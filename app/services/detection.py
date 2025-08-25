import sys
import os
import datetime
import logging
import json
import numpy as np
from pathlib import Path
import tempfile
import cv2
from flask import current_app, url_for

# 设置日志级别
logger = logging.getLogger(__name__)
logger.setLevel(logging.WARNING) # 将日志级别设置为WARNING，减少输出

class DetectionService:
    """检测服务类，处理关键点检测逻辑"""
    
    def __init__(self):
        """初始化检测服务"""
        self.model = None
        self.results_dir = None
        self.last_image_detection = None
        self.last_video_summary = None
        
        # 从环境变量读取阈值
        self.ear_threshold = float(os.environ.get('EAR_THRESHOLD', '0.81'))
        self.mar_threshold = float(os.environ.get('MAR_THRESHOLD', '0.20'))
        self.fatigue_threshold = float(os.environ.get('FATIGUE_THRESHOLD', '0.4'))
        # 使用INFO级别打印初始化信息，但不重复显示已在run.py中显示的内容
        
        # 初始化模型
        self._init_model()
        
    def _init_model(self):
        """初始化关键点检测模型"""
        try:
            # 导入YOLO模块
            from ultralytics import YOLO
            
            # 获取模型路径
            model_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'weights/best.pt')
            if not os.path.exists(model_path):
                raise FileNotFoundError(f"模型文件不存在: {model_path}")
                
            # 加载模型
            self.model = YOLO(model_path)
            # 保留模型加载成功的日志
            logger.info("成功加载关键点检测模型")
        except ImportError as e:
            logger.error(f"导入ultralytics模块失败: {e}")
            raise
        except Exception as e:
            logger.error(f"初始化模型失败: {e}")
            raise
    
    def _get_results_dir(self, username=None):
        """获取结果保存目录，可按用户名组织"""
        if self.results_dir is None:
            self.results_dir = current_app.config['RESULTS_DIR']
            Path(self.results_dir).mkdir(parents=True, exist_ok=True)
        
        # 如果提供了用户名，则创建用户专属目录
        if username:
            user_results_dir = Path(self.results_dir) / username
            user_results_dir.mkdir(parents=True, exist_ok=True)
            return user_results_dir
        
        return self.results_dir
    
    # 计算欧几里得距离
    def _euclidean_dist(self, p1, p2):
        return np.linalg.norm(np.array(p1) - np.array(p2))

    # 计算 EAR（眼睛纵横比）
    def _compute_ear(self, eye_points):
        A = self._euclidean_dist(eye_points[1], eye_points[5])  # 竖直距离1
        B = self._euclidean_dist(eye_points[2], eye_points[4])  # 竖直距离2
        C = self._euclidean_dist(eye_points[0], eye_points[3])  # 水平距离
        ear = (A + B) / (2.0 * C)
        return ear

    # 计算 MAR（嘴巴纵横比）
    def _compute_mar(self, mouth_points):
        A = self._euclidean_dist(mouth_points[1], mouth_points[7])  # 13-19
        B = self._euclidean_dist(mouth_points[2], mouth_points[6])  # 14-18
        C = self._euclidean_dist(mouth_points[3], mouth_points[5])  # 15-17
        D = self._euclidean_dist(mouth_points[0], mouth_points[4])  # 12-16
        mar = (A + B + C) / (3.0 * D)
        return mar
    
    # 计算PERCLOS疲劳值
    def _compute_fatigue(self, eye_closed_frames, total_frames):
        """根据PERCLOS方法计算疲劳值"""
        if total_frames == 0:
            return 0.0
        
        # PERCLOS指标：闭眼时间占比
        perclos = eye_closed_frames / total_frames
        return perclos
    
    # 判断疲劳状态
    def _is_fatigue(self, fatigue_value):
        """判断是否疲劳"""
        return fatigue_value >= self.fatigue_threshold
    
    def detect_image_video(self, file, device='', original_filename=None, username=None):
        """检测图片或视频并返回结果信息"""
        temp_file_path = None
        try:
            # 准备文件和参数
            filename = original_filename if original_filename else file.filename
            temp_file_path = self._save_upload_file(file)
            
            # 获取结果保存目录
            results_dir = self._get_results_dir(username)
            
            # 设置输出目录
            project_dir = Path(results_dir)
            name = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            output_dir = project_dir / name
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # 判断文件类型
            file_extension = os.path.splitext(filename)[1].lower()
            is_video = file_extension in ['.mp4', '.avi', '.mov', '.mkv', '.webm']
            
            if is_video:
                # 处理视频文件
                self._process_video(temp_file_path, output_dir)
            else:
                # 处理图片文件
                self._process_image(temp_file_path, output_dir)
            
            # 构建结果数据
            response_data = self._build_result_data(filename, output_dir, name, username, is_video)
            
            # 清理临时文件
            self._cleanup_temp_file(temp_file_path)
            
            return response_data
            
        except Exception as e:
            logger.error(f"检测过程出错: {str(e)}")
            self._cleanup_temp_file(temp_file_path)
            raise
    
    def _save_upload_file(self, file):
        """保存上传的文件到临时位置"""
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as temp:
            file.save(temp.name)
            return temp.name
    
    def _process_image(self, image_path, output_dir):
        """处理图片文件"""
        # 读取图片
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError("无法读取图片")
        
        # 使用模型进行检测，使用默认置信度0.25
        results = self.model(img, conf=0.25)
        
        # 分析结果和状态变量
        detection_data = []
        eye_closed = False
        mouth_open = False
        avg_ear = 0
        mar = 0
        
        for result in results:
            keypoints = result.keypoints.xy.cpu().squeeze(0).tolist()
            
            # 确保关键点数量为 20
            if len(keypoints) != 20:
                continue
            
            # 获取眼睛和嘴巴的关键点坐标
            left_eye_points = keypoints[0:6]
            right_eye_points = keypoints[6:12]
            mouth_points = keypoints[12:20]
            
            # 计算 EAR 和 MAR
            left_ear = self._compute_ear(left_eye_points)
            right_ear = self._compute_ear(right_eye_points)
            avg_ear = (left_ear + right_ear) / 2.0
            mar = self._compute_mar(mouth_points)
            
            # 判断闭眼或张嘴状态
            eye_closed = avg_ear < self.ear_threshold
            mouth_open = mar > self.mar_threshold
            
            # 保存检测数据到内存（不写入JSON文件）
            detection_result = {
                "avg_ear": float(avg_ear),
                "mar": float(mar),
                "eye_closed": bool(eye_closed),
                "mouth_open": bool(mouth_open)
            }
            detection_data.append(detection_result)
            
            # 在图片上显示状态信息
            status_text = f"EAR: {avg_ear:.2f} | MAR: {mar:.2f}"
            cv2.putText(img, status_text, (30, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            if eye_closed:
                cv2.putText(img, "Eyes Closed", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                cv2.putText(img, "Eyes Open", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            if mouth_open:
                cv2.putText(img, "Mouth Open", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
            else:
                cv2.putText(img, "Mouth Closed", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            
            # 画出关键点
            for pt in keypoints:
                pt_pos = (int(pt[0]), int(pt[1]))
                cv2.circle(img, pt_pos, 2, (0, 255, 0), -1)
        
        # 保存处理后的图片
        result_image_path = os.path.join(output_dir, "result.jpg")
        cv2.imwrite(result_image_path, img)
        
        # 将检测结果保存在全局变量中供后续使用（替代JSON文件）
        self.last_image_detection = {
            "ear": float(avg_ear),
            "mar": float(mar),
            "eye_closed": bool(eye_closed),
            "mouth_open": bool(mouth_open)
        }
    
    def _process_video(self, video_path, output_dir):
        """处理视频文件"""
        # 打开视频文件
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError("无法打开视频文件")
        
        # 获取视频的帧率和尺寸
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # 创建视频写入对象
        output_video_path = os.path.join(output_dir, "result.mp4")
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_video_path, fourcc, fps, (frame_width, frame_height))
        
        # 获取视频的总帧数
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 初始化统计变量
        frame_count = 0
        eye_closed_frames = 0
        mouth_open_frames = 0
        max_ear = 0.0
        min_ear = 1.0
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            
            # 使用模型进行检测，使用默认置信度0.25
            results = self.model(frame, conf=0.25)
            
            # 计算当前的疲劳值
            current_fatigue_value = self._compute_fatigue(eye_closed_frames, frame_count)
            is_fatigue = self._is_fatigue(current_fatigue_value)
            
            # 在图像上显示疲劳信息，使用英文避免中文显示为问号
            fatigue_text = f"Fatigue Index: {current_fatigue_value:.2f}"
            fatigue_status = "Fatigue State" if is_fatigue else "Alert State"
            cv2.putText(frame, fatigue_text, (30, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255) if is_fatigue else (0, 255, 0), 2)
            cv2.putText(frame, fatigue_status, (30, 180), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255) if is_fatigue else (0, 255, 0), 2)
            
            for result in results:
                if len(result.keypoints.xy) == 0:
                    continue
                    
                keypoints = result.keypoints.xy.cpu().squeeze(0).tolist()
                
                # 确保关键点数量为 20
                if len(keypoints) != 20:
                    continue
                
                # 获取眼睛和嘴巴的关键点坐标
                left_eye_points = keypoints[0:6]
                right_eye_points = keypoints[6:12]
                mouth_points = keypoints[12:20]
                
                # 计算 EAR 和 MAR
                left_ear = self._compute_ear(left_eye_points)
                right_ear = self._compute_ear(right_eye_points)
                avg_ear = (left_ear + right_ear) / 2.0
                mar = self._compute_mar(mouth_points)
                
                # 更新统计数据
                max_ear = max(max_ear, avg_ear)
                min_ear = min(min_ear, avg_ear)
                
                # 判断闭眼或张嘴状态
                eye_closed = avg_ear < self.ear_threshold
                mouth_open = mar > self.mar_threshold
                
                # 统计嘴巴张开和眼睛闭合的帧数
                if eye_closed:
                    eye_closed_frames += 1
                if mouth_open:
                    mouth_open_frames += 1
                
                # 在图像上显示状态信息
                status_text = f"EAR: {avg_ear:.2f} | MAR: {mar:.2f}"
                cv2.putText(frame, status_text, (30, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                
                if eye_closed:
                    cv2.putText(frame, "Eyes Closed", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
                else:
                    cv2.putText(frame, "Eyes Open", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
                
                if mouth_open:
                    cv2.putText(frame, "Mouth Open", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
                else:
                    cv2.putText(frame, "Mouth Closed", (30, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
                
                # 显示帧数信息
                cv2.putText(frame, f"Frame: {frame_count}/{total_frames}", (30, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
                
                # 画出关键点
                for pt in keypoints:
                    pt_pos = (int(pt[0]), int(pt[1]))
                    cv2.circle(frame, pt_pos, 2, (0, 255, 0), -1)
            
            # 写入处理后的帧到输出视频
            out.write(frame)
        
        # 计算最终的疲劳值
        final_fatigue_value = self._compute_fatigue(eye_closed_frames, frame_count)
        is_fatigue = self._is_fatigue(final_fatigue_value)
        
        # 释放资源
        cap.release()
        out.release()
        
        # 保存视频摘要数据到内存变量（不写入JSON文件）
        self.last_video_summary = {
            "total_frames": frame_count,
            "eye_closed_frames": eye_closed_frames,
            "mouth_open_frames": mouth_open_frames,
            "max_ear": float(max_ear),
            "min_ear": float(min_ear),
            "fatigue_value": float(final_fatigue_value),
            "is_fatigue": bool(is_fatigue),
            "eye_closed_percentage": float(eye_closed_frames / frame_count * 100) if frame_count > 0 else 0,
            "mouth_open_percentage": float(mouth_open_frames / frame_count * 100) if frame_count > 0 else 0
        }
    
    def _build_result_data(self, filename, output_dir, name, username=None, is_video=False):
        """构建结果数据"""
        # 读取摘要数据（如果是视频）
        summary_data = None
        if is_video:
            summary_data = self.last_video_summary
        
        # 获取检测数据（如果是图片）
        detection_data = None
        if not is_video:
            detection_data = self.last_image_detection
        
        # 移除文件名中的非ASCII字符，避免中文问题
        safe_filename = ''.join(c for c in filename if c.isascii())
        if not safe_filename:  # 如果去除非ASCII后为空，使用默认名称
            safe_filename = "detection_result"
        
        # 构建基本结果数据
        result_data = {
            "filename": safe_filename,  # 使用处理后的安全文件名
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "is_video": is_video,
            "username": username,
            "run_id": name
        }
        
        # 添加结果文件路径
        if is_video:
            # 构建正确的视频结果路径
            result_data["video_path"] = f"/detection/results/{username}/{name}/result.mp4"
            result_data["thumbnail_path"] = None
        else:
            # 构建正确的图片结果路径
            result_data["image_path"] = f"/detection/results/{username}/{name}/result.jpg"
        
        # 添加摘要数据
        if summary_data:
            result_data["summary"] = summary_data
        
        # 添加检测数据
        if detection_data:
            result_data["detection"] = detection_data
        
        return result_data
    
    def _cleanup_temp_file(self, temp_file_path):
        """清理临时文件"""
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except Exception as e:
                logger.warning(f"清理临时文件失败: {e}")

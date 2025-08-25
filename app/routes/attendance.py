from flask import Blueprint, request, jsonify, Response, current_app, session
import cv2
import numpy as np
import logging
import uuid
import time
import threading
import os
import sys
from pathlib import Path
import datetime
import face_recognition  # 假设已安装face_recognition库
from app.utils import face_encoder
import base64
import tempfile
import pickle

# 配置日志
logger = logging.getLogger(__name__)

# 创建蓝图
attendance_bp = Blueprint('attendance', __name__, url_prefix='/attendance')

# 存储活跃的摄像头会话
active_cameras = {}

# 存储用户的采集帧
collected_frames = {}

# 存储生成进度
generation_status = {}

@attendance_bp.route('/start_attendance_camera', methods=['POST'])
def start_attendance_camera():
    """启动打卡用摄像头会话"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        # 获取用户名
        username = session['username']
        
        # 获取打卡模式
        data = request.json
        mode = data.get('mode', 'checkin')  # 默认为上班打卡
        
        # 检查并清理用户现有的摄像头会话
        user_existing_cameras = []
        for cam_id, camera in list(active_cameras.items()):
            if camera.get('username') == username:
                user_existing_cameras.append(cam_id)
                
        # 清理现有的摄像头资源
        for cam_id in user_existing_cameras:
            try:
                # 从活跃摄像头中移除
                del active_cameras[cam_id]
                logger.info(f"为用户 {username} 清理已有摄像头会话: {cam_id}")
            except Exception as e:
                logger.warning(f"清理用户 {username} 已有摄像头会话失败: {str(e)}")
        
        # 生成唯一ID
        camera_id = str(uuid.uuid4())
        
        # 存储会话信息
        active_cameras[camera_id] = {
            'username': username,
            'mode': mode,
            'timestamp': datetime.datetime.now()
        }
        
        # 返回摄像头信息
        return jsonify({
            "status": "success",
            "camera_id": camera_id,
            "mode": mode
        })
    except Exception as e:
        logger.error(f"启动打卡摄像头时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/process_frame', methods=['POST'])
def process_frame():
    """处理前端发送的帧数据"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        # 获取摄像头ID
        camera_id = request.form.get('camera_id')
        if not camera_id or camera_id not in active_cameras:
            return jsonify({"error": "无效的摄像头ID"}), 400
        
        # 获取会话信息
        camera = active_cameras[camera_id]
        
        # 检查是否是当前用户的会话
        if camera.get('username') != session['username']:
            return jsonify({"error": "无权限访问其他用户的摄像头"}), 403
        
        # 获取帧数据（Base64编码的图像）
        frame_data_str = request.form.get('frame')
        if not frame_data_str:
            return jsonify({"error": "未提供帧数据"}), 400
        
        # 解码Base64图像数据
        try:
            # 移除Base64前缀（如果有）
            if 'base64,' in frame_data_str:
                frame_data_str = frame_data_str.split('base64,')[1]
            
            # 解码Base64数据
            image_data = base64.b64decode(frame_data_str)
            
            # 将二进制数据转换为numpy数组
            nparr = np.frombuffer(image_data, np.uint8)
            
            # 解码图像
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if frame is None:
                raise ValueError("解码图像失败")
                
            # 在这里可以保存图像用于调试
            # 临时保存帧用于验证
            username = camera.get('username')
            temp_dir = Path(f'./app/data/faces/{username}/temp')
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            temp_image_path = temp_dir / f'frame_{timestamp}.jpg'
            cv2.imwrite(str(temp_image_path), frame)
            
            # 返回处理后的帧 - 在这里添加简单的标记
            # 添加时间戳到图像
            current_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cv2.putText(frame, current_time, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # 把处理后的帧转换回Base64
            _, buffer = cv2.imencode('.jpg', frame)
            processed_frame_base64 = base64.b64encode(buffer).decode('utf-8')
            
            return jsonify({
                "status": "success",
                "processed_frame": processed_frame_base64
            })
            
        except Exception as e:
            logger.error(f"解码或处理图像数据失败: {str(e)}")
            return jsonify({"error": f"处理图像失败: {str(e)}"}), 400
            
    except Exception as e:
        logger.error(f"处理帧时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/stop_attendance_camera', methods=['POST'])
def stop_attendance_camera():
    """停止打卡摄像头会话"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        username = session['username']
        
        # 获取摄像头ID
        data = request.json
        camera_id = data.get('camera_id')
        
        if camera_id and camera_id in active_cameras:
            # 如果指定了摄像头ID，只清理特定会话
            camera = active_cameras[camera_id]
            
            # 检查是否是当前用户的会话
            if camera.get('username') != username:
                return jsonify({"error": "无权限停止其他用户的摄像头"}), 403
                
            # 从活跃摄像头中移除
            del active_cameras[camera_id]
        else:
            # 否则清理该用户的所有摄像头会话
            for cam_id, camera in list(active_cameras.items()):
                if camera.get('username') == username:
                    # 从活跃摄像头中移除
                    del active_cameras[cam_id]
        
        return jsonify({
            "status": "success", 
            "message": "摄像头会话已停止"
        })
    except Exception as e:
        logger.error(f"停止摄像头时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/verify_face', methods=['POST'])
def verify_face():
    """拍照并验证人脸是否匹配"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        # 获取参数
        data = request.json
        camera_id = data.get('camera_id')
        frame_data = data.get('frame')  # 获取Base64编码的图像
        
        if not camera_id or camera_id not in active_cameras:
            return jsonify({"error": "无效的摄像头ID"}), 400
        
        if not frame_data:
            return jsonify({"error": "未提供图像数据"}), 400
        
        # 获取摄像头会话
        camera = active_cameras[camera_id]
        
        # 检查是否是当前用户的会话
        if camera.get('username') != session['username']:
            return jsonify({"error": "无权限操作其他用户的摄像头"}), 403
        
        # 获取用户名
        username = session['username']
        
        # 解码图像数据
        try:
            # 移除Base64前缀（如果有）
            if 'base64,' in frame_data:
                frame_data = frame_data.split('base64,')[1]
            
            # 解码Base64数据
            image_data = base64.b64decode(frame_data)
            
            # 将二进制数据转换为numpy数组
            nparr = np.frombuffer(image_data, np.uint8)
            
            # 解码图像
            face_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if face_image is None or face_image.size == 0:
                logger.error("解码图像失败")
                return jsonify({"error": "解码图像失败，请重试"}), 500
                
        except Exception as e:
            logger.error(f"处理图像数据时出错: {str(e)}")
            return jsonify({"error": f"处理图像数据时出错: {str(e)}"}), 500
        
        # 确保人脸数据目录存在
        faces_dir = Path('./app/data/faces')
        faces_dir.mkdir(parents=True, exist_ok=True)
        
        # 保存图像用于后续验证
        user_temp_dir = faces_dir / username / 'temp'
        user_temp_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_image_path = user_temp_dir / f'verify_{timestamp}.jpg'
        cv2.imwrite(str(temp_image_path), face_image)
        
        # 处理人脸验证
        success, message, name, match_results = process_attendance(face_image, username, None)
        
        # 保存验证结果到会话
        if success:
            session['face_verified'] = True
            camera['face_verified'] = True
            
            # 人脸验证成功后，清理临时文件夹
            try:
                # 保存最新的验证照片到临时变量
                latest_image_data = None
                if temp_image_path.exists():
                    with open(temp_image_path, 'rb') as f:
                        latest_image_data = f.read()
                
                # 删除整个临时文件夹
                import shutil
                if user_temp_dir.exists():
                    shutil.rmtree(str(user_temp_dir))
                    logger.info(f"已完全清理用户 {username} 的临时文件夹")
                
                # 重新创建临时文件夹
                user_temp_dir.mkdir(parents=True, exist_ok=True)
                
                # 如果有最新的验证照片，将其保存回临时目录
                if latest_image_data:
                    with open(temp_image_path, 'wb') as f:
                        f.write(latest_image_data)
                    logger.info(f"已保留最新验证照片: {temp_image_path}")
            except Exception as e:
                logger.error(f"清理临时文件夹失败: {str(e)}")
        else:
            session['face_verified'] = False
            camera['face_verified'] = False
        
        return jsonify({
            "status": "success" if success else "error",
            "success": success,
            "message": message,
            "name": name,
            "match_results": match_results,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    except Exception as e:
        logger.error(f"处理人脸验证请求时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/capture_attendance', methods=['POST'])
def capture_attendance():
    """拍照并处理打卡请求"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        # 获取参数
        data = request.json
        camera_id = data.get('camera_id')
        frame_data = data.get('frame')  # 获取Base64编码的图像
        mode = data.get('mode', 'checkin')  # 默认为上班打卡
        
        if not camera_id or camera_id not in active_cameras:
            return jsonify({"error": "无效的摄像头ID"}), 400
            
        if not frame_data:
            return jsonify({"error": "未提供图像数据"}), 400
        
        # 获取摄像头会话
        camera = active_cameras[camera_id]
        
        # 检查是否是当前用户的会话
        if camera.get('username') != session['username']:
            return jsonify({"error": "无权限操作其他用户的摄像头"}), 403
        
        # 获取用户名
        username = session['username']
        
        # 解码图像数据
        try:
            # 移除Base64前缀（如果有）
            if 'base64,' in frame_data:
                frame_data = frame_data.split('base64,')[1]
            
            # 解码Base64数据
            image_data = base64.b64decode(frame_data)
            
            # 将二进制数据转换为numpy数组
            nparr = np.frombuffer(image_data, np.uint8)
            
            # 解码图像
            face_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if face_image is None or face_image.size == 0:
                logger.error("解码图像失败")
                return jsonify({"error": "解码图像失败，请重试"}), 500
                
        except Exception as e:
            logger.error(f"处理图像数据时出错: {str(e)}")
            return jsonify({"error": f"处理图像数据时出错: {str(e)}"}), 500
        
        # 确保人脸数据目录存在
        faces_dir = Path('./app/data/faces')
        faces_dir.mkdir(parents=True, exist_ok=True)
        
        # 处理打卡
        success, message, name, match_results = process_attendance(face_image, username, mode)
        
        if success:
            # 打卡成功，记录到数据库
            if hasattr(current_app, 'attendance_service'):
                current_app.attendance_service.record_attendance(username, mode)
                
                # 获取用户今日打卡记录
                today_record = current_app.attendance_service.get_today_record(username)
            else:
                today_record = None
            
            # 生成时间戳
            timestamp = datetime.datetime.now()
            formatted_time = timestamp.strftime("%Y-%m-%d %H:%M:%S")
            
            # 清理临时文件夹中的验证图像
            try:
                temp_dir = Path(f'./app/data/faces/{username}/temp')
                if temp_dir.exists():
                    import shutil
                    shutil.rmtree(str(temp_dir))
                    logger.info(f"已清理用户 {username} 打卡验证的临时文件夹")
            except Exception as e:
                logger.error(f"清理打卡验证的临时文件失败: {str(e)}")
            
            return jsonify({
                "status": "success",
                "success": True,
                "message": message,
                "name": name,
                "mode": mode,
                "timestamp": formatted_time,
                "today_record": today_record,
                "formatted_time": {
                    "date": timestamp.strftime("%Y年%m月%d日"),
                    "time": timestamp.strftime("%H:%M:%S"),
                    "weekday": ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][timestamp.weekday()]
                },
                "match_results": match_results
            })
        else:
            # 即使验证失败也清理临时文件夹
            try:
                temp_dir = Path(f'./app/data/faces/{username}/temp')
                if temp_dir.exists():
                    import shutil
                    shutil.rmtree(str(temp_dir))
                    logger.info(f"已清理用户 {username} 验证失败的临时文件夹")
            except Exception as e:
                logger.error(f"清理验证失败的临时文件失败: {str(e)}")
                
            return jsonify({
                "status": "error",
                "success": False,
                "message": message,
                "mode": mode,
                "match_results": match_results
            })
    except Exception as e:
        logger.error(f"处理打卡请求时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/get_attendance_records', methods=['GET'])
def get_attendance_records():
    """获取用户的打卡记录"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        username = session['username']
        records = []
        
        # 从服务获取记录
        if hasattr(current_app, 'attendance_service'):
            records = current_app.attendance_service.get_user_records(username)
        
        return jsonify({
            "status": "success",
            "records": records
        })
    except Exception as e:
        logger.error(f"获取打卡记录时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/generate_face_encodings', methods=['POST'])
def generate_face_encodings_route():
    """手动生成用户的人脸特征向量"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        username = session['username']
        
        # 调用生成特征向量的函数
        success, message = face_encoder.generate_face_encodings(username)
        
        if success:
            return jsonify({
                "status": "success",
                "message": message,
                "username": username
            })
        else:
            return jsonify({
                "status": "error",
                "message": message,
                "username": username
            }), 400
    except Exception as e:
        logger.error(f"生成特征向量时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/check_face_encodings', methods=['GET'])
def check_face_encodings():
    """检查用户是否已有人脸特征向量"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        username = session['username']
        
        # 检查特征向量文件是否存在
        encoding_file = Path(f'./app/data/faces/{username}/weight/face_encodings.pkl')
        has_encodings = encoding_file.exists()
        
        return jsonify({
            "status": "success",
            "has_encodings": has_encodings,
            "username": username
        })
    except Exception as e:
        logger.error(f"检查特征向量时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/upload_face_photo', methods=['POST'])
def upload_face_photo():
    """处理上传的图片进行人脸验证"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        # 检查是否有文件上传
        if 'photo' not in request.files:
            return jsonify({'status': 'error', 'message': '没有上传文件'}), 400
        
        photo_file = request.files['photo']
        
        # 检查文件名是否为空
        if photo_file.filename == '':
            return jsonify({'status': 'error', 'message': '未选择文件'}), 400
        
        # 检查文件类型
        if not photo_file.filename.lower().endswith(('.png', '.jpg', '.jpeg')):
            return jsonify({'status': 'error', 'message': '只支持PNG和JPG格式的图片'}), 400
        
        # 获取用户名
        username = session['username']
        
        # 保存上传的图片到临时文件
        try:
            # 确保用户临时目录存在
            user_temp_dir = Path(f'./app/data/faces/{username}/temp')
            user_temp_dir.mkdir(parents=True, exist_ok=True)
            
            # 生成带时间戳的文件名
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            temp_image_path = user_temp_dir / f'upload_{timestamp}.jpg'
            
            # 保存文件
            photo_file.save(str(temp_image_path))
            logger.info(f"已保存上传图像到用户临时目录: {temp_image_path}")
            
        except Exception as e:
            logger.error(f"保存上传图像时出错: {str(e)}")
            return jsonify({"error": f"保存图像时出错: {str(e)}"}), 500
        
        # 读取保存的图片并处理
        try:
            # 读取图像
            face_image = cv2.imread(str(temp_image_path))
            if face_image is None or face_image.size == 0:
                return jsonify({"error": "无法读取上传的图像，请确保图片格式正确"}), 400
            
            # 转换图像格式（如果需要）
            if len(face_image.shape) == 3 and face_image.shape[2] == 4:  # 如果是RGBA
                face_image = cv2.cvtColor(face_image, cv2.COLOR_RGBA2RGB)
            
        except Exception as e:
            logger.error(f"处理上传图像时出错: {str(e)}")
            return jsonify({"error": f"处理图像时出错: {str(e)}"}), 500
        
        # 处理人脸验证
        success, message, name, match_results = process_attendance(face_image, username, None)
        
        # 确保success是Python原生bool类型
        success = bool(success)
        
        # 保存验证结果到会话
        session['face_verified'] = success
        
        # 确保所有JSON数据都是可序列化的
        response_data = {
            "status": "success" if success else "error",
            "success": success,
            "message": message,
            "name": name,
            "match_results": match_results,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "uploaded_image": str(temp_image_path)
        }
        
        return jsonify(response_data)
    except Exception as e:
        logger.error(f"处理上传图片验证时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/collect_frame', methods=['POST'])
def collect_frame():
    """接收前端发送的采集帧"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        username = session['username']
        
        # 获取帧数据
        data = request.json
        frame_data = data.get('frame')
        
        if not frame_data:
            return jsonify({"error": "未提供帧数据"}), 400
        
        # 确保用户目录存在
        frames_dir = Path(f'./app/data/faces/{username}/collected_frames')
        frames_dir.mkdir(parents=True, exist_ok=True)
        
        # 解码Base64数据
        if 'base64,' in frame_data:
            frame_data = frame_data.split('base64,')[1]
            
        # 保存帧
        timestamp = int(time.time() * 1000)
        frame_path = frames_dir / f'frame_{timestamp}.jpg'
        
        # 解码并保存图像
        image_data = base64.b64decode(frame_data)
        with open(frame_path, 'wb') as f:
            f.write(image_data)
        
        # 初始化用户的帧列表（如果不存在）
        if username not in collected_frames:
            collected_frames[username] = []
            
        # 添加帧路径
        collected_frames[username].append(str(frame_path))
        
        # 获取面部信息进行简单检测
        try:
            # 将二进制数据转换为numpy数组
            nparr = np.frombuffer(image_data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            # 检测人脸
            face_locations = face_recognition.face_locations(frame)
            faces_count = len(face_locations)
            
            message = f"已采集帧: {len(collected_frames[username])}, 检测到 {faces_count} 张人脸"
            status = "success" if faces_count > 0 else "warning"
            
            return jsonify({
                "status": status,
                "message": message,
                "faces_count": faces_count
            })
            
        except Exception as e:
            logger.error(f"检测人脸出错: {str(e)}")
            return jsonify({
                "status": "warning",
                "message": f"已采集帧: {len(collected_frames[username])}, 但分析失败",
                "faces_count": 0
            })
            
    except Exception as e:
        logger.error(f"处理采集帧时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/process_collected_frames', methods=['POST'])
def process_collected_frames():
    """处理采集的帧并生成特征向量"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        username = session['username']
        
        # 检查是否有采集的帧
        if username not in collected_frames or not collected_frames[username]:
            return jsonify({"error": "没有采集到帧数据"}), 400
        
        # 初始化进度状态
        generation_status[username] = {
            'progress': 0,
            'message': '正在准备处理...',
            'completed': False,
            'error': None
        }
        
        # 在后台线程中处理特征生成
        threading.Thread(target=generate_features_from_frames, args=(username,)).start()
        
        return jsonify({
            "status": "success",
            "message": "后台开始处理帧数据",
            "frames_count": len(collected_frames[username])
        })
        
    except Exception as e:
        logger.error(f"开始处理采集帧时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/check_generation_progress', methods=['GET'])
def check_generation_progress():
    """检查特征生成进度"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        username = session['username']
        
        # 检查是否有进度信息
        if username not in generation_status:
            return jsonify({
                "status": "error",
                "message": "未找到生成进度信息",
                "progress": 0,
                "completed": False
            }), 404
        
        # 返回进度信息
        status_info = generation_status[username]
        
        return jsonify({
            "status": "success" if not status_info.get('error') else "error",
            "message": status_info.get('message', '处理中...'),
            "progress": status_info.get('progress', 0),
            "completed": status_info.get('completed', False),
            "error": status_info.get('error')
        })
        
    except Exception as e:
        logger.error(f"检查生成进度时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

def generate_features_from_frames(username):
    """从采集的帧中生成特征向量（在后台线程中运行）"""
    try:
        # 更新状态
        generation_status[username]['message'] = '开始处理帧...'
        generation_status[username]['progress'] = 5
        
        # 获取采集的帧路径
        frame_paths = collected_frames.get(username, [])
        
        if not frame_paths:
            generation_status[username]['error'] = "没有采集到帧"
            generation_status[username]['completed'] = True
            return
        
        # 确保目录存在
        user_dir = Path(f'./app/data/faces/{username}')
        weight_dir = user_dir / 'weight'
        weight_dir.mkdir(parents=True, exist_ok=True)
        
        # 提取特征向量的目标文件
        encoding_file = weight_dir / 'face_encodings.pkl'
        
        # 保存到正式训练图像目录
        raw_dir = user_dir / 'raw'
        raw_dir.mkdir(parents=True, exist_ok=True)
        
        # 更新状态
        generation_status[username]['message'] = '分析帧中的人脸...'
        generation_status[username]['progress'] = 15
        
        # 准备存储特征向量
        face_encodings = []
        valid_frames = 0
        total_frames = len(frame_paths)
        
        # 处理每一帧
        for i, frame_path in enumerate(frame_paths):
            try:
                # 读取图像
                image = cv2.imread(frame_path)
                if image is None:
                    continue
                
                # 检测人脸
                face_locations = face_recognition.face_locations(image)
                
                # 如果检测到人脸
                if face_locations:
                    # 获取第一个人脸
                    top, right, bottom, left = face_locations[0]
                    
                    # 提取人脸区域
                    face_image = image[top:bottom, left:right]
                    
                    # 保存到训练目录
                    timestamp = int(time.time() * 1000) + i
                    train_path = raw_dir / f'face_{timestamp}.jpg'
                    cv2.imwrite(str(train_path), face_image)
                    
                    # 提取特征向量
                    encodings = face_recognition.face_encodings(image, [face_locations[0]])
                    
                    if encodings:
                        face_encodings.append(encodings[0])
                        valid_frames += 1
                
                # 更新进度
                progress = 15 + int((i + 1) / total_frames * 70)
                generation_status[username]['progress'] = min(85, progress)
                generation_status[username]['message'] = f'已处理 {i+1}/{total_frames} 帧, 有效帧: {valid_frames}'
                
            except Exception as e:
                logger.error(f"处理帧 {frame_path} 时出错: {str(e)}")
                continue
        
        # 检查是否提取到了足够的特征向量
        if len(face_encodings) < 3:
            generation_status[username]['error'] = "未能提取到足够的有效人脸特征，请重新采集"
            generation_status[username]['completed'] = True
            return
        
        # 更新状态
        generation_status[username]['message'] = '保存特征向量...'
        generation_status[username]['progress'] = 90
        
        # 保存特征向量
        with open(encoding_file, 'wb') as f:
            pickle.dump(face_encodings, f)
        
        # 清理临时帧文件
        for frame_path in frame_paths:
            try:
                os.remove(frame_path)
            except Exception:
                pass
        
        # 清理所有临时文件夹，只保留weight文件夹
        try:
            # 清理临时目录
            temp_dir = user_dir / 'temp'
            if temp_dir.exists():
                import shutil
                shutil.rmtree(str(temp_dir))
                logger.info(f"已清理用户 {username} 的临时文件夹")
            
            # 清理采集帧目录 - 已处理完成后不再需要
            collected_frames_dir = user_dir / 'collected_frames'
            if collected_frames_dir.exists():
                import shutil
                shutil.rmtree(str(collected_frames_dir))
                logger.info(f"已清理用户 {username} 的采集帧目录")
            
            # 清理原始图像目录 - 特征向量已生成后不再需要
            raw_dir = user_dir / 'raw'
            if raw_dir.exists():
                import shutil
                shutil.rmtree(str(raw_dir))
                logger.info(f"已清理用户 {username} 的原始图像目录")
        except Exception as e:
            logger.error(f"清理临时文件失败: {str(e)}")
        
        # 清理采集状态
        if username in collected_frames:
            del collected_frames[username]
        
        # 标记完成
        generation_status[username]['message'] = f'成功! 已提取 {len(face_encodings)} 个特征向量'
        generation_status[username]['progress'] = 100
        generation_status[username]['completed'] = True
        
        logger.info(f"为用户 {username} 成功生成 {len(face_encodings)} 个特征向量")
        
    except Exception as e:
        logger.error(f"生成特征向量时出错: {str(e)}")
        generation_status[username]['error'] = str(e)
        generation_status[username]['completed'] = True

def process_attendance(face_image, username, mode):
    """处理打卡，比对人脸"""
    try:
        # 检查用户目录是否存在
        faces_dir = Path('./app/data/faces')
        user_dir = faces_dir / username
        
        # 加载用户的特征向量
        known_encodings = face_encoder.load_face_encodings(username)
        
        # 如果没有特征向量，直接返回错误信息
        if not known_encodings:
            logger.warning(f"未找到用户 {username} 的特征向量，不再自动生成")
            return False, "未找到您的人脸特征数据。请点击下方'生成人脸特征'按钮生成特征向量后再尝试打卡。", None, None
        
        logger.info(f"成功加载 {len(known_encodings)} 个特征向量")
        
        # 检测上传图像中的人脸
        face_locations = face_recognition.face_locations(face_image)
        if not face_locations:
            return False, "未检测到人脸，请正对摄像头", None, None
        
        logger.info(f"检测到 {len(face_locations)} 个人脸")
        
        # 编码检测到的人脸
        face_encodings = face_recognition.face_encodings(face_image, face_locations)
        
        # 存储匹配结果
        match_results = []
        best_similarity = 0  # 记录最佳匹配度
        is_match = False    # 默认匹配失败
        threshold = 0.5     # 匹配阈值
        
        # 比对人脸
        for face_encoding in face_encodings:
            # 与特征向量进行比较
            for i, known_encoding in enumerate(known_encodings):
                # 计算人脸距离（越小越相似）
                face_distance = face_recognition.face_distance([known_encoding], face_encoding)[0]
                # 使用距离计算相似度（1表示完全匹配，0表示完全不匹配）
                # 确保转换为Python原生float类型
                similarity = float(1.0 - face_distance)
                # 记录匹配结果 - 转换为Python原生bool类型
                current_match = bool(similarity > threshold)
                
                # 更新匹配状态
                if current_match:
                    is_match = True
                
                # 记录最佳相似度
                if similarity > best_similarity:
                    best_similarity = similarity
                
                match_results.append({
                    "vector": f"特征向量 #{i+1}",
                    "similarity": round(similarity * 100, 2),  # 转换为百分比
                    "match": current_match
                })
                
                logger.info(f"与特征向量 #{i+1} 的相似度: {similarity:.4f}（阈值{threshold}）")
            
            # 只要有特征向量匹配成功就通过
            if is_match:
                # 记录详细日志
                action_msg = "人脸验证" if mode is None else f"{mode}打卡"
                logger.info(f"用户 {username} {action_msg}成功！最佳匹配率: {best_similarity:.4f}，时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                
                # 返回结果
                if mode is None:
                    return True, f"人脸验证成功", username, match_results
                else:
                    return True, f"{'上班' if mode == 'checkin' else '下班'}打卡成功", username, match_results
        
        # 如果没有匹配成功，返回详细的匹配信息
        if best_similarity > 0:
            # 检测到人脸但匹配失败，返回最佳匹配度
            failure_message = f"人脸匹配失败: 最佳匹配度 {best_similarity:.2f}，低于阈值 {threshold}"
            logger.warning(f"用户 {username} 人脸匹配失败: 最佳匹配度 {best_similarity:.2f}，低于阈值 {threshold}")
            return False, failure_message, None, match_results
        else:
            # 没有任何匹配结果
            return False, "人脸匹配失败: 无法识别该人脸", None, match_results
        
    except Exception as e:
        logger.error(f"处理人脸识别时出错: {str(e)}")
        return False, f"人脸识别过程出错: {str(e)}", None, None

@attendance_bp.route('/cleanup_temp_files', methods=['POST'])
def cleanup_temp_files():
    """清理临时文件，只保留weight文件夹中的权重文件"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        username = session['username']
        
        # 获取用户路径
        user_dir = Path(f'./app/data/faces/{username}')
        
        # 检查用户目录是否存在
        if not user_dir.exists():
            return jsonify({
                "status": "warning",
                "message": "用户目录不存在"
            })
        
        # 清理临时文件夹
        temp_dir = user_dir / 'temp'
        if temp_dir.exists():
            try:
                import shutil
                shutil.rmtree(str(temp_dir))
                logger.info(f"已清理用户 {username} 的临时文件夹")
            except Exception as e:
                logger.error(f"清理临时文件夹出错: {str(e)}")
        
        # 清理采集帧文件夹
        frames_dir = user_dir / 'collected_frames'
        if frames_dir.exists():
            try:
                import shutil
                shutil.rmtree(str(frames_dir))
                logger.info(f"已清理用户 {username} 的采集帧文件夹")
            except Exception as e:
                logger.error(f"清理采集帧文件夹出错: {str(e)}")
        
        # 清理原始图像文件夹
        raw_dir = user_dir / 'raw'
        if raw_dir.exists():
            try:
                import shutil
                shutil.rmtree(str(raw_dir))
                logger.info(f"已清理用户 {username} 的原始图像文件夹")
            except Exception as e:
                logger.error(f"清理原始图像文件夹出错: {str(e)}")
        
        # 检查权重文件是否存在
        weight_dir = user_dir / 'weight'
        encoding_file = weight_dir / 'face_encodings.pkl'
        
        if not encoding_file.exists():
            return jsonify({
                "status": "error",
                "message": "权重文件不存在"
            })
        
        return jsonify({
            "status": "success",
            "message": "临时文件清理完成"
        })
        
    except Exception as e:
        logger.error(f"清理临时文件时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@attendance_bp.route('/cleanup_old_temp_files', methods=['POST'])
def cleanup_old_temp_files():
    """定期清理过期的临时文件（可由前端定期调用）"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
            
        username = session['username']
        
        # 获取用户路径
        user_dir = Path(f'./app/data/faces/{username}')
        
        # 检查用户目录是否存在
        if not user_dir.exists():
            return jsonify({
                "status": "warning",
                "message": "用户目录不存在"
            })
        
        # 清理临时文件夹中超过1小时的文件
        temp_dir = user_dir / 'temp'
        if temp_dir.exists():
            try:
                current_time = time.time()
                file_count = 0
                
                # 遍历所有文件
                for file_path in temp_dir.glob('*'):
                    if file_path.is_file():
                        # 获取文件修改时间
                        file_mod_time = file_path.stat().st_mtime
                        # 如果文件超过1小时未修改
                        if current_time - file_mod_time > 3600:  # 3600秒 = 1小时
                            file_path.unlink()
                            file_count += 1
                
                if file_count > 0:
                    logger.info(f"已清理用户 {username} 的 {file_count} 个过期临时文件")
                
                # 如果临时目录为空，则删除目录
                if not any(temp_dir.iterdir()):
                    temp_dir.rmdir()
                    logger.info(f"已删除用户 {username} 的空临时目录")
                    
            except Exception as e:
                logger.error(f"清理过期临时文件出错: {str(e)}")
        
        return jsonify({
            "status": "success",
            "message": "过期临时文件清理完成"
        })
        
    except Exception as e:
        logger.error(f"清理过期临时文件时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500 
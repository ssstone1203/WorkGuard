from flask import Blueprint, request, jsonify, Response, current_app, session, url_for, send_file
import cv2
import numpy as np
import logging
import uuid
import time
import threading
import os
import json
import csv
from datetime import datetime
from pathlib import Path
import torch
import base64
import sys
import pandas as pd
import flask
import socket as socket_lib
import requests

# 配置日志
logger = logging.getLogger(__name__)

# 创建蓝图
realtime_bp = Blueprint('realtime', __name__, url_prefix='/realtime')

# Server酱推送配置
SERVER_CHAN_KEY = "SCT290586TERHahEcTwD9grS4ho6lNnFdO"
SERVER_CHAN_URL = "https://sctapi.ftqq.com/{}.send"

# 推送相关全局变量
last_push_time = 0
push_cooldown = 30  # 5分钟冷却时间，避免频繁推送

# 存储活跃的检测会话
active_detections = {}

# 存储实时疲劳检测数据的全局变量
realtime_fatigue_data = {
    'frame_history': [],       # 存储最近帧的历史记录 {timestamp: float, eye_closed: bool, mouth_open: bool}
    'fatigue_value': 0.0,      # PERCLOS疲劳值
    'is_fatigue': False,       # 是否疲劳
    'last_fatigue_status': False, # 上次的疲劳状态，用于检测状态变化
    'last_alert_time': 0,      # 上次发送疲劳警报的时间
    'last_reset': time.time()  # 上次重置时间
}

# RTMP流相关全局变量
rtmp_frame_buffer = None
rtmp_frame_lock = threading.Lock()
is_rtmp_receiving = False
rtmp_receive_thread = None
rtmp_url = os.environ.get('RTMP_URL', 'rtmp://172.24.31.180:1935/live/test')

# 将原有的存储从开发板接收到的最新数据的全局变量修改为字典的字典
device_data = {
    '1234': {  # 飞腾派
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    },
    '1235': {  # 龙芯派
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    },
    '1236': {  # 设备3
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    },
    '1237': {  # 设备4
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    },
    '1238': {  # 设备5
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    },
    '1239': {  # 设备6
        'breaths': 0,      # 每分钟呼吸频率
        'heart': 0,        # 每分钟心跳
        'ppm0': 0.0,       # 烟雾浓度(ppm)
        'ppm1': 0.0,       # 有害气体浓度(ppm)
        'humidity': 0.0,   # 湿度(%)
        'temperature': 0.0,# 温度(摄氏度)
        'shoulders': True, # 肩膀姿势(True表示正常, False表示高低肩)
        'head': True,      # 头部姿势(True表示正常, False表示头过低)
        'last_update': 0,  # 最后更新时间戳
        'device_ip': None  # 连接的设备IP地址
    }
}

# 设备数据接收线程锁
device_data_lock = threading.Lock()

# Socket服务器线程
socket_server_threads = {}
is_socket_running = {
    '1234': False,
    '1235': False,
    '1236': False,
    '1237': False,
    '1238': False,
    '1239': False
}

# 当前使用的设备端口（默认使用飞腾派）
current_device_port = '1234'

# 添加客户端连接字典，用于存储连接到服务器的设备socket
client_connections = {
    '1234': None,  # 飞腾派
    '1235': None,   # 龙芯派
    '1236': None,   # 设备3
    '1237': None,   # 设备4
    '1238': None,   # 设备5
    '1239': None    # 设备6
}
client_connections_lock = threading.Lock()

# 用户验证辅助函数
def check_user_authenticated():
    """检查用户是否已认证"""
    if 'username' not in session:
        return False, jsonify({'status': 'error', 'message': '请先登录'}), 401
    return True, None, None

def receive_rtmp_stream():
    """从RTMP流接收视频帧的线程函数"""
    global rtmp_frame_buffer, is_rtmp_receiving
    
    logger.info(f"开始接收RTMP流: {rtmp_url}")
    
    try:
        # 使用OpenCV的VideoCapture打开RTMP流
        cap = cv2.VideoCapture(rtmp_url)
        
        if not cap.isOpened():
            logger.error("无法打开RTMP流")
            is_rtmp_receiving = False
            return
            
        # 读取和处理视频帧
        while is_rtmp_receiving:
            ret, frame = cap.read()
            
            if not ret:
                logger.warning("无法读取帧，可能流已断开，尝试重新连接...")
                # 尝试重新打开流
                cap.release()
                time.sleep(2)  # 等待2秒后重试
                cap = cv2.VideoCapture(rtmp_url)
                continue
                
            # 更新帧缓冲区
            with rtmp_frame_lock:
                rtmp_frame_buffer = frame
                
            # 降低CPU使用率
            time.sleep(0.01)
            
        # 清理资源
        cap.release()
        logger.info("停止接收RTMP流")
        
    except Exception as e:
        logger.error(f"接收RTMP流时发生错误: {str(e)}")
        is_rtmp_receiving = False

def start_rtmp_receiver():
    """启动RTMP接收线程"""
    global is_rtmp_receiving, rtmp_receive_thread
    
    if not is_rtmp_receiving:
        is_rtmp_receiving = True
        rtmp_receive_thread = threading.Thread(target=receive_rtmp_stream)
        rtmp_receive_thread.daemon = True
        rtmp_receive_thread.start()
        logger.info("RTMP接收线程已启动")
        
def stop_rtmp_receiver():
    """停止RTMP接收线程"""
    global is_rtmp_receiving
    
    if is_rtmp_receiving:
        is_rtmp_receiving = False
        logger.info("已发出停止RTMP接收线程的信号")

@realtime_bp.route('/check-available-devices', methods=['GET'])
def check_available_devices():
    """检查可用的计算设备"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        # 检查CUDA可用性
        cuda_available = torch.cuda.is_available()
        cuda_device_count = torch.cuda.device_count() if cuda_available else 0
        cuda_devices = []
        
        # 获取CUDA设备信息
        if cuda_available:
            for i in range(cuda_device_count):
                device_name = torch.cuda.get_device_name(i)
                cuda_devices.append(device_name)
        
        return jsonify({
            'status': 'success',
            'cuda_available': cuda_available,
            'cuda_device_count': cuda_device_count,
            'cuda_devices': cuda_devices
        })
    except Exception as e:
        logger.error(f"检查可用设备时出错: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@realtime_bp.route('/start_realtime_detection', methods=['POST'])
def start_realtime_detection():
    """启动实时检测"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        # 获取用户名
        username = session['username']
        
        # 生成唯一ID
        detection_id = str(uuid.uuid4())
        
        # 获取参数，设备类型和模式
        device = request.form.get('device', '')
        mode = request.form.get('mode', 'demo')  # 模式：demo(演示模式) 或 focus(专注模式)
        data_source = request.form.get('data_source', '1234')  # 新增：数据源选择参数
        
        # 保存选择的数据源
        global current_device_port
        current_device_port = data_source
        
        logger.info(f"用户 {username} 启动实时检测，设备: {device}, 模式: {mode}, 数据源: {data_source}")
        
        # 确保静态目录存在
        stream_dir = Path('./app/static/camera_stream')
        stream_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成流图像路径
        stream_image_path = stream_dir / f'{detection_id}.jpg'
        
        # 准备结果保存目录
        results_dir = current_app.config['RESULTS_DIR']
        user_results_dir = Path(results_dir) / username if username else Path(results_dir)
        user_results_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建本次检测的唯一目录
        detection_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        detection_dir = user_results_dir / f'realtime_{detection_time}'
        detection_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建一个空白图像初始化
        blank_image = np.ones((480, 640, 3), np.uint8) * 255
        cv2.putText(blank_image, '初始化中...', (150, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        cv2.imwrite(str(stream_image_path), blank_image)
        
        # 如果是专注模式，确保RTMP接收线程和Socket服务器已启动
        if mode == 'focus':
            if not is_rtmp_receiving:
                start_rtmp_receiver()
            
            # 确保设备数据接收服务器已启动（为选定的数据源）
            if not is_socket_running[data_source]:
                start_socket_server(int(data_source))

        # 存储会话信息
        active_detections[detection_id] = {
            'stop': False,
            'stream_image_path': str(stream_image_path),
            'username': username,
            'detection_dir': str(detection_dir),
            'detection_time': detection_time,
            'mode': mode,  # 保存模式信息
            'data_source': data_source,  # 保存数据源信息
            'data': {
                'frames': [],
                'environment_data': [],  # 为专注模式添加环境数据存储
                'statistics': {
                    'total_frames': int(0),
                    'processed_frames': int(0),
                    'eye_closed_frames': int(0),
                    'mouth_open_frames': int(0),
                    'max_ear': float(0.0),
                    'min_ear': float(1.0)
                }
            }
        }
        
        # 重置疲劳检测计数器
        reset_fatigue_counters()
        
        # 尝试加载模型
        try:
            from ultralytics import YOLO
            
            # 获取模型路径
            sys_path = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            weights_path = os.path.join(sys_path, 'weights', 'best.pt')
            
            if not os.path.exists(weights_path):
                raise FileNotFoundError(f"模型文件不存在: {weights_path}")
            
            # 加载模型
            model = YOLO(weights_path)
            logger.info(f"成功加载关键点检测模型")
            
            # 存储模型到会话信息中
            active_detections[detection_id]['model'] = model
            active_detections[detection_id]['device'] = device
            
        except Exception as e:
            error_msg = f"加载模型出错: {e}"
            logger.error(error_msg)
            # 显示错误信息
            error_image = np.ones((480, 640, 3), np.uint8) * 255
            cv2.putText(error_image, 'Error: Failed to load model', 
                      (50, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            cv2.imwrite(stream_image_path, error_image)
            return jsonify({"error": error_msg}), 500
        
        # 返回检测信息和流URL
        return jsonify({
            "status": "success",
            "detection_id": detection_id,
            "mode": mode,
            "data_source": data_source
        })
    except Exception as e:
        logger.error(f"启动实时检测时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@realtime_bp.route('/process_frame', methods=['POST'])
def process_frame():
    """处理前端发送的帧数据"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        # 获取检测ID
        detection_id = request.form.get('detection_id')
        if not detection_id or detection_id not in active_detections:
            return jsonify({"error": "无效的检测ID"}), 400
        
        # 获取会话信息
        detection = active_detections[detection_id]
        
        # 检查是否是当前用户的会话
        if detection.get('username') != session['username']:
            return jsonify({"error": "无权限访问其他用户的检测"}), 403
        
        # 检查是否已停止
        if detection.get('stop', False):
            return jsonify({"error": "检测已停止"}), 400
        
        # 检查是否是预热帧
        is_warmup = request.form.get('is_warmup') == 'true'
        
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
        except Exception as e:
            logger.error(f"解码图像数据失败: {str(e)}")
            return jsonify({"error": f"解码图像数据失败: {str(e)}"}), 400
        
        # 获取模型和设备
        model = detection.get('model')
        device = detection.get('device', '')
        
        if model is None:
            return jsonify({"error": "模型未初始化"}), 500
        
        # 处理帧
        try:
            # 更新帧计数
            frame_count = detection['data']['statistics']['total_frames'] + 1
            detection['data']['statistics']['total_frames'] = frame_count
            
            # 初始化变量，防止在没有检测到人脸时出错
            avg_ear = 0.0
            mar = 0.0
            
            # 创建帧数据结构
            frame_data_dict = {
                "frame_index": frame_count,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],  # 添加毫秒级时间戳
                "ear": float(avg_ear),
                "mar": float(mar),
                "fatigue_value": float(0.0)
            }
            
            # 使用模型进行关键点检测
            results = model(frame, conf=0.25)
            
            # 计算当前疲劳值并获取状态
            fatigue_data = compute_fatigue()
            
            # 更新帧数据中的疲劳值
            frame_data_dict["fatigue_value"] = float(fatigue_data['fatigue_value'])
            
            # 计算 EAR（眼睛纵横比）
            def compute_ear(eye_points):
                A = euclidean_dist(eye_points[1], eye_points[5])  # 竖直距离1
                B = euclidean_dist(eye_points[2], eye_points[4])  # 竖直距离2
                C = euclidean_dist(eye_points[0], eye_points[3])  # 水平距离
                return (A + B) / (2.0 * C)

            # 计算 MAR（嘴巴纵横比）
            def compute_mar(mouth_points):
                A = euclidean_dist(mouth_points[1], mouth_points[7])  # 13-19
                B = euclidean_dist(mouth_points[2], mouth_points[6])  # 14-18
                C = euclidean_dist(mouth_points[3], mouth_points[5])  # 15-17
                D = euclidean_dist(mouth_points[0], mouth_points[4])  # 12-16
                return (A + B + C) / (3.0 * D)
            
            # 设置阈值
            ear_threshold = float(current_app.config.get('EAR_THRESHOLD', 0.81))
            mar_threshold = float(current_app.config.get('MAR_THRESHOLD', 0.20))
            # FATIGUE_THRESHOLD 会在 compute_fatigue 中获取
            
            # 处理检测结果
            has_detection = False
            eye_closed = False  # <--- 初始化 eye_closed
            mouth_open = False  # <--- 初始化 mouth_open
            for result in results:
                if len(result.keypoints.xy) == 0:
                    continue
                    
                keypoints = result.keypoints.xy.cpu().squeeze(0).tolist()
                
                # 确保关键点数量为 20
                if len(keypoints) != 20:
                    continue
                
                # 标记已检测到人脸
                has_detection = True
                
                # 获取眼睛和嘴巴的关键点坐标
                left_eye_points = keypoints[0:6]
                right_eye_points = keypoints[6:12]
                mouth_points = keypoints[12:20]
                
                # 计算 EAR 和 MAR
                left_ear = compute_ear(left_eye_points)
                right_ear = compute_ear(right_eye_points)
                avg_ear = (left_ear + right_ear) / 2.0
                mar = compute_mar(mouth_points)
                
                # 更新帧数据
                frame_data_dict["ear"] = float(avg_ear)
                frame_data_dict["mar"] = float(mar)
                
                # 判断闭眼或张嘴状态
                eye_closed = avg_ear < ear_threshold
                mouth_open = mar > mar_threshold
                
                # 统计嘴巴张开和眼睛闭合的帧数
                if eye_closed:
                    eye_closed_frames = detection['data']['statistics'].get('eye_closed_frames', 0) + 1
                    detection['data']['statistics']['eye_closed_frames'] = eye_closed_frames
                if mouth_open:
                    mouth_open_frames = detection['data']['statistics'].get('mouth_open_frames', 0) + 1
                    detection['data']['statistics']['mouth_open_frames'] = mouth_open_frames
                
                # 更新统计数据
                max_ear = detection['data']['statistics'].get('max_ear', 0.0)
                min_ear = detection['data']['statistics'].get('min_ear', 1.0)
                max_ear = max(max_ear, avg_ear)
                min_ear = min(min_ear, avg_ear)
                detection['data']['statistics']['max_ear'] = float(max_ear)
                detection['data']['statistics']['min_ear'] = float(min_ear)
                
                # 画出关键点
                for pt in keypoints:
                    pt_pos = (int(pt[0]), int(pt[1]))
                    cv2.circle(frame, pt_pos, 2, (0, 255, 0), -1)
            
            # 如果没有检测到人脸，显示提示信息
            if not has_detection:
                pass
            
            # 将当前帧的疲劳相关信息添加到全局历史记录，但排除预热帧
            if not is_warmup:
                current_time_sec = time.time()
                realtime_fatigue_data['frame_history'].append({
                    'timestamp': current_time_sec,
                    'eye_closed': eye_closed, # 使用当前帧的判断结果
                    'mouth_open': mouth_open  # 使用当前帧的判断结果
                })

                # 移除超出时间窗口的旧帧
                fatigue_window_seconds = float(current_app.config.get('FATIGUE_WINDOW_SECONDS', 60))
                realtime_fatigue_data['frame_history'] = [
                    f for f in realtime_fatigue_data['frame_history']
                    if current_time_sec - f['timestamp'] <= fatigue_window_seconds
                ]

            # 计算当前FPS
            current_time = time.time()
            elapsed_time = current_time - detection.get('last_frame_time', current_time - 0.1)
            fps = int(1 / max(elapsed_time, 0.001))  # 避免除零错误
            detection['last_frame_time'] = current_time
            
            # 只绘制FPS，不绘制帧号
            # FPS - 黑色轮廓 + 绿色文本
            cv2.putText(frame, f"FPS: {fps}", (250, 100), cv2.FONT_HERSHEY_SIMPLEX, 
                        1.0, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(frame, f"FPS: {fps}", (250, 100), cv2.FONT_HERSHEY_SIMPLEX, 
                        1.0, (0, 255, 0), 2, cv2.LINE_AA)
            
            # 更新统计数据
            detection['data']['statistics']['processed_frames'] = frame_count
            
            # 计算百分比数据
            if frame_count > 0:
                eye_closed_percentage = (detection['data']['statistics'].get('eye_closed_frames', 0) / frame_count) * 100
                mouth_open_percentage = (detection['data']['statistics'].get('mouth_open_frames', 0) / frame_count) * 100
                detection['data']['statistics']['eye_closed_percentage'] = float(eye_closed_percentage)
                detection['data']['statistics']['mouth_open_percentage'] = float(mouth_open_percentage)
            
            # 将当前帧的数据添加到集合中
            detection['data']['frames'].append(frame_data_dict)
            
            # 将处理后的帧保存为流图像
            stream_image_path = detection.get('stream_image_path')
            if stream_image_path:
                cv2.imwrite(stream_image_path, frame)
            
            # 将处理后的帧编码为Base64
            _, buffer = cv2.imencode('.jpg', frame)
            processed_frame_base64 = base64.b64encode(buffer).decode('utf-8')
            
            # 构建返回数据
            response_data = {
                "status": "success",
                "processed_frame": processed_frame_base64,
                "fatigue_value": float(fatigue_data['fatigue_value']),
                "is_fatigue": fatigue_data['is_fatigue'],
                "ear": frame_data_dict.get("ear", 0),
                "mar": frame_data_dict.get("mar", 0),
                "eye_closed": bool(eye_closed),
                "mouth_open": bool(mouth_open), # <--- 添加/确认这一行
                "frame_index": frame_count,
                "fatigue_alert_sent": fatigue_data.get('alert_sent', False)  # 使用新字段判断是否发送警报
            }
            
            # 在专注模式下，添加开发板传感器数据到响应中
            if detection.get('mode') == 'focus':
                with device_data_lock:
                    response_data.update({
                        "breaths": device_data['breaths'],
                        "heart": device_data['heart'],
                        "shoulders": device_data['shoulders'],
                        "head": device_data['head'],
                        "temperature": device_data['temperature'],
                        "humidity": device_data['humidity'],
                        "ppm0": device_data['ppm0'],
                        "ppm1": device_data['ppm1']
                    })
            
            # 返回处理结果
            return jsonify(response_data)
            
        except Exception as e:
            logger.error(f"处理帧时出错: {str(e)}")
            return jsonify({"error": f"处理帧时出错: {str(e)}"}), 500
        
    except Exception as e:
        logger.error(f"处理帧请求时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@realtime_bp.route('/stop_realtime_detection', methods=['POST'])
def stop_realtime_detection():
    """停止实时检测并保存数据"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        # 获取检测ID
        data = request.json
        detection_id = data.get('detection_id')
        
        if not detection_id or detection_id not in active_detections:
            return jsonify({"error": "无效的检测ID"}), 400
        
        # 获取会话信息
        detection = active_detections[detection_id]
        
        # 检查是否是当前用户的会话
        username = session['username']
        if detection.get('username') != username:
            return jsonify({"error": "无权限停止其他用户的检测"}), 403
        
        # 标记停止
        detection['stop'] = True
        
        # 获取检测数据和时间戳
        detection_data = detection.get('data', {'frames': [], 'environment_data': []})
        detection_time = detection.get('detection_time', datetime.now().strftime('%Y%m%d_%H%M%S'))
        detection_mode = detection.get('mode', 'demo')
        
        logger.info(f"停止实时检测: 用户={username}, 模式={detection_mode}, 时间戳={detection_time}, 帧数={len(detection_data.get('frames', []))}")
        
        # 准备保存目录
        results_dir = current_app.config['RESULTS_DIR']
        user_results_dir = Path(results_dir) / username
        user_results_dir.mkdir(parents=True, exist_ok=True)
        
        detection_dir = user_results_dir / f'realtime_{detection_time}'
        detection_dir.mkdir(exist_ok=True)
        
        # 保存检测结果到CSV，根据模式不同保存不同数据
        if detection_mode == 'demo':
            # 演示模式只保存基本数据
            data_file_path = detection_dir / "data.csv"
            logger.info(f"保存检测数据到: {data_file_path} (演示模式)")
            
            with open(data_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                # 演示模式字段: frame_index, timestamp, ear, mar, fatigue_value
                fieldnames = ['frame_index', 'timestamp', 'ear', 'mar', 'fatigue_value']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for frame_data in detection_data.get('frames', []):
                    # 将数值四舍五入到3位小数，保留需要的列
                    row = {
                        'frame_index': frame_data.get('frame_index', 0),
                        'timestamp': frame_data.get('timestamp', ''),
                        'ear': round(frame_data.get('ear', 0), 3),
                        'mar': round(frame_data.get('mar', 0), 3),
                        'fatigue_value': round(frame_data.get('fatigue_value', 0), 3)
                    }
                    writer.writerow(row)
                    
        else:
            # 专注模式保存多个数据文件
            
            # 1. 保存主数据文件 (包含frame_index,timestamp,ear,mar,fatigue_value,breaths,heart,shoulders,head)
            data_file_path = detection_dir / "data.csv"
            logger.info(f"保存检测数据到: {data_file_path} (专注模式)")
            
            with open(data_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                # 专注模式字段包含额外的传感器数据
                fieldnames = ['frame_index', 'timestamp', 'ear', 'mar', 'fatigue_value', 'breaths', 'heart', 'shoulders', 'head']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for frame_data in detection_data.get('frames', []):
                    # 将数值四舍五入到3位小数，保留需要的列，并添加传感器数据
                    row = {
                        'frame_index': frame_data.get('frame_index', 0),
                        'timestamp': frame_data.get('timestamp', ''),
                        'ear': round(frame_data.get('ear', 0), 3),
                        'mar': round(frame_data.get('mar', 0), 3),
                        'fatigue_value': round(frame_data.get('fatigue_value', 0), 3),
                        'breaths': frame_data.get('breaths', 0),
                        'heart': frame_data.get('heart', 0),
                        'shoulders': frame_data.get('shoulders', True),
                        'head': frame_data.get('head', True)
                    }
                    writer.writerow(row)
            
            # 2. 保存环境数据文件 (包含frame_index,timestamp,ppm0,ppm1,humidity,temperature)
            env_file_path = detection_dir / "environment.csv"
            logger.info(f"保存环境数据到: {env_file_path}")
            
            with open(env_file_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['frame_index', 'timestamp', 'ppm0', 'ppm1', 'humidity', 'temperature']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for env_data in detection_data.get('environment_data', []):
                    # 将数值四舍五入到3位小数
                    row = {
                        'frame_index': env_data.get('frame_index', 0),
                        'timestamp': env_data.get('timestamp', ''),
                        'ppm0': round(env_data.get('ppm0', 0), 3),
                        'ppm1': round(env_data.get('ppm1', 0), 3),
                        'humidity': round(env_data.get('humidity', 0), 3),
                        'temperature': round(env_data.get('temperature', 0), 3)
                    }
                    writer.writerow(row)
        
        # 清理资源
        try:
            stream_image_path = detection.get('stream_image_path')
            if stream_image_path and os.path.exists(stream_image_path):
                os.remove(stream_image_path)
        except Exception as e:
            logger.warning(f"清理流图像失败: {str(e)}")
        
        # 从活跃检测中移除
        del active_detections[detection_id]
        
        # 构建下载链接
        data_url = url_for('realtime.download_detection_data', 
                        detection_time=detection_time, 
                        username=username,
                        file_type="data",
                        _external=True)
        
        logger.info(f"生成的下载链接: {data_url}")
        
        return jsonify({
            'status': 'success',
            'message': '检测已停止，数据已保存',
            'detection_time': detection_time,
            'data_url': data_url,
            'total_frames': len(detection_data.get('frames', []))
        })
        
    except Exception as e:
        logger.error(f"停止实时检测时出错: {str(e)}")
        return jsonify({'status': 'error', 'message': f'停止检测时出错: {str(e)}'}), 500

@realtime_bp.route('/download/<detection_time>/<username>/<file_type>', methods=['GET'])
def download_detection_data(detection_time, username, file_type="data"):
    """下载检测数据"""
    try:
        # 验证当前用户权限
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        current_user = session.get('username')
        
        # 只允许管理员或本人下载
        if current_user != username and current_user != 'admin':
            return jsonify({'error': '没有权限下载此文件'}), 403
            
        results_dir = current_app.config['RESULTS_DIR']
        folder_path = os.path.join(results_dir, username, f'realtime_{detection_time}')
        
        # 根据文件类型确定文件路径和显示名称
        if file_type == "data":
            file_path = os.path.join(folder_path, "data.csv")
            display_name = f'检测数据_{detection_time}.csv'
        elif file_type == "environment":
            file_path = os.path.join(folder_path, "environment.csv")
            display_name = f'环境数据_{detection_time}.csv'
        else:
            return jsonify({'error': '无效的文件类型'}), 400
        
        # 检查文件是否存在
        if not os.path.exists(file_path):
            return jsonify({'error': '找不到请求的文件'}), 404
            
        # 返回文件下载
        return send_file(
            file_path, 
            as_attachment=True,
            download_name=display_name,
            mimetype='text/csv'
        )
        
    except Exception as e:
        logger.error(f"下载文件出错: {str(e)}")
        return jsonify({'error': str(e)}), 500

def compute_fatigue():
    """计算疲劳值及状态"""
    global realtime_fatigue_data
    fatigue_threshold_realtime = float(current_app.config.get('FATIGUE_THRESHOLD', 0.4))
    light_fatigue_threshold = float(current_app.config.get('LIGHT_FATIGUE_THRESHOLD', 0.3))  # 新增轻度疲劳阈值
    fatigue_window_seconds = float(current_app.config.get('FATIGUE_WINDOW_SECONDS', 60))
    logger.debug(f"compute_fatigue using FATIGUE_THRESHOLD: {fatigue_threshold_realtime}, LIGHT_THRESHOLD: {light_fatigue_threshold}, WINDOW_SECONDS: {fatigue_window_seconds}")

    current_time_sec = time.time()
    
    # 检查是否满足1秒发送间隔
    send_status = False
    if current_time_sec - realtime_fatigue_data.get('last_status_send_time', 0) >= 1.0:
        send_status = True
        realtime_fatigue_data['last_status_send_time'] = current_time_sec
    
    # 筛选出在时间窗口内的帧
    valid_frames_in_window = [
        f for f in realtime_fatigue_data['frame_history']
        if current_time_sec - f['timestamp'] <= fatigue_window_seconds
    ]
    
    # 更新 frame_history, 只保留有效窗口内的数据
    realtime_fatigue_data['frame_history'] = valid_frames_in_window

    # 如果没有有效帧，则认为是非疲劳状态（没有检测到人）
    if not valid_frames_in_window:
        # 如果没有有效帧，认为是清醒状态
        realtime_fatigue_data['fatigue_value'] = 0.0
        realtime_fatigue_data['is_fatigue'] = False
        
        # 每秒发送一次状态
        if send_status:
            send_fatigue_alert_to_device(fatigue_level=0)
            
        return {
            'fatigue_value': 0.0,
            'is_fatigue': False,
            'alert_sent': send_status  # 如果本次发送了状态，则为True
        }

    # 计算疲劳值
    total_frames_in_window = len(valid_frames_in_window)
    eye_closed_in_window = sum(1 for f in valid_frames_in_window if f['eye_closed'])
    mouth_open_in_window = sum(1 for f in valid_frames_in_window if f['mouth_open'])

    perclos_value = eye_closed_in_window / total_frames_in_window if total_frames_in_window > 0 else 0
    yawn_ratio = mouth_open_in_window / total_frames_in_window if total_frames_in_window > 0 else 0
    
    fatigue_value = (perclos_value * 0.7) + (min(yawn_ratio * 2.0, 1.0) * 0.3) # 嘴部贡献上限为0.3
    fatigue_value = max(0.0, min(1.0, fatigue_value)) # 确保值在0和1之间
    
    # 判断疲劳级别
    is_fatigue = fatigue_value >= fatigue_threshold_realtime  # 重度疲劳
    is_light_fatigue = fatigue_value >= light_fatigue_threshold and fatigue_value < fatigue_threshold_realtime  # 轻度疲劳
    
    # 更新全局数据
    realtime_fatigue_data['fatigue_value'] = fatigue_value
    realtime_fatigue_data['is_fatigue'] = is_fatigue
    
    # 确定疲劳级别
    fatigue_level = 0  # 清醒
    if is_light_fatigue:
        fatigue_level = 1  # 轻度疲劳
    elif is_fatigue:
        fatigue_level = 2  # 重度疲劳
    
    # 每秒发送一次状态，无论状态是否变化
    alert_sent = False
    if send_status:
        alert_sent = send_fatigue_alert_to_device(fatigue_level)
        if alert_sent:
            logger.info(f"发送疲劳级别: {fatigue_level} (值: {fatigue_value:.2f})")
    
    return {
        'fatigue_value': fatigue_value,
        'is_fatigue': is_fatigue,
        'is_light_fatigue': is_light_fatigue,  # 添加轻度疲劳状态
        'fatigue_level': fatigue_level,  # 添加疲劳级别
        'alert_sent': alert_sent
    }

def reset_fatigue_counters():
    """重置疲劳计数器"""
    global realtime_fatigue_data
    realtime_fatigue_data = {
        'frame_history': [],
        'fatigue_value': 0.0,
        'is_fatigue': False,
        'last_fatigue_status': False,
        'last_alert_time': 0,
        'last_nonalert_time': 0,  # 添加非疲劳信号的时间戳
        'last_reset': time.time()
    }

def send_wechat_push(title, content):
    """
    使用Server酱发送微信推送
    参数:
        title: 推送标题
        content: 推送内容
    """
    global last_push_time

    try:
        current_time = time.time()

        # 检查冷却时间，避免频繁推送
        if current_time - last_push_time < push_cooldown:
            logger.info(f"推送冷却中，距离上次推送仅{current_time - last_push_time:.1f}秒")
            return False

        # 构建推送URL
        url = SERVER_CHAN_URL.format(SERVER_CHAN_KEY)

        # 构建推送数据
        data = {
            'title': title,
            'desp': content
        }

        # 发送推送请求
        response = requests.post(url, data=data, timeout=10)

        if response.status_code == 200:
            result = response.json()
            if result.get('code') == 0:
                logger.info(f"微信推送发送成功: {title}")
                last_push_time = current_time
                return True
            else:
                logger.error(f"微信推送发送失败: {result.get('message', '未知错误')}")
                return False
        else:
            logger.error(f"微信推送请求失败，状态码: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"发送微信推送时出错: {str(e)}")
        return False

def send_fatigue_alert_to_device(fatigue_level=0):
    """
    向开发板发送疲劳警报
    格式为: 0(清醒) 或 1(轻度疲劳) 或 2(重度疲劳)
    参数:
        fatigue_level: 整数，0表示清醒，1表示轻度疲劳，2表示重度疲劳
    """
    try:
        # 简化消息格式：0表示清醒，1表示轻度疲劳，2表示重度疲劳
        message = str(fatigue_level)

        # 获取当前选择的设备端口
        port_str = current_device_port

        logger.info(f"向开发板(端口:{port_str})发送疲劳状态: {message}，级别: {'清醒' if fatigue_level == 0 else '轻度疲劳' if fatigue_level == 1 else '重度疲劳'}")

        # 当疲劳级别为2（重度疲劳）时，发送微信推送
        # 添加状态变化检测，只在从非重度疲劳变为重度疲劳时发送推送
        if fatigue_level == 2:
            # 检查是否是新的重度疲劳状态
            last_fatigue_status = realtime_fatigue_data.get('last_fatigue_status', False)
            if not last_fatigue_status:  # 只在状态从非疲劳变为疲劳时发送
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                title = "⚠️ 疲劳检测警报"
                content = f"""检测到重度疲劳状态！

⏰ 时间：{current_time}
📊 疲劳级别：重度疲劳
🎯 疲劳指数：超过0.4阈值

建议立即休息，注意安全！

---
WorkGuard 工作监护系统"""

                # 异步发送微信推送，避免阻塞主流程
                threading.Thread(target=send_wechat_push, args=(title, content), daemon=True).start()
                
                # 更新状态
                realtime_fatigue_data['last_fatigue_status'] = True
        else:
            # 非重度疲劳状态，重置状态标记
            realtime_fatigue_data['last_fatigue_status'] = False

        # 使用服务器模式发送消息
        with client_connections_lock:
            client_socket = client_connections.get(port_str)

            if client_socket:
                try:
                    # 发送消息
                    client_socket.sendall(message.encode())
                    logger.info(f"疲劳状态发送成功")
                    return True
                except Exception as e:
                    logger.error(f"发送状态到设备时出错: {str(e)}")
                    # 连接可能已断开，重置连接
                    client_connections[port_str] = None
                    return False
            else:
                logger.warning(f"没有设备连接到端口 {port_str}，无法发送状态")
                return False

    except Exception as e:
        logger.error(f"发送状态到设备时出错: {str(e)}")
        return False

@realtime_bp.route('/api/fatigue', methods=['GET'])
def get_fatigue_data():
    """获取当前疲劳数据"""
    fatigue_data = compute_fatigue()
    return jsonify(fatigue_data)

@realtime_bp.route('/api/reset_fatigue', methods=['POST'])
def reset_fatigue():
    """重置疲劳计数器"""
    reset_fatigue_counters()
    return jsonify({"status": "success", "message": "疲劳计数器已重置"})

@realtime_bp.route('/api/test_wechat_push', methods=['POST'])
def test_wechat_push():
    """测试微信推送功能"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp

        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        title = "🧪 WorkGuard 推送测试"
        content = f"""这是一条测试推送消息！

⏰ 测试时间：{current_time}
👤 用户：{session.get('username', '未知用户')}
🔧 功能：微信推送测试

如果您收到这条消息，说明推送功能正常工作。

---
WorkGuard 工作监护系统"""

        # 发送测试推送
        success = send_wechat_push(title, content)

        if success:
            return jsonify({
                "status": "success",
                "message": "测试推送发送成功！请检查您的微信"
            })
        else:
            return jsonify({
                "status": "error",
                "message": "测试推送发送失败，请检查配置"
            }), 500

    except Exception as e:
        logger.error(f"测试微信推送时出错: {str(e)}")
        return jsonify({
            "status": "error",
            "message": f"测试推送时出错: {str(e)}"
        }), 500

@realtime_bp.route('/wechat_push_tutorial')
def wechat_push_tutorial():
    """微信推送绑定教程页面"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp

        from flask import render_template
        return render_template('realtime/wechat_push_tutorial.html')

    except Exception as e:
        logger.error(f"访问教程页面时出错: {str(e)}")
        return f"访问教程页面时出错: {str(e)}", 500

@realtime_bp.route('/')
def realtime():
    """实时检测主页面 - 重定向到main路由"""
    from flask import redirect, url_for
    return redirect(url_for('main.realtime_detection'))

# 计算欧几里得距离
def euclidean_dist(p1, p2):
    return np.linalg.norm(np.array(p1) - np.array(p2))

@realtime_bp.route('/get_session_data', methods=['GET'])
def get_session_data():
    """获取所有会话数据"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        username = session.get('username')
        results_dir = current_app.config['RESULTS_DIR']
        user_dir = os.path.join(results_dir, username)
        
        if not os.path.exists(user_dir):
            return jsonify({'sessions': []})
        
        # 收集所有实时检测会话
        sessions = []
        
        for folder in os.listdir(user_dir):
            folder_path = os.path.join(user_dir, folder)
            # 只处理目录且以realtime_开头的文件夹
            if os.path.isdir(folder_path) and folder.startswith('realtime_'):
                # 从文件夹名中提取时间戳
                timestamp = folder.replace('realtime_', '')
                
                # 检查数据文件是否存在
                data_file = os.path.join(folder_path, "realtime_detection_data.csv")
                
                has_data = os.path.exists(data_file)
                
                if not has_data:
                    continue  # 跳过没有数据的会话
                    
                # 读取CSV的基本信息（帧数等）
                frame_count = 0
                with open(data_file, 'r', encoding='utf-8') as f:
                    # 跳过标题行并计数
                    next(f)
                    for _ in f:
                        frame_count += 1
                
                # 创建会话对象
                session_data = {
                    'id': timestamp,
                    'timestamp': timestamp,
                    'formatted_time': format_timestamp(timestamp),
                    'has_data': has_data,
                    'frame_count': frame_count,
                    'data_url': url_for('realtime.download_detection_data', 
                                      detection_time=timestamp, 
                                      username=username, 
                                      file_type="data", 
                                      _external=True) if has_data else None
                }
                
                sessions.append(session_data)
        
        # 按时间戳降序排序（最新的在前）
        sessions.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({'sessions': sessions})
    
    except Exception as e:
        logger.error(f"获取会话列表出错: {str(e)}")
        return jsonify({'error': str(e)}), 500

@realtime_bp.route('/get_chart_data/<detection_time>', methods=['GET'])
def get_chart_data(detection_time):
    """获取图表数据"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        username = session.get('username')
        results_dir = current_app.config['RESULTS_DIR']
        
        # 构建文件路径
        folder_path = os.path.join(results_dir, username, f'realtime_{detection_time}')
        data_file_path = os.path.join(folder_path, "realtime_detection_data.csv")
        
        # 检查文件是否存在
        if not os.path.exists(data_file_path):
            return jsonify({'error': '找不到检测数据文件'}), 404
            
        # 读取CSV数据
        data = []
        with open(data_file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # 转换数据类型
                processed_row = {
                    'frame_index': int(row['frame_index']),
                    'ear': float(row['ear']),
                    'mar': float(row['mar']),
                    'fatigue_value': float(row['fatigue_value'])
                }
                data.append(processed_row)
                
        # 提取图表所需数据
        x_values = [d['frame_index'] for d in data]
        ear_values = [d['ear'] for d in data]
        mar_values = [d['mar'] for d in data]
        fatigue_values = [d['fatigue_value'] for d in data]
        
        # 返回图表数据和统计信息
        chart_data = {
            'x_values': x_values,
            'ear_values': ear_values,
            'mar_values': mar_values,
            'fatigue_values': fatigue_values
        }
        
        # 获取CSV列信息
        with open(data_file_path, 'r', encoding='utf-8') as csvfile:
            reader = csv.reader(csvfile)
            headers = next(reader)
            # 移除框架列（通常是第一列）
            detected_columns = [h for h in headers if h != 'frame_index']
            
        # 统计信息
        stats = {
            'total_rows': len(data),
            'sampled_rows': len(data),  # 如果没有采样，两者相同
            'detected_columns': detected_columns
        }
        
        return jsonify({
            'chart_data': chart_data,
            'stats': stats
        })
        
    except Exception as e:
        logger.error(f"获取图表数据出错: {str(e)}")
        # 返回错误信息和一个最小可用的数据结构
        return jsonify({
            'error': str(e),
            'chart_data': {'x_values': [], 'ear_values': [], 'mar_values': [], 'fatigue_values': []},
            'stats': {'total_rows': 0, 'sampled_rows': 0, 'detected_columns': []}
        }), 500

def format_timestamp(timestamp):
    """将时间戳格式化为易读的形式"""
    try:
        # 解析YYYYMMDD_HHMMSS格式的时间戳
        if '_' in timestamp and len(timestamp) >= 15:
            date_part, time_part = timestamp.split('_')
            year = date_part[:4]
            month = date_part[4:6]
            day = date_part[6:8]
            
            hour = time_part[:2]
            minute = time_part[2:4]
            second = time_part[4:6] if len(time_part) >= 6 else "00"
            
            return f"{year}年{month}月{day}日 {hour}:{minute}:{second}"
        else:
            return timestamp  # 无法解析则返回原时间戳
    except Exception:
        return timestamp  # 出错时返回原时间戳

@realtime_bp.route('/start_rtmp_receiver', methods=['POST'])
def start_rtmp_stream_receiver():
    """启动RTMP流接收器"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        # 启动RTMP接收线程
        start_rtmp_receiver()
        
        return jsonify({
            'status': 'success',
            'message': 'RTMP流接收器已启动'
        })
    except Exception as e:
        logger.error(f"启动RTMP流接收器时出错: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@realtime_bp.route('/rtmp_frame', methods=['GET'])
def get_rtmp_frame():
    """获取当前RTMP帧"""
    try:
        global rtmp_frame_buffer
        
        # 检查是否正在接收RTMP流
        if not is_rtmp_receiving or rtmp_frame_buffer is None:
            # 返回一个空白帧
            blank_frame = np.ones((480, 640, 3), np.uint8) * 255
            cv2.putText(blank_frame, '等待RTMP流连接...', (150, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
            _, buffer = cv2.imencode('.jpg', blank_frame)
            img_str = base64.b64encode(buffer).decode('utf-8')
            return jsonify({
                'status': 'waiting',
                'frame': img_str
            })
            
        # 获取当前帧
        with rtmp_frame_lock:
            if rtmp_frame_buffer is None:
                # 返回一个空白帧
                blank_frame = np.ones((480, 640, 3), np.uint8) * 255
                cv2.putText(blank_frame, '等待RTMP流数据...', (150, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
                _, buffer = cv2.imencode('.jpg', blank_frame)
                img_str = base64.b64encode(buffer).decode('utf-8')
                return jsonify({
                    'status': 'waiting',
                    'frame': img_str
                })
            current_frame = rtmp_frame_buffer.copy()
        
        # 编码为JPEG并返回Base64字符串
        _, buffer = cv2.imencode('.jpg', current_frame)
        img_str = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'status': 'success',
            'frame': img_str
        })
    except Exception as e:
        logger.error(f"获取RTMP帧时出错: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@realtime_bp.route('/process_rtmp_frame', methods=['POST'])
def process_rtmp_frame():
    """处理RTMP流的帧数据"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        # 获取检测ID
        detection_id = request.form.get('detection_id')
        if not detection_id or detection_id not in active_detections:
            return jsonify({"error": "无效的检测ID"}), 400
        
        # 获取会话信息
        detection = active_detections[detection_id]
        
        # 检查是否是当前用户的会话
        if detection.get('username') != session['username']:
            return jsonify({"error": "无权限访问其他用户的检测"}), 403
        
        # 检查是否已停止
        if detection.get('stop', False):
            return jsonify({"error": "检测已停止"}), 400
        
        # 检查是否是预热帧
        is_warmup = request.form.get('is_warmup') == 'true'
        
        # 获取当前RTMP帧
        global rtmp_frame_buffer
        
        if not is_rtmp_receiving or rtmp_frame_buffer is None:
            return jsonify({"error": "RTMP流尚未连接或无数据"}), 400
        
        # 获取当前帧的副本
        with rtmp_frame_lock:
            if rtmp_frame_buffer is None:
                return jsonify({"error": "RTMP流无数据"}), 400
            frame = rtmp_frame_buffer.copy()
        
        # 获取模型和设备
        model = detection.get('model')
        device = detection.get('device', '')
        
        if model is None:
            return jsonify({"error": "模型未初始化"}), 500
            
        # 获取当前数据源
        data_source = detection.get('data_source', '1234')
        
        # 处理帧
        try:
            # 更新帧计数
            frame_count = detection['data']['statistics']['total_frames'] + 1
            detection['data']['statistics']['total_frames'] = frame_count
            
            # 初始化变量，防止在没有检测到人脸时出错
            avg_ear = 0.0
            mar = 0.0
            
            # 获取当前时间戳，精确到毫秒
            current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            
            # 创建帧数据结构
            frame_data_dict = {
                "frame_index": frame_count,
                "timestamp": current_timestamp,
                "ear": float(avg_ear),
                "mar": float(mar),
                "fatigue_value": float(0.0)
            }
            
            # 专注模式下，添加开发板的传感器数据
            if detection.get('mode') == 'focus':
                with device_data_lock:
                    # 使用选择的数据源对应的数据
                    current_port_data = device_data[data_source]
                    
                    # 复制当前开发板数据
                    frame_data_dict["breaths"] = current_port_data['breaths']
                    frame_data_dict["heart"] = current_port_data['heart']
                    frame_data_dict["shoulders"] = current_port_data['shoulders']
                    frame_data_dict["head"] = current_port_data['head']
                    
                    # 创建环境数据记录
                    environment_data = {
                        "frame_index": frame_count,
                        "timestamp": current_timestamp,
                        "ppm0": float(current_port_data['ppm0']),
                        "ppm1": float(current_port_data['ppm1']),
                        "humidity": float(current_port_data['humidity']),
                        "temperature": float(current_port_data['temperature'])
                    }
                    
                    # 将环境数据添加到环境数据列表
                    detection['data']['environment_data'].append(environment_data)
            
            # 使用模型进行关键点检测
            results = model(frame, conf=0.25)
            
            # 计算当前疲劳值并获取状态
            fatigue_data = compute_fatigue()
            
            # 更新帧数据中的疲劳值
            frame_data_dict["fatigue_value"] = float(fatigue_data['fatigue_value'])
            
            # 在专注模式下检查疲劳状态，如果检测到疲劳，考虑向设备发送警报
            if detection.get('mode') == 'focus' and fatigue_data['is_fatigue']:
                # 检查是否是新的疲劳状态（从非疲劳变为疲劳）
                # 注意：主要的疲劳警报逻辑已经移到compute_fatigue函数中
                # 这里只是记录在日志中，表明当前帧被检测为疲劳状态
                logger.debug(f"专注模式下检测到疲劳状态 - 帧 {frame_count}, 疲劳值: {fatigue_data['fatigue_value']:.2f}")
            
            # 计算 EAR（眼睛纵横比）
            def compute_ear(eye_points):
                A = euclidean_dist(eye_points[1], eye_points[5])  # 竖直距离1
                B = euclidean_dist(eye_points[2], eye_points[4])  # 竖直距离2
                C = euclidean_dist(eye_points[0], eye_points[3])  # 水平距离
                return (A + B) / (2.0 * C)

            # 计算 MAR（嘴巴纵横比）
            def compute_mar(mouth_points):
                A = euclidean_dist(mouth_points[1], mouth_points[7])  # 13-19
                B = euclidean_dist(mouth_points[2], mouth_points[6])  # 14-18
                C = euclidean_dist(mouth_points[3], mouth_points[5])  # 15-17
                D = euclidean_dist(mouth_points[0], mouth_points[4])  # 12-16
                return (A + B + C) / (3.0 * D)
            
            # 设置阈值
            ear_threshold = float(current_app.config.get('EAR_THRESHOLD', 0.81))
            mar_threshold = float(current_app.config.get('MAR_THRESHOLD', 0.20))
            # FATIGUE_THRESHOLD 会在 compute_fatigue 中获取
            
            # 处理检测结果
            has_detection = False
            eye_closed = False  # <--- 初始化 eye_closed
            mouth_open = False  # <--- 初始化 mouth_open
            for result in results:
                if len(result.keypoints.xy) == 0:
                    continue
                    
                keypoints = result.keypoints.xy.cpu().squeeze(0).tolist()
                
                # 确保关键点数量为 20
                if len(keypoints) != 20:
                    continue
                
                # 标记已检测到人脸
                has_detection = True
                
                # 获取眼睛和嘴巴的关键点坐标
                left_eye_points = keypoints[0:6]
                right_eye_points = keypoints[6:12]
                mouth_points = keypoints[12:20]
                
                # 计算 EAR 和 MAR
                left_ear = compute_ear(left_eye_points)
                right_ear = compute_ear(right_eye_points)
                avg_ear = (left_ear + right_ear) / 2.0
                mar = compute_mar(mouth_points)
                
                # 更新帧数据
                frame_data_dict["ear"] = float(avg_ear)
                frame_data_dict["mar"] = float(mar)
                
                # 判断闭眼或张嘴状态
                eye_closed = avg_ear < ear_threshold
                mouth_open = mar > mar_threshold
                
                # 统计嘴巴张开和眼睛闭合的帧数
                if eye_closed:
                    eye_closed_frames = detection['data']['statistics'].get('eye_closed_frames', 0) + 1
                    detection['data']['statistics']['eye_closed_frames'] = eye_closed_frames
                if mouth_open:
                    mouth_open_frames = detection['data']['statistics'].get('mouth_open_frames', 0) + 1
                    detection['data']['statistics']['mouth_open_frames'] = mouth_open_frames
                
                # 更新统计数据
                max_ear = detection['data']['statistics'].get('max_ear', 0.0)
                min_ear = detection['data']['statistics'].get('min_ear', 1.0)
                max_ear = max(max_ear, avg_ear)
                min_ear = min(min_ear, avg_ear)
                detection['data']['statistics']['max_ear'] = float(max_ear)
                detection['data']['statistics']['min_ear'] = float(min_ear)
                
                # 画出关键点
                for pt in keypoints:
                    pt_pos = (int(pt[0]), int(pt[1]))
                    cv2.circle(frame, pt_pos, 2, (0, 255, 0), -1)
            
            # 如果没有检测到人脸，显示提示信息
            if not has_detection:
                pass
            
            # 将当前帧的疲劳相关信息添加到全局历史记录，但排除预热帧
            if not is_warmup:
                current_time_sec_rtmp = time.time() # 使用新的变量名以避免与 process_frame 中的 current_time 混淆
                realtime_fatigue_data['frame_history'].append({
                    'timestamp': current_time_sec_rtmp,
                    'eye_closed': eye_closed, # 使用当前帧的判断结果
                    'mouth_open': mouth_open  # 使用当前帧的判断结果
                })

                # 移除超出时间窗口的旧帧
                fatigue_window_seconds_rtmp = float(current_app.config.get('FATIGUE_WINDOW_SECONDS', 60)) # 使用新的变量名
                realtime_fatigue_data['frame_history'] = [
                    f for f in realtime_fatigue_data['frame_history']
                    if current_time_sec_rtmp - f['timestamp'] <= fatigue_window_seconds_rtmp
                ]
            
            # 计算当前FPS
            current_time = time.time()
            elapsed_time = current_time - detection.get('last_frame_time', current_time - 0.1)
            fps = int(1 / max(elapsed_time, 0.001))  # 避免除零错误
            detection['last_frame_time'] = current_time
            
            # 只绘制FPS，不绘制帧号
            # FPS - 黑色轮廓 + 绿色文本
            cv2.putText(frame, f"FPS: {fps}", (250, 100), cv2.FONT_HERSHEY_SIMPLEX, 
                        1.0, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(frame, f"FPS: {fps}", (250, 100), cv2.FONT_HERSHEY_SIMPLEX, 
                        1.0, (0, 255, 0), 2, cv2.LINE_AA)
            
            # 更新统计数据
            detection['data']['statistics']['processed_frames'] = frame_count
            
            # 计算百分比数据
            if frame_count > 0:
                eye_closed_percentage = (detection['data']['statistics'].get('eye_closed_frames', 0) / frame_count) * 100
                mouth_open_percentage = (detection['data']['statistics'].get('mouth_open_frames', 0) / frame_count) * 100
                detection['data']['statistics']['eye_closed_percentage'] = float(eye_closed_percentage)
                detection['data']['statistics']['mouth_open_percentage'] = float(mouth_open_percentage)
            
            # 将当前帧的数据添加到集合中
            detection['data']['frames'].append(frame_data_dict)
            
            # 将处理后的帧保存为流图像
            stream_image_path = detection.get('stream_image_path')
            if stream_image_path:
                cv2.imwrite(stream_image_path, frame)
            
            # 将处理后的帧编码为Base64
            _, buffer = cv2.imencode('.jpg', frame)
            processed_frame_base64 = base64.b64encode(buffer).decode('utf-8')
            
            # 构建返回数据
            response_data = {
                "status": "success",
                "processed_frame": processed_frame_base64,
                "fatigue_value": float(fatigue_data['fatigue_value']),
                "is_fatigue": fatigue_data['is_fatigue'],
                "ear": frame_data_dict.get("ear", 0),
                "mar": frame_data_dict.get("mar", 0),
                "eye_closed": bool(eye_closed),
                "mouth_open": bool(mouth_open), # <--- 添加/确认这一行
                "frame_index": frame_count,
                "fatigue_alert_sent": fatigue_data.get('alert_sent', False)  # 使用新字段判断是否发送警报
            }
            
            # 在专注模式下，添加开发板传感器数据到响应中
            if detection.get('mode') == 'focus':
                with device_data_lock:
                    # 使用选择的数据源
                    current_port_data = device_data[data_source]
                    response_data.update({
                        "breaths": current_port_data['breaths'],
                        "heart": current_port_data['heart'],
                        "shoulders": current_port_data['shoulders'],
                        "head": current_port_data['head'],
                        "temperature": current_port_data['temperature'],
                        "humidity": current_port_data['humidity'],
                        "ppm0": current_port_data['ppm0'],
                        "ppm1": current_port_data['ppm1']
                    })
            
            # 返回处理结果
            return jsonify(response_data)
            
        except Exception as e:
            logger.error(f"处理RTMP帧时出错: {str(e)}")
            return jsonify({"error": f"处理RTMP帧时出错: {str(e)}"}), 500
        
    except Exception as e:
        logger.error(f"处理RTMP帧请求时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

# 添加路由以提供realtime.css文件
@realtime_bp.route('/realtime.css')
def serve_realtime_css():
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'realtime'),
        'realtime.css',
        mimetype='text/css'
    )

# 添加路由以提供realtime.js文件
@realtime_bp.route('/realtime.js')
def serve_realtime_js():
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'realtime'),
        'realtime.js',
        mimetype='text/javascript'
    )

def receive_device_data(port):
    """接收开发板数据的线程函数"""
    global device_data, is_socket_running, client_connections
    
    port_str = str(port)  # 将端口号转为字符串，用于字典键
    
    try:
        # 创建socket对象
        server_socket = socket_lib.socket(socket_lib.AF_INET, socket_lib.SOCK_STREAM)
        
        # 设置端口复用选项
        server_socket.setsockopt(socket_lib.SOL_SOCKET, socket_lib.SO_REUSEADDR, 1)
        
        # 设置服务器地址和端口
        host = "0.0.0.0"  # 监听所有地址
        
        # 绑定端口
        server_socket.bind((host, port))
        
        # 设置最大连接数，超过后排队
        server_socket.listen(5)
        
        logger.info(f"设备数据接收服务器已启动，监听 {host}:{port}")
        
        while is_socket_running[port_str]:
            # 建立客户端连接
            client_socket, addr = server_socket.accept()
            client_ip = addr[0]  # 获取客户端IP地址
            logger.info(f"设备 {addr} 已连接到端口 {port}")
            
            # 保存设备IP地址
            with device_data_lock:
                device_data[port_str]['device_ip'] = client_ip
                logger.info(f"已记录端口 {port} 设备IP: {client_ip}")
            
            # 保存客户端连接
            with client_connections_lock:
                client_connections[port_str] = client_socket
                logger.info(f"已保存端口 {port} 的客户端连接")
            
            try:
                while is_socket_running[port_str]:
                    # 接收客户端发送的数据
                    data = client_socket.recv(1024)
                    if not data:
                        # 客户端断开连接
                        logger.info(f"设备 {addr} 已断开端口 {port} 的连接")
                        with client_connections_lock:
                            client_connections[port_str] = None
                        break
                    
                    # 解码并处理接收到的数据
                    data_str = data.decode()
                    logger.debug(f"接收到端口 {port} 的设备数据: {data_str}")
                    
                    # 解析数据格式: "breaths: XX heart: XX ppm0: X.XX ppm1: X.XX humidity: XX.XX temperature: XX.XX posture True/False True/False"
                    try:
                        # 使用split解析数据
                        parts = data_str.split()
                        
                        with device_data_lock:
                            if len(parts) >= 14 and parts[0] == "breaths:":
                                device_data[port_str]['breaths'] = int(parts[1])
                                device_data[port_str]['heart'] = int(parts[3])
                                device_data[port_str]['ppm0'] = float(parts[5])
                                device_data[port_str]['ppm1'] = float(parts[7])
                                device_data[port_str]['humidity'] = float(parts[9])
                                device_data[port_str]['temperature'] = float(parts[11])
                                device_data[port_str]['shoulders'] = parts[13] == "True"
                                device_data[port_str]['head'] = parts[14] == "True" if len(parts) > 14 else True
                                device_data[port_str]['last_update'] = time.time()
                                
                                logger.debug(f"已更新端口 {port} 设备数据: 呼吸率={device_data[port_str]['breaths']}, 心率={device_data[port_str]['heart']}")
                    except Exception as e:
                        logger.error(f"解析端口 {port} 设备数据时出错: {str(e)}")
            
            except Exception as e:
                logger.error(f"接收端口 {port} 设备数据时出错: {str(e)}")
                # 关闭并清理客户端连接
                with client_connections_lock:
                    client_connections[port_str] = None
            finally:
                # 关闭客户端连接
                try:
                    client_socket.close()
                except:
                    pass
                logger.info(f"已关闭与设备 {addr} 在端口 {port} 的连接")
        
        # 关闭服务器socket
        server_socket.close()
        logger.info(f"端口 {port} 设备数据接收服务器已关闭")
        
    except Exception as e:
        logger.error(f"端口 {port} 设备数据接收服务器运行出错: {str(e)}")
        is_socket_running[port_str] = False
        
        # 确保在出错时清理客户端连接
        with client_connections_lock:
            if client_connections[port_str]:
                try:
                    client_connections[port_str].close()
                except:
                    pass
                client_connections[port_str] = None
                logger.info(f"已关闭端口 {port} 的客户端连接")
        
        return False

def start_socket_server(port=1234):
    """启动设备数据接收服务器"""
    global socket_server_threads, is_socket_running
    
    port_str = str(port)
    
    if not is_socket_running.get(port_str, False):
        is_socket_running[port_str] = True
        socket_server_threads[port_str] = threading.Thread(target=receive_device_data, args=(port,))
        socket_server_threads[port_str].daemon = True
        socket_server_threads[port_str].start()
        logger.info(f"端口 {port} 设备数据接收服务器线程已启动")
        return True
    else:
        logger.warning(f"端口 {port} 设备数据接收服务器已在运行中")
        return False

def stop_socket_server(port=1234):
    """停止设备数据接收服务器"""
    global is_socket_running, client_connections
    
    port_str = str(port)
    
    if is_socket_running.get(port_str, False):
        is_socket_running[port_str] = False
        logger.info(f"已发出停止端口 {port} 设备数据接收服务器的信号")
        
        # 关闭客户端连接
        with client_connections_lock:
            if client_connections[port_str]:
                try:
                    client_connections[port_str].close()
                except:
                    pass
                client_connections[port_str] = None
                logger.info(f"已关闭端口 {port} 的客户端连接")
        
        return True
    else:
        logger.warning(f"端口 {port} 设备数据接收服务器未在运行中")
        return False

# 添加获取可用数据源的API
@realtime_bp.route('/get_available_data_sources', methods=['GET'])
def get_available_data_sources():
    """获取可用的数据源"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        # 准备数据源信息
        data_sources = [
            {"port": "1234", "name": "飞腾派", "description": "飞腾派设备 (端口1234)"},
            {"port": "1235", "name": "龙芯派", "description": "龙芯派设备 (端口1235)"},
            {"port": "1236", "name": "设备3", "description": "设备3 (端口1236)"},
            {"port": "1237", "name": "设备4", "description": "设备4 (端口1237)"},
            {"port": "1238", "name": "设备5", "description": "设备5 (端口1238)"},
            {"port": "1239", "name": "设备6", "description": "设备6 (端口1239)"}
        ]
        
        # 检查每个数据源是否已启动
        with device_data_lock:
            for source in data_sources:
                port = source["port"]
                source["running"] = is_socket_running.get(port, False)
                source["last_update"] = device_data.get(port, {}).get('last_update', 0)
                source["device_ip"] = device_data.get(port, {}).get('device_ip', None)
                
        return jsonify({
            "status": "success",
            "data_sources": data_sources
        })
    except Exception as e:
        logger.error(f"获取数据源列表时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@realtime_bp.route('/api/send_manual_alert', methods=['POST'])
def send_manual_alert():
    """手动发送疲劳警报到设备的API端点"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
        
        # 获取疲劳级别参数，默认为重度疲劳
        data = request.json or {}
        fatigue_level = data.get('fatigue_level', 2)
        
        # 确保fatigue_level是有效值
        fatigue_level = max(0, min(2, fatigue_level))
        
        # 检查是否有活跃的专注模式检测会话
        has_active_focus_session = False
        for detection_id, detection in active_detections.items():
            if detection.get('mode') == 'focus' and not detection.get('stop', False):
                has_active_focus_session = True
                break
                
        if not has_active_focus_session:
            return jsonify({
                'status': 'error',
                'message': '没有活跃的专注模式检测会话，无法发送警报'
            }), 400
            
        # 发送警报
        level_desc = "清醒" if fatigue_level == 0 else "轻度疲劳" if fatigue_level == 1 else "重度疲劳"
        success = send_fatigue_alert_to_device(fatigue_level=fatigue_level)
            
        if success:
            # 如果发送成功，根据级别更新疲劳状态
            if fatigue_level > 0:
                realtime_fatigue_data['is_fatigue'] = (fatigue_level == 2)  # 仅级别2为重度疲劳
                realtime_fatigue_data['fatigue_value'] = 0.3 if fatigue_level == 1 else 0.5  # 轻度或重度疲劳的大致值
            else:
                realtime_fatigue_data['is_fatigue'] = False
                realtime_fatigue_data['fatigue_value'] = 0.0
            
            return jsonify({
                'status': 'success',
                'message': f'已成功发送{level_desc}状态到设备',
                'fatigue_level': fatigue_level
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'发送{level_desc}状态失败'
            }), 500
            
    except Exception as e:
        logger.error(f"手动发送疲劳警报出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'发送警报时出错: {str(e)}'
        }), 500

# 添加初始化FPS计时器的路由
@realtime_bp.route('/init_fps_timer', methods=['POST'])
def init_fps_timer():
    """初始化FPS计时器"""
    try:
        # 检查用户是否登录
        is_auth, error_resp, _ = check_user_authenticated()
        if not is_auth:
            return error_resp
            
        # 获取检测ID
        data = request.json
        detection_id = data.get('detection_id')
        
        if not detection_id or detection_id not in active_detections:
            return jsonify({"error": "无效的检测ID"}), 400
        
        # 获取会话信息
        detection = active_detections[detection_id]
        
        # 初始化last_frame_time
        detection['last_frame_time'] = time.time()
        
        return jsonify({
            'status': 'success',
            'message': 'FPS计时器已初始化'
        })
        
    except Exception as e:
        logger.error(f"初始化FPS计时器出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'初始化FPS计时器出错: {str(e)}'
        }), 500 

# 初始化时启动所有设备数据接收服务器
start_socket_server(1234)  # 飞腾派
start_socket_server(1235)  # 设备2
start_socket_server(1236)  # 设备3
start_socket_server(1237)  # 设备4
start_socket_server(1238)  # 设备5
start_socket_server(1239)  # 设备6
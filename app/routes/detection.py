from flask import Blueprint, request, jsonify, send_from_directory, Response, current_app, session, send_file
from pathlib import Path
import logging
import os
import traceback
import tempfile
import zipfile
import time

# 配置日志
logger = logging.getLogger(__name__)

# 创建蓝图
detection_bp = Blueprint('detection', __name__, url_prefix='/detection')

def get_project_path(args, default_project, username=None):
    """从请求参数中获取项目路径，可以指定用户名"""
    project = Path(args.get('project', default_project))
    if username:
        return project / username
    return project

def add_response_headers(response):
    """添加必要的响应头以防止缓存"""
    response.headers.update({
        'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
        'Pragma': 'no-cache',
        'Expires': '0'
    })
    return response

@detection_bp.route('/api/available-devices', methods=['GET'])
def available_devices():
    """获取可用的计算设备"""
    try:
        # 默认设备配置
        device_info = {
            "cuda_available": False,
            "cuda_device_count": 0,
            "cuda_devices": []
        }
        
        # 尝试导入torch获取CUDA信息
        try:
            import torch
            if torch.cuda.is_available():
                device_info["cuda_available"] = True
                device_info["cuda_device_count"] = torch.cuda.device_count()
                device_info["cuda_devices"] = [
                    f"{torch.cuda.get_device_name(i)}" for i in range(torch.cuda.device_count())
                ]
        except ImportError:
            # 如果没有torch，保持默认配置
            pass
        
        return jsonify(device_info), 200
    
    except Exception as e:
        logger.error(f"获取设备信息出错: {str(e)}")
        return jsonify({"status": "错误", "message": f"获取设备信息出错: {str(e)}"}), 500

@detection_bp.route('/api/detect', methods=['POST'])
def detect():
    """API 检测处理接口"""
    try:
        # 检查是否有文件上传
        if 'file' not in request.files:
            return jsonify({"status": "错误", "message": "未提供文件"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"status": "错误", "message": "未选择文件"}), 400
        
        # 检查设备设置
        device = request.form.get('device', '')
        
        # 获取当前用户名
        username = session.get('username', None)
        
        # 调用检测服务
        detection_result = current_app.detection_service.detect_image_video(
            file, device=device, username=username
        )
        
        # 构建检测结果的JSON响应
        result_data = {
            "status": "成功",
            "message": "检测完成",
            "result": detection_result
        }
        
        # 仅对视频结果添加疲劳信息
        if detection_result.get("is_video", False):
            result_data["fatigue"] = {
                "value": detection_result.get("summary", {}).get("fatigue_value", 0),
                "status": detection_result.get("summary", {}).get("is_fatigue", False)
            }
        
        return jsonify(result_data), 200
    
    except Exception as e:
        logger.error(f"检测请求处理错误: {str(e)}")
        return jsonify({"status": "错误", "message": f"检测过程发生错误: {str(e)}"}), 500

@detection_bp.route('/download/<name>/<path:filename>')
def download_file(name, filename):
    """下载文件"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        # 获取用户名（如果提供了用户名，则使用它，否则使用当前登录用户）
        username = request.args.get('username', session['username'])
        
        # 检查权限（仅允许下载自己的数据，或管理员可下载所有人的）
        if username != session['username'] and session.get('role') != 'admin':
            return jsonify({"error": "无权限下载其他用户的数据"}), 403
        
        # 构建文件路径
        results_dir = current_app.config['RESULTS_DIR']
        user_results_dir = os.path.join(results_dir, username)
        file_dir = os.path.join(user_results_dir, name)
        file_path = os.path.join(file_dir, filename)
        
        # 检查文件是否存在
        if not os.path.exists(file_path):
            return jsonify({"error": "文件不存在"}), 404
        
        # 确定文件类型
        file_ext = os.path.splitext(filename)[1].lower()
        
        # 设置正确的MIME类型
        mime_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.mp4': 'video/mp4',
            '.avi': 'video/x-msvideo',
            '.mov': 'video/quicktime',
            '.json': 'application/json',
            '.zip': 'application/zip'
        }
        
        # 默认MIME类型
        mime_type = mime_types.get(file_ext, 'application/octet-stream')
        
        # 确保文件名是ASCII编码，移除非ASCII字符
        safe_filename = ''.join(c for c in filename if ord(c) < 128)
        if not safe_filename:
            safe_filename = f"download_{name}{file_ext}"
        
        # 设置Content-Disposition头，确保文件可以下载
        response = send_file(
            file_path,
            mimetype=mime_type,
            as_attachment=True,
            download_name=safe_filename
        )
        
        # 添加响应头
        response.headers["Content-Disposition"] = f"attachment; filename=\"{safe_filename}\""
        return response
        
    except Exception as e:
        logger.error(f"下载文件出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@detection_bp.route('/download-zip/<name>')
def download_zip(name):
    """打包并下载检测结果"""
    try:
        # 获取用户名，如果存在
        username = request.args.get('username')
        
        # 获取项目目录
        project = get_project_path(request.args, current_app.config['RESULTS_DIR'], username)
        dir_path = project / name
        
        if not dir_path.exists():
            return jsonify({"error": "目录不存在"}), 404
            
        # 创建ZIP文件
        zip_filename = f"{name}_{int(time.time())}.zip"
        temp_zip_path = os.path.join(tempfile.gettempdir(), zip_filename)
        
        with zipfile.ZipFile(temp_zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, _, files in os.walk(dir_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    arc_name = os.path.relpath(file_path, project)
                    zipf.write(file_path, arc_name)
        
        # 返回ZIP文件
        response = send_from_directory(
            tempfile.gettempdir(),
            zip_filename,
            as_attachment=True,
            mimetype='application/zip'
        )
        
        # 设置文件下载名
        response.headers['Content-Disposition'] = f'attachment; filename="{zip_filename}"'
        
        return add_response_headers(response)
        
    except Exception as e:
        logger.error(f"创建ZIP归档时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500

@detection_bp.route('/results/<username>/<path:file_path>')
def serve_user_results(username, file_path):
    """提供用户结果文件访问"""
    try:
        # 检查用户是否登录
        if 'username' not in session:
            return jsonify({'status': 'error', 'message': '请先登录'}), 401
        
        # 获取结果目录
        results_dir = current_app.config['RESULTS_DIR']
        
        # 构建完整的文件路径，加入用户名目录
        full_path = os.path.join(results_dir, username, file_path)
        
        # 检查文件是否存在
        if not os.path.exists(full_path):
            logger.warning(f"请求访问不存在的文件: {full_path}")
            return jsonify({"error": "文件不存在"}), 404
        
        # 获取文件目录和文件名
        file_dir = os.path.dirname(full_path)
        filename = os.path.basename(full_path)
        
        # 确定文件类型
        file_ext = os.path.splitext(filename)[1].lower()
        
        # 设置正确的MIME类型
        mime_types = {
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.mp4': 'video/mp4',
            '.avi': 'video/x-msvideo',
            '.mov': 'video/quicktime',
            '.json': 'application/json',
            '.zip': 'application/zip'
        }
        
        # 默认MIME类型
        mime_type = mime_types.get(file_ext, 'application/octet-stream')
        
        # 如果是图像或视频，添加时间戳到URL以避免缓存
        timestamp = request.args.get('t')
        
        # 确保文件名是ASCII编码，移除非ASCII字符
        safe_filename = ''.join(c for c in filename if ord(c) < 128)
        if not safe_filename:
            safe_filename = f"download{file_ext}"
        
        # 如果是图像，直接显示
        if file_ext in ['.jpg', '.jpeg', '.png']:
            response = send_file(full_path, mimetype=mime_type)
            # 添加缓存控制头，避免浏览器缓存
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
            return response
        
        # 如果是视频或其他文件，设置为下载
        response = send_file(
            full_path,
            mimetype=mime_type,
            as_attachment=True,
            download_name=safe_filename
        )
        
        # 添加响应头
        response.headers["Content-Disposition"] = f"attachment; filename=\"{safe_filename}\""
        # 添加缓存控制头，避免浏览器缓存
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
        
    except Exception as e:
        logger.error(f"提供结果文件时出错: {str(e)}")
        return jsonify({"error": str(e)}), 500 
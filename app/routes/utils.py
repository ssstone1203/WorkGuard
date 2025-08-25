from flask import Blueprint, jsonify, request, current_app, send_file
import io
import zipfile
import os
import logging
from pathlib import Path
import platform
import psutil

# 配置日志
logger = logging.getLogger(__name__)

# 创建蓝图
utils_bp = Blueprint('utils', __name__, url_prefix='/utils')

def get_project_path(args, default_project):
    """从请求参数中获取项目路径"""
    if 'project' in args:
        return Path(args['project'])
    return Path(default_project)

def add_response_headers(response):
    """添加必要的响应头"""
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@utils_bp.route('/available-devices', methods=['GET'])
def get_available_devices():
    """获取当前系统可用的计算设备"""
    try:
        # 检查CUDA是否可用
        cuda_available = False
        cuda_device_count = 0
        cuda_devices = []
        
        try:
            import torch
            cuda_available = torch.cuda.is_available()
            if cuda_available:
                cuda_device_count = torch.cuda.device_count()
                cuda_devices = [torch.cuda.get_device_name(i) for i in range(cuda_device_count)]
        except ImportError:
            logger.warning("无法导入PyTorch以检查CUDA可用性")
        except Exception as e:
            logger.warning(f"检查CUDA可用性时出错: {e}")
            
        # 获取CPU信息
        cpu_info = {
            'name': platform.processor(),
            'cores': psutil.cpu_count(logical=False),
            'threads': psutil.cpu_count(logical=True),
        }
        
        # 获取内存信息
        memory_info = psutil.virtual_memory()
        memory = {
            'total': memory_info.total / (1024**3),  # GB
            'available': memory_info.available / (1024**3),  # GB
            'percent_used': memory_info.percent
        }
        
        # 构建响应
        return jsonify({
            'status': 'success',
            'cuda_available': cuda_available,
            'cuda_device_count': cuda_device_count,
            'cuda_devices': cuda_devices,
            'cpu_info': cpu_info,
            'memory': memory
        })
        
    except Exception as e:
        logger.error(f"获取设备信息时出错: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@utils_bp.route('/download-zip/<name>')
def download_zip(name):
    """打包并下载结果目录"""
    try:
        project = get_project_path(request.args, current_app.config['RESULTS_DIR'])
        folder_path = project / name
        
        # 检查目录是否存在
        if not folder_path.exists() or not folder_path.is_dir():
            logger.warning(f"请求下载不存在的文件夹: {folder_path}")
            return jsonify({"error": "文件夹未找到"}), 404
        
        # 获取目录中的所有文件
        files = list(folder_path.glob('*'))
        
        # 如果没有文件，返回错误
        if not files:
            logger.warning(f"请求下载空文件夹: {folder_path}")
            return jsonify({"error": "文件夹为空"}), 404
        
        # 创建内存中的ZIP文件
        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # 将目录中的所有文件添加到ZIP中
            for file_path in files:
                if file_path.is_file():
                    # 将文件添加到ZIP，并使用相对路径
                    zipf.write(file_path, arcname=file_path.name)
        
        # 将指针移回文件开头
        memory_file.seek(0)
        
        # 设置文件名
        zip_filename = f"{name}_results.zip"
        
        logger.info(f"创建ZIP文件: {zip_filename}, 包含 {len(files)} 个文件")
        
        # 返回ZIP文件并设置适当的头信息
        response = send_file(
            memory_file,
            mimetype='application/zip',
            as_attachment=True,
            download_name=zip_filename
        )
        
        return add_response_headers(response)
    except Exception as e:
        logger.error(f"创建ZIP文件失败: {str(e)}")
        return jsonify({"error": str(e)}), 500 
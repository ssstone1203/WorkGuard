"""
通用工具函数模块，提供各种实用功能
"""
import os
import time
import logging
import numpy as np
from pathlib import Path
from functools import wraps

# 配置日志
logger = logging.getLogger(__name__)

def get_project_path(args_dict, default_path):
    """
    从请求参数中获取项目路径
    
    参数:
        args_dict: 请求参数字典
        default_path: 默认路径
        
    返回:
        项目路径
    """
    return Path(args_dict.get('project', str(default_path))).absolute()

def get_output_dir(project, name):
    """
    获取输出目录路径
    
    参数:
        project: 项目目录
        name: 子目录名
        
    返回:
        输出目录路径
    """
    output_dir = project / name
    # 确保目录存在
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir

def safe_cleanup(path):
    """
    安全删除文件
    
    参数:
        path: 文件路径
        
    返回:
        是否成功删除
    """
    try:
        if path and path.exists():
            if path.is_file():
                path.unlink()
            else:
                os.rmdir(str(path))
            return True
    except Exception as e:
        logger.error(f"清理文件失败: {e}")
    return False

def add_response_headers(response, with_cache=False):
    """
    添加常用响应头
    
    参数:
        response: Flask响应对象
        with_cache: 是否启用缓存
        
    返回:
        添加头信息后的响应对象
    """
    # 跨域访问
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, OPTIONS, POST'
    
    # 缓存控制
    if with_cache:
        response.headers['Cache-Control'] = 'public, max-age=31536000'  # 缓存一年
    else:
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    
    return response

def timeit(func):
    """
    函数执行时间装饰器
    
    参数:
        func: 要计时的函数
        
    返回:
        包装后的函数
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        logger.info(f"{func.__name__} 执行时间: {end_time - start_time:.2f}秒")
        return result
    return wrapper 
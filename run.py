#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
启动脚本，用于运行整合了关键点检测的Web应用程序。
"""

import os
import sys
from pathlib import Path
import logging

# 配置日志 - 设置根级别较高以过滤不必要信息
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)
# 其他模块的日志级别设置为WARNING，除非特别需要
logging.getLogger('werkzeug').setLevel(logging.INFO)  # 保留HTTP请求日志

DESIRED_EAR_THRESHOLD = 0.18
DESIRED_MAR_THRESHOLD = 0.2
DESIRED_FATIGUE_THRESHOLD = 0.4
DESIRED_RTMP_URL = 'rtmp://192.168.61.189:1935/live/test' # 您可以按需修改

def ensure_dirs(dirs):
    """确保目录存在"""
    for name, path in dirs.items():
        if not path.exists():
            if name == "weights":
                logger.error(f"权重文件目录不存在: {path}")
                return False
            path.mkdir(exist_ok=True, parents=True)
            # 不打印创建目录信息，除非是错误
    return True

def main():
    """主函数，配置并运行应用程序"""
    current_dir = Path(__file__).resolve().parent
    
    weights_dir = current_dir / 'weights'
    results_dir = current_dir / 'myruns' 
    uploads_dir = current_dir / 'app' / 'static' / 'uploads'
    model_path = weights_dir / 'best.pt'
    
    # 打印环境变量设置信息
    logger.info("========== WorkGuard系统启动 ==========")
    logger.info(f"系统环境设置:")
    logger.info(f"- EAR阈值: {DESIRED_EAR_THRESHOLD}")
    logger.info(f"- MAR阈值: {DESIRED_MAR_THRESHOLD}")
    logger.info(f"- 疲劳阈值: {DESIRED_FATIGUE_THRESHOLD}")
    logger.info(f"- RTMP地址: {DESIRED_RTMP_URL}")
    logger.info("=======================================")

    # 设置环境变量
    os.environ['EAR_THRESHOLD'] = str(DESIRED_EAR_THRESHOLD)
    os.environ['MAR_THRESHOLD'] = str(DESIRED_MAR_THRESHOLD)
    os.environ['FATIGUE_THRESHOLD'] = str(DESIRED_FATIGUE_THRESHOLD)
    os.environ['RTMP_URL'] = DESIRED_RTMP_URL
    
    if not ensure_dirs({"weights": weights_dir, "results": results_dir, "uploads": uploads_dir}):
        return 1
    
    if not model_path.exists():
        logger.error(f"关键点检测模型文件不存在: {model_path}")
        return 1
    
    project_root = current_dir
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    # 现在启动服务器
    try:
        from app.wsgi import app # app 对象由 wsgi.py 创建，并已配置
        host = '0.0.0.0'
        port = 5000
        
        # 设置werkzeug的日志级别，仅显示请求信息
        logging.getLogger('werkzeug').setLevel(logging.INFO)
        
        # 运行服务器
        app.run(host=host, port=port, debug=app.config.get('DEBUG', False))
        return 0
    except ImportError as e:
        logger.error(f"无法从 app.wsgi 导入 app 对象: {e}")
        return 1
    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(main()) 
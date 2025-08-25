import os
from pathlib import Path
import logging
import secrets

# 配置日志
logger = logging.getLogger(__name__)

class Config:
    """应用配置类"""
    # 获取项目根目录
    ROOT_DIR = Path(__file__).resolve().parents[2]
    
    # 应用目录
    APP_DIR = ROOT_DIR / 'app'
    
    # 权重目录
    WEIGHTS_DIR = ROOT_DIR / 'weights'
    
    # 检测结果保存目录
    RESULTS_DIR = ROOT_DIR / 'myruns'
    
    # 临时文件目录
    TEMP_DIR = APP_DIR / 'temp'
    
    # 用户数据目录
    USER_DATA_DIR = ROOT_DIR / 'user_data'
    
    # SSL证书目录和文件
    SSL_DIR = ROOT_DIR / 'ssl'
    SSL_CERT = SSL_DIR / 'cert.pem'
    SSL_KEY = SSL_DIR / 'key.pem'
    
    # HTTPS配置
    FORCE_HTTPS = False  # 不强制HTTP到HTTPS重定向
    
    # 默认检测参数
    DEFAULT_CONF_THRES = 0.25
    
    # 视频流设置
    STREAM_QUALITY = 75  # JPEG图像质量
    
    # 人脸识别设置
    AUTO_PROCESS_FACE_FEATURES = False  # 是否在启动时自动处理所有用户的人脸特征
    
    # Flask会话秘钥
    SECRET_KEY = os.environ.get('SECRET_KEY') or secrets.token_hex(16)
    
    # 在开发环境中开启调试
    DEBUG = os.environ.get('FLASK_ENV') == 'development'
    
    def __init__(self):
        """初始化配置，检查关键目录并确保存在"""
        # 验证权重目录
        if not self.WEIGHTS_DIR.exists():
            logger.error(f"权重目录不存在: {self.WEIGHTS_DIR}")
            # 不抛出异常，允许应用启动，但检测功能可能不可用
        else:
            logger.info(f"权重目录: {self.WEIGHTS_DIR}")
            
            # 检查模型文件
            model_path = self.WEIGHTS_DIR / 'best.pt'
            if not model_path.exists():
                logger.error(f"关键点检测模型文件不存在: {model_path}")
            else:
                logger.info(f"关键点检测模型: {model_path}")
        
        # 确保结果目录存在
        try:
            self.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            logger.info(f"结果保存目录: {self.RESULTS_DIR}")
        except Exception as e:
            logger.error(f"创建结果目录失败: {e}")
        
        # 确保临时目录存在
        try:
            self.TEMP_DIR.mkdir(parents=True, exist_ok=True)
            logger.info(f"临时文件目录: {self.TEMP_DIR}")
        except Exception as e:
            logger.error(f"创建临时目录失败: {e}")
            
        # 确保用户数据目录存在
        try:
            self.USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
            logger.info(f"用户数据目录: {self.USER_DATA_DIR}")
        except Exception as e:
            logger.error(f"创建用户数据目录失败: {e}")
    
    @classmethod
    def check_dir(cls, dir_path, dir_name="目录"):
        """检查目录是否存在，如果不存在则创建"""
        path = Path(dir_path)
        try:
            path.mkdir(parents=True, exist_ok=True)
            return True
        except Exception as e:
            logger.error(f"创建{dir_name}失败: {path}, 错误: {e}")
            return False 
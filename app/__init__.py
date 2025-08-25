from flask import Flask
from pathlib import Path
import logging
import os
from app.utils.datetime_utils import datetime_filter
from flask import request, redirect

# 配置日志 - 设置更高的日志级别来减少输出
logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
# 专门设置realtime模块的日志级别，保留端口状态信息
logging.getLogger('app.routes.realtime').setLevel(logging.INFO)

def create_app(config=None, override_config=None):
    """创建并配置Flask应用"""
    # 创建应用实例
    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')
    
    # 加载基础配置
    from app.config.config import Config
    app.config.from_object(Config)
    
    # 如果提供了其他配置（例如来自测试），则加载
    if config:
        app.config.from_mapping(config)
    
    # 加载来自run.py的覆盖配置
    if override_config:
        app.config.from_mapping(override_config)
        # 不再打印日志，这已经在run.py中打印
    
    # 设置密钥
    app.secret_key = app.config['SECRET_KEY']
    
    # 配置会话安全性 - 为HTTP环境设置
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['REMEMBER_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['PREFERRED_URL_SCHEME'] = 'http'
    
    # 配置CSP (Content Security Policy)
    @app.after_request
    def set_secure_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        return response
    
    # 确保必要的目录存在
    results_dir = Path(app.config['RESULTS_DIR'])
    results_dir.mkdir(exist_ok=True)
    
    user_data_dir = Path(app.config['USER_DATA_DIR'])
    user_data_dir.mkdir(exist_ok=True)
    
    # 初始化所有服务
    initialize_services(app)
    
    # 注册过滤器
    app.jinja_env.filters['datetime'] = datetime_filter
    
    # 注册蓝图
    from app.routes import init_routes
    init_routes(app)
    
    # 添加健康检查路由
    @app.route('/health')
    def health_check():
        return {'status': 'ok'}
    
    # 不再在这里打印配置信息，这已经在run.py中打印

    return app

def initialize_services(app):
    """初始化所有应用服务"""
    from app.services.detection import DetectionService
    app.detection_service = DetectionService()
    
    from app.services.user import UserService
    app.user_service = UserService()
    
    from app.services.suggestion import SuggestionService
    app.suggestion_service = SuggestionService()
    
    from app.services.attendance import AttendanceService
    app.attendance_service = AttendanceService()
    
    # 处理所有用户的人脸特征
    from app.utils import face_encoder 
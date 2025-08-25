# 路由包初始化文件
"""
此模块包含应用的所有路由蓝图定义。
每个功能模块应有独立的蓝图，并且路由路径应遵循REST风格。
"""

from flask import Blueprint
import importlib
import logging

logger = logging.getLogger(__name__)

# 蓝图模块映射：模块名和蓝图变量名
blueprint_modules = [
    ('main', 'main_bp'),
    ('detection', 'detection_bp'),
    ('utils', 'utils_bp'),
    ('user', 'user_bp'),
    ('admin', 'admin_bp'),
    ('suggestion', 'suggestion_bp'),
    ('realtime', 'realtime_bp'),
    ('attendance', 'attendance_bp'),
    ('fatigue_analysis', 'fatigue_bp')
]

def init_routes(app):
    """初始化所有路由蓝图"""
    for module_name, blueprint_name in blueprint_modules:
        try:
            # 动态导入模块
            module = importlib.import_module(f'app.routes.{module_name}')
            blueprint = getattr(module, blueprint_name)
            
            # 注册蓝图
            app.register_blueprint(blueprint)
            
            # 记录注册的路由
            routes = [f"{blueprint.name}.{rule.endpoint.replace(blueprint.name+'.', '')}" 
                    for rule in app.url_map.iter_rules() 
                    if rule.endpoint.startswith(blueprint.name+'.')]
            
            logger.debug(f"已注册蓝图 '{blueprint.name}', URL前缀: '{blueprint.url_prefix}', 路由数: {len(routes)}")
            
        except (ImportError, AttributeError) as e:
            logger.error(f"注册蓝图 '{module_name}' 失败: {str(e)}") 
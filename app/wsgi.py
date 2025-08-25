"""
关键点检测系统入口文件
"""
import os
import sys
from pathlib import Path
import logging

# 设置日志级别为WARNING，减少不必要的输出
logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
logger.setLevel(logging.WARNING)  # 将主日志级别设置为WARNING，以减少输出

# 获取项目根目录
ROOT_DIR = Path(__file__).resolve().parents[1]

# 确保权重目录在Python路径中
WEIGHTS_DIR = ROOT_DIR / 'weights'
if not WEIGHTS_DIR.exists():
    logger.warning(f"权重目录不存在: {WEIGHTS_DIR}")

# 确保项目根目录在Python路径中
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# --- 从环境变量获取配置 ---
# 这些值应该是在run.py中通过环境变量设置的
app_config_overrides = {
    'EAR_THRESHOLD': float(os.environ.get('EAR_THRESHOLD', '0.81')),
    'MAR_THRESHOLD': float(os.environ.get('MAR_THRESHOLD', '0.75')),
    'FATIGUE_THRESHOLD': float(os.environ.get('FATIGUE_THRESHOLD', '0.6')),
    'RTMP_URL': os.environ.get('RTMP_URL', 'rtmp://172.24.31.180:1935/live/test')
}
# 不再打印配置覆盖信息，这已经在run.py中打印
# --- 结束配置获取 ---

# 使用工厂函数创建应用，并传递覆盖配置
from app import create_app
app = create_app(override_config=app_config_overrides)

if __name__ == '__main__':
    # 启动应用
    # debug状态应该从app.config读取，create_app会处理
    app.run(host='0.0.0.0', port=5000, debug=app.config.get('DEBUG', False)) 
 
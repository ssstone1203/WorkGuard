"""
用户服务模块，管理用户注册、登录和验证
"""
import json
import hashlib
from pathlib import Path
from flask import current_app
from datetime import datetime
import logging

# 配置日志
logger = logging.getLogger(__name__)

class UserService:
    """用户服务类，提供用户管理功能"""
    
    def __init__(self):
        """初始化用户服务"""
        self.user_data_path = None
    
    def _get_user_data_path(self):
        """获取用户数据文件路径"""
        if self.user_data_path is None:
            user_data_dir = current_app.config['USER_DATA_DIR']
            self.user_data_path = Path(user_data_dir) / 'users.json'
            
            # 如果文件不存在，创建空的用户数据文件
            if not self.user_data_path.exists():
                self._save_users({})
                logger.info(f"创建新的用户数据文件: {self.user_data_path}")
        
        return self.user_data_path
    
    def _load_users(self):
        """从文件加载用户数据"""
        try:
            user_path = self._get_user_data_path()
            if not user_path.exists():
                return {}
                
            with open(user_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载用户数据失败: {e}")
            return {}
    
    def _save_users(self, users):
        """保存用户数据到文件"""
        try:
            user_path = self._get_user_data_path()
            user_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(user_path, 'w', encoding='utf-8') as f:
                json.dump(users, f, ensure_ascii=False, indent=2)
            
            return True
        except Exception as e:
            logger.error(f"保存用户数据失败: {e}")
            return False
    
    def _hash_password(self, password):
        """密码哈希处理"""
        return hashlib.sha256(password.encode()).hexdigest()
    
    def register(self, username, password, is_admin=False):
        """注册新用户"""
        if not username or not password:
            return False, "用户名和密码不能为空"
            
        # 加载现有用户
        users = self._load_users()
        
        # 检查用户名是否已存在
        if username in users:
            return False, "用户名已存在"
            
        # 创建用户目录
        user_dir = Path(current_app.config['RESULTS_DIR']) / username
        user_dir.mkdir(parents=True, exist_ok=True)
        
        # 哈希密码并保存用户
        users[username] = {
            "password": self._hash_password(password),
            "created_at": datetime.now().timestamp(),
            "last_login": None,
            "is_admin": is_admin
        }
        
        if self._save_users(users):
            logger.info(f"新用户注册成功: {username}")
            return True, "用户注册成功"
        else:
            return False, "用户注册失败，请重试"
    
    def login(self, username, password):
        """用户登录验证"""
        if not username or not password:
            return False, "用户名和密码不能为空"
            
        # 加载用户数据
        users = self._load_users()
        
        # 检查用户是否存在
        if username not in users:
            return False, "用户名不存在"
            
        # 验证密码
        if users[username]["password"] != self._hash_password(password):
            return False, "密码错误"
            
        # 更新最后登录时间
        users[username]["last_login"] = datetime.now().timestamp()
        self._save_users(users)
            
        return True, "登录成功"
    
    def user_exists(self, username):
        """检查用户是否存在"""
        users = self._load_users()
        return username in users
    
    def is_admin(self, username):
        """检查用户是否是管理员"""
        users = self._load_users()
        return users.get(username, {}).get("is_admin", False)
    
    def get_all_users(self, exclude_admins=False):
        """获取所有用户信息（管理员功能）
        
        Args:
            exclude_admins: 是否排除管理员用户
        """
        users = self._load_users()
        result = []
        
        for username, data in users.items():
            # 如果需要排除管理员且当前用户是管理员，则跳过
            if exclude_admins and data.get("is_admin", False):
                continue
                
            user_data = data.copy()
            user_data["username"] = username
            result.append(user_data)
            
        return result
    
    def delete_user(self, username):
        """删除用户（管理员功能）"""
        users = self._load_users()
        if username not in users:
            return False, "用户不存在"
            
        if users[username].get("is_admin"):
            return False, "不能删除管理员用户"
            
        del users[username]
        if self._save_users(users):
            return True, "用户删除成功"
        return False, "用户删除失败" 
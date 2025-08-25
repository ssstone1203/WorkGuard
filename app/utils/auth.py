"""
认证相关的工具函数
"""
from functools import wraps
from flask import session, redirect, url_for, flash

def login_required(f):
    """
    检查用户是否已登录的装饰器
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('请先登录', 'error')
            return redirect(url_for('user.login'))
        return f(*args, **kwargs)
    return decorated_function 
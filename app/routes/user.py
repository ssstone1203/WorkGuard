"""
用户相关路由，处理登录、注册和登出
"""
from flask import Blueprint, request, jsonify, render_template, redirect, url_for, session, current_app, flash

user_bp = Blueprint('user', __name__, url_prefix='/user')

@user_bp.route('/register', methods=['GET', 'POST'])
def register():
    """用户注册"""
    if 'username' in session:
        return redirect(url_for('main.dashboard'))
        
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram_flag = 'micromessenger' in user_agent

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        success, message = current_app.user_service.register(username, password)
        
        if success:
            session['username'] = username
            return redirect(url_for('main.dashboard'))
        else:
            return render_template('register.html', error=message, is_miniprogram=is_miniprogram_flag)
            
    return render_template('register.html', is_miniprogram=is_miniprogram_flag)

@user_bp.route('/login', methods=['GET', 'POST'])
def login():
    """用户登录"""
    if 'username' in session:
        return redirect(url_for('main.dashboard'))
        
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram_flag = 'micromessenger' in user_agent
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        login_type = request.form.get('login_type', 'user')
        
        success, message = current_app.user_service.login(username, password)
        
        if success:
            is_admin = current_app.user_service.is_admin(username)
            
            if (login_type == 'admin' and not is_admin):
                return render_template('login.html', error="该账号没有管理员权限", is_miniprogram=is_miniprogram_flag)
            
            if (login_type == 'user' and is_admin):
                return render_template('login.html', error="请使用管理员入口登录", is_miniprogram=is_miniprogram_flag)
            
            session['username'] = username
            return redirect(url_for('main.dashboard'))
        else:
            return render_template('login.html', error=message, is_miniprogram=is_miniprogram_flag)
    
    return render_template('login.html', is_miniprogram=is_miniprogram_flag)

@user_bp.route('/logout')
def logout():
    """用户登出"""
    session.pop('username', None)
    return redirect(url_for('user.login'))

@user_bp.route('/status')
def status():
    """获取当前用户登录状态"""
    if 'username' in session:
        return jsonify({
            'loggedIn': True,
            'username': session['username']
        })
    else:
        return jsonify({
            'loggedIn': False
        }) 
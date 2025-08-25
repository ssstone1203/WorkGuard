from flask import Blueprint, render_template, send_from_directory, current_app, session, redirect, url_for, request
from functools import wraps

main_bp = Blueprint('main', __name__, url_prefix='')

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('user.login'))
        return f(*args, **kwargs)
    return decorated_function

@main_bp.route('/')
@login_required
def dashboard():
    """仪表板页面"""
    username = session['username']
    is_admin = current_app.user_service.is_admin(username)
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('dashboard.html', username=username, is_admin=is_admin, is_miniprogram=is_miniprogram)

@main_bp.route('/visualization')
@login_required
def visualization():
    """可视化功能页面"""
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('index.html', username=session['username'], is_miniprogram=is_miniprogram)

@main_bp.route('/realtime-detection')
@login_required
def realtime_detection():
    """实时检测页面"""
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('realtime/realtime.html', username=session['username'], is_miniprogram=is_miniprogram)

@main_bp.route('/attendance')
@login_required
def attendance():
    """打卡页面"""
    username = session['username']
    # 获取用户的打卡记录
    attendance_records = []
    if hasattr(current_app, 'attendance_service'):
        attendance_records = current_app.attendance_service.get_user_records(username)
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('attendance.html', username=username, attendance_records=attendance_records, is_miniprogram=is_miniprogram)

@main_bp.route('/favicon.ico')
def favicon():
    """提供网站图标"""
    return current_app.send_static_file('favicon.ico') 
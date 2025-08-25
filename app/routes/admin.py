"""
管理员相关的路由处理
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from functools import wraps
from app.services.suggestion import SuggestionService
import time
import json
from pathlib import Path
import os

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('user.login'))
        
        username = session['username']
        if not current_app.user_service.is_admin(username):
            flash('需要管理员权限', 'error')
            return redirect(url_for('main.dashboard'))
            
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/users')
@admin_required
def users():
    """显示所有用户"""
    users = current_app.user_service.get_all_users()
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('admin/users.html', users=users, username=session['username'], is_miniprogram=is_miniprogram)

@admin_bp.route('/user/delete/<username>', methods=['POST'])
@admin_required
def delete_user(username):
    """删除用户"""
    current_user = session['username']
    
    # 不允许删除自己
    if username == current_user:
        return jsonify({'success': False, 'message': '不能删除当前登录的用户'})
    
    success, message = current_app.user_service.delete_user(username)
    return jsonify({'success': success, 'message': message})

@admin_bp.route('/create_user', methods=['POST'])
@admin_required
def create_user():
    """创建新用户"""
    username = request.form.get('username')
    password = request.form.get('password')
    is_admin = True if request.form.get('is_admin') else False
    
    if not username or not password:
        flash('用户名和密码不能为空', 'error')
        return redirect(url_for('admin.users'))
    
    success, message = current_app.user_service.register(username, password, is_admin)
    
    if success:
        flash(f'用户 {username} 创建成功', 'success')
    else:
        flash(message, 'error')
        
    return redirect(url_for('admin.users'))

@admin_bp.route('/suggestions')
@admin_required
def suggestions():
    """管理员查看所有建议"""
    suggestion_service = SuggestionService()
    all_suggestions = suggestion_service.get_all_suggestions()
    processed_suggestions = suggestion_service.get_all_processed_suggestions()
    unprocessed_suggestions = suggestion_service.get_all_unprocessed_suggestions()
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template(
        'admin/suggestions.html', 
        suggestions=all_suggestions,
        processed_suggestions=processed_suggestions,
        unprocessed_suggestions=unprocessed_suggestions,
        is_miniprogram=is_miniprogram
    )

@admin_bp.route('/suggestion/reply/<suggestion_id>', methods=['POST'])
@admin_required
def reply_suggestion(suggestion_id):
    """回复建议"""
    reply = request.form.get('reply')
    
    if not reply:
        flash('回复内容不能为空', 'error')
        return redirect(url_for('admin.suggestions'))
    
    suggestion_service = SuggestionService()
    success, message = suggestion_service.reply_suggestion(int(suggestion_id), reply)
    
    if success:
        flash('回复成功', 'success')
    else:
        flash(message, 'error')
        
    return redirect(url_for('admin.suggestions'))

@admin_bp.route('/suggestion/delete/<suggestion_id>', methods=['POST'])
@admin_required
def delete_suggestion(suggestion_id):
    """删除建议"""
    suggestion_service = SuggestionService()
    success, message = suggestion_service.delete_suggestion(int(suggestion_id))
    return jsonify({'success': success, 'message': message})

@admin_bp.route('/attendance')
@admin_required
def attendance():
    """管理员查看所有用户的打卡记录"""
    # 获取所有用户
    users = current_app.user_service.get_all_users()
    
    # 获取打卡记录目录
    attendance_dir = Path('./app/data/attendance')
    
    # 存储所有用户的打卡记录
    attendance_records = {}
    
    # 存储用户的管理员状态
    admin_status = {}
    
    # 遍历所有用户，读取他们的打卡记录（排除管理员）
    for user in users:
        username = user['username']
        # 记录用户的管理员状态
        admin_status[username] = current_app.user_service.is_admin(username)
        
        # 跳过管理员用户
        if admin_status[username]:
            continue
            
        user_attendance_file = attendance_dir / f"{username}.json"
        
        if user_attendance_file.exists():
            try:
                with open(user_attendance_file, 'r', encoding='utf-8') as f:
                    records = json.load(f)
                attendance_records[username] = records
            except Exception as e:
                attendance_records[username] = []
                flash(f'读取用户 {username} 的打卡记录时出错: {str(e)}', 'error')
        else:
            attendance_records[username] = []
    
    # 过滤非管理员用户
    non_admin_users = [user for user in users if not admin_status[user['username']]]
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template(
        'admin/attendance.html',
        users=non_admin_users,
        attendance_records=attendance_records,
        admin_status=admin_status,
        username=session['username'],
        is_miniprogram=is_miniprogram
    )

@admin_bp.route('/attendance/<username>')
@admin_required
def user_attendance(username):
    """查看特定用户的打卡记录"""
    # 检查用户是否存在
    if not current_app.user_service.user_exists(username):
        flash(f'用户 {username} 不存在', 'error')
        return redirect(url_for('admin.attendance'))
    
    # 检查用户是否是管理员
    if current_app.user_service.is_admin(username):
        flash('不能查看管理员的打卡记录', 'error')
        return redirect(url_for('admin.attendance'))
    
    # 获取用户的打卡记录文件
    attendance_file = Path(f'./app/data/attendance/{username}.json')
    
    if not attendance_file.exists():
        flash(f'用户 {username} 没有打卡记录', 'info')
        return redirect(url_for('admin.attendance'))
    
    try:
        with open(attendance_file, 'r', encoding='utf-8') as f:
            records = json.load(f)
            
        # 按日期倒序排序（最新的在前面）
        records.sort(key=lambda x: x['date'], reverse=True)
        
        # 计算打卡统计
        total_checkins = sum(1 for record in records if record.get('check_in'))
        total_checkouts = sum(1 for record in records if record.get('check_out'))
        total_records = total_checkins + total_checkouts
        
    except Exception as e:
        flash(f'读取打卡记录时出错: {str(e)}', 'error')
        records = []
        total_records = 0
        total_checkins = 0
        total_checkouts = 0
    
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template(
        'admin/user_attendance.html',
        target_username=username,
        records=records,
        total_records=total_records,
        total_checkins=total_checkins,
        total_checkouts=total_checkouts,
        username=session['username'],
        is_miniprogram=is_miniprogram
    )

@admin_bp.route('/fatigue')
@admin_required
def fatigue_redirect():
    """重定向到疲劳分析页面"""
    return redirect(url_for('fatigue.analysis')) 
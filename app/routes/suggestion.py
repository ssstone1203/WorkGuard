"""
建议相关的路由处理
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from app.utils.auth import login_required
from app.routes.admin import admin_required
from app.services.suggestion import SuggestionService
import logging

suggestion_bp = Blueprint('suggestion', __name__, url_prefix='/suggestion')
suggestion_service = SuggestionService()

@suggestion_bp.route('/list')
@suggestion_bp.route('/list/<int:page>')
@login_required
def list(page=1):
    """显示用户的建议列表"""
    username = session.get('username')
    per_page = 10  # 每页显示10条建议
    
    suggestions = suggestion_service.get_user_suggestions(username)
    processed_suggestions = suggestion_service.get_user_processed_suggestions(username)
    unprocessed_suggestions = suggestion_service.get_user_unprocessed_suggestions(username)
    
    # 计算总页数
    total_count = len(suggestions)
    page_count = (total_count + per_page - 1) // per_page if total_count > 0 else 1
    
    # 确保页码在有效范围内
    page = max(1, min(page, page_count))
    
    # 根据页码获取当前页的建议
    start_idx = (page - 1) * per_page
    end_idx = min(start_idx + per_page, total_count)
    current_page_suggestions = suggestions[start_idx:end_idx] if suggestions else []
    
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template('suggestion/list.html', 
                          suggestions=current_page_suggestions,
                          processed_suggestions=processed_suggestions,
                          unprocessed_suggestions=unprocessed_suggestions,
                          page=page,
                          page_count=page_count,
                          total_count=total_count,
                          is_miniprogram=is_miniprogram)

@suggestion_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    """创建新建议"""
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram_flag = 'micromessenger' in user_agent
    if request.method == 'POST':
        username = session['username']
        title = request.form.get('title')
        content = request.form.get('content')
        
        if not title or not content:
            flash('标题和内容不能为空', 'error')
            return redirect(url_for('suggestion.create')) 
            
        success, message = suggestion_service.create_suggestion(username, title, content)
        if success:
            flash('建议提交成功', 'success')
            return redirect(url_for('suggestion.list'))
        else:
            flash(message, 'error')
            return render_template('suggestion/create.html', username=session['username'], is_miniprogram=is_miniprogram_flag, error=message)
            
    return render_template('suggestion/create.html', username=session['username'], is_miniprogram=is_miniprogram_flag)

@suggestion_bp.route('/edit/<int:suggestion_id>', methods=['GET', 'POST'])
@login_required
def edit(suggestion_id):
    """编辑建议"""
    username = session['username']
    suggestion = suggestion_service.get_suggestion(suggestion_id)
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram_flag = 'micromessenger' in user_agent
    
    if not suggestion or suggestion['username'] != username:
        flash('无权编辑此建议', 'error')
        return redirect(url_for('suggestion.list'))
        
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        
        if not title or not content:
            flash('标题和内容不能为空', 'error')
            return render_template('suggestion/edit.html', suggestion=suggestion, username=username, is_miniprogram=is_miniprogram_flag, error='标题和内容不能为空')
            
        success, message = suggestion_service.update_suggestion(suggestion_id, title, content)
        if success:
            flash('建议更新成功', 'success')
            return redirect(url_for('suggestion.list'))
        else:
            flash(message, 'error')
            return render_template('suggestion/edit.html', suggestion=suggestion, username=username, is_miniprogram=is_miniprogram_flag, error=message)
            
    return render_template('suggestion/edit.html', suggestion=suggestion, username=username, is_miniprogram=is_miniprogram_flag)

@suggestion_bp.route('/reply/<suggestion_id>', methods=['POST'])
@admin_required
def reply(suggestion_id):
    """管理员回复建议"""
    admin_reply = request.form.get('admin_reply')
    
    if not admin_reply:
        flash('回复内容不能为空', 'error')
        return redirect(url_for('suggestion.list'))
        
    success, message = suggestion_service.reply_suggestion(
        suggestion_id, admin_reply
    )
    
    if success:
        flash(message, 'success')
    else:
        flash(message, 'error')
        
    return redirect(url_for('suggestion.list'))

@suggestion_bp.route('/delete/<int:suggestion_id>', methods=['POST'])
@login_required
def delete(suggestion_id):
    """删除建议"""
    username = session['username']
    suggestion = suggestion_service.get_suggestion(suggestion_id)
    
    if not suggestion or suggestion['username'] != username:
        return jsonify({'success': False, 'message': '无权删除此建议'})
    
    success, message = suggestion_service.delete_suggestion(suggestion_id)
    return jsonify({'success': success, 'message': message}) 
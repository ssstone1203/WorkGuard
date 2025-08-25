"""
建议服务模块，处理用户建议的创建、编辑和反馈
"""
import os
import json
import logging
from pathlib import Path
from datetime import datetime
from flask import current_app
import time

# 配置日志
logger = logging.getLogger(__name__)

class SuggestionService:
    """建议服务类，提供建议管理功能"""
    
    def __init__(self):
        """初始化建议服务"""
        self.suggestions_file = Path('user_data/suggestions.json')
        self._ensure_suggestions_file()
    
    def _ensure_suggestions_file(self):
        """确保建议数据文件存在"""
        if not self.suggestions_file.exists():
            self.suggestions_file.parent.mkdir(exist_ok=True)
            self._save_suggestions([])
    
    def _load_suggestions(self):
        """加载所有建议"""
        try:
            with open(self.suggestions_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"加载建议数据失败: {e}")
            return []
    
    def _save_suggestions(self, suggestions):
        """保存所有建议"""
        try:
            with open(self.suggestions_file, 'w', encoding='utf-8') as f:
                json.dump(suggestions, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存建议数据失败: {e}")
    
    def create_suggestion(self, username, title, content):
        """创建新建议"""
        try:
            suggestions = self._load_suggestions()
            
            # 生成新的建议ID
            new_id = max([s['id'] for s in suggestions], default=0) + 1
            
            # 创建新建议
            new_suggestion = {
                'id': new_id,
                'username': username,
                'title': title,
                'content': content,
                'created_at': time.time(),
                'updated_at': time.time(),
                'replies': []
            }
            
            suggestions.append(new_suggestion)
            self._save_suggestions(suggestions)
            
            return True, "建议创建成功"
        except Exception as e:
            logger.error(f"创建建议失败: {e}")
            return False, "创建建议失败"
    
    def get_user_suggestions(self, username):
        """获取用户的所有建议"""
        suggestions = self._load_suggestions()
        return [s for s in suggestions if s['username'] == username]
    
    def get_user_processed_suggestions(self, username):
        """获取用户已处理的建议（有回复的）"""
        suggestions = self._load_suggestions()
        return [s for s in suggestions if s['username'] == username and len(s.get('replies', [])) > 0]
    
    def get_user_unprocessed_suggestions(self, username):
        """获取用户未处理的建议（无回复的）"""
        suggestions = self._load_suggestions()
        return [s for s in suggestions if s['username'] == username and len(s.get('replies', [])) == 0]
    
    def get_suggestion(self, suggestion_id):
        """获取单个建议"""
        suggestions = self._load_suggestions()
        return next((s for s in suggestions if s['id'] == suggestion_id), None)
    
    def update_suggestion(self, suggestion_id, title, content):
        """更新建议"""
        try:
            suggestions = self._load_suggestions()
            suggestion = self.get_suggestion(suggestion_id)
            
            if not suggestion:
                return False, "建议不存在"
                
            suggestion['title'] = title
            suggestion['content'] = content
            suggestion['updated_at'] = time.time()
            
            self._save_suggestions(suggestions)
            return True, "建议更新成功"
        except Exception as e:
            logger.error(f"更新建议失败: {e}")
            return False, "更新建议失败"
    
    def get_all_suggestions(self):
        """获取所有建议（管理员功能）"""
        return self._load_suggestions()
    
    def get_all_processed_suggestions(self):
        """获取所有已处理的建议（管理员功能）"""
        suggestions = self._load_suggestions()
        return [s for s in suggestions if len(s.get('replies', [])) > 0]
    
    def get_all_unprocessed_suggestions(self):
        """获取所有未处理的建议（管理员功能）"""
        suggestions = self._load_suggestions()
        return [s for s in suggestions if len(s.get('replies', [])) == 0]
    
    def reply_suggestion(self, suggestion_id, admin_reply):
        """管理员回复建议"""
        suggestions = self._load_suggestions()
        
        suggestion = next((s for s in suggestions if s['id'] == suggestion_id), None)
        if not suggestion:
            return False, "建议不存在"
        
        # 创建符合模板预期格式的回复
        suggestion['replies'].append({
            "content": admin_reply,
            "created_at": time.time()
        })
        
        suggestion['updated_at'] = time.time()
        
        self._save_suggestions(suggestions)
        return True, "回复成功"
    
    def delete_suggestion(self, suggestion_id):
        """删除建议"""
        suggestions = self._load_suggestions()
        
        suggestion = next((s for s in suggestions if s['id'] == suggestion_id), None)
        if not suggestion:
            return False, "建议不存在"
            
        suggestions = [s for s in suggestions if s['id'] != suggestion_id]
        self._save_suggestions(suggestions)
        return True, "建议删除成功" 
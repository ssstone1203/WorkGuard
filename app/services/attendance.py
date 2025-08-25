import os
import json
import datetime
import logging
from pathlib import Path

# 配置日志
logger = logging.getLogger(__name__)

class AttendanceService:
    """考勤服务类，处理打卡记录"""
    
    def __init__(self):
        """初始化考勤服务"""
        # 确保数据目录存在
        self.data_dir = Path('./app/data/attendance')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
    def record_attendance(self, username, mode):
        """记录打卡"""
        try:
            # 获取当前日期和时间
            now = datetime.datetime.now()
            date_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M:%S")
            
            # 用户打卡记录文件路径
            user_file = self.data_dir / f"{username}.json"
            
            # 读取现有记录
            records = []
            if user_file.exists():
                with open(user_file, 'r', encoding='utf-8') as f:
                    records = json.load(f)
            
            # 查找今天的记录
            today_record = None
            for record in records:
                if record.get('date') == date_str:
                    today_record = record
                    break
            
            # 如果没有今天的记录，创建一个
            if not today_record:
                today_record = {
                    'date': date_str,
                    'check_in': None,
                    'check_out': None
                }
                records.append(today_record)
            
            # 更新打卡时间
            if mode == 'checkin':
                today_record['check_in'] = time_str
            else:  # checkout
                today_record['check_out'] = time_str
            
            # 保存记录
            with open(user_file, 'w', encoding='utf-8') as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"记录打卡时出错: {str(e)}")
            return False
    
    def get_user_records(self, username, limit=10):
        """获取用户的打卡记录"""
        try:
            # 用户打卡记录文件路径
            user_file = self.data_dir / f"{username}.json"
            
            # 检查文件是否存在
            if not user_file.exists():
                return []
            
            # 读取记录
            with open(user_file, 'r', encoding='utf-8') as f:
                records = json.load(f)
            
            # 按日期排序（最新的在前）
            records.sort(key=lambda x: x.get('date', ''), reverse=True)
            
            # 返回限制数量的记录
            return records[:limit]
            
        except Exception as e:
            logger.error(f"获取用户打卡记录时出错: {str(e)}")
            return []
    
    def get_today_record(self, username):
        """获取用户今天的打卡记录"""
        try:
            # 获取当前日期
            date_str = datetime.datetime.now().strftime("%Y-%m-%d")
            
            # 获取用户的所有记录
            records = self.get_user_records(username)
            
            # 查找今天的记录
            for record in records:
                if record.get('date') == date_str:
                    return record
            
            # 如果没有找到，返回空记录
            return {
                'date': date_str,
                'check_in': None,
                'check_out': None
            }
            
        except Exception as e:
            logger.error(f"获取今日打卡记录时出错: {str(e)}")
            return None
    
    def get_department_records(self, department, date=None):
        """获取部门的打卡记录（管理员功能）"""
        # 在实际应用中，这里需要与用户服务进行集成
        # 本示例中暂不实现
        return [] 
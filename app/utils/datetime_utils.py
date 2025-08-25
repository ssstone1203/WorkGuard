from datetime import datetime

def datetime_filter(timestamp):
    """将时间戳转换为格式化的日期时间字符串"""
    if not timestamp:
        return ''
    try:
        dt = datetime.fromtimestamp(timestamp)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError, TypeError):
        return '' 
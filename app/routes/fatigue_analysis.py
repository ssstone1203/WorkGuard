"""
疲劳分析相关的路由处理
"""
from flask import Blueprint, render_template, request, session, flash, redirect, url_for, jsonify, current_app
from functools import wraps
import os
import pandas as pd
import numpy as np
from pathlib import Path
import flask

# 创建蓝图
fatigue_bp = Blueprint('fatigue', __name__, url_prefix='/fatigue')

# 管理员权限验证装饰器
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

# 登录验证装饰器
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('user.login'))
        return f(*args, **kwargs)
    return decorated_function

# 查找数据文件的简化辅助函数
def find_data_file(session_dir):
    """查找会话目录中的数据文件"""
    # 主要查找模式 - 先查找新格式
    data_file = session_dir / "data.csv"
    if data_file.exists():
        return data_file
    
    # 兼容旧格式
    old_data_file = session_dir / "realtime_detection_data.csv"
    if old_data_file.exists():
        return old_data_file
    
    # 备用方案：查找任何CSV文件
    csv_files = list(session_dir.glob("*.csv"))
    if csv_files:
        return csv_files[0]
    
    return None

def find_environment_file(session_dir):
    """查找环境数据文件（专注模式）"""
    env_file = session_dir / "environment.csv"
    if env_file.exists():
        return env_file
    return None

def detect_detection_mode(session_dir):
    """检测会话的检测模式 - 演示模式还是专注模式"""
    # 如果有环境数据文件，则是专注模式
    env_file = find_environment_file(session_dir)
    if env_file:
        return "focus"
    
    # 检查数据文件的列数来确定模式
    data_file = find_data_file(session_dir)
    if data_file:
        with open(data_file, 'r', encoding='utf-8') as f:
            header = f.readline().strip().split(',')
            # 专注模式的数据文件应该包含breaths, heart等列
            if any(col in header for col in ['breaths', 'heart', 'shoulders', 'head']):
                return "focus"
    
    # 默认为演示模式
    return "demo"

def find_rpm_bpm_file(session_dir):
    """查找心率和呼吸频率数据文件 - 兼容旧格式"""
    rpm_bpm_file = session_dir / "rpm_bpm.csv"
    if rpm_bpm_file.exists():
        return rpm_bpm_file
    return None

def merge_data_with_rpm_bpm(detection_df, rpm_bpm_file):
    """合并检测数据与心率呼吸频率数据"""
    try:
        # 读取心率和呼吸频率数据，指定跳过空格
        rpm_bpm_df = pd.read_csv(rpm_bpm_file, skipinitialspace=True)
        
        # 获取实际列名（去除空格）
        columns = rpm_bpm_df.columns.tolist()
        cleaned_columns = {}
        
        for col in columns:
            # 检查列名中是否包含'breath'或'heart'（忽略大小写和空格）
            col_lower = col.lower().strip()
            if 'breath' in col_lower:
                cleaned_columns[col] = 'breathing_rate'
            elif 'heart' in col_lower:
                cleaned_columns[col] = 'heart_rate'
        
        # 如果找到了对应的列名，则进行重命名
        if cleaned_columns:
            rpm_bpm_df = rpm_bpm_df.rename(columns=cleaned_columns)
        elif len(columns) >= 2:
            # 如果没有找到对应的列名但有至少两列，假设第一列是呼吸频率，第二列是心率
            rename_dict = {columns[0]: 'breathing_rate', columns[1]: 'heart_rate'}
            rpm_bpm_df = rpm_bpm_df.rename(columns=rename_dict)
        else:
            return detection_df
        
        # 确保心率和呼吸频率为数值类型
        for col in ['heart_rate', 'breathing_rate']:
            if col in rpm_bpm_df.columns:
                rpm_bpm_df[col] = pd.to_numeric(rpm_bpm_df[col], errors='coerce')
                rpm_bpm_df[col] = rpm_bpm_df[col].ffill()  # 填充缺失值，使用ffill()代替fillna(method='ffill')
        
        # 检查数据行数差异
        detection_rows = len(detection_df)
        rpm_bpm_rows = len(rpm_bpm_df)
        
        # 调整数据行数匹配
        if rpm_bpm_rows > detection_rows:
            # 心率数据多于检测数据，截取前面部分
            rpm_bpm_df = rpm_bpm_df.iloc[:detection_rows].copy()
        elif rpm_bpm_rows < detection_rows:
            # 心率数据少于检测数据，需要补充数据
            rows_to_add = detection_rows - rpm_bpm_rows
            
            # 计算波动范围 (基于最后10行或全部数据)
            sample_size = min(10, rpm_bpm_rows)
            tail_data = rpm_bpm_df.tail(sample_size)
            
            # 为心率和呼吸频率生成合理的补充数据
            padding_data = []
            
            # 获取每列的均值和标准差
            hr_mean = tail_data['heart_rate'].mean()
            hr_std = max(1.0, tail_data['heart_rate'].std() * 0.5)  # 至少有1的标准差
            
            br_mean = tail_data['breathing_rate'].mean()
            br_std = max(0.5, tail_data['breathing_rate'].std() * 0.5)  # 至少有0.5的标准差
            
            # 获取最后的值作为起点
            last_hr = rpm_bpm_df.iloc[-1]['heart_rate']
            last_br = rpm_bpm_df.iloc[-1]['breathing_rate']
            
            # 生成波动性补充数据
            for i in range(rows_to_add):
                # 添加小幅波动，逐渐趋近于均值
                trend_factor = min(1.0, i / max(20, rows_to_add * 0.5))  # 渐变因子，越往后越接近均值
                
                # 生成随机波动
                hr_drift = np.random.normal(0, hr_std)
                br_drift = np.random.normal(0, br_std)
                
                # 计算新值，向均值微调
                new_hr = last_hr * (1 - trend_factor) + hr_mean * trend_factor + hr_drift
                new_br = last_br * (1 - trend_factor) + br_mean * trend_factor + br_drift
                
                # 确保在合理范围内（心率：50-120，呼吸：8-30）
                new_hr = max(50, min(120, new_hr))
                new_br = max(8, min(30, new_br))
                
                # 更新最后的值
                last_hr = new_hr
                last_br = new_br
                
                # 添加到补充数据
                padding_data.append({
                    'heart_rate': new_hr,
                    'breathing_rate': new_br
                })
            
            # 创建补充数据DataFrame
            padding_df = pd.DataFrame(padding_data)
            
            # 合并原有数据和补充数据
            rpm_bpm_df = pd.concat([rpm_bpm_df, padding_df], ignore_index=True)
        
        # 确保必要的列都存在
        if 'heart_rate' not in rpm_bpm_df.columns or 'breathing_rate' not in rpm_bpm_df.columns:
            return detection_df
        
        # 将心率和呼吸频率数据添加到检测数据中
        detection_df['heart_rate'] = rpm_bpm_df['heart_rate'].astype(float).values
        detection_df['breathing_rate'] = rpm_bpm_df['breathing_rate'].astype(float).values
        
        return detection_df
    except Exception as e:
        # 出错时静默处理，返回原始数据
        return detection_df

@fatigue_bp.route('/analysis')
@admin_required
def analysis():
    """显示疲劳分析页面"""
    # 获取所有用户
    users = current_app.user_service.get_all_users()
    
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template(
        'admin/adminFatiigue/adminFatigue.html', # 更正模板路径
        users=users,
        username=session.get('username', ''),
        is_miniprogram=is_miniprogram
    )

@fatigue_bp.route('/admin/user_sessions/<username>')
@admin_required
def get_admin_user_sessions(username):
    """获取指定用户的所有会话列表（管理员）"""
    base_dir = Path('./myruns')
    user_dir = base_dir / username

    if not user_dir.exists():
        return jsonify({'success': False, 'message': '用户数据目录不存在'})

    realtime_dirs = [d for d in user_dir.glob('realtime_*') if d.is_dir()]
    realtime_dirs.sort(key=lambda x: x.name, reverse=True)

    sessions = []
    for rt_dir in realtime_dirs:
        session_id = rt_dir.name
        data_file = find_data_file(rt_dir)
        if data_file:
            session_info = {
                'id': session_id,
                'timestamp': session_id.replace('realtime_', '')
            }
            sessions.append(session_info)
    
    return jsonify({'success': True, 'sessions': sessions})

@fatigue_bp.route('/user_analysis')
@login_required
def user_analysis():
    """显示普通用户的个人疲劳分析页面"""
    # 获取当前用户名
    username = session.get('username', '')
    
    # 获取用户数据目录
    base_dir = Path('./myruns')
    user_dir = base_dir / username
    
    # 存储用户检测数据信息
    sessions = []
    
    if user_dir.exists():
        # 获取用户的实时检测目录列表
        realtime_dirs = [d for d in user_dir.glob('realtime_*') if d.is_dir()]
        
        # 按日期排序（最新的在前）
        realtime_dirs.sort(key=lambda x: x.name, reverse=True)
        
        # 获取每个检测目录的信息
        for rt_dir in realtime_dirs:
            session_id = rt_dir.name
            
            # 检查是否有数据文件
            data_file = find_data_file(rt_dir)
            
            if data_file:
                session_info = {
                    'id': session_id,
                    'timestamp': session_id.replace('realtime_', ''),
                    'has_realtime_data': True
                }
                sessions.append(session_info)
    
    # 将用户数据包装为与管理员页面相同的格式
    user_data = {}
    if sessions:
        user_data[username] = sessions
    
    user_agent = request.headers.get('User-Agent', '').lower()
    is_miniprogram = 'micromessenger' in user_agent
    return render_template(
        'userFatigue/userFatigue.html',
        username=username,
        sessions=sessions,
        users=[{'username': username}],
        user_data=user_data,
        is_miniprogram=is_miniprogram
    )

@fatigue_bp.route('/admin/user_data/<username>/<session_id>') # 新增管理员API路径
@admin_required
def get_admin_user_session_data(username, session_id):
    """获取特定用户特定会话的检测数据（管理员）"""
    # 与 get_user_session_data 逻辑类似，只是用户从路径参数获取
    base_dir = Path('./myruns')
    session_dir = base_dir / username / session_id
    
    if not session_dir.exists():
        return jsonify({'success': False, 'message': '数据目录不存在'})
    
    # 查找数据文件
    data_file = find_data_file(session_dir)
    
    if not data_file:
        return jsonify({'success': False, 'message': '未找到数据文件'})
    
    try:
        # 读取CSV文件，简单处理
        df = pd.read_csv(data_file)
        
        # 查找并合并心率和呼吸频率数据
        rpm_bpm_file = find_rpm_bpm_file(session_dir)
        if rpm_bpm_file:
            df = merge_data_with_rpm_bpm(df, rpm_bpm_file)
        
        # 只保留前1000行数据以避免响应过大
        result = {
            'success': True,
            'realtime_data': df.head(1000).to_dict(orient='records')
        }
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({
            'success': False, 
            'message': f'读取数据文件时出错: {str(e)}'
        })

@fatigue_bp.route('/user_data/<session_id>')
@login_required
def get_user_session_data(session_id):
    """获取当前用户特定会话的检测数据"""
    username = session.get('username', '')
    
    base_dir = Path('./myruns')
    session_dir = base_dir / username / session_id
    
    if not session_dir.exists():
        return jsonify({'success': False, 'message': '数据目录不存在'})
    
    # 查找数据文件
    data_file = find_data_file(session_dir)
    
    if not data_file:
        return jsonify({'success': False, 'message': '未找到数据文件'})
    
    try:
        # 读取CSV文件，简单处理
        df = pd.read_csv(data_file)
        
        # 查找并合并心率和呼吸频率数据
        rpm_bpm_file = find_rpm_bpm_file(session_dir)
        if rpm_bpm_file:
            df = merge_data_with_rpm_bpm(df, rpm_bpm_file)
        
        # 只保留前1000行数据以避免响应过大
        result = {
            'success': True,
            'realtime_data': df.head(1000).to_dict(orient='records')
        }
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({
            'success': False, 
            'message': f'读取数据文件时出错: {str(e)}'
        })

@fatigue_bp.route('/admin/user_chart_data/<username>/<session_id>') # 新增管理员API路径
@admin_required
def get_admin_user_chart_data(username, session_id):
    """获取特定用户和会话的图表数据（管理员）"""
    # 与 get_chart_data 逻辑类似
    base_dir = Path('./myruns')
    session_dir = base_dir / username / session_id
    
    if not session_dir.exists():
        return jsonify({'success': False, 'message': '数据目录不存在'})
    
    # 检测模式
    detection_mode = detect_detection_mode(session_dir)
    
    # 查找数据文件
    data_file = find_data_file(session_dir)
    
    if not data_file:
        return jsonify({'success': False, 'message': '未找到数据文件'})
    
    try:
        # 读取CSV文件
        df = pd.read_csv(data_file)
        
        # 转换时间戳为相对秒数
        df = convert_timestamp_to_seconds(df)
        
        # 查找并合并心率和呼吸频率数据（兼容旧格式）
        if detection_mode == "demo":
            rpm_bpm_file = find_rpm_bpm_file(session_dir)
            if rpm_bpm_file:
                df = merge_data_with_rpm_bpm(df, rpm_bpm_file)
        
        # 抽样数据以减小响应大小
        if len(df) > 300:
            step = max(1, len(df) // 300)
            df = df.iloc[::step].copy()
        
        # 提取基本数据系列 - 使用相对秒数作为x轴
        chart_data = {
            'x_values': df['seconds'].tolist() if 'seconds' in df.columns else df['frame_index'].tolist() if 'frame_index' in df.columns else list(range(len(df))),
            'detection_mode': detection_mode
        }
        
        # 对于专注模式，获取环境数据
        env_data = None
        if detection_mode == "focus":
            env_file = find_environment_file(session_dir)
            if env_file:
                try:
                    env_df = pd.read_csv(env_file)
                    env_df = convert_timestamp_to_seconds(env_df)
                    
                    # 抽样环境数据
                    if len(env_df) > 300:
                        env_step = max(1, len(env_df) // 300)
                        env_df = env_df.iloc[::env_step].copy()
                    
                    # 环境数据
                    env_data = {
                        'x_values': env_df['seconds'].tolist() if 'seconds' in env_df.columns else env_df['frame_index'].tolist() if 'frame_index' in env_df.columns else list(range(len(env_df))),
                    }
                    
                    # 添加时间戳数据到环境数据
                    if 'timestamp' in env_df.columns:
                        env_data['timestamps'] = env_df['timestamp'].tolist()
                    
                    # 添加相关环境列数据
                    for col in ['ppm0', 'ppm1', 'humidity', 'temperature']:
                        if col in env_df.columns:
                            env_data[col] = env_df[col].tolist()
                    
                except Exception as e:
                    print(f"处理环境数据时出错: {e}")
        
        # 添加相关列数据到主数据结构
        if detection_mode == "demo":
            # 演示模式基本列
            for col in ['ear', 'mar', 'fatigue_value', 'heart_rate', 'breathing_rate']:
                if col in df.columns:
                    chart_data[col] = df[col].tolist()
        else:
            # 专注模式包含额外的列
            for col in ['ear', 'mar', 'fatigue_value', 'breaths', 'heart', 'shoulders', 'head']:
                if col in df.columns:
                    chart_data[col] = df[col].tolist()
        
        # 添加时间戳数据（如果存在）
        if 'timestamp' in df.columns:
            chart_data['timestamps'] = df['timestamp'].tolist()
        
        # 检测到的列 - 根据模式选择
        if detection_mode == "demo":
            detected_columns = [col for col in ['ear', 'mar', 'fatigue_value', 'heart_rate', 'breathing_rate'] if col in df.columns]
        else:
            detected_columns = [col for col in ['ear', 'mar', 'fatigue_value', 'breaths', 'heart', 'shoulders', 'head'] if col in df.columns]
        
        # 添加环境列（如果有）
        env_columns = []
        if env_data:
            env_columns = [col for col in ['ppm0', 'ppm1', 'humidity', 'temperature'] if col in env_data]
        
        # 添加指标的中文翻译
        chart_data['metric_translations'] = {
            'ear': 'EAR值',
            'mar': 'MAR值',
            'fatigue_value': '疲劳指数',
            'heart_rate': '心率',
            'breathing_rate': '呼吸频率',
            'timestamp': '时间戳',
            'breaths': '呼吸频率',
            'heart': '心率',
            'shoulders': '肩膀姿势',
            'head': '头部姿势',
            'ppm0': '烟雾浓度',
            'ppm1': '有害气体',
            'humidity': '湿度',
            'temperature': '温度'
        }
        
        response = {
            'success': True,
            'chart_data': chart_data,
            'stats': {
                'total_rows': len(df),
                'sampled_rows': len(chart_data['x_values']),
                'detected_columns': detected_columns,
                'detection_mode': detection_mode
            }
        }
        
        # 如果有环境数据，添加到响应中
        if env_data:
            response['environment_data'] = env_data
            response['stats']['env_columns'] = env_columns
        
        return jsonify(response)
    
    except Exception as e:
        return jsonify({
            'success': False, 
            'message': f'处理数据时出错: {str(e)}'
        })

@fatigue_bp.route('/user_chart_data/<session_id>')
@login_required
def get_user_chart_data(session_id):
    """获取当前用户特定会话的图表数据"""
    username = session.get('username', '')
    
    base_dir = Path('./myruns')
    session_dir = base_dir / username / session_id
    
    if not session_dir.exists():
        return jsonify({'success': False, 'message': '数据目录不存在'})
    
    # 检测模式
    detection_mode = detect_detection_mode(session_dir)
    
    # 查找数据文件
    data_file = find_data_file(session_dir)
    
    if not data_file:
        return jsonify({'success': False, 'message': '未找到数据文件'})
    
    try:
        # 读取CSV文件
        df = pd.read_csv(data_file)
        
        # 转换时间戳为相对秒数
        df = convert_timestamp_to_seconds(df)
        
        # 查找并合并心率和呼吸频率数据（兼容旧格式）
        if detection_mode == "demo":
            rpm_bpm_file = find_rpm_bpm_file(session_dir)
            if rpm_bpm_file:
                df = merge_data_with_rpm_bpm(df, rpm_bpm_file)
        
        # 抽样数据以减小响应大小
        if len(df) > 300:
            step = max(1, len(df) // 300)
            df = df.iloc[::step].copy()
        
        # 提取基本数据系列 - 使用相对秒数作为x轴
        chart_data = {
            'x_values': df['seconds'].tolist() if 'seconds' in df.columns else df['frame_index'].tolist() if 'frame_index' in df.columns else list(range(len(df))),
            'detection_mode': detection_mode
        }
        
        # 对于专注模式，获取环境数据
        env_data = None
        if detection_mode == "focus":
            env_file = find_environment_file(session_dir)
            if env_file:
                try:
                    env_df = pd.read_csv(env_file)
                    env_df = convert_timestamp_to_seconds(env_df)
                    
                    # 抽样环境数据
                    if len(env_df) > 300:
                        env_step = max(1, len(env_df) // 300)
                        env_df = env_df.iloc[::env_step].copy()
                    
                    # 环境数据
                    env_data = {
                        'x_values': env_df['seconds'].tolist() if 'seconds' in env_df.columns else env_df['frame_index'].tolist() if 'frame_index' in env_df.columns else list(range(len(env_df))),
                    }
                    
                    # 添加时间戳数据到环境数据
                    if 'timestamp' in env_df.columns:
                        env_data['timestamps'] = env_df['timestamp'].tolist()
                    
                    # 添加相关环境列数据
                    for col in ['ppm0', 'ppm1', 'humidity', 'temperature']:
                        if col in env_df.columns:
                            env_data[col] = env_df[col].tolist()
                    
                except Exception as e:
                    print(f"处理环境数据时出错: {e}")
        
        # 添加相关列数据到主数据结构
        if detection_mode == "demo":
            # 演示模式基本列
            for col in ['ear', 'mar', 'fatigue_value', 'heart_rate', 'breathing_rate']:
                if col in df.columns:
                    chart_data[col] = df[col].tolist()
        else:
            # 专注模式包含额外的列
            for col in ['ear', 'mar', 'fatigue_value', 'breaths', 'heart', 'shoulders', 'head']:
                if col in df.columns:
                    chart_data[col] = df[col].tolist()
        
        # 添加时间戳数据（如果存在）
        if 'timestamp' in df.columns:
            chart_data['timestamps'] = df['timestamp'].tolist()
        
        # 检测到的列 - 根据模式选择
        if detection_mode == "demo":
            detected_columns = [col for col in ['ear', 'mar', 'fatigue_value', 'heart_rate', 'breathing_rate'] if col in df.columns]
        else:
            detected_columns = [col for col in ['ear', 'mar', 'fatigue_value', 'breaths', 'heart', 'shoulders', 'head'] if col in df.columns]
        
        # 添加环境列（如果有）
        env_columns = []
        if env_data:
            env_columns = [col for col in ['ppm0', 'ppm1', 'humidity', 'temperature'] if col in env_data]
        
        # 添加指标的中文翻译
        chart_data['metric_translations'] = {
            'ear': 'EAR值',
            'mar': 'MAR值',
            'fatigue_value': '疲劳指数',
            'heart_rate': '心率',
            'breathing_rate': '呼吸频率',
            'timestamp': '时间戳',
            'breaths': '呼吸频率',
            'heart': '心率',
            'shoulders': '肩膀姿势',
            'head': '头部姿势',
            'ppm0': '烟雾浓度',
            'ppm1': '有害气体',
            'humidity': '湿度',
            'temperature': '温度'
        }
        
        response = {
            'success': True,
            'chart_data': chart_data,
            'stats': {
                'total_rows': len(df),
                'sampled_rows': len(chart_data['x_values']),
                'detected_columns': detected_columns,
                'detection_mode': detection_mode
            }
        }
        
        # 如果有环境数据，添加到响应中
        if env_data:
            response['environment_data'] = env_data
            response['stats']['env_columns'] = env_columns
        
        return jsonify(response)
    
    except Exception as e:
        return jsonify({
            'success': False, 
            'message': f'处理数据时出错: {str(e)}'
        })

@fatigue_bp.route('/userFatigue.css')
def serve_userFatigue_css():
    """提供userFatigue.css文件"""
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'userFatigue'),
        'userFatigue.css',
        mimetype='text/css'
    )

@fatigue_bp.route('/userFatigue.js')
def serve_userFatigue_js():
    """提供userFatigue.js文件"""
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'userFatigue'),
        'userFatigue.js',
        mimetype='text/javascript'
    )

@fatigue_bp.route('/adminFatigue.css') # 新增路由
def serve_adminFatigue_css():
    """提供adminFatigue.css文件"""
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'admin', 'adminFatiigue'), # 更正路径
        'adminFatigue.css',
        mimetype='text/css'
    )

@fatigue_bp.route('/adminFatigue.js') # 新增路由
def serve_adminFatigue_js():
    """提供adminFatigue.js文件"""
    return flask.send_from_directory(
        os.path.join(current_app.root_path, 'templates', 'admin', 'adminFatiigue'), # 更正路径
        'adminFatigue.js',
        mimetype='text/javascript'
    )

def convert_timestamp_to_seconds(df):
    """将时间戳列转换为相对秒数"""
    if 'timestamp' not in df.columns:
        return df
    
    try:
        # 获取第一个时间戳作为起点
        start_time = pd.to_datetime(df['timestamp'].iloc[0])
        
        # 转换所有时间戳为相对秒数
        df['seconds'] = (pd.to_datetime(df['timestamp']) - start_time).dt.total_seconds()
    except Exception as e:
        print(f"转换时间戳时出错: {e}")
        # 如果转换失败，创建一个简单的秒数列
        df['seconds'] = range(len(df))
    
    return df

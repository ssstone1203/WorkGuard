"""
人脸特征向量生成工具

此模块提供工具函数来处理用户照片并生成特征向量，用于高效的人脸识别
"""
import os
import pickle
import traceback
import logging
import face_recognition
import numpy as np
import cv2
from pathlib import Path

# 配置日志
logger = logging.getLogger('app')

def generate_face_encodings(username):
    """
    为指定用户生成人脸特征向量。
    该函数处理用户目录下的所有图片，将所有图片的特征向量合并为一个统一的特征向量。
    
    参数：
    username (str): 用户名
    
    返回：
    bool: 生成成功返回True，否则返回False
    """
    try:
        logger.info(f"开始为用户 {username} 生成人脸特征向量...")
        
        # 检查用户目录是否存在
        faces_dir = Path('./app/data/faces')
        user_dir = faces_dir / username
        
        if not user_dir.exists():
            logger.error(f"用户 {username} 的照片目录不存在: {user_dir}")
            return False, "用户照片目录不存在，请联系管理员添加您的照片"
        
        # 创建权重目录
        weights_dir = user_dir / 'weight'
        weights_dir.mkdir(exist_ok=True)
        
        # 获取用户照片列表
        image_files = [f for f in os.listdir(user_dir) if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
        
        if not image_files:
            logger.error(f"未找到用户 {username} 的照片")
            return False, "未检测到您的特征图片，请联系管理员添加"
        
        logger.info(f"找到 {len(image_files)} 张照片，开始处理...")
        
        # 存储提取的所有特征向量
        all_face_encodings = []
        processed_images = 0
        
        # 处理每张照片
        for image_file in image_files:
            image_path = user_dir / image_file
            logger.info(f"处理图片: {image_path}")
            
            try:
                # 读取图片
                image = face_recognition.load_image_file(str(image_path))
                
                # 检测人脸
                face_locations = face_recognition.face_locations(image)
                
                if not face_locations:
                    logger.warning(f"在图片 {image_file} 中未检测到人脸")
                    continue
                
                if len(face_locations) > 1:
                    logger.warning(f"在图片 {image_file} 中检测到多个人脸，将使用第一个检测到的人脸")
                
                # 提取人脸特征
                face_encodings = face_recognition.face_encodings(image, face_locations)
                
                if face_encodings:
                    # 添加到列表中
                    all_face_encodings.append(face_encodings[0])
                    processed_images += 1
                    logger.info(f"成功从图片 {image_file} 中提取特征向量")
                else:
                    logger.warning(f"无法从图片 {image_file} 中提取特征向量")
                
            except Exception as e:
                logger.error(f"处理图片 {image_file} 时出错: {str(e)}")
                continue
        
        # 检查是否成功处理了任何图片
        if not all_face_encodings:
            logger.error(f"未能从用户 {username} 的任何照片中提取特征向量")
            return False, "无法从您的照片中提取人脸特征，请确保照片中有清晰的人脸"
        
        # 计算平均特征向量
        logger.info(f"合并 {len(all_face_encodings)} 个特征向量为一个统一的特征向量...")
        average_encoding = np.mean(all_face_encodings, axis=0)
        
        # 将平均特征向量作为单个元素的列表保存，保持原有格式兼容性
        face_encodings = [average_encoding]
        
        # 保存特征向量到文件
        output_path = weights_dir / 'face_encodings.pkl'
        with open(output_path, 'wb') as f:
            pickle.dump(face_encodings, f)
        
        logger.info(f"成功生成特征向量文件: {output_path}，处理了 {processed_images}/{len(image_files)} 张照片")
        return True, "人脸特征向量生成成功"
        
    except Exception as e:
        logger.error(f"生成用户 {username} 的特征向量时出错: {str(e)}")
        logger.error(traceback.format_exc())
        return False, f"生成特征向量时出错: {str(e)}"

def load_face_encodings(username):
    """
    加载用户的人脸特征向量
    
    参数：
    username (str): 用户名
    
    返回：
    list: 人脸特征向量列表，如果不存在则返回空列表
    """
    try:
        # 检查用户权重目录是否存在
        weights_path = Path('./app/data/faces') / username / 'weight' / 'face_encodings.pkl'
        
        if not weights_path.exists():
            logger.warning(f"用户 {username} 的特征向量文件不存在: {weights_path}")
            return []
        
        # 加载特征向量
        with open(weights_path, 'rb') as f:
            face_encodings = pickle.load(f)
        
        logger.info(f"成功加载用户 {username} 的特征向量: {len(face_encodings)} 个")
        return face_encodings
        
    except Exception as e:
        logger.error(f"加载用户 {username} 的特征向量时出错: {str(e)}")
        return []

def process_all_users():
    """
    处理所有用户目录，为每个用户生成人脸特征向量
    
    返回：
    dict: 处理结果，包含成功和失败的用户列表
    """
    try:
        logger.info("开始处理所有用户的人脸特征...")
        
        # 获取用户目录列表
        faces_dir = Path('./app/data/faces')
        
        if not faces_dir.exists():
            logger.error(f"人脸目录不存在: {faces_dir}")
            return {"success": [], "failed": []}
        
        # 获取所有用户目录
        user_dirs = [d for d in faces_dir.iterdir() if d.is_dir()]
        
        if not user_dirs:
            logger.warning(f"未找到任何用户目录")
            return {"success": [], "failed": []}
        
        logger.info(f"找到 {len(user_dirs)} 个用户目录，开始处理...")
        
        # 存储处理结果
        results = {"success": [], "failed": []}
        
        # 处理每个用户
        for user_dir in user_dirs:
            username = user_dir.name
            
            # 跳过特殊目录
            if username.startswith('.') or username == 'temp':
                continue
                
            # 生成特征向量
            success, message = generate_face_encodings(username)
            
            if success:
                results["success"].append(username)
                logger.info(f"用户 {username}: {message}")
            else:
                results["failed"].append(username)
                logger.warning(f"用户 {username}: {message}")
        
        # 记录结果
        logger.info(f"处理完成，成功: {len(results['success'])}，失败: {len(results['failed'])}")
        
        if results["failed"]:
            logger.warning(f"以下用户处理失败: {', '.join(results['failed'])}")
        
        return results
        
    except Exception as e:
        logger.error(f"处理所有用户的人脸特征时出错: {str(e)}")
        return {"success": [], "failed": []} 
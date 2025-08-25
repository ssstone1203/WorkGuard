# WorkGuard 搭配飞腾派的智护系统

基于人工智能的员工疲劳检测与考勤管理系统

## 项目介绍

WorkGuard是一个集成了人脸识别、疲劳检测、考勤管理的综合性Web应用，同时提供微信小程序访问入口。该系统旨在通过人工智能技术监测员工工作状态，预防疲劳工作，提高工作效率和安全性，同时简化考勤管理流程。

![image-20250825231403707](https://ssstone.oss-cn-beijing.aliyuncs.com/image-20250825231403707.png)

## 主要功能

### 1. 疲劳检测
- 基于计算机视觉的实时疲劳监测
- 通过眼睛纵横比(EAR)和嘴巴纵横比(MAR)分析疲劳状态
- PERCLOS疲劳指数计算与预警
- 支持图片和视频分析

![image-20250825231431744](https://ssstone.oss-cn-beijing.aliyuncs.com/image-20250825231431744.png)

### 2. 人脸识别与考勤系统
- 自动人脸识别打卡
- 支持上下班打卡记录
- 考勤数据统计与分析
- 多用户人脸特征管理

![image-20250825231450798](https://ssstone.oss-cn-beijing.aliyuncs.com/image-20250825231450798.png)

### 3. 管理功能
- 员工考勤记录管理
- 疲劳分析数据统计
- 用户管理
- 建议与反馈管理

![image-20250825231543948](https://ssstone.oss-cn-beijing.aliyuncs.com/image-20250825231543948.png)

### 4. 微信推送功能
- 疲劳检测警报推送
- 基于Server酱的微信通知
- 支持测试推送功能
- 智能推送冷却机制

### 5. 多平台支持
- Web应用界面
- 微信小程序入口

## 技术栈

### 后端
- Python 3.8+
- Flask 2.2.3 Web框架
- Ultralytics YOLOv8 用于人脸关键点检测
- OpenCV 用于图像处理
- face-recognition 用于人脸识别

### 前端
- HTML/CSS/JavaScript
- 微信小程序

## 系统架构

```
|- Web应用 (Flask)
|   |- 用户认证模块
|   |- 疲劳检测服务
|   |- 考勤管理服务
|   |- 用户管理服务
|   |- 建议反馈服务
|
|- 微信小程序
    |- Web-view接入
```

## 安装与部署

### 环境要求
- Python 3.8+
- OpenCV 依赖
- CUDA支持(可选，用于GPU加速)

### 安装步骤

1. 克隆仓库
```bash
git clone <仓库地址>
cd APP
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 确保模型文件存在
确保 `weights/best.pt` 文件存在，这是疲劳检测所需的关键点检测模型

4. 运行应用
```bash
python run.py
```

默认情况下，应用将在 http://0.0.0.0:5000 运行

### 微信小程序配置

微信小程序通过web-view组件连接到Web应用。请确保在`miniapp/app.js`中配置的`targetUrl`指向您的Web应用服务器地址。

### Server酱微信推送配置

系统集成了Server酱推送服务，当检测到重度疲劳时会自动发送微信提醒。

#### 1. 获取Server酱推送KEY

1. 访问 [Server酱官网](https://sct.ftqq.com/)
2. 使用微信扫码登录
3. 进入"发送消息"页面，获取您的SendKey
4. 复制SendKey备用

#### 2. 绑定微信接收推送

1. 关注"Server酱"微信公众号
2. 在公众号中发送您的SendKey进行绑定
3. 绑定成功后，您将收到确认消息

#### 3. 配置推送KEY

在 `app/routes/realtime.py` 文件中找到以下配置：

```python
# Server酱推送配置
SERVER_CHAN_KEY = "SCT290586TERHahEcTwD9grS4ho6lNnFdO"  # 替换为您的SendKey
```

将 `SERVER_CHAN_KEY` 替换为您从Server酱获取的SendKey。

#### 4. 测试推送功能

1. 启动应用并登录系统
2. 进入"实时检测"页面
3. 在左侧控制面板找到"微信推送测试"区域
4. 点击"测试微信推送"按钮
5. 检查您的微信是否收到测试消息

#### 5. 推送触发条件

- **触发阈值**: 疲劳指数超过0.4时自动推送
- **推送冷却**: 5分钟内最多推送一次，避免频繁打扰
- **推送内容**: 包含检测时间、疲劳级别、疲劳指数等信息

#### 6. 推送消息示例

```
⚠️ 疲劳检测警报

⏰ 时间：2024-01-15 14:30:25
📊 疲劳级别：重度疲劳
🎯 疲劳指数：超过0.4阈值

建议立即休息，注意安全！

---
WorkGuard 工作监护系统
```

## 配置参数

在`run.py`中可以配置以下关键参数:
- EAR_THRESHOLD: 眼睛纵横比阈值，默认0.18
- MAR_THRESHOLD: 嘴巴纵横比阈值，默认0.2  
- FATIGUE_THRESHOLD: 疲劳阈值，默认0.4
- RTMP_URL: 流媒体地址

## 目录结构

- `/app`: Flask应用主目录
  - `/config`: 配置文件
  - `/data`: 数据存储
  - `/routes`: 路由定义
  - `/services`: 业务逻辑服务
  - `/static`: 静态资源
  - `/templates`: 前端模板
  - `/utils`: 工具函数
- `/miniapp`: 微信小程序代码
- `/weights`: 模型权重文件
- `/user_data`: 用户数据
- `/myruns`: 运行结果存储

## 使用说明

1. 注册/登录系统
2. 上传人脸数据用于识别
3. 开始使用考勤功能
4. 进行疲劳检测(实时/图片/视频)
5. 查看个人报告与统计数据

管理员可以:
- 管理所有用户
- 查看考勤报表
- 查看疲劳检测统计
- 处理用户反馈

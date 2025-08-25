// 全局变量
let detectionActive = false;
let detectionId = null;
let frameProcessingInterval = null;
let fatigueUpdateInterval = null;
let videoStream = null;
let videoElement = null;
let processedVideoImg = null;
let canvasElement = null;
let canvasContext = null;
let currentMode = 'demo'; // 当前模式：demo(演示模式) 或 focus(专注模式)
let rtmpFrameInterval = null; // RTMP帧获取定时器
let currentDataSource = '1234'; // 当前数据源：默认使用飞腾派
let isWarmupPhase = false; // 新增：标记是否处于预热阶段

// FPS统计相关变量
let frameCount = 0;
let lastFrameTime = 0;
let fps = 0;
let fpsUpdateInterval = null;

// 页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
    // 初始化本地变量
    let deviceReady = false;
    let cameraReady = false;
    let modelLoaded = false;
    let modelWarmupDone = false;
    let initialFramesProcessed = 0;
    const requiredInitialFrames = 5; // 需要处理的初始帧数
    
    // DOM元素
    const modeSelect = document.getElementById('mode-select');
    const cameraSelect = document.getElementById('camera-select');
    const cameraGroup = document.querySelector('.camera-group');
    const dataSourceGroup = document.querySelector('.data-source-group');
    const dataSourceSelect = document.getElementById('data-source-select');
    const deviceSelect = document.getElementById('device');
    const startButton = document.getElementById('start-button');
    const stopButton = document.getElementById('stop-button');
    videoElement = document.getElementById('video-element');
    processedVideoImg = document.getElementById('processed-video');
    const infoText = document.getElementById('info-text');
    const statusText = document.getElementById('status');
    const loadingSpinner = document.getElementById('loading-spinner');
    const downloadArea = document.getElementById('download-area');
    const downloadDataBtn = document.getElementById('download-data-btn');

    // 手动警报按钮
    const manualAlertBtn = document.getElementById('manual-alert-btn');
    const manualAlertStatus = document.getElementById('manual-alert-status');

    // 微信推送测试按钮
    const testWechatPushBtn = document.getElementById('test-wechat-push-btn');
    const pushTestStatus = document.getElementById('push-test-status');

    // 教程按钮
    const tutorialBtn = document.getElementById('tutorial-btn');
    
    // 进度条相关元素
    const loadingProgressContainer = document.getElementById('loading-progress-container');
    const loadingProgressValue = document.getElementById('loading-progress-value');
    const loadingProgressText = document.querySelector('.loading-progress-text');
    const loadingProgressPercentage = document.getElementById('loading-progress-percentage');
    
    // 创建隐藏的canvas元素，用于捕获视频帧
    canvasElement = document.createElement('canvas');
    canvasContext = canvasElement.getContext('2d');
    
    // 模式选择变化处理
    modeSelect.addEventListener('change', function() {
        currentMode = this.value;
        
        if (currentMode === 'demo') {
            // 演示模式：显示摄像头选择，隐藏数据源选择和传感器数据面板
            cameraGroup.classList.remove('hidden');
            dataSourceGroup.style.display = 'none'; // 隐藏数据源选择
            document.getElementById('sensor-data-panel').style.display = 'none';
            enumerateCameras();
        } else {
            // 专注模式：隐藏摄像头选择，显示数据源选择和传感器数据面板
            cameraGroup.classList.add('hidden');
            dataSourceGroup.style.display = 'block'; // 显示数据源选择
            document.getElementById('sensor-data-panel').style.display = 'block';
            
            // 获取可用数据源
            fetchAvailableDataSources();
            
            // 启动RTMP接收器
            fetch('/realtime/start_rtmp_receiver', {
                method: 'POST'
            })
            .then(response => response.json())
            .then(data => {
                console.log('RTMP接收器启动:', data);
                
                // 显示提示信息
                showStatus('正在连接RTMP流，请稍候...');
                updateUIState('ready', '专注模式已准备就绪，点击"开始检测"按钮开始');
                
                // 设置准备状态
                cameraReady = true;
                updateButtonState();
            })
            .catch(error => {
                console.error('启动RTMP接收器出错:', error);
                showStatus('启动RTMP接收器出错', 'error');
            });
        }
    });
    
    // 数据源选择变化处理
    if (dataSourceSelect) {
        dataSourceSelect.addEventListener('change', function() {
            currentDataSource = this.value;
            console.log('数据源已切换为:', currentDataSource);
            
            // 可以在这里添加一些UI反馈，如果需要
            const selectedOption = this.options[this.selectedIndex];
            showStatus(`已选择 ${selectedOption.text} 作为数据源`);
        });
    }
    
    // 更新UI状态的辅助函数
    function updateUIState(state, message = '') {
        switch(state) {
            case 'loading':
                loadingSpinner.style.display = 'block';
                infoText.style.display = 'block';
                infoText.textContent = message || '加载中...';
                processedVideoImg.style.display = 'none';
                loadingProgressContainer.style.display = 'none';
                break;
            case 'preparing':
                loadingSpinner.style.display = 'none';
                infoText.style.display = 'none';
                processedVideoImg.style.display = 'none';
                loadingProgressContainer.style.display = 'block';
                break;
            case 'ready':
                loadingSpinner.style.display = 'none';
                infoText.style.display = 'block';
                infoText.textContent = message || '准备就绪，点击"开始检测"按钮开始';
                processedVideoImg.style.display = 'none';
                loadingProgressContainer.style.display = 'none';
                break;
            case 'active':
                loadingSpinner.style.display = 'none';
                infoText.style.display = 'none';
                processedVideoImg.style.display = 'block';
                loadingProgressContainer.style.display = 'none';
                break;
            case 'error':
                loadingSpinner.style.display = 'none';
                infoText.style.display = 'block';
                infoText.textContent = message || '发生错误';
                processedVideoImg.style.display = 'none';
                loadingProgressContainer.style.display = 'none';
                break;
        }
    }
    
    // 更新加载进度
    function updateLoadingProgress(percent, message) {
        if (percent < 0) percent = 0;
        if (percent > 100) percent = 100;
        
        loadingProgressValue.style.width = `${percent}%`;
        loadingProgressPercentage.textContent = `${Math.round(percent)}%`;
        
        if (message) {
            loadingProgressText.textContent = message;
        }
    }
    
    // 显示状态信息
    function showStatus(message, type = 'info') {
        statusText.textContent = `状态: ${message}`;
        
        // 移除所有状态类
        statusText.classList.remove('success', 'error');
        
        if (type === 'error') {
            statusText.classList.add('error');
        } else if (type === 'success') {
            statusText.classList.add('success');
        }
        
        console.log(`状态: ${message} (${type})`);
    }
    
    // 更新按钮状态
    function updateButtonState() {
        startButton.disabled = !cameraReady || detectionActive;
        stopButton.disabled = !detectionActive;
        
        if (currentMode === 'demo') {
            cameraSelect.disabled = detectionActive;
        } else {
            cameraSelect.disabled = true;
        }
        
        deviceSelect.disabled = detectionActive;
        modeSelect.disabled = detectionActive;
    }
    
    // 枚举可用的摄像头
    async function enumerateCameras() {
        try {
            updateUIState('loading', '正在检测摄像头...');
            cameraSelect.innerHTML = '<option value="">正在检测摄像头...</option>';
            cameraSelect.disabled = true;
            
            // 检查浏览器是否支持MediaDevices API
            if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
                throw new Error('您的浏览器不支持摄像头访问');
            }
            
            // 请求摄像头访问权限
            await navigator.mediaDevices.getUserMedia({ video: true })
                .then(stream => {
                    // 获取权限成功，释放该流
                    stream.getTracks().forEach(track => track.stop());
                })
                .catch(error => {
                    throw new Error('无法访问摄像头: ' + error.message);
                });
            
            // 枚举设备
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            // 过滤出视频输入设备
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            
            // 清空选择框
            cameraSelect.innerHTML = '';
            
            if (videoDevices.length > 0) {
                // 添加摄像头选项
                videoDevices.forEach((device, index) => {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.textContent = device.label || `摄像头 ${index + 1}`;
                    cameraSelect.appendChild(option);
                });
                
                cameraReady = true;
                updateButtonState();
                
                showStatus(`已检测到 ${videoDevices.length} 个摄像头`);
                updateUIState('ready', '请选择摄像头并点击"开始检测"按钮');
            } else {
                cameraSelect.innerHTML = '<option value="">未检测到摄像头</option>';
                showStatus('未找到可用摄像头', 'error');
                updateUIState('error', '请确认您的摄像头已正确连接并已启用');
            }
        } catch (error) {
            console.error('检查摄像头时出错:', error);
            cameraSelect.innerHTML = '<option value="">检测摄像头失败</option>';
            showStatus(`错误 - ${error.message}`, 'error');
            updateUIState('error', '摄像头检测失败，请确保已授予摄像头访问权限');
        }
    }
    
    // 检查可用的计算设备
    async function checkDevices() {
        try {
            const response = await fetch('/realtime/check-available-devices');
            
            if (!response.ok) {
                throw new Error('获取计算设备列表失败');
            }
            
            const data = await response.json();
            
            if (data.status === 'success') {
                // 清空现有选项
                deviceSelect.innerHTML = '<option value="">自动选择</option>';
                deviceSelect.innerHTML += '<option value="cpu">CPU</option>';
                
                // 如果CUDA可用，添加GPU选项
                if (data.cuda_available && data.cuda_device_count > 0) {
                    for (let i = 0; i < data.cuda_device_count; i++) {
                        const option = document.createElement('option');
                        option.value = i.toString();
                        option.textContent = `GPU:${i} (${data.cuda_devices[i]})`;
                        deviceSelect.appendChild(option);
                    }
                    
                    // 添加所有GPU选项
                    if (data.cuda_device_count > 1) {
                        const allOption = document.createElement('option');
                        const devices = Array.from({length: data.cuda_device_count}, (_, i) => i).join(',');
                        allOption.value = devices;
                        allOption.textContent = '所有GPU';
                        deviceSelect.appendChild(allOption);
                    }
                }
                
                deviceReady = true;
                updateButtonState();
            } else {
                deviceSelect.innerHTML = '<option value="cpu">CPU</option>';
            }
        } catch (error) {
            console.error('检查计算设备时出错:', error);
            deviceSelect.innerHTML = '<option value="cpu">CPU</option>';
            showStatus(`警告 - ${error.message}，将使用CPU模式`, 'error');
        }
        
        // 枚举摄像头
        enumerateCameras();
    }
    
    // 获取可用数据源
    function fetchAvailableDataSources() {
        fetch('/realtime/get_available_data_sources')
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    // 清除现有选项
                    dataSourceSelect.innerHTML = '';
                    
                    // 添加数据源选项
                    data.data_sources.forEach(source => {
                        const option = document.createElement('option');
                        option.value = source.port;
                        option.textContent = `${source.name} (端口${source.port})`;
                        
                        // 添加额外状态信息
                        if (source.running) {
                            const lastUpdateTime = new Date(source.last_update * 1000);
                            const timeStr = source.last_update > 0 
                                ? `，最后更新: ${lastUpdateTime.toLocaleTimeString()}`
                                : '';
                            option.textContent += ` - 运行中${timeStr}`;
                        } else {
                            option.textContent += ' - 未运行';
                        }
                        
                        dataSourceSelect.appendChild(option);
                    });
                    
                    // 设置当前选择的数据源
                    if (dataSourceSelect.options.length > 0) {
                        // 如果currentDataSource存在于选项中，则选择它
                        for (let i = 0; i < dataSourceSelect.options.length; i++) {
                            if (dataSourceSelect.options[i].value === currentDataSource) {
                                dataSourceSelect.selectedIndex = i;
                                break;
                            }
                        }
                        
                        // 触发change事件，确保选择回调被调用
                        dataSourceSelect.dispatchEvent(new Event('change'));
                    }
                }
            })
            .catch(error => {
                console.error('获取数据源出错:', error);
                showStatus('获取数据源列表失败', 'error');
            });
    }
    
    // 开始检测
    async function startDetection() {
        if (detectionActive || !cameraReady) {
            return;
        }
        
        if (currentMode === 'demo') {
            // 演示模式：检查摄像头选择
            const selectedCameraId = cameraSelect.value;
            if (!selectedCameraId) {
                showStatus('错误 - 请选择一个摄像头', 'error');
                return;
            }
        }
        
        // 准备表单数据
        const formData = new FormData();
        formData.append('device', deviceSelect.value);
        formData.append('mode', currentMode);
        
        // 在专注模式下，添加数据源参数
        if (currentMode === 'focus') {
            formData.append('data_source', currentDataSource);
        }
        
        try {
            // 显示准备状态和进度条
            updateUIState('preparing');
            updateLoadingProgress(0, '正在初始化检测系统...');
            showStatus('正在初始化');
            
            // 禁用控件
            startButton.disabled = true;
            stopButton.disabled = true;
            cameraSelect.disabled = true;
            deviceSelect.disabled = true;
            modeSelect.disabled = true;
            
            // 隐藏下载区域
            downloadArea.style.display = 'none';
            
            // 第一阶段：准备视频源 (20%)
            updateLoadingProgress(5, '正在准备视频源...');
            
            if (currentMode === 'demo') {
                // 演示模式：启动摄像头
                try {
                    const constraints = {
                        video: {
                            deviceId: { exact: cameraSelect.value },
                            width: { ideal: 640 },
                            height: { ideal: 480 },
                            frameRate: { ideal: 30 }
                        }
                    };
                    
                    videoStream = await navigator.mediaDevices.getUserMedia(constraints);
                    videoElement.srcObject = videoStream;
                    
                    // 等待视频元素加载完成
                    await new Promise(resolve => {
                        videoElement.onloadedmetadata = () => {
                            resolve();
                        };
                    });
                    
                    // 设置canvas尺寸与视频一致
                    canvasElement.width = videoElement.videoWidth;
                    canvasElement.height = videoElement.videoHeight;
                    
                    updateLoadingProgress(20, '摄像头已启动');
                    
                } catch (error) {
                    throw new Error('无法访问摄像头: ' + error.message);
                }
            } else {
                // 专注模式：检查RTMP流
                try {
                    // 设置默认的canvas尺寸
                    canvasElement.width = 640;
                    canvasElement.height = 480;
                    
                    // 获取一帧RTMP进行测试
                    const response = await fetch('/realtime/rtmp_frame');
                    const data = await response.json();
                    
                    if (data.status === 'waiting') {
                        updateLoadingProgress(10, '等待RTMP流连接...');
                        // 再等待一会儿
                        await new Promise(resolve => setTimeout(resolve, 2000));
                        
                        // 再次尝试获取帧
                        const retryResponse = await fetch('/realtime/rtmp_frame');
                        const retryData = await retryResponse.json();
                        
                        if (retryData.status === 'waiting') {
                            // 仍在等待，但继续进行
                            console.warn('RTMP流尚未就绪，但继续初始化过程');
                        }
                    }
                    
                    updateLoadingProgress(20, 'RTMP流已连接');
                    
                } catch (error) {
                    console.warn('检查RTMP流时出错，但继续初始化过程: ' + error.message);
                    updateLoadingProgress(20, '等待RTMP流...');
                }
            }
            
            // 第二阶段：加载模型 (20% -> 50%)
            updateLoadingProgress(25, '正在加载模型...');
            
            // 发送请求启动实时检测
            const response = await fetch('/realtime/start_realtime_detection', {
                method: 'POST',
                body: formData,
                credentials: 'same-origin'
            });
            
            const data = await response.json();
            
            if (data.error) {
                console.error('检测错误:', data.error);
                showStatus('检测出错: ' + data.error, 'error');
                stopDetection();
                return;
            }
            
            console.log('检测启动成功:', data);
            updateLoadingProgress(50, '模型加载完成');
            
            // 更新状态
            detectionActive = true;
            detectionId = data.detection_id;
            modelLoaded = true;
            
            // 初始化last_frame_time用于FPS计算
            // 发送请求初始化last_frame_time
            fetch('/realtime/init_fps_timer', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    detection_id: detectionId
                })
            }).catch(error => console.error('初始化FPS计时器失败:', error));
            
            // 第三阶段：模型预热 (50% -> 90%)
            updateLoadingProgress(55, '系统预热中...');
            
            // 重置疲劳计数器，确保预热阶段不影响疲劳检测
            fetch('/realtime/api/reset_fatigue', {
                method: 'POST'
            }).catch(error => {
                console.error('重置疲劳计数器失败:', error);
            });

            // 标记为预热阶段
            isWarmupPhase = true;
            
            // 创建一个Promise来等待初始帧处理完成
            await new Promise((resolve) => {
                // 预处理几帧以确保系统稳定
                const warmupFrames = async () => {
                    if (initialFramesProcessed >= requiredInitialFrames) {
                        // 预热完成
                        modelWarmupDone = true;
                        isWarmupPhase = false; // 预热结束
                        resolve();
                        return;
                    }
                    
                    try {
                        // 根据模式处理帧
                        if (currentMode === 'demo') {
                            // 在canvas上绘制当前视频帧
                            canvasContext.drawImage(videoElement, 0, 0, canvasElement.width, canvasElement.height);
                            
                            // 获取canvas图像数据
                            const imageDataUrl = canvasElement.toDataURL('image/jpeg', 0.8);
                            
                            // 准备表单数据
                            const formData = new FormData();
                            formData.append('detection_id', detectionId);
                            formData.append('frame', imageDataUrl);
                            formData.append('is_warmup', 'true'); // 添加标记，表示这是预热帧
                            
                            // 发送帧到服务器处理
                            const response = await fetch('/realtime/process_frame', {
                                method: 'POST',
                                body: formData,
                                credentials: 'same-origin'
                            });
                            
                            if (response.ok) {
                                const data = await response.json();
                                if (data.processed_frame) {
                                    // 预加载图像但不显示
                                    const tempImg = new Image();
                                    tempImg.src = 'data:image/jpeg;base64,' + data.processed_frame;
                                    
                                    // 如果是最后一帧，保存它用于显示
                                    if (initialFramesProcessed === requiredInitialFrames - 1) {
                                        processedVideoImg.src = tempImg.src;
                                    }
                                }
                            }
                        } else {
                            // 专注模式：处理RTMP帧
                            const formData = new FormData();
                            formData.append('detection_id', detectionId);
                            formData.append('is_warmup', 'true'); // 添加标记，表示这是预热帧
                            
                            // 发送请求处理RTMP帧
                            const response = await fetch('/realtime/process_rtmp_frame', {
                                method: 'POST',
                                body: formData,
                                credentials: 'same-origin'
                            });
                            
                            if (response.ok) {
                                const data = await response.json();
                                if (data.processed_frame) {
                                    // 预加载图像但不显示
                                    const tempImg = new Image();
                                    tempImg.src = 'data:image/jpeg;base64,' + data.processed_frame;
                                    
                                    // 如果是最后一帧，保存它用于显示
                                    if (initialFramesProcessed === requiredInitialFrames - 1) {
                                        processedVideoImg.src = tempImg.src;
                                    }
                                }
                            }
                        }
                        
                        // 更新进度和计数
                        initialFramesProcessed++;
                        const progress = 55 + Math.round((initialFramesProcessed / requiredInitialFrames) * 35);
                        updateLoadingProgress(progress, `系统预热中...(${initialFramesProcessed}/${requiredInitialFrames})`);
                        
                        // 继续处理下一帧
                        setTimeout(warmupFrames, 100);
                        
                    } catch (error) {
                        console.error('预热过程中出错:', error);
                        isWarmupPhase = false; // 确保在出错时也重置预热标志
                        resolve(); // 即使出错也继续
                    }
                };
                
                // 开始预热过程
                warmupFrames();
            });
            
            // 第四阶段：完成准备 (90% -> 100%)
            updateLoadingProgress(95, '准备完成，即将显示视频...');
            
            // 短暂延迟，让用户看到完成的进度条
            await new Promise(resolve => setTimeout(resolve, 500));
            updateLoadingProgress(100, '检测系统已就绪!');
            await new Promise(resolve => setTimeout(resolve, 500));
            
            // 重置初始帧计数器，为下次使用做准备
            initialFramesProcessed = 0;
            
            // 更新UI状态
            showStatus('检测中');
            updateUIState('active');
            stopButton.disabled = false;
            
            // 开始帧处理
            startFrameProcessing();
            
            // 启动疲劳检测更新
            if (typeof updateFatigueData === 'function') {
                fatigueUpdateInterval = setInterval(updateFatigueData, 1000);
            }
            
        } catch (error) {
            console.error('启动检测时出错:', error);
            showStatus(`错误 - ${error.message}`, 'error');
            updateUIState('error', `启动失败: ${error.message}`);
            
            // 释放视频流（如果已获取）
            if (videoStream) {
                videoStream.getTracks().forEach(track => track.stop());
                videoStream = null;
            }
            
            // 重置控件状态
            cameraReady = true;
            startButton.disabled = false;
            stopButton.disabled = true;
            cameraSelect.disabled = false;
            deviceSelect.disabled = false;
            modeSelect.disabled = false;
        }
    }
    
    // 停止检测
    async function stopDetection() {
        if (!detectionActive || !detectionId) {
            console.log('没有活动的检测，无需停止');
            return;
        }
        
        try {
            // 先标记为非活动状态，防止重复调用
            const currentDetectionId = detectionId;
            detectionActive = false;
            detectionId = null;
            
            // 停止帧处理
            if (frameProcessingInterval) {
                clearInterval(frameProcessingInterval);
                frameProcessingInterval = null;
            }
            
            // 如果是演示模式，停止摄像头流
            if (currentMode === 'demo' && videoStream) {
                videoStream.getTracks().forEach(track => track.stop());
                videoStream = null;
                
                // 清除视频元素源
                if (videoElement.srcObject) {
                    videoElement.srcObject = null;
                }
            }
            
            // 停止疲劳数据更新
            if (fatigueUpdateInterval) {
                clearInterval(fatigueUpdateInterval);
                fatigueUpdateInterval = null;
            }
            
            // 更新UI
            updateUIState('ready', '点击"开始检测"按钮开始实时关键点检测');
            updateButtonState();
            
            try {
                // 发送停止请求
                const response = await fetch('/realtime/stop_realtime_detection', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ detection_id: currentDetectionId }),
                    credentials: 'same-origin'
                });
                
                if (response.ok) {
                    const data = await response.json();
                    
                    if (data.error) {
                        showStatus(data.error, 'error');
                    } else if (data.data_url) {
                        showStatus('检测已停止，数据已保存', 'success');
                        downloadArea.style.display = 'block';
                        downloadDataBtn.href = data.data_url;
                        
                        // 专注模式下，显示环境数据下载按钮
                        if (currentMode === 'focus') {
                            // 检查是否存在环境数据下载按钮，如果不存在则创建
                            let downloadEnvBtn = document.getElementById('download-env-btn');
                            if (!downloadEnvBtn) {
                                downloadEnvBtn = document.createElement('a');
                                downloadEnvBtn.id = 'download-env-btn';
                                downloadEnvBtn.className = 'download-button';
                                downloadEnvBtn.innerText = '下载环境数据';
                                downloadArea.appendChild(downloadEnvBtn);
                            }
                            
                            // 设置环境数据下载链接
                            const envUrl = data.data_url.replace('/data/', '/environment/');
                            downloadEnvBtn.href = envUrl;
                            downloadEnvBtn.style.display = 'block';
                            downloadEnvBtn.style.marginTop = '10px';
                        }
                    } else {
                        showStatus('检测已停止', 'success');
                    }
                } else {
                    console.error('停止检测请求失败:', response.status);
                    showStatus('停止检测请求失败', 'error');
                }
            } catch (error) {
                console.error('发送停止请求时出错:', error);
                showStatus('停止请求出错: ' + error.message, 'error');
            }
            
            // 重新启用模式选择
            modeSelect.disabled = false;
            
        } catch (error) {
            console.error('停止检测时出错:', error);
            showStatus('停止检测时出错: ' + error.message, 'error');
            
            // 确保清理资源
            if (currentMode === 'demo' && videoStream) {
                videoStream.getTracks().forEach(track => track.stop());
                videoStream = null;
            }
            
            // 重置状态
            detectionActive = false;
            detectionId = null;
            updateUIState('error', '停止检测时出错，请刷新页面重试');
            updateButtonState();
            modeSelect.disabled = false;
        }
    }
    
    // 处理视频帧
    async function processVideoFrame() {
        if (!detectionActive || !detectionId) {
            return;
        }
        
        try {
            // FPS计算 - 更新帧计数
            frameCount++;
            const now = performance.now();
            
            if (currentMode === 'demo') {
                // 演示模式：使用本地摄像头
                if (!videoStream || !videoElement.srcObject) {
                    return;
                }
                
                // 在canvas上绘制当前视频帧
                canvasContext.drawImage(videoElement, 0, 0, canvasElement.width, canvasElement.height);
                
                // 获取canvas图像数据
                const imageDataUrl = canvasElement.toDataURL('image/jpeg', 0.8);
                
                // 准备表单数据
                const formData = new FormData();
                formData.append('detection_id', detectionId);
                formData.append('frame', imageDataUrl);
                if (isWarmupPhase) {
                    formData.append('is_warmup', 'true'); // 添加标记，如果仍在预热阶段
                }
                
                // 发送帧到服务器处理
                const response = await fetch('/realtime/process_frame', {
                    method: 'POST',
                    body: formData,
                    credentials: 'same-origin'
                });
                
                // 检查响应状态
                if (!response.ok) {
                    const errorData = await response.json();
                    console.error('处理帧响应错误:', errorData);
                    
                    if (errorData.error === '检测已停止') {
                        // 如果检测已停止，我们也停止帧处理
                        stopFrameProcessing();
                    }
                    
                    return;
                }
                
                // 解析响应数据
                const data = await response.json();
                
                if (data.error) {
                    console.error('处理帧错误:', data.error);
                    return;
                }
                
                // 显示处理后的帧
                if (data.processed_frame) {
                    processedVideoImg.src = 'data:image/jpeg;base64,' + data.processed_frame;
                }
                
                // 更新实时信息面板
                updateInfoPanel(data);
                
            } else {
                // 专注模式：处理RTMP流
                const formData = new FormData();
                formData.append('detection_id', detectionId);
                if (isWarmupPhase) {
                    formData.append('is_warmup', 'true'); // 添加标记，如果仍在预热阶段
                }
                
                // 发送请求处理RTMP帧
                const response = await fetch('/realtime/process_rtmp_frame', {
                    method: 'POST',
                    body: formData,
                    credentials: 'same-origin'
                });
                
                // 检查响应状态
                if (!response.ok) {
                    const errorData = await response.json();
                    console.error('处理RTMP帧响应错误:', errorData);
                    
                    if (errorData.error === '检测已停止') {
                        // 如果检测已停止，我们也停止帧处理
                        stopFrameProcessing();
                    }
                    
                    return;
                }
                
                // 解析响应数据
                const data = await response.json();
                
                if (data.error) {
                    console.error('处理RTMP帧错误:', data.error);
                    return;
                }
                
                // 显示处理后的帧
                if (data.processed_frame) {
                    processedVideoImg.src = 'data:image/jpeg;base64,' + data.processed_frame;
                }
                
                // 更新实时信息面板
                updateInfoPanel(data);
            }
            
        } catch (error) {
            console.error('处理视频帧时出错:', error);
        }
    }
    
    // 更新信息面板
    function updateInfoPanel(data) {
        // 显示侧边指标面板
        const fatiguePanel = document.querySelector('.left-metrics');
        if (fatiguePanel) {
            fatiguePanel.style.display = 'flex';
        }
        
        // 更新帧数
        const currentFrameElement = document.getElementById('current-frame');
        if (currentFrameElement) {
            currentFrameElement.textContent = data.frame_index || '-';
        }

        // 修改为更新EAR和MAR值及其状态
        const earElement = document.getElementById('ear-display');
        const marElement = document.getElementById('mar-display');
        const eyeStatus = document.getElementById('eye-status');
        const mouthStatus = document.getElementById('mouth-status');
        
        // 眼睛指数和状态
        if (earElement && data.ear !== undefined) {
            earElement.textContent = data.ear.toFixed(2);
            
            // 根据后端判断的 eye_closed 状态来更新显示
            const isEyeClosed = data.eye_closed;
            
            if (isEyeClosed) {
                earElement.style.color = '#dc3545'; // 红色，表示眼睛闭合
                
                if (eyeStatus) {
                    eyeStatus.textContent = '闭合';
                    eyeStatus.className = 'status-badge closed';
                }
            } else {
                earElement.style.color = '#28a745'; // 绿色，表示眼睛正常
                
                if (eyeStatus) {
                    eyeStatus.textContent = '睁开';
                    eyeStatus.className = 'status-badge open';
                }
            }
        }
        
        // 嘴巴指数和状态
        if (marElement && data.mar !== undefined) {
            marElement.textContent = data.mar.toFixed(2);
            
            // 根据后端返回的 mouth_open 状态更新显示
            const isMouthOpen = data.mouth_open;
            
            if (isMouthOpen) {
                marElement.style.color = '#dc3545'; // 红色，表示嘴巴张开
                
                if (mouthStatus) {
                    mouthStatus.textContent = '打哈欠';
                    mouthStatus.className = 'status-badge yawning';
                }
            } else {
                marElement.style.color = '#28a745'; // 绿色，表示嘴巴正常
                
                if (mouthStatus) {
                    mouthStatus.textContent = '正常';
                    mouthStatus.className = 'status-badge normal';
                }
            }
        }
        
        // 更新状态和疲劳指数
        const statusElement = document.getElementById('fatigue-status-display');
        const fatigueValueElement = document.getElementById('fatigue-value-display');
        const alertStatus = document.getElementById('alert-status');
        
        // 静态变量存储警报状态，防止UI闪烁
        if (typeof updateInfoPanel.alertShowing === 'undefined') {
            updateInfoPanel.alertShowing = false;
        }
        
        if (statusElement && data.is_fatigue !== undefined) {
            statusElement.textContent = data.is_fatigue ? '疲劳状态' : '清醒状态';
            statusElement.className = `info-value ${data.is_fatigue ? 'closed' : 'open'}`;
            
            // 当检测到疲劳并发送警报时，设置标志位并显示警报
            if (data.is_fatigue) {
                if (data.fatigue_alert_sent || updateInfoPanel.alertShowing) {
                    updateInfoPanel.alertShowing = true;
                    statusElement.textContent = '疲劳状态 (已发送警报)';
                    statusElement.classList.add('alert-sent');
                    
                    // 显示警报发送状态
                    if (alertStatus) {
                        alertStatus.style.display = 'block';
                        alertStatus.textContent = '已向设备发送疲劳提醒';
                    }
                }
            } else {
                // 当用户恢复清醒状态时，重置警报标志和UI
                updateInfoPanel.alertShowing = false;
                statusElement.classList.remove('alert-sent');
                
                // 隐藏警报状态
                if (alertStatus) {
                    alertStatus.style.display = 'none';
                }
            }
        }
        
        if (fatigueValueElement && data.fatigue_value !== undefined) {
            const percent = (data.fatigue_value * 100).toFixed(1);
            fatigueValueElement.textContent = `${percent}%`;
            
            // 根据疲劳指数设置颜色
            if (data.fatigue_value < 0.2) {
                fatigueValueElement.style.color = '#28a745'; // 绿色
            } else if (data.fatigue_value < 0.4) {
                fatigueValueElement.style.color = '#ffc107'; // 黄色
            } else {
                fatigueValueElement.style.color = '#dc3545'; // 红色
            }
            
            // 显示并更新疲劳提示话语栏
            const tipsPanel = document.getElementById('fatigue-tips-panel');
            const tipsContent = document.getElementById('fatigue-tips-content');
            
            if (tipsPanel && tipsContent) {
                tipsPanel.style.display = 'block';
                
                // 根据疲劳值显示不同提示语
                if (data.fatigue_value < 0.2) {
                    tipsContent.className = 'tips-content tips-normal';
                    tipsContent.textContent = '状态良好，请保持专注！';
                } else if (data.fatigue_value < 0.4) {
                    tipsContent.className = 'tips-content tips-warning';
                    tipsContent.textContent = '您可能有些疲劳，建议小憩片刻。';
                } else {
                    tipsContent.className = 'tips-content tips-danger';
                    // 使用保持的警报状态来显示提示
                    if (updateInfoPanel.alertShowing) {
                        tipsContent.textContent = '警告：检测到疲劳状态，已向设备发送提醒！';
                    } else {
                        tipsContent.textContent = '警告：您已处于疲劳状态，请立即休息！';
                    }
                }
            }
        }
        
        // 专注模式下，显示传感器数据（如果存在）
        if (currentMode === 'focus') {
            // 显示传感器数据面板
            document.getElementById('sensor-data-left').style.display = 'block';
            document.getElementById('sensor-data-right').style.display = 'block';
            document.getElementById('sensor-data-env').style.display = 'block';
            document.getElementById('manual-alert-section').style.display = 'block';
            
            // 添加数据源信息显示
            const dataSourceInfo = document.querySelector('.data-source-info');
            if (dataSourceInfo) {
                let sourceName;
                switch(currentDataSource) {
                    case '1234':
                        sourceName = '飞腾派';
                        break;
                    case '1235':
                        sourceName = '龙芯派';
                        break;
                    case '1236':
                        sourceName = '设备3';
                        break;
                    case '1237':
                        sourceName = '设备4';
                        break;
                    case '1238':
                        sourceName = '设备5';
                        break;
                    case '1239':
                        sourceName = '设备6';
                        break;
                    default:
                        sourceName = '未知设备';
                }
                dataSourceInfo.textContent = `当前数据源: ${sourceName} (端口${currentDataSource})`;
            }
            
            // 心率和呼吸率显示
            const breathsElement = document.getElementById('breaths-value');
            const heartElement = document.getElementById('heart-value');
            
            if (breathsElement && data.breaths !== undefined) {
                breathsElement.textContent = data.breaths + ' 次/分钟';
            }
            
            if (heartElement && data.heart !== undefined) {
                heartElement.textContent = data.heart + ' 次/分钟';
            }
            
            // 姿势状态显示
            const shouldersElement = document.getElementById('shoulders-status');
            const headElement = document.getElementById('head-status');
            
            if (shouldersElement && data.shoulders !== undefined) {
                const isGood = data.shoulders === true;
                shouldersElement.textContent = isGood ? '正常' : '高低肩';
                shouldersElement.className = `info-value ${isGood ? 'open' : 'closed'}`;
            }
            
            if (headElement && data.head !== undefined) {
                const isGood = data.head === true;
                headElement.textContent = isGood ? '正常' : '过低';
                headElement.className = `info-value ${isGood ? 'open' : 'closed'}`;
            }
            
            // 环境数据显示
            const temperatureElement = document.getElementById('temperature-value');
            const humidityElement = document.getElementById('humidity-value');
            const ppm0Element = document.getElementById('ppm0-value');
            const ppm1Element = document.getElementById('ppm1-value');
            
            if (temperatureElement && data.temperature !== undefined) {
                temperatureElement.textContent = data.temperature.toFixed(1) + ' °C';
            }
            
            if (humidityElement && data.humidity !== undefined) {
                humidityElement.textContent = data.humidity.toFixed(1) + ' %';
            }
            
            if (ppm0Element && data.ppm0 !== undefined) {
                ppm0Element.textContent = data.ppm0.toFixed(2) + ' ppm';
            }
            
            if (ppm1Element && data.ppm1 !== undefined) {
                ppm1Element.textContent = data.ppm1.toFixed(2) + ' ppm';
            }
        } else {
            // 演示模式，隐藏传感器相关面板
            document.getElementById('sensor-data-left').style.display = 'none';
            document.getElementById('sensor-data-right').style.display = 'none';
            document.getElementById('sensor-data-env').style.display = 'none';
            document.getElementById('manual-alert-section').style.display = 'none';
        }
        
        // 兼容旧布局（可以在完全迁移后移除）
        document.getElementById('realtime-info-panel').style.display = 'block';
    }
    
    // 开始帧处理
    function startFrameProcessing() {
        if (frameProcessingInterval) {
            clearInterval(frameProcessingInterval);
        }
        
        // 立即执行一次处理
        processVideoFrame();
        
        // 设置定期处理
        frameProcessingInterval = setInterval(processVideoFrame, 100); // 每100毫秒处理一次
        
        // 启动FPS计算
        startFPSUpdate();
    }
    
    // 停止帧处理
    function stopFrameProcessing() {
        if (frameProcessingInterval) {
            clearInterval(frameProcessingInterval);
            frameProcessingInterval = null;
        }
        
        // 停止FPS计算
        stopFPSUpdate();
    }
    
    // 绑定事件
    startButton.addEventListener('click', startDetection);
    stopButton.addEventListener('click', stopDetection);

    // 微信推送测试按钮事件
    if (testWechatPushBtn) {
        testWechatPushBtn.addEventListener('click', testWechatPush);
    }

    // 教程按钮事件
    if (tutorialBtn) {
        tutorialBtn.addEventListener('click', function() {
            // 在新窗口中打开教程页面
            window.open('/realtime/wechat_push_tutorial', '_blank');
        });
    }
    
    // 如果手动警报按钮存在，添加点击事件
    if (manualAlertBtn) {
        manualAlertBtn.addEventListener('click', function() {
            sendManualStatus(true); // 发送疲劳状态
        });
    }
    
    // 如果手动清醒按钮存在，添加点击事件
    const manualClearBtn = document.getElementById('manual-clear-btn');
    if (manualClearBtn) {
        manualClearBtn.addEventListener('click', function() {
            sendManualStatus(false); // 发送清醒状态
        });
    }
    
    // 发送手动状态的函数
    function sendManualStatus(isFatigue) {
        // 获取按钮和状态显示元素
        const alertBtn = document.getElementById('manual-alert-btn');
        const clearBtn = document.getElementById('manual-clear-btn');
        const statusEl = document.getElementById('manual-alert-status');
        
        // 禁用两个按钮，防止重复点击
        alertBtn.disabled = true;
        clearBtn.disabled = true;
        
        // 设置发送中的按钮文本
        const originalText = isFatigue ? alertBtn.textContent : clearBtn.textContent;
        if (isFatigue) {
            alertBtn.textContent = '发送中...';
        } else {
            clearBtn.textContent = '发送中...';
        }
        
        // 显示状态
        if (statusEl) {
            statusEl.style.display = 'block';
            statusEl.textContent = '正在发送状态信号...';
            statusEl.style.color = '#ffc107'; // 警告色
        }
        
        // 发送请求
        fetch('/realtime/api/send_manual_alert', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                is_fatigue: isFatigue
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                // 成功
                if (statusEl) {
                    statusEl.textContent = data.message || '状态发送成功';
                    statusEl.style.color = '#28a745'; // 成功色
                    
                    // 3秒后隐藏状态
                    setTimeout(() => {
                        statusEl.style.display = 'none';
                    }, 3000);
                }
            } else {
                // 失败
                if (statusEl) {
                    statusEl.textContent = `发送失败: ${data.message || '未知错误'}`;
                    statusEl.style.color = '#dc3545'; // 错误色
                }
            }
        })
        .catch(error => {
            console.error('发送状态请求失败:', error);
            if (statusEl) {
                statusEl.textContent = '发送失败: 网络错误';
                statusEl.style.color = '#dc3545'; // 错误色
            }
        })
        .finally(() => {
            // 恢复按钮状态
            alertBtn.disabled = false;
            clearBtn.disabled = false;
            
            // 恢复原文本
            if (isFatigue) {
                alertBtn.textContent = '手动发送疲劳警报';
            } else {
                clearBtn.textContent = '手动发送清醒信号';
            }
        });
    }

    // 测试微信推送的函数
    function testWechatPush() {
        // 禁用按钮，防止重复点击
        testWechatPushBtn.disabled = true;
        testWechatPushBtn.textContent = '发送中...';

        // 显示发送中状态
        pushTestStatus.textContent = '正在发送测试推送...';
        pushTestStatus.style.display = 'block';
        pushTestStatus.className = 'test-status';

        // 发送测试推送请求
        fetch('/realtime/api/test_wechat_push', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                pushTestStatus.textContent = data.message;
                pushTestStatus.className = 'test-status success';
            } else {
                pushTestStatus.textContent = data.message || '测试推送发送失败';
                pushTestStatus.className = 'test-status error';
            }
        })
        .catch(error => {
            console.error('测试微信推送出错:', error);
            pushTestStatus.textContent = '测试推送发送失败，请重试';
            pushTestStatus.className = 'test-status error';
        })
        .finally(() => {
            // 重新启用按钮
            testWechatPushBtn.disabled = false;
            testWechatPushBtn.textContent = '测试微信推送';

            // 5秒后隐藏状态信息
            setTimeout(() => {
                pushTestStatus.style.display = 'none';
            }, 5000);
        });
    }

    // 初始化页面 - 先检查计算设备，然后根据当前模式进行处理
    checkDevices();

    // 触发默认模式的初始化
    modeSelect.dispatchEvent(new Event('change'));
});

// 定期更新疲劳数据
function updateFatigueData() {
    if (!detectionActive) return;
    
    fetch('/realtime/api/fatigue')
        .then(response => {
            if (!response.ok) {
                throw new Error('获取疲劳数据失败: ' + response.status);
            }
            return response.json();
        })
        .then(data => {
            // 更新疲劳值
            const fatigueValue = document.getElementById('fatigue-value');
            const fatigueStatus = document.getElementById('fatigue-status');
            const fatigueBar = document.getElementById('fatigue-bar');
            
            // 显示疲劳值百分比
            const percent = (data.fatigue_value * 100).toFixed(1);
            if (fatigueValue) fatigueValue.textContent = `${percent}%`;
            
            // 设置状态文本和颜色
            if (fatigueStatus) {
                fatigueStatus.textContent = data.is_fatigue ? '疲劳状态' : '清醒状态';
                fatigueStatus.className = `value ${data.is_fatigue ? 'closed' : 'open'}`;
            }
            
            // 设置进度条
            if (fatigueBar) {
                fatigueBar.style.width = `${percent}%`;
                
                // 设置进度条颜色
                if (data.fatigue_value < 0.2) {
                    fatigueBar.style.backgroundColor = '#28a745'; // 绿色
                } else if (data.fatigue_value < 0.4) {
                    fatigueBar.style.backgroundColor = '#ffc107'; // 黄色
                } else {
                    fatigueBar.style.backgroundColor = '#dc3545'; // 红色
                }
            }
        })
        .catch(error => console.error('获取疲劳数据失败:', error));
}

// 开始FPS更新
function startFPSUpdate() {
    // 重置FPS计数变量
    frameCount = 0;
    lastFrameTime = performance.now();
}

// 停止FPS更新
function stopFPSUpdate() {
    if (fpsUpdateInterval) {
        clearInterval(fpsUpdateInterval);
        fpsUpdateInterval = null;
    }
}



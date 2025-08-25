// scripts.js
// 全局变量
let detectionInProgress = false;
let downloadLinks = [];

// DOM元素
const uploadForm = document.getElementById('upload-form') || { addEventListener: () => {} };
const fileInput = document.getElementById('file-input');
const uploadBtn = document.getElementById('upload-button');
const statusDiv = document.getElementById('status');
const resultDiv = document.getElementById('result-container');
const loadingDiv = document.getElementById('loading');
const deviceSelect = document.getElementById('device') || { value: '', innerHTML: '' };

// 初始化console.log，防止在不支持console的环境中出错
if (typeof console === 'undefined') {
    window.console = {
        log: function(){},
        error: function(){},
        warn: function(){}
    };
}

// DOM元素缓存
const DOM = {
    getById: (id) => document.getElementById(id) || {},
    create: (tag) => document.createElement(tag)
};

// 统一的状态更新函数
function updateStatus(message, isError = false) {
    const status = DOM.getById('status');
    if (!status) return;
    
    status.textContent = message;
    status.className = isError ? 'error-status' : '';
}

// 检查用户登录状态
function checkLoginStatus() {
    return fetch('/user/status')
        .then(response => response.json())
        .then(data => {
            if (!data.loggedIn) {
                window.location.href = '/user/login';
                return false;
            }
            return true;
        })
        .catch(error => {
            console.error('检查登录状态出错:', error);
            return false;
        });
}

// 切换输入类型的显示
function toggleInputType() {
    const inputType = document.getElementById('input-type');
    if (!inputType) return;
    
    const value = inputType.value;
    const imageInput = document.getElementById('image-input');
    const videoInput = document.getElementById('video-input');
    
    if (imageInput) {
        imageInput.style.display = value === 'image' ? 'block' : 'none';
    }
    
    if (videoInput) {
        videoInput.style.display = value === 'video' ? 'block' : 'none';
    }
}

// 创建元素辅助函数
function createElement(tag, className, textContent = '') {
    const element = DOM.create(tag);
    if (className) element.className = className;
    if (textContent) element.textContent = textContent;
    return element;
}

// 创建并添加复制按钮
function createCopyButton(input, buttonText, color = null) {
    const copyButton = createElement('button', 'copy-button', buttonText);
    if (color) copyButton.style.backgroundColor = color;
    
    copyButton.onclick = function() {
        input.select();
        document.execCommand('copy');
        copyButton.textContent = '已复制!';
        setTimeout(() => {
            copyButton.textContent = buttonText;
        }, 2000);
    };
    
    return copyButton;
}

// 创建链接输入框和复制按钮
function createLinkWithCopy(url, buttonText, color = null) {
    const linkBox = createElement('div', 'link-box');
    
    // 创建输入框
    const linkInput = createElement('input', 'link-input');
    linkInput.type = 'text';
    linkInput.value = url;
    linkInput.readOnly = true;
    linkBox.appendChild(linkInput);
    
    // 添加复制按钮
    const copyButton = createCopyButton(linkInput, buttonText, color);
    linkBox.appendChild(copyButton);
    
    return linkBox;
}

// 创建结果盒子
function createResultBox(videoUrl) {
    // 提取URL信息
    const urlParts = videoUrl.split('/');
    const name = urlParts[2]; // 获取路径中的name部分
    const filename = urlParts[urlParts.length-1].split('?')[0];
    const projectParam = videoUrl.split('?')[1]; // 获取查询参数
    
    // 创建结果盒子
    const resultBox = createElement('div', 'result-box');
    
    // 添加标题
    resultBox.appendChild(createElement('h3', 'result-title', '视频检测已完成'));
    
    // 添加成功图标
    const icon = createElement('div', 'success-icon');
    icon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48"><path fill="none" d="M0 0h24v24H0z"/><path d="M12 22C6.477 22 2 17.523 2 12S6.477 2 12 2s10 4.477 10 10-4.477 10-10 10zm0-2a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm-.997-4L6.76 11.757l1.414-1.414 2.829 2.829 5.656-5.657 1.415 1.414L11.003 16z" fill="#4CAF50"/></svg>';
    resultBox.appendChild(icon);
    
    // 添加信息文本
    resultBox.appendChild(createElement('p', 'result-info', '视频检测结果已保存在服务器上，请点击下方按钮下载'));
    
    // 添加文件名
    resultBox.appendChild(createElement('p', 'file-info', `文件名: ${filename}`));
    
    // 创建链接容器
    const linkContainer = createElement('div', 'link-container');
    
    // 添加视频直接下载链接
    const fullVideoUrl = window.location.origin + videoUrl;
    linkContainer.appendChild(createLinkWithCopy(fullVideoUrl, '复制链接'));
    
    resultBox.appendChild(linkContainer);
    
    // 添加下载按钮
    const downloadButton = createElement('a', 'download-button primary-download', '下载检测结果视频');
    downloadButton.href = videoUrl;
    downloadButton.target = '_blank';
    downloadButton.download = filename;
    resultBox.appendChild(downloadButton);
    
    return resultBox;
}

// 调试辅助函数
function safeExec(fn, context, args, errorMessage) {
    try {
        return fn.apply(context, args);
    } catch (error) {
        console.error(`${errorMessage || '执行函数时出错'}: `, error);
        return null;
    }
}

// 发送请求到后端进行检测
async function sendRequest() {
    const inputType = document.getElementById('input-type').value;
    let file;
    
    // 获取文件
    if (inputType === 'image') {
        file = document.getElementById('image-file').files[0];
    } else {
        file = document.getElementById('video-file').files[0];
    }
    
    // 检查是否选择了文件
    if (!file) {
        showStatus('请先选择文件', 'error');
        return;
    }
    
    // 检查文件类型
    const fileType = file.type.split('/')[0];
    if ((inputType === 'image' && fileType !== 'image') || 
        (inputType === 'video' && fileType !== 'video')) {
        showStatus(`请选择正确的${inputType === 'image' ? '图片' : '视频'}文件`, 'error');
        return;
    }
    
    // 准备表单数据
    const formData = new FormData();
    formData.append('file', file);
    
    // 添加设备参数
    const device = document.getElementById('device').value;
    if (device) {
        formData.append('device', device);
    }
    
    // 显示加载状态
    document.getElementById('loading').style.display = 'flex';
    document.getElementById('result-container').innerHTML = '';
    
    // 发送请求
    fetch('/detection/api/detect', {
        method: 'POST',
        body: formData
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('请求失败');
        }
        return response.json();
    })
    .then(data => {
        document.getElementById('loading').style.display = 'none';
        
        if (data.status === '成功') {
            displayResults(data);
        } else {
            showStatus(data.message || '检测失败', 'error');
        }
    })
    .catch(error => {
        document.getElementById('loading').style.display = 'none';
        showStatus('请求过程中发生错误: ' + error.message, 'error');
    });
}

function displayResults(data) {
    const resultContainer = document.getElementById('result-container');
    resultContainer.innerHTML = '';
    
    // 检查是否有结果数据
    const result = data.result;
    if (!result) {
        resultContainer.innerHTML = '<p class="error-message">未找到结果数据</p>';
        return;
    }
    
    // 创建结果容器
    const resultBox = document.createElement('div');
    resultBox.className = 'result-box';
    
    // 根据结果类型显示不同内容
    if (result.is_video) {
        // 显示视频结果
        const videoResult = document.createElement('div');
        videoResult.className = 'video-result';
        
        // 添加视频检测成功信息
        const successInfo = document.createElement('div');
        successInfo.className = 'success-info';
        successInfo.innerHTML = `
            <h3>视频检测完成</h3>
            <div class="success-icon">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48">
                    <path fill="none" d="M0 0h24v24H0z"/>
                    <path d="M12 22C6.477 22 2 17.523 2 12S6.477 2 12 2s10 4.477 10 10-4.477 10-10 10zm0-2a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm-.997-4L6.76 11.757l1.414-1.414 2.829 2.829 5.656-5.657 1.415 1.414L11.003 16z" fill="#4CAF50"/>
                </svg>
            </div>
        `;
        videoResult.appendChild(successInfo);
        
        // 添加视频下载按钮
        const downloadSection = document.createElement('div');
        downloadSection.className = 'download-section';
        downloadSection.innerHTML = `
            <a href="${result.video_path}" class="download-button" download="result.mp4">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16">
                    <path d="M.5 9.9a.5.5 0 0 1 .5.5v2.5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-2.5a.5.5 0 0 1 1 0v2.5a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2v-2.5a.5.5 0 0 1 .5-.5z"/>
                    <path d="M7.646 11.854a.5.5 0 0 0 .708 0l3-3a.5.5 0 0 0-.708-.708L8.5 10.293V1.5a.5.5 0 0 0-1 0v8.793L5.354 8.146a.5.5 0 1 0-.708.708l3 3z"/>
                </svg>
                下载检测结果视频
            </a>
        `;
        videoResult.appendChild(downloadSection);
        
        // 添加疲劳指数信息
        if (data.fatigue) {
            const fatigueValue = (data.fatigue.value * 100).toFixed(0);
            const fatigueStatus = document.createElement('div');
            fatigueStatus.className = 'fatigue-status-simple';
            fatigueStatus.innerHTML = `
                <h4>疲劳检测结果</h4>
                <div class="fatigue-value-display">
                    <span class="fatigue-percent ${data.fatigue.status ? 'danger' : 'safe'}">${fatigueValue}%</span>
                </div>
                <div class="status ${data.fatigue.status ? 'danger' : 'safe'}">
                    ${data.fatigue.status ? '疲劳状态' : '清醒状态'}
                </div>
            `;
            videoResult.appendChild(fatigueStatus);
        }
        
        resultBox.appendChild(videoResult);
    } else {
        // 显示图像结果
        const imageResult = document.createElement('div');
        imageResult.className = 'image-result';
        
        // 添加图片检测成功信息
        const successInfo = document.createElement('div');
        successInfo.className = 'success-info';
        successInfo.innerHTML = `
            <h3>图像检测完成</h3>
            <div class="success-icon">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48">
                    <path fill="none" d="M0 0h24v24H0z"/>
                    <path d="M12 22C6.477 22 2 17.523 2 12S6.477 2 12 2s10 4.477 10 10-4.477 10-10 10zm0-2a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm-.997-4L6.76 11.757l1.414-1.414 2.829 2.829 5.656-5.657 1.415 1.414L11.003 16z" fill="#4CAF50"/>
                </svg>
            </div>
        `;
        imageResult.appendChild(successInfo);
        
        // 添加结果图片
        const imgContainer = document.createElement('div');
        imgContainer.className = 'image-container';
        imgContainer.innerHTML = `<img src="${result.image_path}" alt="检测结果" />`;
        imageResult.appendChild(imgContainer);
        
        resultBox.appendChild(imageResult);
    }
    
    resultContainer.appendChild(resultBox);
}

// 禁用/启用表单元素
function disableFormElements(disable) {
    try {
        // 获取所有表单输入元素
        const inputs = document.querySelectorAll('#input-form input, #input-form select, #input-form button');
        
        // 设置禁用状态
        inputs.forEach(input => {
            if (input) {
                input.disabled = disable;
            }
        });
    } catch (error) {
        console.error('禁用/启用表单元素时出错:', error);
    }
}

function updateDownloadArea(downloads) {
    // 获取下载区域
    const downloadList = DOM.getById('download-list');
    if (!downloadList) return;
    
    // 清空现有内容
    downloadList.innerHTML = '';
    
    // 添加新的下载项
    if (downloads && downloads.length > 0) {
        downloads.forEach(item => {
            const li = createElement('li', 'download-item');
            
            // 创建下载链接
            const downloadLink = createElement('a', 'download-link', item.name);
            downloadLink.href = item.url;
            downloadLink.target = '_blank';
            downloadLink.download = item.name;
            
            // 创建文件类型图标
            const fileIcon = createElement('span', 'file-icon');
            const ext = item.name.split('.').pop().toLowerCase();
            
            // 根据文件类型设置图标
            if (['mp4', 'avi', 'mov'].includes(ext)) {
                fileIcon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="18" height="18"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 3.993C3 3.445 3.445 3 3.993 3h16.014c.548 0 .993.445.993.993v16.014c0 .548-.445.993-.993.993H3.993A.993.993 0 0 1 3 20.007V3.993zM5 5v14h14V5H5zm5.622 3.415l4.879 3.252a.4.4 0 0 1 0 .666l-4.88 3.252a.4.4 0 0 1-.621-.332V8.747a.4.4 0 0 1 .622-.332z"/></svg>';
            } else if (['jpg', 'jpeg', 'png'].includes(ext)) {
                fileIcon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="18" height="18"><path fill="none" d="M0 0h24v24H0z"/><path d="M5 11.1l2-2 5.5 5.5 3.5-3.5 3 3V5H5v6.1zm0 2.829V19h3.1l2.55-2.55-2.55-2.55L5 11.1v2.829zm14 5.071v-2.9l-3-3-4.5 4.5L13 19h6zM4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zm11.5 7a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z"/></svg>';
            } else {
                fileIcon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="18" height="18"><path fill="none" d="M0 0h24v24H0z"/><path d="M3 8l6.003-6h10.995C20.55 2 21 2.455 21 2.992v18.016a.993.993 0 0 1-.993.992H3.993A1 1 0 0 1 3 20.993V8zm7-4.5L4.5 9H10V3.5z"/></svg>';
            }
            
            li.appendChild(fileIcon);
            li.appendChild(downloadLink);
            downloadList.appendChild(li);
            
            // 保存链接到全局变量
            downloadLinks.push(item);
        });
    }
}

// 检查设备可用性
async function checkAvailableDevices() {
    try {
        const deviceSelect = document.getElementById('device');
        if (!deviceSelect) return;
        
        // 设置默认选项
        deviceSelect.innerHTML = '<option value="">CPU</option>';
        
        // 如果服务器有API检查设备
        const response = await fetch('/detection/api/available-devices').catch(() => null);
        if (!response || !response.ok) return;
        
        const data = await response.json();
        deviceSelect.innerHTML = '';
        
        // 添加选项
        const options = [
            { value: '', text: '自动选择' },
            { value: 'cpu', text: 'CPU' }
        ];
        
        // 添加GPU选项
        if (data.cuda_available) {
            // 添加单GPU选项
            for (let i = 0; i < data.cuda_device_count; i++) {
                options.push({ 
                    value: i.toString(), 
                    text: `GPU:${i} (${data.cuda_devices[i]})` 
                });
            }
            
            // 多GPU选项
            if (data.cuda_device_count > 1) {
                const gpuIndices = Array.from({length: data.cuda_device_count}, (_, i) => i).join(',');
                options.push({ value: gpuIndices, text: '所有GPU' });
            }
        }
        
        // 渲染选项
        options.forEach(opt => {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.text;
            deviceSelect.appendChild(option);
        });
    } catch (error) {
        console.error('设备检测失败:', error);
    }
}

// 页面加载完成时初始化
document.addEventListener('DOMContentLoaded', function() {
    try {
        // 初始化状态
        checkLoginStatus();
        detectionInProgress = false;
        
        // 初始化UI元素
        const resultContainer = document.getElementById('result-container');
        const statusElement = document.getElementById('status');
        const loadingElement = document.getElementById('loading');
        
        if (resultContainer) {
            resultContainer.innerHTML = '';
            resultContainer.style.display = 'flex';
        }
        
        if (statusElement) {
            statusElement.textContent = '';
            statusElement.className = '';
        }
        
        if (loadingElement) {
            loadingElement.style.display = 'none';
        }
        
        // 初始化输入类型和检查设备
        toggleInputType();
        checkAvailableDevices();
        
        // 设置输入类型切换事件
        const inputTypeSelect = document.getElementById('input-type');
        if (inputTypeSelect) {
            inputTypeSelect.addEventListener('change', toggleInputType);
        }
    } catch (error) {
        console.error('页面初始化失败:', error);
    }
});

// 处理文件上传
uploadForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    handleDetectionRequest();
});

// 检测请求处理
async function handleDetectionRequest() {
    try {
        // 先检查登录状态
        const isLoggedIn = await checkLoginStatus();
        if (!isLoggedIn) return;
        
        // 检查是否有正在进行的检测
        if (detectionInProgress) {
            showStatus('正在进行检测，请等待完成', true);
            return;
        }

        // 验证输入
        const file = fileInput?.files?.[0];
        if (!file) {
            showStatus('请选择文件进行检测', true);
            return;
        }
        
        // 检查文件类型
        const validTypes = ['image/jpeg', 'image/png', 'image/jpg', 'video/mp4', 'video/avi', 'video/quicktime'];
        if (!validTypes.includes(file.type)) {
            showStatus('不支持的文件类型，请上传JPG/PNG图片或MP4/AVI视频', true);
            return;
        }
        
        // 标记检测开始并准备表单数据
        detectionInProgress = true;
        const formData = new FormData();
        formData.append('file', file);
        formData.append('device', deviceSelect.value);
        formData.append('original_filename', file.name);
        
        // 更新UI状态
        showLoading(true);
        disableFormElements(true);
        showStatus('正在上传和处理文件，请稍候...', false);
        
        // 发送检测请求
        const response = await fetch('/detection/detect', {
            method: 'POST',
            body: formData
        });
        
        // 处理未认证状态
        if (response.status === 401) {
            window.location.href = '/user/login';
            throw new Error('请先登录');
        }
        
        // 处理响应
        const result = await response.json();
        if (!response.ok || result.status === 'error') {
            throw new Error(result.message || '检测请求失败');
        }
        
        // 显示结果
        showResult(result);
        showStatus('检测完成!', false);
        
    } catch (error) {
        console.error('检测错误:', error);
        showStatus(`检测错误: ${error.message}`, true);
    } finally {
        showLoading(false);
        disableFormElements(false);
        detectionInProgress = false;
    }
}

// 显示检测结果
function showResult(result) {
    const resultDiv = document.getElementById('result-container');
    if (!resultDiv) return;
    
    resultDiv.innerHTML = '';
    
    // 根据结果类型创建显示元素
    const resultBox = result.result_type === 'image' 
        ? createImageResultBox(result) 
        : result.result_type === 'video'
            ? createVideoResultBox(result)
            : createErrorBox('未知的结果类型');
    
    resultDiv.appendChild(resultBox);
    resultDiv.scrollIntoView({ behavior: 'smooth' });
}

// 创建错误信息框
function createErrorBox(message) {
    const box = document.createElement('div');
    box.className = 'result-box';
    box.innerHTML = `<div class="error-message">${message}</div>`;
    return box;
}

// 创建图片结果显示
function createImageResultBox(result) {
    if (!result || !result.result_url) {
        console.error('无效的图片结果数据');
        return createErrorBox('无法显示结果');
    }
    
    const resultBox = createElement('div', 'result-box');
    
    // 添加标题
    resultBox.appendChild(createElement('h3', 'result-title', '关键点检测已完成'));
    
    // 添加成功图标
    const icon = createElement('div', 'success-icon');
    icon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48"><path fill="none" d="M0 0h24v24H0z"/><path d="M12 22C6.477 22 2 17.523 2 12S6.477 2 12 2s10 4.477 10 10-4.477 10-10 10zm0-2a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm-.997-4L6.76 11.757l1.414-1.414 2.829 2.829 5.656-5.657 1.415 1.414L11.003 16z" fill="#4CAF50"/></svg>';
    resultBox.appendChild(icon);
    
    // 添加信息文本
    resultBox.appendChild(createElement('p', 'result-info', '关键点检测已完成，请查看结果'));
    
    // 添加结果图片
    const imgElement = createElement('img', 'result-image');
    imgElement.src = result.result_url;
    imgElement.alt = '检测结果';
    resultBox.appendChild(imgElement);
    
    // 创建下载按钮容器
    const downloadContainer = createElement('div', 'download-container');
    
    // 添加图片下载按钮
    const downloadImageButton = createElement('a', 'download-button primary-download', '下载检测结果');
    downloadImageButton.href = result.result_url;
    downloadImageButton.target = '_blank';
    downloadImageButton.download = '';
    downloadContainer.appendChild(downloadImageButton);
    
    // 添加数据下载按钮（如果有）
    if (result.data_url) {
        const downloadDataButton = createElement('a', 'download-button secondary-download', '下载检测数据');
        downloadDataButton.href = result.data_url;
        downloadDataButton.target = '_blank';
        downloadDataButton.download = '';
        downloadContainer.appendChild(downloadDataButton);
    }
    
    // 添加ZIP下载按钮（如果有）
    if (result.zip_url) {
        const downloadZipButton = createElement('a', 'download-button tertiary-download', '下载所有文件 (ZIP)');
        downloadZipButton.href = result.zip_url;
        downloadZipButton.target = '_blank';
        downloadZipButton.download = '';
        downloadContainer.appendChild(downloadZipButton);
    }
    
    resultBox.appendChild(downloadContainer);
    
    return resultBox;
}

// 创建视频结果显示
function createVideoResultBox(result) {
    if (!result || !result.result_url) {
        console.error('无效的视频结果数据');
        return createErrorBox('无法显示结果');
    }
    
    const resultBox = createElement('div', 'result-box');
    
    // 添加标题
    resultBox.appendChild(createElement('h3', 'result-title', '关键点检测已完成'));
    
    // 添加成功图标
    const icon = createElement('div', 'success-icon');
    icon.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48"><path fill="none" d="M0 0h24v24H0z"/><path d="M12 22C6.477 22 2 17.523 2 12S6.477 2 12 2s10 4.477 10 10-4.477 10-10 10zm0-2a8 8 0 1 0 0-16 8 8 0 0 0 0 16zm-.997-4L6.76 11.757l1.414-1.414 2.829 2.829 5.656-5.657 1.415 1.414L11.003 16z" fill="#4CAF50"/></svg>';
    resultBox.appendChild(icon);
    
    // 添加信息文本
    resultBox.appendChild(createElement('p', 'result-info', '视频关键点检测结果已保存在服务器上，请点击下方按钮查看或下载'));
    
    // 添加视频播放器
    const videoElement = createElement('video', 'result-video');
    videoElement.controls = true;
    videoElement.src = result.result_url;
    videoElement.type = 'video/mp4';
    resultBox.appendChild(videoElement);
    
    // 创建下载按钮容器
    const downloadContainer = createElement('div', 'download-container');
    
    // 添加视频下载按钮
    const downloadVideoButton = createElement('a', 'download-button primary-download', '下载检测视频');
    downloadVideoButton.href = result.result_url;
    downloadVideoButton.target = '_blank';
    downloadVideoButton.download = '';
    downloadContainer.appendChild(downloadVideoButton);
    
    // 添加数据下载按钮（如果有）
    if (result.data_url) {
        const downloadDataButton = createElement('a', 'download-button secondary-download', '下载检测数据');
        downloadDataButton.href = result.data_url;
        downloadDataButton.target = '_blank';
        downloadDataButton.download = '';
        downloadContainer.appendChild(downloadDataButton);
    }
    
    // 添加ZIP下载按钮（如果有）
    if (result.zip_url) {
        const downloadZipButton = createElement('a', 'download-button tertiary-download', '下载所有文件 (ZIP)');
        downloadZipButton.href = result.zip_url;
        downloadZipButton.target = '_blank';
        downloadZipButton.download = '';
        downloadContainer.appendChild(downloadZipButton);
    }
    
    resultBox.appendChild(downloadContainer);
    
    return resultBox;
}

// 辅助函数
function showStatus(message, isError = false) {
    const statusDiv = document.getElementById('status');
    if (!statusDiv) return;
    
    statusDiv.textContent = message;
    statusDiv.className = isError ? 'error-status' : '';
    statusDiv.style.display = 'block';
}

function showLoading(show) {
    const loadingDiv = document.getElementById('loading');
    if (loadingDiv) loadingDiv.style.display = show ? 'flex' : 'none';
}

function disableForm(disable) {
    ['file-input', 'upload-button', 'device'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.disabled = disable;
    });
}

function initInputType() {
    const inputTypeRadios = document.querySelectorAll('input[name="input-type"]');
    if (!inputTypeRadios || inputTypeRadios.length === 0) {
        console.log('没有找到输入类型单选按钮，可能使用的是下拉选择框');
        // 使用下拉选择框的情况已在toggleInputType中处理
        return;
    }
    
    inputTypeRadios.forEach(radio => {
        radio.addEventListener('change', () => {
            const fileSection = document.getElementById('file-input-section');
            const cameraSection = document.getElementById('camera-input-section');
            
            if (radio.value === 'file' && fileSection) {
                fileSection.style.display = 'block';
                if (cameraSection) cameraSection.style.display = 'none';
            } else if (radio.value === 'camera' && cameraSection) {
                if (fileSection) fileSection.style.display = 'none';
                cameraSection.style.display = 'block';
            }
        });
    });
}
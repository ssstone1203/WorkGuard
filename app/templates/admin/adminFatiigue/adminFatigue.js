// 全局变量
let chartData = null;
let environmentData = null;
let chart = null;
let currentSessionId = null;
let currentUsername = null;
let detectionMode = "demo"; // 默认为演示模式

// 页面加载完成后初始化事件处理
document.addEventListener('DOMContentLoaded', function() {
    // 绑定用户搜索框事件
    const userSearchInput = document.getElementById('user-search');
    if (userSearchInput) {
        userSearchInput.addEventListener('input', function() {
            filterUsers(this.value);
        });
    }
    
    // 绑定用户选择事件
    document.querySelectorAll('.user-item').forEach(item => {
        item.addEventListener('click', function() {
            const username = this.getAttribute('data-username');
            selectUser(this, username);
        });
    });
    
    // 绑定标签切换事件
    document.querySelectorAll('.analysis-tabs .tab').forEach(tab => {
        tab.addEventListener('click', function() {
            const tabId = this.getAttribute('data-tab');
            
            // 移除所有选项卡的活动状态
            document.querySelectorAll('.analysis-tabs .tab').forEach(t => {
                t.classList.remove('active');
            });
            
            // 添加当前选项卡的活动状态
            this.classList.add('active');
            
            // 获取标签页索引并更新滑块位置
            const tabIndex = Array.from(this.parentNode.children).indexOf(this);
            updateTabSlider(tabIndex);
            
            // 隐藏所有内容
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            
            // 显示目标内容
            document.getElementById(tabId).classList.add('active');
        });
    });

    // 绑定图表指标选择事件 - 工作状态图表
    const metricSelect = document.getElementById('metric-select');
    if (metricSelect) {
        metricSelect.addEventListener('change', function() {
            if (chartData) {
                renderChart(this.value, 'data-chart', chartData);
            }
        });
    }
    
    // 绑定环境图表指标选择事件
    const envMetricSelect = document.getElementById('env-metric-select');
    if (envMetricSelect) {
        envMetricSelect.addEventListener('change', function() {
            if (environmentData) {
                renderChart(this.value, 'env-data-chart', environmentData);
            }
        });
    }
});

// 筛选用户列表
function filterUsers(searchTerm) {
    const userItems = document.querySelectorAll('.user-item');
    searchTerm = searchTerm.toLowerCase();
    
    let matchCount = 0;
    
    userItems.forEach(item => {
        const username = item.getAttribute('data-username').toLowerCase();
        
        if (username.includes(searchTerm)) {
            item.style.display = 'flex';
            matchCount++;
        } else {
            item.style.display = 'none';
        }
    });
    
    // 更新用户计数
    const usersCount = document.querySelector('.users-count');
    if (usersCount) {
        usersCount.textContent = `找到 ${matchCount} 名用户`;
    }
}

// 选择用户
function selectUser(element, username) {
    // 移除所有用户项的选中状态
    document.querySelectorAll('.user-item').forEach(item => {
        item.classList.remove('selected');
    });
    
    // 添加当前用户的选中状态
    element.classList.add('selected');
    
    // 保存当前用户名
    currentUsername = username;
    
    // 更新显示的用户名
    const selectedUsername = document.getElementById('selected-username');
    if (selectedUsername) {
        selectedUsername.textContent = username;
    }
    
    // 显示会话容器
    const sessionsContainer = document.getElementById('sessions-container');
    if (sessionsContainer) {
        sessionsContainer.style.display = 'block';
    }
    
    // 隐藏空状态
    const emptyState = document.getElementById('empty-state');
    if (emptyState) {
        emptyState.style.display = 'none';
    }
    
    // 加载用户会话
    loadUserSessions(username);
}

// 加载用户会话
function loadUserSessions(username) {
    // 清空会话网格
    const sessionsGrid = document.getElementById('sessions-grid');
    if (sessionsGrid) {
        sessionsGrid.innerHTML = '<div class="spinner"></div>';
    }
    
    // 隐藏数据分析容器
    const dataAnalysisContainer = document.getElementById('data-analysis-container');
    if (dataAnalysisContainer) {
        dataAnalysisContainer.style.display = 'none';
    }
    
    // 通过API获取用户会话
    fetch(`/fatigue/admin/user_sessions/${username}`)
        .then(response => response.json())
        .then(data => {
            if (data.success && data.sessions && data.sessions.length > 0) {
                displaySessions(data.sessions, username);
            } else {
                // 显示空状态
                if (sessionsGrid) {
                    sessionsGrid.innerHTML = '<div class="empty-message">该用户暂无会话数据</div>';
                }
                
                // 更新会话计数
                const sessionsCount = document.getElementById('sessions-count');
                if (sessionsCount) {
                    sessionsCount.textContent = '0个会话';
                }
                
                // 显示空状态提示
                const emptyState = document.getElementById('empty-state');
                if (emptyState) {
                    emptyState.style.display = 'block';
                }
            }
        })
        .catch(error => {
            console.error('加载用户会话出错:', error);
            if (sessionsGrid) {
                sessionsGrid.innerHTML = `<div class="empty-message">加载会话出错: ${error.message}</div>`;
            }
        });
}

// 显示会话
function displaySessions(sessions, username) {
    const sessionsGrid = document.getElementById('sessions-grid');
    if (!sessionsGrid) return;
    
    // 清空会话网格
    sessionsGrid.innerHTML = '';
    
    // 更新会话计数
    const sessionsCount = document.getElementById('sessions-count');
    if (sessionsCount) {
        sessionsCount.textContent = `${sessions.length}个会话`;
    }
    
    // 创建会话卡片
    sessions.forEach(session => {
        const sessionCard = document.createElement('div');
        sessionCard.className = 'session-card';
        sessionCard.setAttribute('data-session', session.id);
        sessionCard.setAttribute('data-username', username);
        
        const timestamp = document.createElement('div');
        timestamp.className = 'session-timestamp';
        timestamp.textContent = session.timestamp.replace('_', ' ').replace('-', '/');
        
        const detail = document.createElement('div');
        detail.className = 'session-detail';
        detail.innerHTML = `
            <span>检测数据</span>
            <span class="data-badge available">可用</span>
        `;
        
        sessionCard.appendChild(timestamp);
        sessionCard.appendChild(detail);
        
        // 绑定会话卡片点击事件
        sessionCard.addEventListener('click', function() {
            const sessionId = this.getAttribute('data-session');
            selectSession(this, sessionId, username);
        });
        
        sessionsGrid.appendChild(sessionCard);
    });
}

// 选择会话
function selectSession(element, sessionId, username) {
    // 移除所有卡片的选中状态
    document.querySelectorAll('.session-card').forEach(card => {
        card.classList.remove('selected');
    });
    
    // 添加当前卡片的选中状态
    element.classList.add('selected');
    
    // 保存当前会话ID
    currentSessionId = sessionId;
    
    // 显示数据分析容器
    const dataContainer = document.getElementById('data-analysis-container');
    if (dataContainer) {
        dataContainer.style.display = 'block';
    }
    
    // 显示加载状态
    const loadingOverlay = document.querySelector('.loading-overlay');
    if (loadingOverlay) {
        loadingOverlay.style.display = 'flex';
    }
    
    // 加载会话数据
    loadSessionData(sessionId, username);
}

// 加载会话数据
function loadSessionData(sessionId, username) {
    // 清空表格内容
    const tableBody = document.getElementById('data-table-body');
    if (tableBody) {
        tableBody.innerHTML = '';
    }
    
    // 清空环境数据表格
    const envTableBody = document.getElementById('env-table-body');
    if (envTableBody) {
        envTableBody.innerHTML = '';
    }
    
    // 隐藏环境数据容器
    const envDataContainer = document.getElementById('env-data-container');
    if (envDataContainer) {
        envDataContainer.style.display = 'none';
    }
    
    // 隐藏模式指示器
    const modeIndicator = document.getElementById('mode-indicator');
    if (modeIndicator) {
        modeIndicator.style.display = 'none';
    }
    
    // 加载实时数据
    fetch(`/fatigue/admin/user_data/${username}/${sessionId}`)
        .then(response => response.json())
        .then(data => {
            if (data.success && data.realtime_data && data.realtime_data.length > 0) {
                // 检测模式
                const mode = data.realtime_data[0].hasOwnProperty('breaths') || 
                             data.realtime_data[0].hasOwnProperty('heart') ? "focus" : "demo";
                
                detectionMode = mode;
                
                // 显示模式指示器
                if (modeIndicator) {
                    modeIndicator.className = `mode-indicator ${mode}`;
                    modeIndicator.textContent = mode === "demo" ? "演示模式" : "专注模式";
                    modeIndicator.style.display = 'inline-block';
                }
                
                // 根据模式更新表头
                updateTableHeaders(mode);
                
                // 显示主数据表格
                displayRealtimeData(data.realtime_data);
                
                // 如果是专注模式，尝试加载环境数据
                if (mode === "focus") {
                    loadEnvironmentData(sessionId, username);
                }
            } else {
                if (tableBody) {
                    tableBody.innerHTML = '<tr><td colspan="8" class="empty-message">无数据可显示</td></tr>';
                }
            }
            // 隐藏加载状态
            const loadingOverlay = document.querySelector('.loading-overlay');
            if (loadingOverlay) {
                loadingOverlay.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('加载实时数据出错:', error);
            if (tableBody) {
                tableBody.innerHTML = `<tr><td colspan="8" class="empty-message">加载数据出错: ${error.message}</td></tr>`;
            }
            // 隐藏加载状态
            const loadingOverlay = document.querySelector('.loading-overlay');
            if (loadingOverlay) {
                loadingOverlay.style.display = 'none';
            }
        });
    
    // 加载图表数据
    fetch(`/fatigue/admin/user_chart_data/${username}/${sessionId}`)
        .then(response => response.json())
        .then(data => {
            if (data.success && data.chart_data) {
                // 存储图表数据
                chartData = data.chart_data;
                
                // 存储模式
                detectionMode = data.stats.detection_mode || "demo";
                
                // 获取默认指标
                const metricSelect = document.getElementById('metric-select');
                const defaultMetric = detectionMode === "demo" ? "fatigue_value" : 
                    (chartData.ear ? "ear" : (chartData.fatigue_value ? "fatigue_value" : "breaths"));
                
                if (metricSelect) {
                    // 更新指标选择下拉菜单
                    updateMetricOptions(metricSelect, data.stats.detected_columns, detectionMode);
                    
                    // 设置默认值
                    metricSelect.value = defaultMetric;
                }
                
                // 渲染工作状态图表
                renderChart(defaultMetric, 'data-chart', chartData);
                
                // 处理环境数据 - 只适用于专注模式
                if (detectionMode === "focus" && data.environment_data) {
                    environmentData = data.environment_data;
                    
                    // 显示环境图表容器
                    const envChartContainer = document.getElementById('env-chart-container');
                    if (envChartContainer) {
                        envChartContainer.style.display = 'block';
                    }
                    
                    // 更新环境指标选择下拉菜单
                    const envMetricSelect = document.getElementById('env-metric-select');
                    if (envMetricSelect) {
                        updateEnvMetricOptions(envMetricSelect, data.stats.env_columns);
                        
                        // 设置默认环境指标
                        const defaultEnvMetric = environmentData.temperature ? "temperature" : 
                            (environmentData.humidity ? "humidity" : "ppm0");
                        envMetricSelect.value = defaultEnvMetric;
                        
                        // 渲染环境图表
                        renderChart(defaultEnvMetric, 'env-data-chart', environmentData);
                    }
                    
                    // 显示环境数据表格 - 直接使用已获取的环境数据
                    displayEnvironmentData(environmentData);
                } else {
                    // 隐藏环境图表容器
                    const envChartContainer = document.getElementById('env-chart-container');
                    if (envChartContainer) {
                        envChartContainer.style.display = 'none';
                    }
                    
                    // 隐藏环境数据表格容器
                    const envDataContainer = document.getElementById('env-data-container');
                    if (envDataContainer) {
                        envDataContainer.style.display = 'none';
                    }
                }
            } else {
                const chartContainer = document.getElementById('data-chart');
                if (chartContainer) {
                    chartContainer.parentElement.innerHTML = '<div class="empty-message">无图表数据可显示</div>';
                }
            }
        })
        .catch(error => {
            console.error('加载图表数据出错:', error);
            const chartContainer = document.getElementById('data-chart');
            if (chartContainer) {
                chartContainer.parentElement.innerHTML = `<div class="empty-message">加载图表数据出错: ${error.message}</div>`;
            }
        });
}

// 加载环境数据
function loadEnvironmentData(sessionId, username) {
    // 由于后端在加载图表数据时已经包含了环境数据
    // 这个函数主要是为了向用户显示加载状态
    const envTableBody = document.getElementById('env-table-body');
    const envDataContainer = document.getElementById('env-data-container');
    
    // 如果没有表格或容器，直接返回
    if (!envTableBody || !envDataContainer) return;
    
    // 显示加载状态
    envTableBody.innerHTML = '<tr><td colspan="6" class="empty-message">加载环境数据中...</td></tr>';
    envDataContainer.style.display = 'block';
    
    // 注意：实际的环境数据加载已经在loadSessionData的fetch('/fatigue/admin/user_chart_data/${username}/${sessionId}')中完成
    // 如果environmentData已经存在，直接显示
    if (environmentData && environmentData.x_values) {
        displayEnvironmentData(environmentData);
    }
}

// 更新表头
function updateTableHeaders(mode) {
    const mainHeader = document.getElementById('main-table-header');
    if (!mainHeader) return;
    
    if (mode === "demo") {
        // 演示模式 - 只显示基本数据列
        mainHeader.innerHTML = `
            <th>帧索引</th>
            <th>时间戳</th>
            <th>EAR值</th>
            <th>MAR值</th>
            <th>疲劳指数</th>
        `;
    } else {
        // 专注模式
        mainHeader.innerHTML = `
            <th>帧索引</th>
            <th>时间戳</th>
            <th>EAR值</th>
            <th>MAR值</th>
            <th>疲劳指数</th>
            <th>呼吸频率(次/min)</th>
            <th>心率(次/min)</th>
            <th>肩部姿势</th>
            <th>头部姿势</th>
        `;
    }
}

// 显示实时数据
function displayRealtimeData(data) {
    if (!data || data.length === 0) return;
    
    const tableBody = document.getElementById('data-table-body');
    if (!tableBody) return;
    
    // 清空表格
    tableBody.innerHTML = '';
    
    // 确定数据模式 - 通过检查是否有专注模式特有的列
    const mode = data[0].hasOwnProperty('breaths') || data[0].hasOwnProperty('heart') ? "focus" : "demo";
    
    // 填充数据
    data.forEach((row, index) => {
        const tr = document.createElement('tr');
        
        // 帧索引/时间序号
        const tdFrame = document.createElement('td');
        tdFrame.textContent = index + 1; // 使用序号代替帧索引
        tr.appendChild(tdFrame);
        
        // 时间戳
        const tdTimestamp = document.createElement('td');
        tdTimestamp.textContent = row.timestamp || '-';
        tr.appendChild(tdTimestamp);
        
        // EAR值 - 直接显示原始值，不格式化
        const tdEar = document.createElement('td');
        tdEar.textContent = row.ear !== undefined ? row.ear : '-';
        tr.appendChild(tdEar);
        
        // MAR值 - 直接显示原始值，不格式化
        const tdMar = document.createElement('td');
        tdMar.textContent = row.mar !== undefined ? row.mar : '-';
        tr.appendChild(tdMar);
        
        // 疲劳指数 - 直接显示原始值，不格式化
        const tdFatigue = document.createElement('td');
        tdFatigue.textContent = row.fatigue_value !== undefined ? row.fatigue_value : '-1';
        tr.appendChild(tdFatigue);
        
        // 在专注模式下显示额外的列
        if (mode !== "demo") {
            // 呼吸频率 - 专注模式
            const tdBreaths = document.createElement('td');
            tdBreaths.textContent = row.breaths !== undefined ? `${row.breaths}` : '-';
            tr.appendChild(tdBreaths);
            
            // 心率 - 专注模式
            const tdHeart = document.createElement('td');
            tdHeart.textContent = row.heart !== undefined ? `${row.heart}` : '-';
            tr.appendChild(tdHeart);
            
            // 肩部姿势
            const tdShoulders = document.createElement('td');
            const shouldersValue = row.shoulders !== undefined ? (row.shoulders ? '正常' : '不正常') : '-';
            tdShoulders.textContent = shouldersValue;
            tdShoulders.className = row.shoulders ? 'status-normal' : 'status-fatigue';
            tr.appendChild(tdShoulders);
            
            // 头部姿势
            const tdHead = document.createElement('td');
            const headValue = row.head !== undefined ? (row.head ? '正常' : '不正常') : '-';
            tdHead.textContent = headValue;
            tdHead.className = row.head ? 'status-normal' : 'status-fatigue';
            tr.appendChild(tdHead);
        }
        
        tableBody.appendChild(tr);
    });
    
    // 如果是专注模式，并且环境数据已加载
    if (mode === "focus" && environmentData && environmentData.x_values) {
        displayEnvironmentData(environmentData);
    }
}

// 显示环境数据
function displayEnvironmentData(envData) {
    const envTableBody = document.getElementById('env-table-body');
    const envDataContainer = document.getElementById('env-data-container');
    
    // 如果没有表格或容器，直接返回
    if (!envTableBody || !envDataContainer) return;
    
    // 清空表格
    envTableBody.innerHTML = '';
    
    // 显示环境数据容器
    envDataContainer.style.display = 'block';
    
    // 确保有数据
    if (!envData || !envData.x_values || envData.x_values.length === 0) {
        envTableBody.innerHTML = '<tr><td colspan="6" class="empty-message">无环境数据可显示</td></tr>';
        return;
    }
    
    // 从environmentData中提取数据并填充表格
    // 数据长度可能不同，我们使用最小长度
    const dataLength = Math.min(
        envData.x_values.length,
        envData.ppm0 ? envData.ppm0.length : 0,
        envData.ppm1 ? envData.ppm1.length : 0,
        envData.humidity ? envData.humidity.length : 0,
        envData.temperature ? envData.temperature.length : 0
    );
    
    // 如果没有有效数据，显示提示信息
    if (dataLength === 0) {
        envTableBody.innerHTML = '<tr><td colspan="6" class="empty-message">无环境数据可显示</td></tr>';
        return;
    }
    
    // 填充环境数据表格 - 限制最多显示1000行数据，避免浏览器性能问题
    const maxRows = Math.min(dataLength, 1000);
    
    // 创建文档片段提高性能
    const fragment = document.createDocumentFragment();
    
    for (let i = 0; i < maxRows; i++) {
        const tr = document.createElement('tr');
        
        // 帧索引
        const tdFrame = document.createElement('td');
        tdFrame.textContent = i + 1;
        tr.appendChild(tdFrame);
        
        // 时间戳 - 直接显示原始时间戳，不格式化
        const tdTimestamp = document.createElement('td');
        if (envData.timestamps && envData.timestamps[i]) {
            tdTimestamp.textContent = envData.timestamps[i];
        } else {
            tdTimestamp.textContent = `${envData.x_values[i].toFixed(1)}秒`;
        }
        tr.appendChild(tdTimestamp);
        
        // 烟雾浓度
        const tdPpm0 = document.createElement('td');
        tdPpm0.textContent = envData.ppm0 && envData.ppm0[i] !== undefined ? envData.ppm0[i] : '-';
        tr.appendChild(tdPpm0);
        
        // 有害气体
        const tdPpm1 = document.createElement('td');
        tdPpm1.textContent = envData.ppm1 && envData.ppm1[i] !== undefined ? envData.ppm1[i] : '-';
        tr.appendChild(tdPpm1);
        
        // 湿度
        const tdHumidity = document.createElement('td');
        tdHumidity.textContent = envData.humidity && envData.humidity[i] !== undefined ? envData.humidity[i] : '-';
        tr.appendChild(tdHumidity);
        
        // 温度
        const tdTemperature = document.createElement('td');
        tdTemperature.textContent = envData.temperature && envData.temperature[i] !== undefined ? envData.temperature[i] : '-';
        tr.appendChild(tdTemperature);
        
        fragment.appendChild(tr);
    }
    
    // 一次性添加所有行到表格
    envTableBody.appendChild(fragment);
    
    // 如果数据被截断，添加提示信息
    if (dataLength > maxRows) {
        const infoRow = document.createElement('tr');
        const infoCell = document.createElement('td');
        infoCell.colSpan = 6;
        infoCell.className = 'info-message';
        infoCell.textContent = `显示了 ${maxRows} 行中的 ${dataLength} 行数据`;
        infoRow.appendChild(infoCell);
        envTableBody.appendChild(infoRow);
    }
}

// 更新指标选择下拉菜单
function updateMetricOptions(selectElement, columns, mode) {
    // 清空现有选项
    selectElement.innerHTML = '';
    
    // 添加新选项
    if (mode === "demo") {
        // 演示模式选项 - 只包含基本指标
        const options = [
            { value: 'fatigue_value', text: '疲劳指数' },
            { value: 'ear', text: 'EAR值' },
            { value: 'mar', text: 'MAR值' }
        ];
        
        options.forEach(opt => {
            if (columns.includes(opt.value)) {
                const option = document.createElement('option');
                option.value = opt.value;
                option.textContent = opt.text;
                selectElement.appendChild(option);
            }
        });
    } else {
        // 专注模式选项
        const options = [
            { value: 'fatigue_value', text: '疲劳指数' },
            { value: 'ear', text: 'EAR值' },
            { value: 'mar', text: 'MAR值' },
            { value: 'breaths', text: '呼吸频率' },
            { value: 'heart', text: '心率' },
            { value: 'shoulders', text: '肩膀姿势' },
            { value: 'head', text: '头部姿势' }
        ];
        
        options.forEach(opt => {
            if (columns.includes(opt.value)) {
                const option = document.createElement('option');
                option.value = opt.value;
                option.textContent = opt.text;
                selectElement.appendChild(option);
            }
        });
    }
}

// 更新环境指标选择下拉菜单
function updateEnvMetricOptions(selectElement, columns) {
    // 清空现有选项
    selectElement.innerHTML = '';
    
    // 添加新选项
    const options = [
        { value: 'temperature', text: '温度' },
        { value: 'humidity', text: '湿度' },
        { value: 'ppm0', text: '烟雾浓度' },
        { value: 'ppm1', text: '有害气体' }
    ];
    
    options.forEach(opt => {
        if (columns.includes(opt.value)) {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.text;
            selectElement.appendChild(option);
        }
    });
}

// 渲染图表
function renderChart(column, canvasId, data) {
    if (!data || (!data[column] && column !== 'heart_rate' && column !== 'breathing_rate' && 
                 column !== 'breaths' && column !== 'heart')) {
        // 如果是心率或呼吸频率，但数据不存在，生成模拟数据
        if ((column === 'heart_rate' || column === 'heart') && data) {
            // 生成模拟数据
            simulateData(column, data);
        } else {
            return;
        }
    }
    
    // 获取指标的显示名称
    const columnDisplayName = getColumnDisplayName(column);
    
    // 获取颜色
    let lineColor, fillColor;
    
    switch(column) {
        case 'ear':
            lineColor = 'rgba(75, 192, 192, 1)';
            fillColor = 'rgba(75, 192, 192, 0.2)';
            break;
        case 'mar':
            lineColor = 'rgba(255, 99, 132, 1)';
            fillColor = 'rgba(255, 99, 132, 0.2)';
            break;
        case 'fatigue_value':
            lineColor = 'rgba(255, 159, 64, 1)';
            fillColor = 'rgba(255, 159, 64, 0.2)';
            break;
        case 'heart_rate':
        case 'heart':
            lineColor = 'rgba(153, 102, 255, 1)';
            fillColor = 'rgba(153, 102, 255, 0.2)';
            break;
        case 'breathing_rate':
        case 'breaths':
            lineColor = 'rgba(54, 162, 235, 1)';
            fillColor = 'rgba(54, 162, 235, 0.2)';
            break;
        case 'shoulders':
        case 'head':
            lineColor = 'rgba(255, 206, 86, 1)';
            fillColor = 'rgba(255, 206, 86, 0.2)';
            break;
        case 'temperature':
            lineColor = 'rgba(255, 99, 132, 1)';
            fillColor = 'rgba(255, 99, 132, 0.2)';
            break;
        case 'humidity':
            lineColor = 'rgba(54, 162, 235, 1)';
            fillColor = 'rgba(54, 162, 235, 0.2)';
            break;
        case 'ppm0':
            lineColor = 'rgba(75, 192, 192, 1)';
            fillColor = 'rgba(75, 192, 192, 0.2)';
            break;
        case 'ppm1':
            lineColor = 'rgba(153, 102, 255, 1)';
            fillColor = 'rgba(153, 102, 255, 0.2)';
            break;
        default:
            lineColor = 'rgba(54, 162, 235, 1)';
            fillColor = 'rgba(54, 162, 235, 0.2)';
    }
    
    // 查找旧图表并销毁
    if (window.chartInstances && window.chartInstances[canvasId]) {
        window.chartInstances[canvasId].destroy();
    }
    
    // 获取canvas上下文
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    
    // 处理时间戳标签 - 使用timestamps数组如果可用，否则使用相对秒数
    let chartLabels = [];
    let chartData = [];
    let uniqueSeconds = new Set();
    
    // 创建经过处理的数据和标签数组
    if (data.timestamps && data.timestamps.length > 0) {
        // 使用真实时间戳作为标签，但格式化为更简洁的形式
        for (let i = 0; i < data.x_values.length; i++) {
            const timestamp = data.timestamps[i];
            const value = data[column] ? data[column][i] : null;
            
            // 格式化时间戳，转为更简洁的格式
            let formattedTime = timestamp;
            // 如果是完整时间格式（包含年份），则提取月日时分秒
            if (timestamp.includes('-') && timestamp.includes(':')) {
                // 匹配提取月-日 时:分:秒 格式
                const match = timestamp.match(/\d{4}-(\d{2}-\d{2} \d{2}:\d{2}:\d{2})/);
                if (match && match[1]) {
                    formattedTime = match[1]; // 只保留月-日 时:分:秒
                }
            }
            
            // 获取第一个秒数来去重
            const secondKey = formattedTime.substring(0, formattedTime.lastIndexOf(':') + 3); // 截取到秒位
            
            // 如果这一秒的数据还没有被记录，则添加
            if (!uniqueSeconds.has(secondKey) && value !== undefined && value !== null) {
                uniqueSeconds.add(secondKey);
                chartLabels.push(formattedTime);
                chartData.push(value);
            }
        }
    } else {
        // 如果没有时间戳，则使用相对秒数
        for (let i = 0; i < data.x_values.length; i++) {
            const second = Math.floor(data.x_values[i]); // 取整到秒
            const value = data[column] ? data[column][i] : null;
            
            // 如果这一秒的数据还没有被记录，则添加
            if (!uniqueSeconds.has(second) && value !== undefined && value !== null) {
                uniqueSeconds.add(second);
                chartLabels.push(second + 's'); // 去掉小数点，只显示整数秒
                chartData.push(value);
            }
        }
    }
    
    // 创建图表
    const newChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: chartLabels,
            datasets: [{
                label: columnDisplayName,
                data: chartData,
                borderColor: lineColor,
                backgroundColor: fillColor,
                borderWidth: 2,
                pointRadius: 1,
                fill: true,
                tension: 0.2,
                // 对于布尔值，设置步进线条
                stepped: column === 'shoulders' || column === 'head' ? true : false
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    title: {
                        display: true,
                        text: '时间'
                    },
                    grid: {
                        display: true,
                        color: 'rgba(0,0,0,0.05)'
                    },
                    ticks: {
                        maxRotation: 45,
                        minRotation: 45
                    }
                },
                y: {
                    title: {
                        display: true,
                        text: columnDisplayName
                    },
                    grid: {
                        display: true,
                        color: 'rgba(0,0,0,0.05)'
                    },
                    // 对于布尔值姿势数据，调整刻度
                    min: column === 'shoulders' || column === 'head' ? -0.1 : undefined,
                    max: column === 'shoulders' || column === 'head' ? 1.1 : undefined,
                    // 为温度和湿度设置合适的值域范围
                    min: column === 'temperature' ? 15 : (column === 'shoulders' || column === 'head' ? -0.1 : undefined),
                    max: column === 'temperature' ? 35 : (column === 'shoulders' || column === 'head' ? 1.1 : undefined),
                    // 为湿度设置合适的值域范围
                    min: column === 'humidity' ? 20 : (column === 'temperature' ? 15 : (column === 'shoulders' || column === 'head' ? -0.1 : undefined)),
                    max: column === 'humidity' ? 80 : (column === 'temperature' ? 35 : (column === 'shoulders' || column === 'head' ? 1.1 : undefined)),
                    ticks: column === 'shoulders' || column === 'head' ? {
                        callback: function(value) {
                            if (value === 0) return '不正常';
                            if (value === 1) return '正常';
                            return '';
                        }
                    } : undefined
                }
            },
            plugins: {
                title: {
                    display: false
                },
                tooltip: {
                    enabled: true,
                    backgroundColor: 'rgba(0,0,0,0.7)',
                    titleFont: {
                        weight: 'bold'
                    },
                    callbacks: {
                        label: function(context) {
                            if (column === 'shoulders' || column === 'head') {
                                return `${columnDisplayName}: ${context.raw ? '正常' : '不正常'}`;
                            } else if (column === 'heart' || column === 'heart_rate') {
                                return `${columnDisplayName}: ${context.raw} 次/分钟`;
                            } else if (column === 'breaths' || column === 'breathing_rate') {
                                return `${columnDisplayName}: ${context.raw} 次/分钟`;
                            } else if (column === 'temperature') {
                                return `${columnDisplayName}: ${context.raw} °C`;
                            } else if (column === 'humidity') {
                                return `${columnDisplayName}: ${context.raw} %`;
                            } else if (column === 'ppm0' || column === 'ppm1') {
                                return `${columnDisplayName}: ${context.raw} ppm`;
                            }
                            return `${columnDisplayName}: ${context.raw}`;
                        }
                    }
                },
                legend: {
                    display: true,
                    position: 'top'
                }
            }
        }
    });
    
    // 存储图表实例以便后续销毁
    if (!window.chartInstances) {
        window.chartInstances = {};
    }
    window.chartInstances[canvasId] = newChart;
}

// 生成模拟数据函数（当后端数据不存在时使用）
function simulateData(column, targetData) {
    if (!targetData || !targetData.x_values) return;
    
    const xValues = targetData.x_values;
    const length = xValues.length;
    const simulatedData = [];
    
    // 根据不同指标生成不同范围的模拟数据
    if (column === 'heart_rate' || column === 'heart') {
        // 心率一般在60-100之间
        const baseValue = 75;
        for (let i = 0; i < length; i++) {
            // 添加一些波动
            simulatedData.push(baseValue + Math.sin(i/10) * 15 + Math.random() * 5);
        }
        
        // 将模拟数据添加到目标数据中
        if (column === 'heart_rate') {
            targetData['heart_rate'] = simulatedData;
        } else {
            targetData['heart'] = simulatedData;
        }
    } else if (column === 'breathing_rate' || column === 'breaths') {
        // 呼吸频率一般在12-20之间
        const baseValue = 16;
        for (let i = 0; i < length; i++) {
            // 添加一些波动
            simulatedData.push(baseValue + Math.sin(i/20) * 4 + Math.random() * 2);
        }
        
        // 将模拟数据添加到目标数据中
        if (column === 'breathing_rate') {
            targetData['breathing_rate'] = simulatedData;
        } else {
            targetData['breaths'] = simulatedData;
        }
    }
}

// 获取列的显示名称
function getColumnDisplayName(column) {
    // 先检查指标翻译对象
    if (chartData && chartData.metric_translations && chartData.metric_translations[column]) {
        return chartData.metric_translations[column];
    }
    
    // 默认翻译
    switch(column) {
        case 'ear': return 'EAR值';
        case 'mar': return 'MAR值';
        case 'fatigue_value': return '疲劳指数';
        case 'frame_index': return '帧序号';
        case 'timestamp': return '时间戳';
        case 'heart_rate': 
        case 'heart': return '心率';
        case 'breathing_rate': 
        case 'breaths': return '呼吸频率';
        case 'shoulders': return '肩膀姿势';
        case 'head': return '头部姿势';
        case 'temperature': return '温度';
        case 'humidity': return '湿度';
        case 'ppm0': return '烟雾浓度';
        case 'ppm1': return '有害气体';
        default: return column;
    }
}

// 添加更新标签页滑块位置的函数
function updateTabSlider(tabIndex) {
    const tabsContainer = document.querySelector('.analysis-tabs');
    
    if (tabIndex === 0) {
        // 第一个标签页，滑块在左侧
        tabsContainer.style.setProperty('--slider-left', '5px');
        tabsContainer.style.setProperty('--slider-width', 'calc(50% - 5px)');
    } else if (tabIndex === 1) {
        // 第二个标签页，滑块在右侧
        tabsContainer.style.setProperty('--slider-left', 'calc(50% + 5px)');
        tabsContainer.style.setProperty('--slider-width', 'calc(50% - 10px)');
    }
}

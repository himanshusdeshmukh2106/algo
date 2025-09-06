/**
 * NIFTY 50 Trading System - Frontend Application
 * 
 * This file contains the main JavaScript application for the trading system
 * including WebSocket communication, UI management, and real-time updates.
 */

class TradingSystemApp {
    constructor() {
        this.websocket = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectDelay = 1000;
        this.isConnected = false;
        this.clientId = this.generateClientId();
        
        // Data storage
        this.data = {
            positions: [],
            signals: [],
            patterns: [],
            systemStatus: {},
            marketData: {},
            candleData: {},  // Store 1-minute candles
            logs: []
        };
        
        // Chart instance
        this.chart = null;
        this.chartSeries = null;
        
        // UI state
        this.currentTab = 'dashboard';
        this.selectedSymbol = null;
        
        // Initialize the application
        this.init();
    }
    
    /**
     * Initialize the application
     */
    init() {
        this.setupEventListeners();
        this.initializeWebSocket();
        this.startSystemTimeUpdate();
        this.loadInitialData();
        
        // Hide loading screen and show app
        setTimeout(() => {
            document.getElementById('loading-screen').style.display = 'none';
            document.getElementById('app').style.display = 'block';
        }, 1000);
    }
    
    /**
     * Generate a unique client ID
     */
    generateClientId() {
        return 'client_' + Math.random().toString(36).substr(2, 9) + '_' + Date.now();
    }
    
    /**
     * Setup event listeners for UI interactions
     */
    setupEventListeners() {
        // Tab navigation
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                this.switchTab(e.target.dataset.tab);
            });
        });
        
        // Trading controls
        document.getElementById('start-trading')?.addEventListener('click', () => {
            this.startTrading();
        });
        
        document.getElementById('stop-trading')?.addEventListener('click', () => {
            this.stopTrading();
        });
        
        document.getElementById('emergency-stop')?.addEventListener('click', () => {
            this.emergencyStop();
        });
        
        // Manual trading
        document.getElementById('simulate-trade')?.addEventListener('click', () => {
            this.simulateTrade();
        });
        
        document.getElementById('execute-trade')?.addEventListener('click', () => {
            this.executeTrade();
        });
        
        // Position management
        document.getElementById('close-all-positions')?.addEventListener('click', () => {
            this.closeAllPositions();
        });
        
        document.getElementById('refresh-positions')?.addEventListener('click', () => {
            this.refreshPositions();
        });
        
        // Symbol selector
        document.getElementById('symbol-selector')?.addEventListener('change', (e) => {
            this.selectSymbol(e.target.value);
        });
        
        // Pattern scanning
        document.getElementById('scan-patterns')?.addEventListener('click', () => {
            this.scanPatterns();
        });
        
        // Modal controls
        document.getElementById('modal-cancel')?.addEventListener('click', () => {
            this.hideModal();
        });
        
        document.getElementById('modal-confirm')?.addEventListener('click', () => {
            this.confirmModalAction();
        });
        
        document.querySelector('.modal-close')?.addEventListener('click', () => {
            this.hideModal();
        });
        
        // Chart fullscreen
        document.getElementById('fullscreen-chart')?.addEventListener('click', () => {
            this.toggleChartFullscreen();
        });
        
        // Zerodha authentication controls
        document.getElementById('zerodha-login')?.addEventListener('click', () => {
            this.zerodhaLogin();
        });
        
        document.getElementById('zerodha-logout')?.addEventListener('click', () => {
            this.zerodhaLogout();
        });
        
        document.getElementById('zerodha-refresh')?.addEventListener('click', () => {
            this.refreshZerodhaStatus();
        });
    }
    
    /**
     * Initialize WebSocket connection
     */
    initializeWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws?client_id=${this.clientId}`;
        
        try {
            this.websocket = new WebSocket(wsUrl);
            
            this.websocket.onopen = (event) => {
                console.log('WebSocket connected');
                this.isConnected = true;
                this.reconnectAttempts = 0;
                this.updateConnectionStatus('connected');
                
                // Subscribe to all message types
                this.subscribe('all');
            };
            
            this.websocket.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    this.handleWebSocketMessage(message);
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };
            
            this.websocket.onclose = (event) => {
                console.log('WebSocket disconnected');
                this.isConnected = false;
                this.updateConnectionStatus('disconnected');
                
                // Attempt to reconnect
                if (this.reconnectAttempts < this.maxReconnectAttempts) {
                    setTimeout(() => {
                        this.reconnectAttempts++;
                        this.updateConnectionStatus('connecting');
                        this.initializeWebSocket();
                    }, this.reconnectDelay * this.reconnectAttempts);
                }
            };
            
            this.websocket.onerror = (error) => {
                console.error('WebSocket error:', error);
                this.updateConnectionStatus('error');
            };
            
        } catch (error) {
            console.error('Failed to initialize WebSocket:', error);
            this.updateConnectionStatus('error');
        }
    }
    
    /**
     * Handle incoming WebSocket messages
     */
    handleWebSocketMessage(message) {
        switch (message.type) {
            case 'connection_status':
                this.handleConnectionStatus(message);
                break;
            case 'subscription_confirm':
                this.handleSubscriptionConfirm(message);
                break;
            case 'price_update':
                this.handlePriceUpdate(message);
                break;
            case 'candle_update':
                this.handleCandleUpdate(message);
                break;
            case 'signal_alert':
                this.handleSignalAlert(message);
                break;
            case 'trade_update':
                this.handleTradeUpdate(message);
                break;
            case 'pattern_update':
                this.handlePatternUpdate(message);
                break;
            case 'system_status':
                this.handleSystemStatus(message);
                break;
            case 'portfolio_update':
                this.handlePortfolioUpdate(message);
                break;
            case 'risk_alert':
                this.handleRiskAlert(message);
                break;
            case 'heartbeat':
                // Respond to heartbeat
                this.sendMessage({ type: 'heartbeat' });
                break;
            default:
                console.log('Unknown message type:', message.type);
        }
    }
    
    /**
     * Send message via WebSocket
     */
    sendMessage(message) {
        if (this.websocket && this.websocket.readyState === WebSocket.OPEN) {
            this.websocket.send(JSON.stringify(message));
        }
    }
    
    /**
     * Subscribe to message types
     */
    subscribe(subscriptionType) {
        this.sendMessage({
            type: 'subscribe',
            subscription: subscriptionType
        });
    }
    
    /**
     * Update connection status in UI
     */
    updateConnectionStatus(status) {
        const statusElement = document.getElementById('connection-status');
        const statusDot = statusElement.querySelector('.status-dot');
        const statusText = statusElement.querySelector('.status-text');
        
        statusDot.className = `status-dot ${status}`;
        
        switch (status) {
            case 'connected':
                statusText.textContent = 'Connected';
                break;
            case 'connecting':
                statusText.textContent = 'Connecting...';
                break;
            case 'disconnected':
                statusText.textContent = 'Disconnected';
                break;
            case 'error':
                statusText.textContent = 'Connection Error';
                break;
        }
    }
    
    /**
     * Handle connection status message
     */
    handleConnectionStatus(message) {
        console.log('Connection status:', message);
        if (message.status === 'connected') {
            this.showToast('Connected to trading system', 'success');
        }
    }
    
    /**
     * Handle subscription confirmation
     */
    handleSubscriptionConfirm(message) {
        console.log('Subscription confirmed:', message.subscription_type || message.subscription);
        const subscriptionType = message.subscription_type || message.subscription;
        this.showToast(`Subscribed to ${subscriptionType} updates`, 'success');
    }
    
    /**
     * Handle price update message
     */
    handlePriceUpdate(message) {
        this.data.marketData[message.symbol] = message.data;
        
        // Update chart if this symbol is selected
        if (this.selectedSymbol === message.symbol && this.chartSeries) {
            this.updateChart(message.data);
        }
        
        // Update any displayed prices
        this.updatePriceDisplays(message.symbol, message.data);
    }
    
    /**
     * Handle candle update message
     */
    handleCandleUpdate(message) {
        const symbol = message.symbol;
        const candle = message.candle;
        
        // Initialize candle data storage for symbol if not exists
        if (!this.data.candleData[symbol]) {
            this.data.candleData[symbol] = [];
        }
        
        // Add the new 1-minute candle
        this.data.candleData[symbol].push(candle);
        
        // Keep only last 500 candles to prevent memory issues
        if (this.data.candleData[symbol].length > 500) {
            this.data.candleData[symbol] = this.data.candleData[symbol].slice(-500);
        }
        
        // Update chart if this symbol is selected
        if (this.selectedSymbol === symbol && this.chartSeries) {
            this.updateChartWithCandle(candle);
        }
        
        // Update price displays with latest candle data
        this.updatePriceDisplays(symbol, {
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close,
            volume: candle.volume,
            timestamp: candle.timestamp,
            body_size_percent: candle.body_size_percent
        });
        
        console.log(`Received 1-min candle for ${symbol}: O:${candle.open} H:${candle.high} L:${candle.low} C:${candle.close}`);
    }
    
    /**
     * Handle signal alert message
     */
    handleSignalAlert(message) {
        this.data.signals.unshift(message.signal);
        this.updateSignalsList();
        this.showToast(`New ${message.signal.signal_type} signal for ${message.signal.symbol}`, 'info');
    }
    
    /**
     * Handle trade update message
     */
    handleTradeUpdate(message) {
        const trade = message.trade;
        const existingIndex = this.data.positions.findIndex(p => p.id === trade.id);
        
        if (existingIndex >= 0) {
            this.data.positions[existingIndex] = trade;
        } else {
            this.data.positions.push(trade);
        }
        
        this.updatePositionsTable();
        this.updateMetrics();
        
        this.showToast(`Trade ${trade.status}: ${trade.symbol}`, 'info');
    }
    
    /**
     * Handle pattern update message
     */
    handlePatternUpdate(message) {
        this.data.patterns.push(message.pattern);
        this.updatePatternsDisplay();
    }
    
    /**
     * Handle system status message
     */
    handleSystemStatus(message) {
        this.data.systemStatus = message.details || {};
        this.updateSystemStatus();
    }
    
    /**
     * Handle portfolio update message
     */
    handlePortfolioUpdate(message) {
        const portfolio = message.portfolio;
        this.updateMetrics(portfolio);
    }
    
    /**
     * Handle risk alert message
     */
    handleRiskAlert(message) {
        const alert = message.alert;
        this.showToast(`Risk Alert: ${alert.message}`, 'warning');
    }
    
    /**
     * Switch between tabs
     */
    switchTab(tabName) {
        // Update tab buttons
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.classList.remove('active');
        });
        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
        
        // Update tab content
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        document.getElementById(`${tabName}-tab`).classList.add('active');
        
        this.currentTab = tabName;
        
        // Load tab-specific data
        this.loadTabData(tabName);
    }
    
    /**
     * Load data for specific tab
     */
    async loadTabData(tabName) {
        switch (tabName) {
            case 'dashboard':
                await this.loadDashboardData();
                break;
            case 'trading':
                await this.loadTradingData();
                break;
            case 'positions':
                await this.loadPositionsData();
                break;
            case 'patterns':
                await this.loadPatternsData();
                break;
            case 'system':
                await this.loadSystemData();
                await this.loadZerodhaStatus();
                break;
        }
    }
    
    /**
     * Load initial data
     */
    async loadInitialData() {
        try {
            // Load NIFTY 50 symbols
            await this.loadSymbols();
            
            // Load dashboard data
            await this.loadDashboardData();
            
        } catch (error) {
            console.error('Error loading initial data:', error);
            this.showToast('Error loading initial data', 'error');
        }
    }
    
    /**
     * Load NIFTY 50 symbols
     */
    async loadSymbols() {
        try {
            // Complete NIFTY 50 symbols list (50 stocks)
            const symbols = [
                'RELIANCE', 'HDFCBANK', 'TCS', 'HCLTECH', 'ICICIBANK',
                'SBIN', 'HINDUNILVR', 'INFY', 'BHARTIARTL', 'KOTAKBANK',
                'ITC', 'LT', 'AXISBANK', 'BAJFINANCE', 'MARUTI',
                'ASIANPAINT', 'ONGC', 'NESTLEIND', 'TATASTEEL', 'ULTRACEMCO',
                'M&M', 'TITAN', 'BAJAJAUTO', 'NTPC', 'POWERGRID',
                'CIPLA', 'GRASIM', 'WIPRO', 'DRREDDY', 'COALINDIA',
                'HDFCLIFE', 'TATAMOTORS', 'BRITANNIA', 'EICHERMOT', 'SHREECEM',
                'BAJAJFINSV', 'ADANIPORTS', 'INDUSINDBK', 'HEROMOTOCO', 'TECHM',
                'UPL', 'SUNPHARMA', 'TATACONSUM', 'JSWSTEEL', 'HINDALCO', 
                'TATAPOWER', 'BPCL', 'DIVISLAB', 'APOLLOHOSP', 'SBILIFE'
            ];
            
            this.populateSymbolSelectors(symbols);
            
        } catch (error) {
            console.error('Error loading symbols:', error);
        }
    }
    
    /**
     * Populate symbol selector dropdowns
     */
    populateSymbolSelectors(symbols) {
        const selectors = [
            'symbol-selector',
            'manual-symbol',
            'pattern-symbol-filter'
        ];
        
        selectors.forEach(selectorId => {
            const selector = document.getElementById(selectorId);
            if (selector) {
                // Clear existing options (except first)
                while (selector.children.length > 1) {
                    selector.removeChild(selector.lastChild);
                }
                
                // Add symbol options
                symbols.forEach(symbol => {
                    const option = document.createElement('option');
                    option.value = symbol;
                    option.textContent = symbol;
                    selector.appendChild(option);
                });
            }
        });
    }
    
    /**
     * Load dashboard data
     */
    async loadDashboardData() {
        try {
            // Load strategy status
            const statusResponse = await fetch('/api/v1/strategy/status');
            const statusData = await statusResponse.json();
            
            // Load trading statistics
            const statsResponse = await fetch('/api/v1/trades/statistics');
            const statsData = await statsResponse.json();
            
            // Update metrics
            this.updateMetrics(statsData);
            
            // Update system status
            this.updateSystemStatus(statusData);
            
            // Initialize chart
            this.initializeChart();
            
        } catch (error) {
            console.error('Error loading dashboard data:', error);
        }
    }
    
    /**
     * Update metrics display
     */
    updateMetrics(data = {}) {
        const tradingStats = data.trading_stats || {};
        
        // Update metric values
        document.getElementById('total-pnl').textContent = 
            `₹${(tradingStats.total_pnl || 0).toFixed(2)}`;
        document.getElementById('active-positions').textContent = 
            data.current_positions?.count || this.data.positions.length || 0;
        document.getElementById('daily-trades').textContent = 
            tradingStats.total_trades || 0;
        document.getElementById('win-rate').textContent = 
            `${(tradingStats.win_rate || 0).toFixed(1)}%`;
        
        // Update change indicators
        const pnlChange = document.getElementById('pnl-change');
        if (pnlChange && tradingStats.total_pnl) {
            const changePercent = ((tradingStats.total_pnl / 100000) * 100).toFixed(2);
            pnlChange.textContent = `${changePercent >= 0 ? '+' : ''}${changePercent}%`;
            pnlChange.className = `metric-change ${changePercent >= 0 ? 'positive' : 'negative'}`;
        }
    }
    
    /**
     * Update system status display
     */
    updateSystemStatus(data = {}) {
        // Update trading status
        const tradingStatus = document.getElementById('trading-status');
        if (tradingStatus) {
            tradingStatus.textContent = data.strategy_enabled ? 'Active' : 'Stopped';
            tradingStatus.className = `status-value ${data.strategy_enabled ? 'text-success' : 'text-danger'}`;
        }
        
        // Update other status indicators
        document.getElementById('risk-status').textContent = 'Active';
        document.getElementById('data-status').textContent = this.isConnected ? 'Connected' : 'Disconnected';
        document.getElementById('patterns-count').textContent = data.patterns?.total_active || 0;
    }
    
    /**
     * Initialize chart
     */
    initializeChart() {
        const chartContainer = document.getElementById('main-chart');
        if (!chartContainer || this.chart) return;
        
        // Check if LightweightCharts is available
        if (typeof LightweightCharts === 'undefined') {
            console.warn('LightweightCharts library not loaded, using fallback chart');
            this.initializeFallbackChart(chartContainer);
            return;
        }
        
        try {
            this.chart = LightweightCharts.createChart(chartContainer, {
                width: chartContainer.clientWidth,
                height: 400,
                layout: {
                    backgroundColor: '#ffffff',
                    textColor: '#1e293b',
                },
                grid: {
                    vertLines: {
                        color: '#e2e8f0',
                    },
                    horzLines: {
                        color: '#e2e8f0',
                    },
                },
                crosshair: {
                    mode: LightweightCharts.CrosshairMode.Normal,
                },
                rightPriceScale: {
                    borderColor: '#e2e8f0',
                },
                timeScale: {
                    borderColor: '#e2e8f0',
                },
            });
            
            // Try to add candlestick series with error handling
            try {
                if (this.chart && typeof this.chart.addCandlestickSeries === 'function') {
                    this.chartSeries = this.chart.addCandlestickSeries({
                        upColor: '#10b981',
                        downColor: '#ef4444',
                        borderDownColor: '#ef4444',
                        borderUpColor: '#10b981',
                        wickDownColor: '#ef4444',
                        wickUpColor: '#10b981',
                    });
                } else {
                    throw new Error('addCandlestickSeries method not available');
                }
            } catch (seriesError) {
                console.error('Error adding candlestick series:', seriesError);
                // Try alternative series type
                if (this.chart && typeof this.chart.addLineSeries === 'function') {
                    this.chartSeries = this.chart.addLineSeries({
                        color: '#10b981',
                        lineWidth: 2,
                    });
                    console.log('Using line series as fallback');
                }
            }
            
            // Handle window resize
            window.addEventListener('resize', () => {
                if (this.chart) {
                    this.chart.applyOptions({ width: chartContainer.clientWidth });
                }
            });
            
        } catch (error) {
            console.error('Error initializing chart:', error);
            this.initializeFallbackChart(chartContainer);
        }
    }
    
    /**
     * Initialize fallback chart when LightweightCharts is not available
     */
    initializeFallbackChart(container) {
        container.innerHTML = `
            <div class="fallback-chart">
                <h3>Chart Unavailable</h3>
                <p>Chart library not loaded. Please refresh the page.</p>
                <div class="chart-placeholder">
                    <div class="placeholder-text">📊 Chart will appear here when data is available</div>
                </div>
            </div>
        `;
        
        // Add some basic styling
        const style = document.createElement('style');
        style.textContent = `
            .fallback-chart {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                height: 400px;
                border: 1px solid #ddd;
                border-radius: 8px;
                background: #f8f9fa;
            }
            .chart-placeholder {
                margin-top: 20px;
                padding: 20px;
                border: 2px dashed #ccc;
                border-radius: 8px;
                text-align: center;
            }
        `;
        document.head.appendChild(style);
    }
    
    /**
     * Initialize chart with historical candles
     */
    initializeChartWithCandles(symbol, candles) {
        // First initialize the chart if not already done
        if (!this.chart) {
            this.initializeChart();
        }
        
        if (!this.chartSeries || !candles || candles.length === 0) {
            return;
        }
        
        try {
            // Convert candle data to chart format
            const chartData = candles.map(candle => {
                let timestamp;
                if (typeof candle.timestamp === 'string') {
                    timestamp = new Date(candle.timestamp).getTime() / 1000;
                } else {
                    timestamp = candle.timestamp.getTime() / 1000;
                }
                
                return {
                    time: timestamp,
                    open: parseFloat(candle.open),
                    high: parseFloat(candle.high),
                    low: parseFloat(candle.low),
                    close: parseFloat(candle.close)
                };
            }).sort((a, b) => a.time - b.time); // Sort by time
            
            // Set the data to the chart series
            this.chartSeries.setData(chartData);
            
            console.log(`Initialized chart with ${chartData.length} candles for ${symbol}`);
            
        } catch (error) {
            console.error('Error initializing chart with candles:', error);
        }
    }
    
    /**
     * Select symbol and load its data
     */
    async selectSymbol(symbol) {
        if (!symbol) return;
        
        this.selectedSymbol = symbol;
        document.getElementById('chart-title').textContent = `${symbol} - 1 Minute Chart`;
        
        try {
            // Load candle data for the symbol
            const response = await fetch(`/api/v1/system/candles/${symbol}?count=200`);
            const data = await response.json();
            
            if (data.candles && data.candles.length > 0) {
                // Store candle data
                this.data.candleData[symbol] = data.candles;
                
                // Initialize/update chart with historical candles
                this.initializeChartWithCandles(symbol, data.candles);
                
                console.log(`Loaded ${data.candles.length} candles for ${symbol}`);
            } else {
                console.log(`No candle data available for ${symbol}`);
                // Initialize empty chart
                this.initializeChart();
            }
            
        } catch (error) {
            console.error(`Error loading candle data for ${symbol}:`, error);
            this.showToast(`Error loading data for ${symbol}`, 'error');
            // Initialize empty chart on error
            this.initializeChart();
        }
    }
    
    /**
     * Update chart with new data
     */
    updateChart(candleData) {
        if (!this.chartSeries) return;
        
        try {
            const timestamp = new Date(candleData.timestamp).getTime() / 1000;
            
            // Handle both candlestick and line series
            if (this.chartSeries.update) {
                if (candleData.open !== undefined && candleData.high !== undefined && 
                    candleData.low !== undefined && candleData.close !== undefined) {
                    // Candlestick data
                    const chartData = {
                        time: timestamp,
                        open: candleData.open,
                        high: candleData.high,
                        low: candleData.low,
                        close: candleData.close
                    };
                    this.chartSeries.update(chartData);
                } else {
                    // Line series fallback - use close price
                    const lineData = {
                        time: timestamp,
                        value: candleData.close || candleData.price || 0
                    };
                    this.chartSeries.update(lineData);
                }
            }
        } catch (error) {
            console.error('Error updating chart:', error);
        }
    }
    
    /**
     * Update chart with completed 1-minute candle
     */
    updateChartWithCandle(candle) {
        if (!this.chartSeries) return;
        
        try {
            // Parse timestamp if it's a string
            let timestamp;
            if (typeof candle.timestamp === 'string') {
                timestamp = new Date(candle.timestamp).getTime() / 1000;
            } else {
                timestamp = candle.timestamp.getTime() / 1000;
            }
            
            // Create chart data from the 1-minute candle
            const chartData = {
                time: timestamp,
                open: parseFloat(candle.open),
                high: parseFloat(candle.high),
                low: parseFloat(candle.low),
                close: parseFloat(candle.close)
            };
            
            // Update the chart series
            this.chartSeries.update(chartData);
            
            // Log for debugging
            console.log(`Updated chart with 1-min candle for ${candle.symbol}:`, chartData);
            
        } catch (error) {
            console.error('Error updating chart with candle:', error, candle);
        }
    }
    
    /**
     * Start trading
     */
    async startTrading() {
        try {
            const response = await fetch('/api/v1/system/trading/start', {
                method: 'POST'
            });
            
            if (response.ok) {
                this.showToast('Trading started successfully', 'success');
            } else {
                throw new Error('Failed to start trading');
            }
        } catch (error) {
            console.error('Error starting trading:', error);
            this.showToast('Error starting trading', 'error');
        }
    }
    
    /**
     * Stop trading
     */
    async stopTrading() {
        try {
            const response = await fetch('/api/v1/system/trading/stop', {
                method: 'POST'
            });
            
            if (response.ok) {
                this.showToast('Trading stopped successfully', 'success');
            } else {
                throw new Error('Failed to stop trading');
            }
        } catch (error) {
            console.error('Error stopping trading:', error);
            this.showToast('Error stopping trading', 'error');
        }
    }
    
    /**
     * Emergency stop
     */
    async emergencyStop() {
        this.showModal(
            'Emergency Stop',
            'This will immediately close all positions and halt trading. Are you sure?',
            async () => {
                try {
                    const response = await fetch('/api/v1/system/trading/emergency-stop', {
                        method: 'POST'
                    });
                    
                    if (response.ok) {
                        this.showToast('Emergency stop activated', 'warning');
                    } else {
                        throw new Error('Failed to activate emergency stop');
                    }
                } catch (error) {
                    console.error('Error activating emergency stop:', error);
                    this.showToast('Error activating emergency stop', 'error');
                }
            }
        );
    }
    
    /**
     * Show modal dialog
     */
    showModal(title, message, confirmCallback) {
        document.getElementById('modal-title').textContent = title;
        document.getElementById('modal-message').textContent = message;
        document.getElementById('modal-overlay').classList.add('active');
        
        this.modalConfirmCallback = confirmCallback;
    }
    
    /**
     * Hide modal dialog
     */
    hideModal() {
        document.getElementById('modal-overlay').classList.remove('active');
        this.modalConfirmCallback = null;
    }
    
    /**
     * Confirm modal action
     */
    confirmModalAction() {
        if (this.modalConfirmCallback) {
            this.modalConfirmCallback();
        }
        this.hideModal();
    }
    
    /**
     * Show toast notification
     */
    showToast(message, type = 'info') {
        const toastContainer = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-message">${message}</div>
        `;
        
        toastContainer.appendChild(toast);
        
        // Auto remove after 5 seconds
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 5000);
    }
    
    /**
     * Start system time update
     */
    startSystemTimeUpdate() {
        const updateTime = () => {
            const now = new Date();
            const timeString = now.toLocaleTimeString('en-IN', {
                timeZone: 'Asia/Kolkata',
                hour12: false
            });
            
            document.getElementById('system-time').textContent = timeString;
            
            // Update market status based on time
            const hour = now.getHours();
            const minute = now.getMinutes();
            const currentTime = hour * 60 + minute;
            const marketOpen = 9 * 60 + 15; // 9:15 AM
            const marketClose = 15 * 60 + 30; // 3:30 PM
            
            const marketStatus = document.getElementById('market-status');
            const marketIndicator = marketStatus.querySelector('.market-indicator');
            const marketText = marketStatus.querySelector('.market-text');
            
            if (currentTime >= marketOpen && currentTime <= marketClose) {
                marketIndicator.classList.add('open');
                marketText.textContent = 'Market Open';
            } else {
                marketIndicator.classList.remove('open');
                marketText.textContent = 'Market Closed';
            }
        };
        
        updateTime();
        setInterval(updateTime, 1000);
    }
    
    /**
     * Update positions table
     */
    updatePositionsTable() {
        const tbody = document.getElementById('positions-tbody');
        if (!tbody) return;
        
        if (this.data.positions.length === 0) {
            tbody.innerHTML = '<tr class="no-data-row"><td colspan="9">No active positions</td></tr>';
            return;
        }
        
        tbody.innerHTML = this.data.positions.map(position => `
            <tr>
                <td>${position.symbol}</td>
                <td>${position.trade_type}</td>
                <td>₹${position.entry_price.toFixed(2)}</td>
                <td>₹${position.current_price?.toFixed(2) || position.entry_price.toFixed(2)}</td>
                <td>₹${position.stop_loss.toFixed(2)}</td>
                <td>₹${position.target.toFixed(2)}</td>
                <td>${position.quantity}</td>
                <td class="${position.unrealized_pnl >= 0 ? 'text-success' : 'text-danger'}">
                    ₹${position.unrealized_pnl?.toFixed(2) || '0.00'}
                </td>
                <td>
                    <button class="btn btn-sm btn-warning" onclick="app.closePosition('${position.id}')">Close</button>
                </td>
            </tr>
        `).join('');
    }
    
    /**
     * Update signals list
     */
    updateSignalsList() {
        const signalsList = document.getElementById('signals-list');
        if (!signalsList) return;
        
        if (this.data.signals.length === 0) {
            signalsList.innerHTML = '<div class="no-data">No recent signals</div>';
            return;
        }
        
        signalsList.innerHTML = this.data.signals.slice(0, 10).map(signal => `
            <div class="signal-item">
                <div class="signal-header">
                    <strong>${signal.symbol}</strong>
                    <span class="signal-type ${signal.signal_type.toLowerCase()}">${signal.signal_type}</span>
                </div>
                <div class="signal-details">
                    Entry: ₹${signal.entry_price.toFixed(2)} | 
                    SL: ₹${signal.stop_loss.toFixed(2)} | 
                    Target: ₹${signal.target.toFixed(2)}
                </div>
                <div class="signal-time">${new Date(signal.generated_at).toLocaleTimeString()}</div>
            </div>
        `).join('');
    }
    
    /**
     * Close a specific position
     */
    async closePosition(tradeId) {
        try {
            const response = await fetch(`/api/v1/trades/${tradeId}/close`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    exit_reason: 'MANUAL_CLOSE'
                })
            });
            
            if (response.ok) {
                this.showToast('Position closed successfully', 'success');
                this.refreshPositions();
            } else {
                throw new Error('Failed to close position');
            }
        } catch (error) {
            console.error('Error closing position:', error);
            this.showToast('Error closing position', 'error');
        }
    }
    
    /**
     * Refresh positions data
     */
    async refreshPositions() {
        try {
            const response = await fetch('/api/v1/trades/active');
            const data = await response.json();
            
            this.data.positions = data.active_trades || [];
            this.updatePositionsTable();
            this.updateMetrics();
            
        } catch (error) {
            console.error('Error refreshing positions:', error);
            this.showToast('Error refreshing positions', 'error');
        }
    }
    
    /**
     * Load more tab-specific methods as needed...
     */
    async loadTradingData() {
        // Load trading-specific data
    }
    
    async loadPositionsData() {
        await this.refreshPositions();
    }
    
    async loadPatternsData() {
        // Load patterns data
    }
    
    async loadSystemData() {
        // Load system data
    }
    
    // Additional methods for manual trading, pattern scanning, etc.
    async simulateTrade() {
        // Implement trade simulation
        this.showToast('Trade simulation not implemented yet', 'info');
    }
    
    async executeTrade() {
        // Implement manual trade execution
        this.showToast('Manual trade execution not implemented yet', 'info');
    }
    
    async closeAllPositions() {
        // Implement close all positions
        this.showToast('Close all positions not implemented yet', 'info');
    }
    
    async scanPatterns() {
        // Implement pattern scanning
        this.showToast('Pattern scanning not implemented yet', 'info');
    }
    
    toggleChartFullscreen() {
        // Implement chart fullscreen toggle
        this.showToast('Chart fullscreen not implemented yet', 'info');
    }
    
    updatePriceDisplays(symbol, data) {
        // Update any price displays in the UI
    }
    
    updatePatternsDisplay() {
        // Update patterns display
    }
    
    /**
     * Zerodha Authentication Methods
     */
    
    /**
     * Load Zerodha authentication status
     */
    async loadZerodhaStatus() {
        try {
            const response = await fetch('/api/v1/zerodha/status');
            const data = await response.json();
            
            this.updateZerodhaStatus(data.integration_status);
            
        } catch (error) {
            console.error('Error loading Zerodha status:', error);
            this.updateZerodhaStatus({ 
                initialized: false, 
                error: 'Failed to load status' 
            });
        }
    }
    
    /**
     * Update Zerodha status display
     */
    updateZerodhaStatus(status) {
        const statusElement = document.getElementById('zerodha-auth-status');
        const controlsElement = document.getElementById('zerodha-auth-controls');
        const infoElement = document.getElementById('zerodha-auth-info');
        const loginBtn = document.getElementById('zerodha-login');
        const logoutBtn = document.getElementById('zerodha-logout');
        
        if (status.initialized && status.authenticated) {
            // Authenticated state
            statusElement.className = 'auth-status authenticated';
            statusElement.innerHTML = `
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="color: var(--success-color); font-weight: 500;">✓ Connected to Zerodha</span>
                    <span style="font-size: 0.875rem; color: var(--text-secondary);">Integration Active</span>
                </div>
            `;
            
            loginBtn.style.display = 'none';
            logoutBtn.style.display = 'inline-block';
            
            // Show user info
            infoElement.innerHTML = `
                <div class="auth-detail">
                    <span class="auth-label">User ID:</span>
                    <span class="auth-value">${status.user_id || 'N/A'}</span>
                </div>
                <div class="auth-detail">
                    <span class="auth-label">Status:</span>
                    <span class="auth-value" style="color: var(--success-color);">Active</span>
                </div>
                <div class="auth-detail">
                    <span class="auth-label">Paper Trading:</span>
                    <span class="auth-value">${status.paper_trading ? 'Enabled' : 'Disabled'}</span>
                </div>
                <div class="auth-detail">
                    <span class="auth-label">Last Check:</span>
                    <span class="auth-value">${new Date().toLocaleTimeString()}</span>
                </div>
            `;
            
        } else {
            // Not authenticated state
            statusElement.className = 'auth-status not-authenticated';
            statusElement.innerHTML = `
                <div style="display: flex; align-items: center; gap: 8px;">
                    <span style="color: var(--danger-color); font-weight: 500;">✗ Not Connected</span>
                    <span style="font-size: 0.875rem; color: var(--text-secondary);">Login Required</span>
                </div>
            `;
            
            loginBtn.style.display = 'inline-block';
            logoutBtn.style.display = 'none';
            
            // Show login info
            infoElement.innerHTML = `
                <div class="no-data">Please login with Zerodha to enable trading features</div>
            `;
        }
        
        if (status.error) {
            statusElement.innerHTML += `
                <div style="margin-top: 8px; padding: 8px; background: var(--bg-tertiary); border-radius: 4px; font-size: 0.875rem; color: var(--danger-color);">
                    Error: ${status.error}
                </div>
            `;
        }
    }
    
    /**
     * Login with Zerodha
     */
    async zerodhaLogin() {
        try {
            // Get login URL from server
            const response = await fetch('/api/v1/zerodha/login-url');
            const data = await response.json();
            
            if (data.status === 'success') {
                // Open Zerodha login in new window
                window.open(data.login_url, 'zerodha-login', 'width=600,height=700,scrollbars=yes,resizable=yes');
                
                this.showToast('Redirecting to Zerodha for authentication...', 'info');
                
                // Set up listener for successful login
                this.setupLoginListener();
            } else {
                throw new Error(data.detail || 'Failed to get login URL');
            }
            
        } catch (error) {
            console.error('Error initiating Zerodha login:', error);
            this.showToast('Failed to initiate Zerodha login', 'error');
        }
    }
    
    /**
     * Setup listener for successful login callback
     */
    setupLoginListener() {
        // Poll for authentication status
        const checkAuth = async () => {
            try {
                const response = await fetch('/api/v1/zerodha/status');
                const data = await response.json();
                
                if (data.integration_status?.authenticated) {
                    this.showToast('Successfully authenticated with Zerodha!', 'success');
                    await this.loadZerodhaStatus();
                    clearInterval(this.authCheckInterval);
                    this.authCheckInterval = null;
                }
            } catch (error) {
                console.error('Error checking auth status:', error);
            }
        };
        
        // Check every 3 seconds for up to 2 minutes
        this.authCheckInterval = setInterval(checkAuth, 3000);
        
        // Stop checking after 2 minutes
        setTimeout(() => {
            if (this.authCheckInterval) {
                clearInterval(this.authCheckInterval);
                this.authCheckInterval = null;
            }
        }, 120000);
    }
    
    /**
     * Logout from Zerodha
     */
    async zerodhaLogout() {
        this.showModal(
            'Confirm Logout',
            'Are you sure you want to logout from Zerodha? This will disable all trading features.',
            async () => {
                try {
                    const response = await fetch('/api/v1/zerodha/logout', {
                        method: 'POST'
                    });
                    
                    if (response.ok) {
                        this.showToast('Successfully logged out from Zerodha', 'success');
                        await this.loadZerodhaStatus();
                    } else {
                        throw new Error('Logout request failed');
                    }
                    
                } catch (error) {
                    console.error('Error logging out:', error);
                    this.showToast('Failed to logout from Zerodha', 'error');
                }
            }
        );
    }
    
    /**
     * Refresh Zerodha status
     */
    async refreshZerodhaStatus() {
        const refreshBtn = document.getElementById('zerodha-refresh');
        const originalText = refreshBtn.textContent;
        
        refreshBtn.textContent = 'Refreshing...';
        refreshBtn.disabled = true;
        
        try {
            await this.loadZerodhaStatus();
            this.showToast('Zerodha status refreshed', 'success');
        } catch (error) {
            console.error('Error refreshing status:', error);
            this.showToast('Failed to refresh status', 'error');
        } finally {
            refreshBtn.textContent = originalText;
            refreshBtn.disabled = false;
        }
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.app = new TradingSystemApp();
});

// Handle page visibility changes
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        // Page is hidden, reduce update frequency
    } else {
        // Page is visible, resume normal updates
        if (window.app && !window.app.isConnected) {
            window.app.initializeWebSocket();
        }
    }
});

// Handle beforeunload to cleanup WebSocket
window.addEventListener('beforeunload', () => {
    if (window.app && window.app.websocket) {
        window.app.websocket.close();
    }
});
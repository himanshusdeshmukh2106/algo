class TradingApp {
    constructor() {
        this.ws = null;
        this.isConnected = false;
        this.isConnecting = false;
        this.charts = new Map(); // Store charts for each trade
        this.activeTrades = [];
        this.statistics = {
            active_trades: 0,
            todays_trades: 0,
            win_rate: 0,
            total_pnl: 0
        };
        
        this.initializeElements();
        this.bindEvents();
    }

    initializeElements() {
        this.statusDot = document.getElementById('status-dot');
        this.connectionText = document.getElementById('connection-text');
        this.connectBtn = document.getElementById('connect-btn');
        this.activeTradesContainer = document.getElementById('active-trades-container');
        
        // Statistics elements
        this.activeTradesCount = document.getElementById('active-trades-count');
        this.todaysTradesCount = document.getElementById('todays-trades-count');
        this.winRatePercent = document.getElementById('win-rate-percent');
        this.totalPnl = document.getElementById('total-pnl');
        
        this.toastContainer = document.getElementById('toast-container');
    }

    bindEvents() {
        window.toggleConnection = () => this.toggleConnection();
    }

    toggleConnection() {
        if (this.isConnected) {
            this.disconnect();
        } else {
            // First connect to WebSocket, then handle Zerodha authentication
            this.connect();
        }
    }

    async initiateZerodhaAuth() {
        try {
            this.showToast('Initiating Zerodha authentication...', 'info');
            
            // Get login URL from server
            const response = await fetch('/api/v1/zerodha/login-url');
            const data = await response.json();
            
            if (data.status === 'success') {
                // Open Zerodha login in new window
                const loginWindow = window.open(
                    data.login_url, 
                    'zerodha-login', 
                    'width=600,height=700,scrollbars=yes,resizable=yes'
                );
                
                this.showToast('Complete Zerodha authentication in the popup window', 'info');
                
                // Set up listener for successful login
                this.setupZerodhaLoginListener(loginWindow);
            } else {
                throw new Error(data.detail || 'Failed to get login URL');
            }
            
        } catch (error) {
            console.error('Error initiating Zerodha login:', error);
            this.showToast('Failed to initiate Zerodha authentication: ' + error.message, 'error');
        }
    }

    setupZerodhaLoginListener(loginWindow) {
        // Check if login window is closed or authentication is successful
        const checkAuthInterval = setInterval(async () => {
            try {
                // Check if window is closed
                if (loginWindow.closed) {
                    clearInterval(checkAuthInterval);
                    this.showToast('Zerodha authentication window closed', 'warning');
                    return;
                }
                
                // Check authentication status
                const response = await fetch('/api/v1/zerodha/status');
                const data = await response.json();
                
                if (data.status === 'success' && data.authenticated) {
                    clearInterval(checkAuthInterval);
                    loginWindow.close();
                    this.showToast('Zerodha authentication successful!', 'success');
                    
                    // Update UI to show connected status
                    this.updateZerodhaStatus(data);
                }
                
            } catch (error) {
                console.error('Error checking auth status:', error);
            }
        }, 2000); // Check every 2 seconds
        
        // Clear interval after 5 minutes to prevent endless polling
        setTimeout(() => {
            clearInterval(checkAuthInterval);
            if (!loginWindow.closed) {
                loginWindow.close();
            }
        }, 300000); // 5 minutes timeout
    }

    updateZerodhaStatus(status) {
        // Update connection status to show Zerodha is connected
        if (status.authenticated) {
            this.connectBtn.textContent = 'Connected to Zerodha';
            this.connectBtn.style.backgroundColor = '#4CAF50';
            this.connectBtn.disabled = false;
            
            // Add a secondary button for disconnecting from Zerodha
            if (!document.getElementById('zerodha-disconnect-btn')) {
                const disconnectBtn = document.createElement('button');
                disconnectBtn.id = 'zerodha-disconnect-btn';
                disconnectBtn.className = 'connect-btn';
                disconnectBtn.textContent = 'Disconnect Zerodha';
                disconnectBtn.style.backgroundColor = '#ff4444';
                disconnectBtn.style.marginLeft = '10px';
                disconnectBtn.onclick = () => this.disconnectZerodha();
                
                this.connectBtn.parentNode.appendChild(disconnectBtn);
            }
        }
    }

    async disconnectZerodha() {
        try {
            const response = await fetch('/api/v1/zerodha/logout', { method: 'POST' });
            const data = await response.json();
            
            if (data.status === 'success') {
                this.showToast('Disconnected from Zerodha', 'success');
                
                // Reset UI
                this.connectBtn.textContent = 'Connect to Zerodha';
                this.connectBtn.style.backgroundColor = '#4CAF50';
                
                // Remove disconnect button
                const disconnectBtn = document.getElementById('zerodha-disconnect-btn');
                if (disconnectBtn) {
                    disconnectBtn.remove();
                }
            }
        } catch (error) {
            console.error('Error disconnecting from Zerodha:', error);
            this.showToast('Failed to disconnect from Zerodha: ' + error.message, 'error');
        }
    }

    connect() {
        if (this.isConnecting || this.isConnected) return;

        this.isConnecting = true;
        this.updateConnectionStatus('connecting', 'Connecting...');
        this.connectBtn.disabled = true;

        try {
            const wsUrl = `ws://${window.location.host}/ws`;
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                this.isConnected = true;
                this.isConnecting = false;
                this.updateConnectionStatus('connected', 'Connected');
                this.connectBtn.textContent = 'Connected to System';
                this.connectBtn.disabled = false;
                this.showToast('Connected to trading system', 'success');
                
                // Request initial data
                this.requestInitialData();
                
                // Check Zerodha authentication status
                this.checkZerodhaAuth();
            };

            this.ws.onmessage = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    this.handleMessage(message);
                } catch (error) {
                    console.error('Error parsing WebSocket message:', error);
                }
            };

            this.ws.onclose = () => {
                this.isConnected = false;
                this.isConnecting = false;
                this.updateConnectionStatus('disconnected', 'Disconnected');
                this.connectBtn.textContent = 'Connect';
                this.connectBtn.disabled = false;
                this.showToast('Disconnected from trading system', 'error');
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket error:', error);
                this.isConnecting = false;
                this.updateConnectionStatus('disconnected', 'Connection Failed');
                this.connectBtn.disabled = false;
                this.showToast('Connection failed', 'error');
            };

        } catch (error) {
            console.error('Error creating WebSocket connection:', error);
            this.isConnecting = false;
            this.updateConnectionStatus('disconnected', 'Connection Failed');
            this.connectBtn.disabled = false;
            this.showToast('Connection failed', 'error');
        }
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
        }
        this.isConnected = false;
        this.isConnecting = false;
        this.updateConnectionStatus('disconnected', 'Disconnected');
        this.connectBtn.textContent = 'Connect to System';
        this.connectBtn.disabled = false;
    }

    updateConnectionStatus(status, text) {
        this.statusDot.className = `status-dot ${status}`;
        this.connectionText.textContent = text;
    }

    requestInitialData() {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            // Request statistics
            this.ws.send(JSON.stringify({
                type: 'subscribe',
                subscription_type: 'statistics'
            }));
            
            // Request active trades
            this.ws.send(JSON.stringify({
                type: 'subscribe',
                subscription_type: 'trades'
            }));
        }
    }

    handleMessage(message) {
        switch (message.type) {
            case 'connection_status':
                this.handleConnectionStatus(message);
                break;
            case 'statistics':
                this.updateStatistics(message.data);
                break;
            case 'trades':
                this.updateActiveTrades(message.data);
                break;
            case 'trade_update':
                this.handleTradeUpdate(message.data);
                break;
            case 'price_update':
                this.handlePriceUpdate(message.data);
                break;
            case 'subscription_confirm':
                console.log('Subscription confirmed:', message.subscription_type);
                break;
            default:
                console.log('Unknown message type:', message.type);
        }
    }

    async checkZerodhaAuth() {
        try {
            const response = await fetch('/api/v1/zerodha/status');
            const data = await response.json();
            
            if (data.status === 'success' && data.authenticated) {
                this.updateZerodhaStatus(data);
            } else {
                // Show Zerodha connect option
                this.showZerodhaConnectOption();
            }
        } catch (error) {
            console.error('Error checking Zerodha auth:', error);
            this.showZerodhaConnectOption();
        }
    }

    showZerodhaConnectOption() {
        // Update connect button to show Zerodha option
        this.connectBtn.textContent = 'Connect to Zerodha';
        this.connectBtn.onclick = () => this.initiateZerodhaAuth();
        
        // Remove any existing disconnect button
        const disconnectBtn = document.getElementById('zerodha-disconnect-btn');
        if (disconnectBtn) {
            disconnectBtn.remove();
        }
    }

    handleConnectionStatus(message) {
        console.log('Connection status:', message);
        if (message.status === 'connected') {
            this.showToast('Connected to trading system', 'success');
        }
    }

    updateStatistics(stats) {
        this.statistics = { ...this.statistics, ...stats };
        
        this.activeTradesCount.textContent = this.statistics.active_trades || 0;
        this.todaysTradesCount.textContent = this.statistics.todays_trades || 0;
        this.winRatePercent.textContent = `${(this.statistics.win_rate || 0).toFixed(1)}%`;
        
        const pnl = this.statistics.total_pnl || 0;
        this.totalPnl.textContent = `₹${pnl.toFixed(2)}`;
        this.totalPnl.className = `stat-value ${pnl >= 0 ? 'profit' : 'loss'}`;
    }

    updateActiveTrades(trades) {
        this.activeTrades = trades || [];
        this.renderActiveTrades();
    }

    handleTradeUpdate(trade) {
        const index = this.activeTrades.findIndex(t => t.id === trade.id);
        if (index !== -1) {
            this.activeTrades[index] = trade;
        } else {
            this.activeTrades.push(trade);
        }
        this.renderActiveTrades();
    }

    handlePriceUpdate(data) {
        // Update charts with new price data
        if (data.symbol && this.charts.has(data.symbol)) {
            const chart = this.charts.get(data.symbol);
            if (chart && chart.candlestickSeries) {
                const candleData = {
                    time: Math.floor(Date.now() / 1000),
                    open: data.open || data.price,
                    high: data.high || data.price,
                    low: data.low || data.price,
                    close: data.price
                };
                chart.candlestickSeries.update(candleData);
            }
        }
    }

    renderActiveTrades() {
        if (!this.activeTrades || this.activeTrades.length === 0) {
            this.activeTradesContainer.innerHTML = '<div class="no-data">No active trades</div>';
            return;
        }

        const tradesHTML = this.activeTrades.map(trade => this.createTradeHTML(trade)).join('');
        this.activeTradesContainer.innerHTML = tradesHTML;

        // Initialize charts for each trade
        setTimeout(() => {
            this.activeTrades.forEach(trade => {
                this.initializeTradeChart(trade);
            });
        }, 100);
    }

    createTradeHTML(trade) {
        const pnl = trade.unrealized_pnl || 0;
        const pnlClass = pnl > 0 ? 'profit' : pnl < 0 ? 'loss' : 'neutral';
        const tradeType = trade.side === 'buy' ? 'LONG' : 'SHORT';
        const tradeTypeClass = trade.side === 'buy' ? 'long' : 'short';

        return `
            <div class="trade-item">
                <div class="trade-header">
                    <div class="trade-symbol">${trade.symbol || 'N/A'}</div>
                    <div class="trade-type ${tradeTypeClass}">${tradeType}</div>
                </div>
                <div class="trade-details">
                    <div class="trade-detail">
                        <div class="trade-detail-label">Entry Price</div>
                        <div class="trade-detail-value">₹${(trade.entry_price || 0).toFixed(2)}</div>
                    </div>
                    <div class="trade-detail">
                        <div class="trade-detail-label">Current Price</div>
                        <div class="trade-detail-value">₹${(trade.current_price || trade.entry_price || 0).toFixed(2)}</div>
                    </div>
                    <div class="trade-detail">
                        <div class="trade-detail-label">Quantity</div>
                        <div class="trade-detail-value">${trade.quantity || 0}</div>
                    </div>
                    <div class="trade-detail">
                        <div class="trade-detail-label">P&L</div>
                        <div class="trade-detail-value ${pnlClass}">₹${pnl.toFixed(2)}</div>
                    </div>
                    <div class="trade-detail">
                        <div class="trade-detail-label">Target</div>
                        <div class="trade-detail-value">₹${(trade.target_price || 0).toFixed(2)}</div>
                    </div>
                    <div class="trade-detail">
                        <div class="trade-detail-label">Stop Loss</div>
                        <div class="trade-detail-value">₹${(trade.stop_loss || 0).toFixed(2)}</div>
                    </div>
                </div>
                <div class="chart-container">
                    <div class="chart-wrapper" id="chart-${trade.id}"></div>
                </div>
            </div>
        `;
    }

    initializeTradeChart(trade) {
        const chartContainer = document.getElementById(`chart-${trade.id}`);
        if (!chartContainer || this.charts.has(trade.id)) return;

        try {
            // Check if LightweightCharts is available
            if (typeof LightweightCharts === 'undefined') {
                console.warn('LightweightCharts not available, creating placeholder');
                chartContainer.innerHTML = '<div class="no-data">Chart loading...</div>';
                return;
            }

            const chart = LightweightCharts.createChart(chartContainer, {
                width: chartContainer.clientWidth,
                height: 380,
                layout: {
                    backgroundColor: '#1e1e1e',
                    textColor: '#e0e0e0',
                },
                grid: {
                    vertLines: {
                        color: '#404040',
                    },
                    horzLines: {
                        color: '#404040',
                    },
                },
                crosshair: {
                    mode: LightweightCharts.CrosshairMode.Normal,
                },
                rightPriceScale: {
                    borderColor: '#404040',
                },
                timeScale: {
                    borderColor: '#404040',
                },
            });

            // Create candlestick series
            const candlestickSeries = chart.addCandlestickSeries({
                upColor: '#4CAF50',
                downColor: '#ff4444',
                borderDownColor: '#ff4444',
                borderUpColor: '#4CAF50',
                wickDownColor: '#ff4444',
                wickUpColor: '#4CAF50',
            });

            // Add sample data (in a real scenario, you'd fetch historical data)
            const sampleData = this.generateSampleCandleData(trade);
            candlestickSeries.setData(sampleData);

            // Add target and stop loss lines
            if (trade.target_price) {
                const targetLine = chart.addLineSeries({
                    color: '#4CAF50',
                    lineWidth: 2,
                    lineStyle: LightweightCharts.LineStyle.Dashed,
                    title: 'Target',
                });
                targetLine.setData([
                    { time: sampleData[0].time, value: trade.target_price },
                    { time: sampleData[sampleData.length - 1].time, value: trade.target_price }
                ]);
            }

            if (trade.stop_loss) {
                const stopLossLine = chart.addLineSeries({
                    color: '#ff4444',
                    lineWidth: 2,
                    lineStyle: LightweightCharts.LineStyle.Dashed,
                    title: 'Stop Loss',
                });
                stopLossLine.setData([
                    { time: sampleData[0].time, value: trade.stop_loss },
                    { time: sampleData[sampleData.length - 1].time, value: trade.stop_loss }
                ]);
            }

            // Store chart reference
            this.charts.set(trade.id, {
                chart: chart,
                candlestickSeries: candlestickSeries,
                container: chartContainer
            });

            // Handle resize
            const resizeObserver = new ResizeObserver(entries => {
                if (entries.length === 0 || entries[0].target !== chartContainer) return;
                const { width, height } = entries[0].contentRect;
                chart.applyOptions({ width: width, height: Math.max(300, height) });
            });
            resizeObserver.observe(chartContainer);

        } catch (error) {
            console.error('Error initializing chart for trade', trade.id, error);
            chartContainer.innerHTML = '<div class="no-data">Chart unavailable</div>';
        }
    }

    generateSampleCandleData(trade) {
        const data = [];
        const basePrice = trade.entry_price || 100;
        const currentTime = Math.floor(Date.now() / 1000);
        
        // Generate 30 candles (30 minutes of data)
        for (let i = 29; i >= 0; i--) {
            const time = currentTime - (i * 60); // 1 minute intervals
            const volatility = basePrice * 0.002; // 0.2% volatility
            
            const open = basePrice + (Math.random() - 0.5) * volatility;
            const close = basePrice + (Math.random() - 0.5) * volatility;
            const high = Math.max(open, close) + Math.random() * volatility * 0.5;
            const low = Math.min(open, close) - Math.random() * volatility * 0.5;
            
            data.push({
                time: time,
                open: parseFloat(open.toFixed(2)),
                high: parseFloat(high.toFixed(2)),
                low: parseFloat(low.toFixed(2)),
                close: parseFloat(close.toFixed(2))
            });
        }
        
        return data;
    }

    showToast(message, type = 'success') {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        
        this.toastContainer.appendChild(toast);
        
        setTimeout(() => {
            toast.remove();
        }, 3000);
    }
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.tradingApp = new TradingApp();
});
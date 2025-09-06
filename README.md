# NIFTY 50 Algorithmic Trading System

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-12+-blue.svg)](https://www.postgresql.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A comprehensive algorithmic trading system implementing **consolidation breakout and reversal entry strategies** for all 50 stocks in the NIFTY index. The system provides real-time pattern detection, automated signal generation, and advanced risk management with 1-minute candle precision.

## 🎯 Key Features

### Trading Strategies
- **📊 Consolidation Pattern Detection**: 3-candle consolidation with body size ≤ 0.05%
- **🚀 Breakout Entry**: Direct entry on strong trends (ADX ≥ 21)  
- **🔄 Reversal Entry**: Counter-trend entry on weak breakouts (ADX < 21)
- **⚡ Dynamic Target Management**: Breakeven protection + 1:2 risk-reward extension
- **📈 Swing-based Stop Loss**: Intelligent stop placement using swing highs/lows

### System Capabilities
- **⏱️ Real-time Processing**: 1-minute candle data for all NIFTY 50 stocks
- **🔍 Pattern Recognition**: Automated detection of consolidation boxes
- **📡 Live Signal Generation**: WebSocket-based real-time alerts
- **🛡️ Risk Management**: Position sizing, daily limits, and drawdown protection
- **📊 Performance Analytics**: Comprehensive trade statistics and reporting
- **🌐 Web Interface**: Interactive dashboard with candlestick charts

## 📋 Table of Contents

- [Architecture Overview](#architecture-overview)
- [Trading Strategy](#trading-strategy)
- [Installation](#installation)
- [Configuration](#configuration)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Strategy Details](#strategy-details)
- [Performance Monitoring](#performance-monitoring)
- [Contributing](#contributing)
- [License](#license)

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    NIFTY 50 Trading System                 │
└─────────────────────────────────────────────────────────────┘
                              │
            ┌─────────────────┼─────────────────┐
            │                 │                 │
    ┌───────▼───────┐ ┌──────▼──────┐ ┌────────▼────────┐
    │  Presentation │ │   Business  │ │   Data Access   │
    │     Layer     │ │    Logic    │ │     Layer       │
    └───────────────┘ └─────────────┘ └─────────────────┘
            │                 │                 │
    ┌───────▼───────┐ ┌──────▼──────┐ ┌────────▼────────┐
    │ • REST APIs   │ │ • Strategies│ │ • PostgreSQL    │
    │ • WebSocket   │ │ • Risk Mgmt │ │ • Data Models   │
    │ • Web UI      │ │ • Indicators│ │ • Migrations    │
    └───────────────┘ └─────────────┘ └─────────────────┘
```

### Core Components

#### 🎯 **Strategy Engine** (`app/strategies/`)
- **Consolidation Breakout**: Main trading strategy implementation
- **Pattern Detection**: Automated identification of trading setups  
- **Signal Generation**: Entry/exit signal creation with confidence scoring
- **Risk Management**: Position sizing and stop-loss calculations

#### 📡 **Market Data Pipeline** (`app/services/`)
- **Zerodha Integration**: Real-time market data via Kite Connect API
- **Candle Aggregation**: 1-minute OHLCV data processing
- **Indicator Calculation**: ADX, moving averages, and custom indicators
- **Data Validation**: Ensuring data integrity and handling gaps

#### ⚙️ **Service Layer** (`app/services/`)
- **Strategy Manager**: Orchestrates multiple trading strategies
- **Trade Manager**: Handles order placement and position tracking  
- **Risk Manager**: Monitors exposure limits and drawdown
- **System Monitor**: Health checks and performance metrics

#### 🌐 **API Layer** (`app/api/`)
- **REST Endpoints**: Strategy control, trade management, system status
- **WebSocket**: Real-time price updates and trade notifications
- **Authentication**: Secure API access with rate limiting

## 📊 Trading Strategy

### Consolidation Breakout + Reversal Entry Strategy

The system implements a sophisticated dual-entry strategy combining trend-following and mean-reversion approaches:

#### 1. **Pattern Detection Phase**
```
Time: 9:18 AM - 9:21 AM (3 consecutive 1-minute candles)

Requirements:
├── Body Size: ≤ 0.05% of stock price (each candle)
├── Box Formation: Highest high to lowest low (including wicks)
└── Validation: All 3 candles must meet criteria
```

#### 2. **Entry Decision Matrix**

| ADX Value | Action | Entry Type | Stop Loss | Target |
|-----------|--------|------------|-----------|--------|
| ≥ 21-28 | **Breakout Entry** | Direct | Box boundary + buffer | 1:2 Risk-Reward |
| < 21 | **Reversal Monitoring** | Wait for reversal | Swing high/low | Dynamic (BE → 1:2) |

#### 3. **Reversal Entry Criteria**
```
Monitoring Window: Up to 15 candles after weak breakout

Reversal Requirements:
├── Break-in Validation: ≥20% of candle inside box + close inside
├── Candle Color: Red after up-breakout, Green after down-breakout  
├── Candle Strength: Body ≥50% of total range
├── Stop Loss: Most recent swing (N=2, 15-candle lookback)
└── Max Attempts: 2 reversal attempts per box
```

#### 4. **Dynamic Target Management**
```
Phase 1: Initial Target = Breakeven (Entry Price)
    ↓ (Price moves favorably)
Phase 2: Stop Loss → Entry Price (Breakeven Protection)
    ↓ (Price continues favorably)  
Phase 3: Target → 1:2 Risk-Reward (Profit Extension)
```

## 🚀 Installation

### Prerequisites
- **Python 3.8+**
- **PostgreSQL 12+**
- **Zerodha Kite Connect Account**

### 1. Clone Repository
```bash
git clone https://github.com/himanshusdeshmukh2106/algo.git
cd algo
```

### 2. Create Virtual Environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/macOS  
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Database Setup
```bash
# Create PostgreSQL database
createdb nifty_trading

# Run migrations
python scripts/init_db.py
```

## ⚙️ Configuration

### 1. Environment Variables
Create `.env` file in the root directory:

```env
# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/nifty_trading
DB_HOST=localhost
DB_PORT=5432
DB_NAME=nifty_trading
DB_USER=your_username
DB_PASSWORD=your_password

# Zerodha API Configuration  
ZERODHA_API_KEY=your_kite_api_key
ZERODHA_API_SECRET=your_kite_api_secret
ZERODHA_USER_ID=your_user_id
ZERODHA_PASSWORD=your_password
ZERODHA_PIN=your_pin

# Application Settings
APP_HOST=0.0.0.0
APP_PORT=8000
DEBUG=false
LOG_LEVEL=INFO

# Trading Configuration
MAX_POSITION_SIZE=100000
DAILY_LOSS_LIMIT=10000
MAX_OPEN_POSITIONS=10

# Strategy Parameters
STRATEGY_START_TIME=09:18:00
STRATEGY_END_TIME=10:30:00
ADX_PERIOD=14
RISK_REWARD_RATIO=2.0
```

### 2. Strategy Configuration
The strategy parameters can be configured in `app/core/config.py`:

```python
# Consolidation Detection
BODY_SIZE_THRESHOLD = 0.0005  # 0.05%
CONSOLIDATION_CANDLES = 3
MIN_BOX_HEIGHT = 0.001  # Minimum box height

# ADX Settings  
ADX_STRONG_THRESHOLD = 21
ADX_WEAK_THRESHOLD = 21
ADX_MAX_THRESHOLD = 28

# Reversal Settings
REVERSAL_MONITORING_CANDLES = 15
STRONG_CANDLE_THRESHOLD = 0.50  # 50%
BOX_BREAK_IN_THRESHOLD = 0.20   # 20%
MAX_REVERSAL_ATTEMPTS = 2

# Swing Detection
SWING_DETECTION_PERIOD = 2      # N=2
SWING_LOOKBACK_CANDLES = 15
```

## 🎮 Usage

### 1. Start the Application
```bash
# Development mode
python -m app.main

# Production mode (with uvicorn)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### 2. Access Interfaces

- **📊 Web Dashboard**: http://localhost:8000
- **📚 API Documentation**: http://localhost:8000/docs  
- **🔍 Alternative Docs**: http://localhost:8000/redoc

### 3. Strategy Control

#### Start Strategy Execution
```bash
curl -X POST "http://localhost:8000/api/strategies/start"
```

#### Monitor Strategy Status
```bash
curl "http://localhost:8000/api/strategies/status"
```

#### Get Active Signals
```bash
curl "http://localhost:8000/api/strategies/signals"
```

#### View Reversal Monitoring
```bash
curl "http://localhost:8000/api/strategies/reversal-monitoring"
```

## 📡 API Documentation

### Core Endpoints

#### Strategy Management
- `POST /api/strategies/start` - Start strategy execution
- `POST /api/strategies/stop` - Stop strategy execution  
- `GET /api/strategies/status` - Get execution status
- `GET /api/strategies/statistics` - Performance statistics

#### Signal Monitoring  
- `GET /api/strategies/signals` - Recent trading signals
- `GET /api/strategies/signals/{symbol}` - Symbol-specific signals
- `GET /api/strategies/consolidation-boxes` - Active consolidation boxes
- `GET /api/strategies/reversal-monitoring` - Reversal monitoring status

#### Trade Management
- `GET /api/trades` - Active trades
- `GET /api/trades/{trade_id}` - Trade details
- `POST /api/trades/{trade_id}/close` - Manual trade closure

#### System Monitoring
- `GET /api/system/health` - System health check
- `GET /api/system/status` - Comprehensive system status
- `GET /api/system/performance` - Performance metrics

### WebSocket Endpoints

#### Real-time Updates
- `ws://localhost:8000/ws/prices` - Live price updates
- `ws://localhost:8000/ws/signals` - Trading signal notifications  
- `ws://localhost:8000/ws/trades` - Trade status updates
- `ws://localhost:8000/ws/system` - System event notifications

## 🔍 Strategy Details

### Signal Generation Flow

```mermaid
graph TB
    A[Market Data] --> B[Candle Aggregation]
    B --> C[Pattern Detection]
    C --> D{Consolidation Found?}
    
    D -->|No| E[Continue Monitoring]
    D -->|Yes| F[Check Breakout]
    
    F --> G{Breakout Detected?}
    G -->|No| H[Check Reversal Entry]
    G -->|Yes| I[Calculate ADX]
    
    I --> J{ADX >= 21?}
    J -->|Yes| K[Generate Breakout Signal]
    J -->|No| L[Start Reversal Monitoring]
    
    L --> M[Monitor 15 Candles]
    M --> N{Reversal Criteria Met?}
    N -->|Yes| O[Generate Reversal Signal]
    N -->|No| P[Continue/Expire Monitoring]
    
    H --> N
    K --> Q[Execute Trade]
    O --> Q
    E --> A
    P --> A
```

### Risk Management Framework

```mermaid
graph LR
    A[Trade Signal] --> B{Position Size Check}
    B -->|OK| C{Daily Loss Check}
    B -->|Exceeded| D[Reject Signal]
    
    C -->|OK| E{Max Positions Check}
    C -->|Exceeded| D
    
    E -->|OK| F[Calculate Position Size]
    E -->|Exceeded| D
    
    F --> G[Set Stop Loss]
    G --> H[Set Target]
    H --> I[Execute Trade]
    
    I --> J[Monitor Position]
    J --> K{Target/Stop Hit?}
    K -->|Yes| L[Close Position]
    K -->|No| M[Update Trailing Stop]
    M --> J
```

### Performance Metrics

The system tracks comprehensive performance metrics:

#### Signal Metrics
- **Signal Generation Rate**: Signals per hour/day
- **Signal Accuracy**: Success rate of generated signals
- **Confidence Distribution**: HIGH/MEDIUM/LOW signal breakdown
- **Entry Type Distribution**: Breakout vs Reversal entry ratio

#### Risk Metrics  
- **Win Rate**: Percentage of profitable trades
- **Risk-Reward Ratio**: Actual vs target R:R achievement
- **Maximum Drawdown**: Largest peak-to-trough decline
- **Sharpe Ratio**: Risk-adjusted returns

#### System Metrics
- **Latency**: Signal generation and execution speed
- **Uptime**: System availability and reliability
- **Data Quality**: Missing/invalid data handling
- **Error Rate**: System and strategy error frequency

## 📊 Performance Monitoring

### Real-time Dashboard Features

#### 📈 **Strategy Performance Panel**
- Live P&L tracking with visual charts
- Win/loss ratio with color-coded indicators  
- Active positions with entry/exit levels
- Signal generation rate and success metrics

#### 📊 **Market Overview**
- NIFTY 50 heatmap with consolidation highlighting
- Active consolidation boxes across all symbols
- Breakout/reversal signal pipeline status
- Market volatility and ADX distribution

#### 🔔 **Alert System**
- Real-time signal notifications with audio alerts
- Risk limit breach warnings (position size, daily loss)
- System health alerts (data feed, connectivity)
- Performance milestone notifications

#### 📋 **Trade Journal**
- Detailed trade history with entry/exit reasoning
- Strategy performance attribution analysis
- Risk metrics dashboard with drawdown visualization  
- Correlation analysis between signals and market conditions

### Logging and Debugging

The system provides comprehensive logging for debugging and analysis:

```python
# Strategy execution logs
2024-01-15 09:18:45 [INFO] Consolidation box formed for RELIANCE
2024-01-15 09:22:12 [INFO] Weak breakout detected, starting reversal monitoring  
2024-01-15 09:24:33 [INFO] Reversal signal generated: SELL entry at 2498.50

# Risk management logs  
2024-01-15 09:25:01 [WARN] Position size reduced due to daily loss approach
2024-01-15 10:15:22 [INFO] Trade closed at target: +2.1% return

# System health logs
2024-01-15 09:00:00 [INFO] Market data connection established
2024-01-15 09:30:45 [ERROR] Data feed interruption detected, switching to backup
```

## 🏗️ Development

### Project Structure
```
algo/
├── app/
│   ├── api/                    # FastAPI routes and endpoints
│   │   ├── endpoints/          # Individual endpoint modules
│   │   └── routes.py          # Main route configuration
│   ├── core/                  # Core application components
│   │   ├── config.py          # Configuration management  
│   │   ├── logging.py         # Structured logging setup
│   │   └── error_handling.py  # Global error handlers
│   ├── database/              # Database layer
│   │   ├── connection.py      # Database connectivity
│   │   ├── operations.py      # Database operations
│   │   └── migrations.py      # Schema migrations
│   ├── models/                # Data models and schemas
│   │   ├── database.py        # SQLAlchemy models
│   │   └── schemas.py         # Pydantic schemas
│   ├── services/              # Business logic services
│   │   ├── strategy_manager.py    # Strategy orchestration
│   │   ├── candle_aggregator.py   # Data aggregation
│   │   ├── zerodha_client.py      # Market data integration
│   │   └── risk_manager.py        # Risk management
│   ├── strategies/            # Trading strategies
│   │   └── consolidation_breakout.py  # Main strategy
│   ├── websocket/             # WebSocket handlers  
│   └── main.py               # Application entry point
├── static/                    # Frontend assets
│   ├── css/                  # Stylesheets
│   ├── js/                   # JavaScript modules
│   └── index.html            # Main dashboard
├── scripts/                   # Utility scripts
├── tests/                     # Test suite
├── requirements.txt           # Python dependencies
├── .env.example              # Environment template
├── .gitignore               # Git ignore rules
└── README.md                # This documentation
```

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app tests/

# Run specific strategy tests
pytest tests/test_consolidation_breakout.py -v

# Integration tests
pytest tests/integration/ -v
```

### Code Quality

```bash
# Format code
black app/ tests/

# Lint code  
flake8 app/ tests/

# Type checking
mypy app/

# Sort imports
isort app/ tests/
```

## 📈 Backtesting

The system includes comprehensive backtesting capabilities:

### Historical Analysis
```bash
# Run strategy backtest
python scripts/backtest_strategy.py \
    --start-date 2023-01-01 \
    --end-date 2023-12-31 \
    --symbols RELIANCE,TCS,INFY

# Generate performance report
python scripts/generate_report.py \
    --backtest-id bt_20240115_001 \
    --output reports/
```

### Key Backtest Metrics
- **Total Return**: Cumulative strategy performance
- **Sharpe Ratio**: Risk-adjusted returns  
- **Maximum Drawdown**: Worst peak-to-trough decline
- **Win Rate**: Percentage of profitable trades
- **Average Trade Duration**: Typical holding period
- **Profit Factor**: Gross profit ÷ Gross loss

## 🔒 Security Considerations

### API Security
- **Authentication**: JWT-based API authentication
- **Rate Limiting**: Request throttling to prevent abuse
- **Input Validation**: Comprehensive request validation
- **CORS**: Configurable cross-origin resource sharing

### Data Security  
- **Encryption**: Environment variables and sensitive data
- **Database Security**: Connection encryption and access controls
- **Audit Logging**: Complete audit trail of all operations
- **Backup Strategy**: Automated database backups

### Trading Security
- **Position Limits**: Hard caps on position sizes and exposure
- **Circuit Breakers**: Automatic shutdown on excessive losses
- **Manual Override**: Emergency stop functionality
- **Reconciliation**: Trade and position reconciliation checks

## 🤝 Contributing

We welcome contributions to improve the NIFTY 50 algorithmic trading system!

### Development Setup
1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes with comprehensive tests
4. Ensure code quality: `black`, `flake8`, `mypy`
5. Commit changes: `git commit -m 'Add amazing feature'`
6. Push to branch: `git push origin feature/amazing-feature`
7. Open a Pull Request with detailed description

### Contribution Guidelines
- **Code Style**: Follow PEP 8 and use `black` formatting
- **Documentation**: Update README and docstrings for new features
- **Testing**: Add comprehensive tests for new functionality
- **Performance**: Consider performance impact of changes
- **Security**: Review security implications of modifications

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This software is for educational and research purposes only. Trading financial instruments involves substantial risk and may not be suitable for all investors. Past performance does not guarantee future results. Always conduct your own research and consider seeking advice from qualified financial professionals before making investment decisions.

The authors and contributors of this project are not responsible for any financial losses incurred through the use of this software.

## 📞 Support

- **📚 Documentation**: Comprehensive docs available in `/docs`
- **🐛 Issues**: Report bugs via [GitHub Issues](https://github.com/himanshusdeshmukh2106/algo/issues)  
- **💬 Discussions**: Join conversations in [GitHub Discussions](https://github.com/himanshusdeshmukh2106/algo/discussions)
- **📧 Contact**: [himanshusdeshmukh2106@example.com](mailto:himanshusdeshmukh2106@example.com)

## 🎯 Roadmap

### Short Term (Q1 2024)
- [ ] **Enhanced Web Interface**: Advanced charting with TradingView integration
- [ ] **Mobile Dashboard**: Responsive mobile interface for monitoring
- [ ] **Backtesting UI**: Web-based backtesting interface  
- [ ] **Alert System**: SMS/email notifications for critical events

### Medium Term (Q2-Q3 2024)
- [ ] **Multi-Strategy Support**: Additional trading strategies beyond consolidation
- [ ] **Machine Learning Integration**: ML-based signal enhancement
- [ ] **Options Trading**: Extend to options strategies  
- [ ] **Paper Trading Mode**: Risk-free testing environment

### Long Term (Q4 2024+)
- [ ] **Cloud Deployment**: AWS/GCP deployment with auto-scaling
- [ ] **Multi-Broker Support**: Support for additional Indian brokers
- [ ] **Crypto Integration**: Extend to cryptocurrency markets
- [ ] **Community Features**: Strategy sharing and social trading

---

## 🚀 Quick Start Example

```python
from app.strategies.consolidation_breakout import consolidation_breakout_strategy
from app.services.strategy_manager import strategy_manager

# Initialize and start strategy
await strategy_manager.start_strategy_execution()

# Monitor for signals
signals = strategy_manager.get_recent_signals(limit=10)
for signal in signals:
    print(f"Signal: {signal.symbol} {signal.direction.value} at {signal.entry_price}")
```

**Ready to start algorithmic trading with professional-grade infrastructure!** 📊🚀

---

*Built with ❤️ for the Indian trading community*
# Zerodha Kite API Integration Guide

## Overview

This guide explains how to integrate your NIFTY 50 Trading System with Zerodha Kite API for real-time market data and order execution.

## Prerequisites

1. **Zerodha Trading Account**: You need an active Zerodha trading account
2. **Kite Connect Subscription**: Subscribe to Kite Connect APIs (₹2000/month)
3. **Developer Account**: Register at [Zerodha Developer Console](https://developers.kite.trade/)

## Step 1: Zerodha Developer Setup

### 1.1 Create Developer Account
1. Visit [https://developers.kite.trade/](https://developers.kite.trade/)
2. Login with your Zerodha credentials
3. Create a new app in the developer console
4. Note down your `API Key` and `API Secret`

### 1.2 App Configuration
- **App Name**: NIFTY 50 Trading System
- **App Type**: Connect
- **Redirect URL**: `http://localhost:8000/api/v1/zerodha/callback` (for local development)

## Step 2: Generate Access Token

### 2.1 Manual Token Generation (for development)
```python
from kiteconnect import KiteConnect

# Initialize KiteConnect
kite = KiteConnect(api_key="your_api_key")

# Generate login URL
login_url = kite.login_url()
print(f"Please visit: {login_url}")

# After login, you'll get a request_token
# Use it to generate access_token
data = kite.generate_session(request_token, api_secret="your_api_secret")
access_token = data["access_token"]
print(f"Access Token: {access_token}")
```

### 2.2 Automated Token Generation (for production)
For production use, implement the OAuth flow to automatically refresh tokens.

## Step 3: Configuration

### 3.1 Environment Variables
Copy `.env.example` to `.env` and configure:

```bash
# Zerodha Configuration
ZERODHA_ENABLED=True
ZERODHA_API_KEY=your_api_key_here
ZERODHA_API_SECRET=your_api_secret_here
ZERODHA_ACCESS_TOKEN=your_access_token_here
ZERODHA_USER_ID=your_user_id_here
ZERODHA_PAPER_TRADING=True  # Set to False for live trading
```

### 3.2 Trading Configuration
```bash
# Trading Settings
TRADING_ENABLED=True
PAPER_TRADING=True  # Start with paper trading
AUTO_TRADING=False  # Manual approval for orders initially
```

## Step 4: Testing Integration

### 4.1 Start the Application
```bash
python -m app.main
```

### 4.2 Test API Endpoints

#### Check Integration Status
```bash
curl http://localhost:8000/api/v1/zerodha/status
```

#### Initialize Integration
```bash
curl -X POST http://localhost:8000/api/v1/zerodha/initialize
```

#### Test Market Data
```bash
curl http://localhost:8000/api/v1/zerodha/market-data/test?symbols=RELIANCE,TCS
```

#### Test Order Management (Paper Trading)
```bash
curl http://localhost:8000/api/v1/zerodha/orders/test
```

### 4.3 Web Interface Testing
1. Open http://localhost:8000
2. Navigate to System tab
3. Check Zerodha integration status
4. Test market data connectivity

## Step 5: Features Available

### 5.1 Market Data
- **Real-time Quotes**: Live OHLCV data for NIFTY 50 stocks
- **Historical Data**: Minute-wise historical candles
- **Market Status**: Real-time market open/close status
- **Zerodha-Only**: Exclusively uses Zerodha Kite API for all data

### 5.2 Order Management
- **Market Orders**: Immediate execution at market price
- **Limit Orders**: Execute at specified price or better
- **Stop Loss Orders**: Risk management orders
- **Order Tracking**: Real-time order status updates
- **Portfolio Sync**: Automatic position synchronization

### 5.3 Risk Management
- **Paper Trading Mode**: Test strategies without real money
- **Position Limits**: Configurable position size limits
- **Daily Loss Limits**: Automatic trading halt on losses
- **Order Validation**: Pre-trade risk checks

## Step 6: Trading Workflow

### 6.1 Signal Generation
1. System monitors NIFTY 50 stocks for consolidation patterns
2. ADX indicator confirms trend strength
3. Trading signals generated based on breakouts/reversals

### 6.2 Order Execution
1. Signal triggers order placement through Zerodha API
2. Stop loss and target orders placed automatically
3. Position monitored for breakeven and exit conditions

### 6.3 Risk Management
1. Pre-trade validation (position limits, ADX conditions)
2. Real-time position monitoring
3. Automatic stop loss and target execution

## Step 7: Production Deployment

### 7.1 Security Considerations
- Store API credentials securely (environment variables)
- Use HTTPS for all API communications
- Implement proper authentication for web interface
- Regular access token refresh

### 7.2 Monitoring Setup
- Enable comprehensive logging
- Set up alerts for API failures
- Monitor order execution latency
- Track P&L and performance metrics

### 7.3 Performance Optimization
- Connection pooling for API calls
- Caching of market data
- Batch order operations
- Rate limiting compliance

## Step 8: Troubleshooting

### 8.1 Common Issues

#### Connection Errors
```json
{
  "error": "Session validation failed",
  "solution": "Regenerate access token"
}
```

#### Rate Limiting
```json
{
  "error": "Rate limit exceeded",
  "solution": "Reduce API call frequency"
}
```

#### Order Rejection
```json
{
  "error": "Insufficient funds",
  "solution": "Check account balance"
}
```

### 8.2 Debug Endpoints

#### Check Health
```bash
curl http://localhost:8000/api/v1/zerodha/health
```

#### Validate Session
```bash
curl -X POST http://localhost:8000/api/v1/zerodha/validate-session
```

#### Sync Orders
```bash
curl -X POST http://localhost:8000/api/v1/zerodha/orders/sync
```

## Step 9: Advanced Configuration

### 9.1 Custom Symbol Mapping
Edit `zerodha_client.py` to customize symbol mappings:

```python
self.nifty50_symbol_mapping = {
    "RELIANCE": "RELIANCE",
    "TCS": "TCS",
    # Add custom mappings
}
```

### 9.2 Order Types
Configure default order types in settings:

```python
# Intraday trading
PRODUCT_TYPE = "MIS"

# Market orders for immediate execution
ORDER_TYPE = "MARKET"

# Stop loss market orders for risk management
STOP_LOSS_TYPE = "SL-M"
```

### 9.3 Position Sizing
Customize position sizing algorithms:

```python
# Fixed amount per trade
DEFAULT_POSITION_SIZE = 10000.0

# Percentage of capital
RISK_PER_TRADE_PERCENT = 1.0

# Volatility-based sizing
POSITION_SIZE_METHOD = "VOLATILITY"
```

## Step 10: Compliance and Legal

### 10.1 Regulatory Requirements
- Ensure compliance with SEBI regulations
- Maintain proper audit trails
- Implement position limits as per exchange rules

### 10.2 Risk Disclaimers
- Algorithmic trading involves significant risks
- Past performance doesn't guarantee future results
- Use paper trading extensively before live trading

### 10.3 Data Usage
- Respect Zerodha's data usage policies
- Don't redistribute market data
- Comply with exchange data licensing terms

## Support and Resources

### Documentation
- [Zerodha Kite Connect API Docs](https://kite.trade/docs/connect/v3/)
- [Python Client Documentation](https://github.com/zerodhatech/pykiteconnect)

### Community
- [Zerodha TradingQ&A](https://tradingqna.com/)
- [GitHub Issues](https://github.com/zerodhatech/pykiteconnect/issues)

### Contact
- Zerodha Support: support@zerodha.com
- Developer Support: connect@zerodha.com

## Conclusion

This integration provides comprehensive trading capabilities through Zerodha's robust API. Start with paper trading, thoroughly test your strategies, and gradually move to live trading with proper risk management.

Remember: **Algorithmic trading involves substantial risk. Never risk more than you can afford to lose.**
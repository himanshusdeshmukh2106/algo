# NIFTY 50 Trading System - Complete Setup Guide

## ✅ Dependencies Installation Complete

All required dependencies have been successfully installed:

### Core Dependencies
- ✅ FastAPI 0.116.1 - Web framework
- ✅ Uvicorn 0.35.0 - ASGI server
- ✅ SQLAlchemy 2.0.43 - Database ORM
- ✅ AsyncPG 0.30.0 - PostgreSQL async driver
- ✅ Pydantic 2.10.3 - Data validation

### Trading & Market Data
- ✅ KiteConnect 5.0.1 - Zerodha API client
- ✅ TA-Lib 0.6.7 - Technical indicators
- ✅ NumPy 1.26.4 - Numerical computing
- ✅ Pandas 2.2.3 - Data manipulation

### Development Tools
- ✅ Black 25.1.0 - Code formatter
- ✅ isort 6.0.1 - Import organizer
- ✅ Flake8 7.3.0 - Code linter
- ✅ MyPy 1.17.1 - Type checker
- ✅ Pytest 8.4.2 - Testing framework

## 🔧 Environment Configuration

Your `.env` file has been updated with comprehensive configuration. Here's what you need to do:

### 1. **CRITICAL: Configure Zerodha Credentials**

```env
# Replace these with your actual Zerodha credentials
ZERODHA_API_KEY=your_actual_api_key_here
ZERODHA_API_SECRET=your_actual_api_secret_here
```

**How to get these:**
1. Visit: https://developers.kite.trade/
2. Login with your Zerodha credentials
3. Create a new app with these settings:
   - **App Name**: NIFTY 50 Trading System
   - **App Type**: Connect
   - **Redirect URL**: `http://localhost:8000/api/v1/zerodha/callback`
4. Copy your API Key and API Secret to the `.env` file

### 2. **Database Configuration**

Update PostgreSQL credentials if needed:
```env
DATABASE_URL=postgresql+asyncpg://postgres:password@localhost:5432/nifty_trading
DATABASE_USER=postgres
DATABASE_PASSWORD=your_actual_password_here
```

### 3. **Security Configuration**

Change these for production:
```env
SECRET_KEY=your-unique-secret-key-for-production
JWT_SECRET=your-unique-jwt-secret-for-production
```

## 🚀 Next Steps

### Step 1: Set up PostgreSQL Database
```bash
# Install PostgreSQL if not already installed
# Create database
createdb nifty_trading
```

### Step 2: Initialize Database
```bash
cd c:\Users\Lenovo\Desktop\algo
python scripts\init_db.py
```

### Step 3: Configure Zerodha Credentials
1. Edit `.env` file with your actual Zerodha API credentials
2. Keep `ZERODHA_ENABLED=True` and `ZERODHA_PAPER_TRADING=True` for testing

### Step 4: Start the Application
```bash
cd c:\Users\Lenovo\Desktop\algo
python -m app.main
```

### Step 5: Access the Application
1. **Web Interface**: http://localhost:8000
2. **API Documentation**: http://localhost:8000/docs
3. **WebSocket Info**: ws://localhost:8000/ws

### Step 6: Test Zerodha Integration
1. Navigate to System tab in the web interface
2. Click "Login with Zerodha" 
3. Complete authentication in the popup window
4. Verify integration status shows "Connected"

## 📋 Current Configuration Overview

### Trading Configuration
- ✅ Paper Trading: Enabled (safe for testing)
- ✅ Auto Trading: Disabled (manual control)
- ✅ Risk Management: Configured with safe defaults
- ✅ Position Sizing: Fixed amount method

### System Configuration
- ✅ Development Mode: Enabled
- ✅ Debug Logging: Active
- ✅ WebSocket Support: Configured
- ✅ CORS: Configured for local development

### Strategy Configuration
- ✅ Pattern Detection: Enabled
- ✅ Consolidation Threshold: 0.05% (3-candle pattern)
- ✅ ADX Indicator: 25 threshold, 14 period
- ✅ Risk Management: 2% stop loss, 4% target

## 🛡️ Safety Features

### Risk Management
- **Max Position Size**: ₹50,000
- **Max Daily Loss**: ₹10,000
- **Stop Loss**: 2% of entry price
- **Position Size**: ₹10,000 per trade

### Paper Trading
- All trades are simulated by default
- No real money at risk during testing
- Can be disabled in production

### Error Handling
- Comprehensive error recovery
- Automatic session validation
- Rate limiting protection

## 🔍 Troubleshooting

### Common Issues

1. **"Module not found" errors**
   ```bash
   pip install -r requirements.txt
   ```

2. **Database connection errors**
   - Ensure PostgreSQL is running
   - Check database credentials in `.env`

3. **Zerodha authentication issues**
   - Verify API key and secret
   - Check redirect URL matches exactly
   - Ensure Kite Connect subscription is active

4. **Permission errors on Windows**
   - Run PowerShell as Administrator if needed
   - Check Python PATH configuration

### Debug Commands

```bash
# Check if all dependencies are installed
pip list

# Test database connection
python -c "from app.database.connection import get_database_url; print('DB URL configured')"

# Validate configuration
python -c "from app.core.config import settings; print(f'Debug: {settings.DEBUG}')"
```

## 📊 System Architecture

The system follows a layered architecture:

### Presentation Layer
- **Web Interface**: HTML/CSS/JavaScript with real-time updates
- **REST API**: FastAPI endpoints for all operations
- **WebSocket**: Real-time data streaming

### Business Logic Layer
- **Trading Engine**: Signal generation and order management
- **Pattern Detection**: Consolidation pattern identification
- **Risk Management**: Position sizing and risk controls
- **Market Data**: Real-time and historical data processing

### Data Access Layer
- **Database**: PostgreSQL with async operations
- **External APIs**: Zerodha Kite API integration
- **Caching**: In-memory caching for performance

### Core Layer
- **Configuration**: Environment-based settings
- **Logging**: Structured logging with rotation
- **Error Handling**: Comprehensive error recovery

## 🎯 Ready to Launch!

Your NIFTY 50 Trading System is now fully configured and ready to use. The OAuth flow implementation allows for seamless Zerodha authentication, and all safety features are in place for secure testing and trading.

**Remember**: Start with paper trading enabled to test the system thoroughly before considering live trading.
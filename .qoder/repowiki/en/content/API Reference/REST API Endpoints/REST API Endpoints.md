# REST API Endpoints

<cite>
**Referenced Files in This Document**   
- [control.py](file://app/api/endpoints/control.py)
- [strategies.py](file://app/api/endpoints/strategies.py)
- [system.py](file://app/api/endpoints/system.py)
- [trades.py](file://app/api/endpoints/trades.py)
- [zerodha.py](file://app/api/endpoints/zerodha.py)
- [schemas.py](file://app/models/schemas.py)
- [config.py](file://app/core/config.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Control Endpoints](#control-endpoints)
3. [Strategies Endpoints](#strategies-endpoints)
4. [System Endpoints](#system-endpoints)
5. [Trades Endpoints](#trades-endpoints)
6. [Zerodha Endpoints](#zerodha-endpoints)
7. [Request and Response Schemas](#request-and-response-schemas)
8. [Authentication and Security](#authentication-and-security)
9. [Rate Limiting and Versioning](#rate-limiting-and-versioning)
10. [Client Examples](#client-examples)

## Introduction
The NIFTY 50 Trading System provides a comprehensive REST API for managing trading operations, monitoring system status, controlling strategies, and integrating with the Zerodha brokerage platform. The API is built using FastAPI and follows RESTful principles with clear endpoint organization, proper HTTP status codes, and comprehensive error handling.

The API is organized into five main groups:
- **Control**: Manual trade execution and parameter management
- **Strategies**: Strategy lifecycle management and signal monitoring
- **System**: System status, configuration, and maintenance
- **Trades**: Trade management and position monitoring
- **Zerodha**: Zerodha integration and brokerage operations

All endpoints return JSON responses with consistent structure, including timestamp information for audit purposes. The API supports both synchronous operations and real-time data through WebSocket connections.

**Section sources**
- [routes.py](file://app/api/routes.py#L1-L54)

## Control Endpoints
The Control API endpoints provide functionality for manual trade execution, simulation, and system parameter management.

### Execute Trading Signal
Execute a trading signal manually.

**Endpoint**: `POST /control/execute-signal`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Request Body**:
```json
{
  "symbol": "RELIANCE",
  "signal_type": "BREAKOUT_LONG",
  "entry_price": 2505.0,
  "stop_loss": 2495.0,
  "target": 2525.0,
  "adx_value": 25.5,
  "consolidation_box_id": 123,
  "confidence": 0.8
}
```

**Response (Success - 200)**:
```json
{
  "success": true,
  "message": "Signal executed successfully",
  "trade_id": "123e4567-e89b-12d3-a456-426614174000",
  "trade_details": {
    "symbol": "RELIANCE",
    "signal_type": "BREAKOUT_LONG",
    "entry_price": 2505.0,
    "stop_loss": 2495.0,
    "target": 2525.0,
    "quantity": 10
  },
  "risk_details": {
    "approved": true,
    "max_position_exposure": 0.15,
    "daily_loss_utilization": 0.08
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Missing required field: symbol"
}
```

**Response (Error - 500)**:
```json
{
  "detail": "Failed to execute signal"
}
```

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L15-L150)

### Simulate Trading Signal
Simulate a trading signal without actual execution.

**Endpoint**: `POST /control/simulate-signal`  
**Authentication**: Required  
**Rate Limit**: 20 requests/minute

**Request Body**:
```json
{
  "symbol": "RELIANCE",
  "signal_type": "BREAKOUT_LONG",
  "entry_price": 2505.0,
  "stop_loss": 2495.0,
  "target": 2525.0,
  "adx_value": 25.5
}
```

**Response (Success - 200)**:
```json
{
  "simulation_result": {
    "signal": {
      "symbol": "RELIANCE",
      "signal_type": "BREAKOUT_LONG",
      "entry_price": 2505.0,
      "stop_loss": 2495.0,
      "target": 2525.0,
      "risk_amount": 10.0,
      "reward_amount": 20.0,
      "risk_reward_ratio": 2.0
    },
    "risk_validation": {
      "approved": true,
      "details": {
        "max_position_exposure": 0.15,
        "daily_loss_utilization": 0.08
      }
    },
    "position_sizing": {
      "quantity": 10,
      "sizing_info": {
        "method": "FIXED",
        "risk_percentage": 1.0,
        "account_balance": 100000.0
      },
      "position_value": 25050.0,
      "risk_amount": 100.0
    }
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L152-L250)

### Close All Positions
Close all active positions.

**Endpoint**: `POST /control/close-all-positions`  
**Authentication**: Required  
**Rate Limit**: 5 requests/minute

**Request Body**:
```json
{
  "exit_reason": "MANUAL_CLOSE"
}
```

**Response (Success - 200)**:
```json
{
  "message": "Closed 5 positions successfully",
  "closed_positions": [
    "123e4567-e89b-12d3-a456-426614174000",
    "123e4567-e89b-12d3-a456-426614174001"
  ],
  "failed_positions": [],
  "exit_reason": "MANUAL_CLOSE",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L252-L350)

### Update Trading Parameters
Update trading parameters for the current session.

**Endpoint**: `POST /control/update-trading-parameters`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Request Body**:
```json
{
  "max_position_size": 60000,
  "default_position_size": 15000,
  "risk_per_trade": 1.5,
  "max_daily_loss": 6000
}
```

**Response (Success - 200)**:
```json
{
  "message": "Trading parameters updated successfully",
  "updated_parameters": {
    "max_position_size": 60000,
    "default_position_size": 15000,
    "risk_per_trade": 1.5,
    "max_daily_loss": 6000
  },
  "note": "Changes are for current session only",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L352-L400)

### Get Trading Parameters
Retrieve current trading parameters.

**Endpoint**: `GET /control/trading-parameters`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "parameters": {
    "position_management": {
      "max_positions": 10,
      "default_position_size": 10000,
      "risk_per_trade": 1.0
    },
    "risk_management": {
      "max_daily_loss": 5000,
      "max_concentration": 0.2,
      "emergency_stop_active": false
    },
    "monitoring": {
      "position_monitoring_active": true,
      "risk_monitoring_active": true
    }
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [control.py](file://app/api/endpoints/control.py#L402-L450)

## Strategies Endpoints
The Strategies API endpoints provide functionality for managing strategy execution, monitoring signals, and tracking consolidation boxes.

### Get Strategy Status
Get overall strategy execution status.

**Endpoint**: `GET /strategies/status`  
**Authentication**: Required  
**Rate Limit**: 60 requests/minute

**Response (Success - 200)**:
```json
{
  "timestamp": "2024-01-01T09:25:00",
  "strategy_status": {
    "active": true,
    "start_time": "2024-01-01T09:15:00",
    "pattern_detection_active": true,
    "signal_generation_active": true,
    "reversal_monitoring_active": true,
    "statistics": {
      "total_signals": 25,
      "signals_today": 8,
      "active_consolidation_boxes": 12,
      "symbols_monitored": 50
    }
  }
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L15-L50)

### Start Strategy Execution
Start strategy execution.

**Endpoint**: `POST /strategies/start`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Strategy execution started successfully",
  "timestamp": "2024-01-01T09:25:00",
  "status": "active"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L52-L85)

### Stop Strategy Execution
Stop strategy execution.

**Endpoint**: `POST /strategies/stop`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Strategy execution stopped successfully",
  "timestamp": "2024-01-01T09:25:00",
  "status": "inactive"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L87-L120)

### Get Recent Signals
Get recent trading signals.

**Endpoint**: `GET /strategies/signals`  
**Query Parameters**: `limit` (integer, default: 20, range: 1-100)  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "signals": [
    {
      "symbol": "RELIANCE",
      "direction": "UPWARD",
      "trade_type": "BREAKOUT_LONG",
      "entry_price": 2505.0,
      "stop_loss": 2495.0,
      "target": 2525.0,
      "risk_reward_ratio": 2.0,
      "adx_value": 25.5,
      "confidence": "HIGH",
      "timestamp": "2024-01-01T09:25:00",
      "consolidation_box": {
        "resistance_level": 2510.0,
        "support_level": 2495.0,
        "box_height": 15.0,
        "start_time": "2024-01-01T09:18:00",
        "end_time": "2024-01-01T09:21:00",
        "avg_body_percent": 0.04
      }
    }
  ],
  "count": 1,
  "limit": 20,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L122-L250)

### Get Symbol Signals
Get trading signals for a specific symbol.

**Endpoint**: `GET /strategies/signals/{symbol}`  
**Path Parameter**: `symbol` (string)  
**Query Parameters**: `limit` (integer, default: 10, range: 1-50)  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "symbol": "RELIANCE",
  "signals": [
    {
      "symbol": "RELIANCE",
      "direction": "UPWARD",
      "trade_type": "BREAKOUT_LONG",
      "entry_price": 2505.0,
      "stop_loss": 2495.0,
      "target": 2525.0,
      "risk_reward_ratio": 2.0,
      "adx_value": 25.5,
      "confidence": "HIGH",
      "timestamp": "2024-01-01T09:25:00",
      "consolidation_box": {
        "resistance_level": 2510.0,
        "support_level": 2495.0,
        "box_height": 15.0,
        "start_time": "2024-01-01T09:18:00",
        "end_time": "2024-01-01T09:21:00"
      }
    }
  ],
  "count": 1,
  "limit": 10,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 404)**:
```json
{
  "detail": "No signals found for RELIANCE"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L252-L350)

### Get Reversal Monitoring Status
Get active reversal monitoring status for all symbols.

**Endpoint**: `GET /strategies/reversal-monitoring`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "reversal_monitoring": [
    {
      "symbol": "RELIANCE",
      "initial_breakout_direction": "UPWARD",
      "initial_adx": 25.5,
      "candles_monitored": 3,
      "max_monitoring_candles": 5,
      "reversal_attempts": 1,
      "max_reversal_attempts": 2,
      "start_time": "2024-01-01T09:25:00",
      "box_range": 15.0,
      "monitoring_progress": "3/5",
      "attempts_progress": "1/2"
    }
  ],
  "count": 1,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L352-L414)

### Get Active Consolidation Boxes
Get all active consolidation boxes.

**Endpoint**: `GET /strategies/consolidation-boxes`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "consolidation_boxes": [
    {
      "symbol": "RELIANCE",
      "resistance_level": 2510.0,
      "support_level": 2495.0,
      "box_height": 15.0,
      "start_time": "2024-01-01T09:18:00",
      "end_time": "2024-01-01T09:21:00",
      "candle_count": 3,
      "avg_body_percent": 0.04,
      "is_valid": true,
      "age_minutes": 7
    }
  ],
  "count": 1,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L520-L570)

### Get Strategy Statistics
Get comprehensive strategy performance statistics.

**Endpoint**: `GET /strategies/statistics`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "timestamp": "2024-01-01T09:25:00",
  "consolidation_breakout": {
    "total_signals": 25,
    "winning_signals": 18,
    "losing_signals": 7,
    "win_rate": 72.0,
    "avg_adx_value": 24.5,
    "avg_box_height": 18.5,
    "breakout_success_rate": 68.0
  },
  "overall": {
    "active": true,
    "start_time": "2024-01-01T09:15:00",
    "uptime_minutes": 10,
    "symbols_monitored": 50
  },
  "recent_activity": {
    "last_signal_time": "2024-01-01T09:25:00",
    "signals_last_hour": 3,
    "boxes_detected_last_hour": 5
  }
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L680-L750)

### Get Strategy Performance
Get strategy performance analysis.

**Endpoint**: `GET /strategies/performance`  
**Query Parameters**: `days` (integer, default: 7, range: 1-30)  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "performance": {
    "analysis_period": {
      "days": 7,
      "start_date": "2023-12-25",
      "end_date": "2023-12-31"
    },
    "signal_summary": {
      "total_signals": 25,
      "upward_breakouts": 18,
      "downward_breakouts": 7,
      "upward_percentage": 72.0,
      "downward_percentage": 28.0
    },
    "confidence_analysis": {
      "high_confidence": 15,
      "medium_confidence": 7,
      "low_confidence": 3,
      "high_confidence_percentage": 60.0
    },
    "adx_analysis": {
      "average_adx": 24.5,
      "min_adx": 21.0,
      "max_adx": 28.0
    },
    "daily_distribution": {
      "2023-12-25": 3,
      "2023-12-26": 4,
      "2023-12-27": 5,
      "2023-12-28": 6,
      "2023-12-29": 4,
      "2023-12-30": 2,
      "2023-12-31": 1
    },
    "avg_signals_per_day": 3.57
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L752-L850)

## System Endpoints
The System API endpoints provide functionality for system monitoring, configuration management, and maintenance operations.

### Get System Status
Get overall system status.

**Endpoint**: `GET /system/status`  
**Authentication**: Required  
**Rate Limit**: 60 requests/minute

**Response (Success - 200)**:
```json
{
  "timestamp": "2024-01-01T09:25:00",
  "overall_status": "healthy",
  "components": {
    "trading": {
      "enabled": true,
      "active_positions": 5,
      "position_monitoring": true,
      "risk_monitoring": true,
      "emergency_stop": false
    },
    "pattern_detection": {
      "status": "active",
      "active_patterns": 12,
      "monitored_symbols": 50
    },
    "signal_generation": {
      "status": "active",
      "total_signals": 25,
      "recent_signals": 8
    },
    "indicators": {
      "status": "active",
      "monitored_symbols": 50
    },
    "database": {
      "status": "connected",
      "connection_pool": "active"
    }
  },
  "uptime": "N/A",
  "version": "1.0.0"
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L15-L150)

### Start Trading System
Start the trading system.

**Endpoint**: `POST /system/trading/start`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Trading system started successfully",
  "timestamp": "2024-01-01T09:25:00",
  "position_monitoring": true,
  "risk_monitoring": true
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Trading is disabled in configuration"
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L152-L200)

### Stop Trading System
Stop the trading system.

**Endpoint**: `POST /system/trading/stop`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Trading system stopped successfully",
  "timestamp": "2024-01-01T09:25:00",
  "position_monitoring": false,
  "risk_monitoring": false
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L202-L250)

### Emergency Stop
Activate emergency stop to close all positions and halt trading.

**Endpoint**: `POST /system/trading/emergency-stop`  
**Authentication**: Required  
**Rate Limit**: 3 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Emergency stop activated successfully",
  "timestamp": "2024-01-01T09:25:00",
  "closed_positions": [
    "123e4567-e89b-12d3-a456-426614174000",
    "123e4567-e89b-12d3-a456-426614174001"
  ],
  "total_closed": 2,
  "emergency_stop_active": true
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L252-L350)

### Get System Logs
Get system logs with filtering options.

**Endpoint**: `GET /system/logs`  
**Query Parameters**: 
- `level` (string, optional): Filter by log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- `limit` (integer, default: 100, range: 1-1000)
- `hours` (integer, default: 24, range: 1-168)

**Authentication**: Required  
**Rate Limit**: 20 requests/minute

**Response (Success - 200)**:
```json
{
  "logs": [
    {
      "id": "1",
      "event_type": "TRADE_EXECUTED",
      "message": "Breakout trade executed for RELIANCE",
      "level": "INFO",
      "timestamp": "2024-01-01T09:25:00",
      "details": {
        "trade_id": "123e4567-e89b-12d3-a456-426614174000",
        "symbol": "RELIANCE",
        "entry_price": 2505.0
      }
    }
  ],
  "total_count": 1,
  "time_range": {
    "start": "2024-01-01T08:25:00",
    "end": "2024-01-01T09:25:00",
    "hours": 1
  },
  "filters": {
    "level": "INFO",
    "limit": 100
  }
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L352-L400)

### Get System Configuration
Get current system configuration.

**Endpoint**: `GET /system/config`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "timestamp": "2024-01-01T09:25:00",
  "config": {
    "trading": {
      "enabled": true,
      "trading_start_time": "09:18",
      "trading_end_time": "10:30",
      "market_close_time": "15:30",
      "max_position_size": 50000.0,
      "max_daily_loss": 5000.0,
      "default_position_size": 10000.0,
      "risk_per_trade_percent": 1.0,
      "position_size_method": "FIXED",
      "breakeven_threshold": 0.5
    },
    "data": {
      "data_provider": "ZERODHA",
      "update_interval": 60,
      "historical_days": 30
    },
    "monitoring": {
      "monitored_symbols": 50,
      "symbols": ["RELIANCE", "HDFCBANK", "TCS", "HCLTECH", "ICICIBANK"]
    },
    "database": {
      "host": "localhost",
      "port": 5432,
      "name": "nifty_trading"
    }
  }
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L402-L467)

### Get System Performance
Get system performance metrics.

**Endpoint**: `GET /system/performance`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "timestamp": "2024-01-01T09:25:00",
  "performance": {
    "trading_performance": {
      "30_days": {
        "total_trades": 25,
        "winning_trades": 18,
        "losing_trades": 7,
        "win_rate": 72.0,
        "total_pnl": 12500.0,
        "avg_pnl": 500.0,
        "max_profit": 850.0,
        "max_loss": 450.0
      },
      "7_days": {
        "total_trades": 8,
        "winning_trades": 6,
        "losing_trades": 2,
        "win_rate": 75.0,
        "total_pnl": 3200.0,
        "avg_pnl": 400.0,
        "max_profit": 850.0,
        "max_loss": 450.0
      },
      "1_day": {
        "total_trades": 3,
        "winning_trades": 2,
        "losing_trades": 1,
        "win_rate": 66.7,
        "total_pnl": 950.0,
        "avg_pnl": 316.7,
        "max_profit": 850.0,
        "max_loss": 450.0
      }
    },
    "system_metrics": {
      "active_positions": 5,
      "monitoring_active": true,
      "risk_monitoring_active": true,
      "emergency_stop_active": false
    },
    "pattern_detection": {
      "total_active": 12,
      "symbols_monitored": 50,
      "patterns_detected_today": 15
    },
    "signal_generation": {
      "total_generated": 25,
      "recent_count": 8,
      "generation_rate_per_hour": 8
    }
  }
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L469-L550)

### Run Maintenance Cleanup
Run maintenance cleanup tasks.

**Endpoint**: `POST /system/maintenance/cleanup`  
**Authentication**: Required  
**Rate Limit**: 5 requests/day

**Response (Success - 200)**:
```json
{
  "message": "Maintenance cleanup completed",
  "timestamp": "2024-01-01T09:25:00",
  "results": {
    "patterns": {
      "expired_count": 5,
      "remaining_count": 7
    },
    "signals": {
      "cleaned_count": 10,
      "remaining_count": 15
    },
    "logs": {
      "deleted_count": 150,
      "retention_days": 30
    }
  }
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L552-L600)

### Get Candles
Get recent 1-minute candles for a symbol.

**Endpoint**: `GET /system/candles/{symbol}`  
**Path Parameter**: `symbol` (string)  
**Query Parameters**: `count` (integer, default: 100, range: 1-1000)  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "symbol": "RELIANCE",
  "candles": [
    {
      "symbol": "RELIANCE",
      "timestamp": "2024-01-01T09:25:00",
      "open": 2500.0,
      "high": 2510.0,
      "low": 2495.0,
      "close": 2505.0,
      "volume": 100000
    }
  ],
  "count": 1,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L602-L650)

### Health Check
Simple health check endpoint.

**Endpoint**: `GET /system/health`  
**Authentication**: Not required  
**Rate Limit**: 60 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T09:25:00",
  "checks": {
    "database": "ok",
    "trading": "ok"
  }
}
```

**Response (Degraded - 206)**:
```json
{
  "status": "degraded",
  "timestamp": "2024-01-01T09:25:00",
  "checks": {
    "database": "ok",
    "trading": "emergency_stop"
  }
}
```

**Response (Error - 503)**:
```json
{
  "status": "error",
  "timestamp": "2024-01-01T09:25:00",
  "error": "Database connection failed"
}
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L652-L700)

## Trades Endpoints
The Trades API endpoints provide functionality for trade management, position monitoring, and trade history.

### Get Active Trades
Get all active trades and positions.

**Endpoint**: `GET /trades/active`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "active_trades": [
    {
      "id": "123e4567-e89b-12d3-a456-426614174000",
      "symbol": "RELIANCE",
      "trade_type": "BREAKOUT_LONG",
      "entry_price": 2505.0,
      "entry_time": "2024-01-01T09:25:00",
      "stop_loss": 2495.0,
      "target": 2525.0,
      "quantity": 10,
      "current_price": 2510.0,
      "unrealized_pnl": 50.0,
      "position_value": 25100.0,
      "risk_amount": 100.0,
      "reward_amount": 200.0,
      "breakeven_moved": false,
      "adx_value": 25.5,
      "consolidation_box_id": 123
    }
  ],
  "summary": {
    "total_positions": 1,
    "total_value": 25100.0,
    "total_unrealized_pnl": 50.0,
    "monitoring_active": true,
    "risk_metrics": {
      "daily_pnl": 50.0,
      "daily_loss_utilization": 0.01,
      "position_utilization": 0.1
    }
  },
  "total_positions": 1,
  "monitoring_active": true
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L15-L100)

### Get Trade History
Get trade history with filtering options.

**Endpoint**: `GET /trades/history`  
**Query Parameters**:
- `symbol` (string, optional): Filter by symbol
- `status` (string, optional): Filter by status (OPEN, CLOSED)
- `days` (integer, default: 30, range: 1-365)
- `limit` (integer, default: 50, range: 1-200)

**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "trades": [
    {
      "id": "123e4567-e89b-12d3-a456-426614174000",
      "symbol": "RELIANCE",
      "trade_type": "BREAKOUT_LONG",
      "entry_price": 2505.0,
      "entry_time": "2024-01-01T09:25:00",
      "exit_price": 2525.0,
      "exit_time": "2024-01-01T10:15:00",
      "stop_loss": 2495.0,
      "target": 2525.0,
      "quantity": 10,
      "status": "CLOSED",
      "exit_reason": "TARGET_HIT",
      "pnl": 200.0,
      "adx_value": 25.5,
      "consolidation_box_id": 123,
      "created_at": "2024-01-01T09:25:00",
      "updated_at": "2024-01-01T10:15:00"
    }
  ],
  "total_count": 1,
  "filters": {
    "symbol": "RELIANCE",
    "status": "CLOSED",
    "days": 30
  },
  "date_range": {
    "start": "2023-12-02T09:25:00",
    "end": "2024-01-01T09:25:00"
  }
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L102-L200)

### Get Trade Statistics
Get trading statistics.

**Endpoint**: `GET /trades/statistics`  
**Query Parameters**: `days` (integer, default: 30, range: 1-365)  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "period_days": 30,
  "timestamp": "2024-01-01T09:25:00",
  "trading_stats": {
    "total_trades": 25,
    "winning_trades": 18,
    "losing_trades": 7,
    "win_rate": 72.0,
    "total_pnl": 12500.0,
    "avg_pnl": 500.0,
    "max_profit": 850.0,
    "max_loss": 450.0,
    "profit_factor": 2.8,
    "expectancy": 320.0
  },
  "current_positions": {
    "count": 5,
    "symbols": ["RELIANCE", "HDFCBANK", "TCS", "HCLTECH", "ICICIBANK"]
  },
  "risk_metrics": {
    "daily_pnl": 50.0,
    "daily_loss_utilization": 0.01,
    "position_utilization": 0.15,
    "current_drawdown": 0.0,
    "risk_level": "LOW"
  }
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L202-L250)

### Get Trade Details
Get details for a specific trade.

**Endpoint**: `GET /trades/{trade_id}`  
**Path Parameter**: `trade_id` (string, UUID format)  
**Authentication**: Required  
**Rate Limit**: 60 requests/minute

**Response (Success - 200)**:
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "symbol": "RELIANCE",
  "trade_type": "BREAKOUT_LONG",
  "status": "ACTIVE",
  "entry_price": 2505.0,
  "entry_time": "2024-01-01T09:25:00",
  "stop_loss": 2495.0,
  "target": 2525.0,
  "quantity": 10,
  "current_price": 2510.0,
  "unrealized_pnl": 50.0,
  "position_value": 25100.0,
  "breakeven_moved": false,
  "adx_value": 25.5,
  "consolidation_box_id": 123
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Invalid trade ID format"
}
```

**Response (Error - 404)**:
```json
{
  "detail": "Trade not found"
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L252-L350)

### Close Trade
Manually close a trade.

**Endpoint**: `POST /trades/{trade_id}/close`  
**Path Parameter**: `trade_id` (string, UUID format)  
**Request Body**:
```json
{
  "exit_reason": "MANUAL_CLOSE",
  "exit_price": 2515.0
}
```

**Authentication**: Required  
**Rate Limit**: 20 requests/minute

**Response (Success - 200)**:
```json
{
  "message": "Trade closed successfully",
  "trade_id": "123e4567-e89b-12d3-a456-426614174000",
  "exit_reason": "MANUAL_CLOSE",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Trade is not active or does not exist"
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L352-L400)

### Move Trade to Breakeven
Manually move trade to breakeven.

**Endpoint**: `POST /trades/{trade_id}/move-to-breakeven`  
**Path Parameter**: `trade_id` (string, UUID format)  
**Authentication**: Required  
**Rate Limit**: 20 requests/minute

**Response (Success - 200)**:
```json
{
  "message": "Trade moved to breakeven successfully",
  "trade_id": "123e4567-e89b-12d3-a456-426614174000",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Trade is not active or does not exist"
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L402-L450)

### Execute Manual Trade
Execute a manual trade.

**Endpoint**: `POST /trades/execute`  
**Request Body**:
```json
{
  "symbol": "RELIANCE",
  "trade_type": "BREAKOUT_LONG",
  "entry_price": 2505.0,
  "stop_loss": 2495.0,
  "target": 2525.0,
  "quantity": 10,
  "adx_value": 25.5,
  "consolidation_box_id": 123
}
```

**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "message": "Trade executed successfully",
  "trade_id": "123e4567-e89b-12d3-a456-426614174000",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": {
    "message": "Trade validation failed",
    "reasons": ["Position size exceeds maximum allowed"],
    "recommended_quantity": 8
  }
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L452-L500)

### Get Risk Status
Get current risk management status.

**Endpoint**: `GET /trades/risk/status`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "healthy",
  "risk_metrics": {
    "daily_pnl": 50.0,
    "daily_loss_limit": 5000.0,
    "daily_loss_utilization": 0.01,
    "position_count": 5,
    "max_positions": 10,
    "position_utilization": 0.5,
    "total_exposure": 125000.0,
    "max_exposure": 500000.0,
    "exposure_utilization": 0.25,
    "current_drawdown": 0.0,
    "max_drawdown": 1500.0,
    "largest_position_percent": 0.15,
    "risk_level": "LOW"
  },
  "risk_alerts": [],
  "trading_halted": false,
  "can_open_positions": true,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L502-L550)

### Reset Emergency Stop
Reset emergency stop.

**Endpoint**: `POST /trades/risk/reset-emergency-stop`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "message": "Emergency stop reset successfully",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L552-L600)

## Zerodha Endpoints
The Zerodha API endpoints provide functionality for managing Zerodha integration, testing connectivity, and monitoring integration status.

### Get Integration Status
Get comprehensive Zerodha integration status.

**Endpoint**: `GET /zerodha/status`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "timestamp": "2024-01-01T09:25:00",
  "integration_status": {
    "connected": true,
    "authenticated": true,
    "paper_trading": true,
    "last_sync": "2024-01-01T09:24:00",
    "sync_interval": 60,
    "order_manager": {
      "active": true,
      "last_order_sync": "2024-01-01T09:24:30",
      "pending_orders": 0,
      "failed_orders": 0
    },
    "market_data": {
      "connected": true,
      "last_update": "2024-01-01T09:24:50",
      "symbols_subscribed": 50
    }
  }
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L15-L50)

### Get Health Status
Get Zerodha integration health check.

**Endpoint**: `GET /zerodha/health`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "timestamp": "2024-01-01T09:25:00",
  "health": {
    "overall_health": "healthy",
    "api_connection": "connected",
    "rate_limit_remaining": 95,
    "timeout_threshold": 30,
    "retry_attempts": 0,
    "last_request_time": "2024-01-01T09:24:55",
    "response_time_ms": 150,
    "error_rate": 0.0
  }
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L52-L100)

### Initialize Integration
Initialize Zerodha integration.

**Endpoint**: `POST /zerodha/initialize`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "message": "Zerodha integration initialized successfully",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Zerodha integration is disabled in settings"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L102-L150)

### Get Integration Configuration
Get Zerodha integration configuration.

**Endpoint**: `GET /zerodha/config`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "config": {
    "zerodha_enabled": true,
    "paper_trading": true,
    "credentials_configured": true,
    "rate_limit": 100,
    "timeout": 30,
    "retry_attempts": 3,
    "api_key_configured": true,
    "user_id": "AB123***"
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L152-L200)

### Get NIFTY 50 Real-time Data
Get real-time data for all NIFTY 50 stocks.

**Endpoint**: `GET /zerodha/market-data/nifty50`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "data": [
    {
      "symbol": "RELIANCE",
      "instrument_token": 738561,
      "last_price": 2505.0,
      "change": 1.2,
      "volume": 100000,
      "buy_quantity": 5000,
      "sell_quantity": 3000,
      "ohlc": {
        "open": 2495.0,
        "high": 2510.0,
        "low": 2490.0,
        "close": 2498.0
      }
    }
  ],
  "stocks_count": 1,
  "timestamp": "2024-01-01T09:25:00",
  "data_type": "realtime_ohlc"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L202-L250)

### Test Market Data
Test Zerodha market data functionality.

**Endpoint**: `GET /zerodha/market-data/test`  
**Query Parameters**: `symbols` (string, optional, comma-separated)  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "test_results": {
    "RELIANCE": {
      "success": true,
      "last_price": 2505.0,
      "response_time_ms": 120,
      "timestamp": "2024-01-01T09:25:00"
    },
    "HDFCBANK": {
      "success": true,
      "last_price": 1500.0,
      "response_time_ms": 145,
      "timestamp": "2024-01-01T09:25:00"
    }
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L252-L300)

### Get Market Data Status
Get market data service status.

**Endpoint**: `GET /zerodha/market-data/status`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "market_status": {
    "connected": true,
    "subscribed_symbols": 50,
    "last_update": "2024-01-01T09:24:50",
    "update_interval": 1
  },
  "service_info": {
    "uptime": "2h 15m",
    "memory_usage": "150MB",
    "cpu_usage": "25%",
    "active_connections": 1
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L302-L350)

### Test Order Management
Test Zerodha order management functionality.

**Endpoint**: `GET /zerodha/orders/test`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "test_results": {
    "connection": {
      "success": true,
      "response_time_ms": 180
    },
    "order_placement": {
      "success": true,
      "order_id": "1234567890",
      "test_symbol": "RELIANCE",
      "test_quantity": 1,
      "test_type": "BUY"
    },
    "order_modification": {
      "success": true,
      "modified_order_id": "1234567890"
    },
    "order_cancellation": {
      "success": true,
      "cancelled_order_id": "1234567890"
    },
    "position_sync": {
      "success": true,
      "positions_count": 5
    }
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L352-L400)

### Get Order Statistics
Get order management statistics.

**Endpoint**: `GET /zerodha/orders/statistics`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "statistics": {
    "total_orders": 25,
    "successful_orders": 24,
    "failed_orders": 1,
    "success_rate": 96.0,
    "average_execution_time_ms": 250,
    "pending_orders": 0,
    "cancelled_orders": 1,
    "modified_orders": 3,
    "today_volume": 250000.0
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L402-L450)

### Synchronize Orders
Synchronize orders with Zerodha.

**Endpoint**: `POST /zerodha/orders/sync`  
**Authentication**: Required  
**Rate Limit**: 10 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "sync_result": {
    "orders_synced": 25,
    "new_orders": 3,
    "updated_orders": 2,
    "cancelled_orders": 1,
    "sync_duration_ms": 450,
    "timestamp": "2024-01-01T09:25:00"
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L452-L500)

### Get Instruments
Get available instruments from Zerodha.

**Endpoint**: `GET /zerodha/instruments`  
**Authentication**: Required  
**Rate Limit**: 10 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "instruments": [
    {
      "symbol": "RELIANCE",
      "instrument_token": 738561,
      "name": "RELIANCE INDUSTRIES LIMITED",
      "last_price": 2505.0,
      "tick_size": 0.05,
      "lot_size": 1
    }
  ],
  "count": 1,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L502-L550)

### Get Positions
Get current positions from Zerodha.

**Endpoint**: `GET /zerodha/positions`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "positions": [
    {
      "symbol": "RELIANCE",
      "instrument_token": 738561,
      "quantity": 10,
      "overnight_quantity": 10,
      "multiplier": 1,
      "product": "MIS",
      "average_price": 2505.0,
      "close_price": 2498.0,
      "last_price": 2510.0,
      "buy_quantity": 0,
      "buy_price": 0,
      "buy_value": 0,
      "buy_m2m": 0,
      "sell_quantity": 0,
      "sell_price": 0,
      "sell_value": 0,
      "sell_m2m": 0,
      "m2m": 50.0,
      "unrealised": 50.0,
      "realised": 0,
      "pnl": 50.0,
      "last_trade_time": "2024-01-01T09:25:00"
    }
  ],
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L552-L600)

### Get Holdings
Get portfolio holdings from Zerodha.

**Endpoint**: `GET /zerodha/holdings`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "holdings": [
    {
      "symbol": "RELIANCE",
      "instrument_token": 738561,
      "quantity": 10,
      "t1_quantity": 0,
      "isin": "INE002A01018",
      "authorised_to_sell": true,
      "average_price": 2505.0,
      "close_price": 2498.0,
      "last_price": 2510.0,
      "buy_price": 2505.0,
      "sell_price": 2510.0,
      "pnl": 50.0,
      "day_change": 1.2,
      "day_change_percentage": 1.2,
      "quantity_precision": 0,
      "product": "CNC",
      "collateral_quantity": 0,
      "collateral_type": "",
      "quantity_shorted": 0
    }
  ],
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L602-L650)

### Synchronize All Data
Synchronize all data with Zerodha.

**Endpoint**: `POST /zerodha/sync`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "sync_results": {
    "market_data": {
      "success": true,
      "symbols_updated": 50,
      "update_duration_ms": 300
    },
    "orders": {
      "success": true,
      "orders_synced": 25,
      "sync_duration_ms": 450
    },
    "positions": {
      "success": true,
      "positions_synced": 5,
      "sync_duration_ms": 200
    },
    "holdings": {
      "success": true,
      "holdings_synced": 50,
      "sync_duration_ms": 250
    },
    "total_duration_ms": 1200,
    "timestamp": "2024-01-01T09:25:00"
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L652-L700)

### Validate Session
Validate Zerodha API session.

**Endpoint**: `POST /zerodha/validate-session`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "session_valid": true,
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L702-L750)

### Get Connection Information
Get Zerodha connection information.

**Endpoint**: `GET /zerodha/connection-info`  
**Authentication**: Required  
**Rate Limit**: 30 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "connection_info": {
    "connected": true,
    "authenticated": true,
    "session_expiry": "2024-01-02T09:25:00",
    "heartbeat_interval": 30,
    "last_heartbeat": "2024-01-01T09:24:30",
    "connection_duration": "2h 15m",
    "api_rate_limit": 100,
    "rate_limit_remaining": 95,
    "timeout": 30
  },
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L752-L800)

### Get Login URL
Generate Zerodha login URL for OAuth flow.

**Endpoint**: `GET /zerodha/login-url`  
**Authentication**: Required  
**Rate Limit**: 10 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "login_url": "https://kite.zerodha.com/connect/login?api_key=your_api_key&v=3",
  "message": "Visit this URL to authenticate with Zerodha",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L802-L850)

### Handle OAuth Callback
Handle Zerodha OAuth callback and generate access token.

**Endpoint**: `GET /zerodha/callback`  
**Query Parameters**: 
- `request_token` (string, required)
- `action` (string, required, must be "login")

**Authentication**: Not required  
**Rate Limit**: 5 requests/minute

**Response (Success - 200)**:
```json
{
  "status": "success",
  "message": "Authentication successful! Zerodha integration is now active.",
  "user_id": "AB12345",
  "redirect": "/",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Response (Error - 400)**:
```json
{
  "detail": "Authentication failed: Invalid request token"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L852-L950)

### Logout from Zerodha
Logout from Zerodha and clear stored credentials.

**Endpoint**: `POST /zerodha/logout`  
**Authentication**: Required  
**Rate Limit**: 5 requests/hour

**Response (Success - 200)**:
```json
{
  "status": "success",
  "message": "Successfully logged out from Zerodha",
  "timestamp": "2024-01-01T09:25:00"
}
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L952-L1000)

## Request and Response Schemas
This section documents the Pydantic models used for request validation and response serialization.

### SignalType Enum
Trading signal types.

```python
class SignalType(str, Enum):
    BREAKOUT_LONG = "BREAKOUT_LONG"
    BREAKOUT_SHORT = "BREAKOUT_SHORT"
    REVERSAL_LONG = "REVERSAL_LONG"
    REVERSAL_SHORT = "REVERSAL_SHORT"
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L15-L22)

### TradeType Enum
Trade direction types.

```python
class TradeType(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L25-L28)

### SignalStrength Enum
Signal confidence levels.

```python
class SignalStrength(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L31-L37)

### TradeStatus Enum
Trade status types.

```python
class TradeStatus(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L40-L46)

### ExitReason Enum
Trade exit reasons.

```python
class ExitReason(str, Enum):
    TARGET_HIT = "TARGET_HIT"
    STOP_LOSS = "STOP_LOSS"
    BREAKEVEN = "BREAKEVEN"
    MARKET_CLOSE = "MARKET_CLOSE"
    MANUAL_CLOSE = "MANUAL_CLOSE"
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L49-L58)

### CandleDataSchema
Schema for candle data.

```python
class CandleDataSchema(BaseModel):
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    
    @property
    def body_size_percent(self) -> float: ...
    @property
    def is_bullish(self) -> bool: ...
    @property
    def is_bearish(self) -> bool: ...
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L61-L100)

### ConsolidationBoxSchema
Schema for consolidation box patterns.

```python
class ConsolidationBoxSchema(BaseModel):
    id: Optional[int] = None
    symbol: str
    start_time: datetime
    end_time: datetime
    high: float
    low: float
    is_active: bool = True
    candle_count: int = Field(default=3, ge=3)
    avg_body_size_percent: Optional[float] = None
    created_at: Optional[datetime] = None
    
    @property
    def box_height(self) -> float: ...
    @property
    def box_midpoint(self) -> float: ...
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L103-L140)

### TradingSignalSchema
Schema for trading signals.

```python
class TradingSignalSchema(BaseModel):
    id: Optional[int] = None
    symbol: str
    signal_type: SignalType
    timestamp: datetime
    entry_price: float
    stop_loss: float
    target: float
    adx_value: float = Field(..., ge=0, le=100)
    consolidation_box_id: Optional[int] = None
    is_executed: bool = False
    trade_id: Optional[uuid.UUID] = None
    created_at: Optional[datetime] = None
    
    @property
    def is_long(self) -> bool: ...
    @property
    def is_short(self) -> bool: ...
    @property
    def risk_amount(self) -> float: ...
    @property
    def reward_amount(self) -> float: ...
    @property
    def risk_reward_ratio(self) -> float: ...
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L143-L200)

### TradeSchema
Schema for trades.

```python
class TradeSchema(BaseModel):
    id: Optional[uuid.UUID] = None
    symbol: str
    trade_type: SignalType
    entry_price: float
    entry_time: datetime
    stop_loss: float
    target: float
    quantity: int
    status: TradeStatus = TradeStatus.OPEN
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    pnl: Optional[float] = None
    exit_reason: Optional[ExitReason] = None
    consolidation_box_id: Optional[int] = None
    adx_value: Optional[float] = None
    breakeven_moved: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    
    @property
    def is_long(self) -> bool: ...
    @property
    def is_short(self) -> bool: ...
    @property
    def risk_amount(self) -> float: ...
    @property
    def reward_amount(self) -> float: ...
    def calculate_unrealized_pnl(self, current_price: float) -> float: ...
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L203-L270)

### TradeCreateRequest
Request schema for creating trades.

```python
class TradeCreateRequest(BaseModel):
    symbol: str
    trade_type: SignalType
    entry_price: float
    stop_loss: float
    target: float
    quantity: int
    consolidation_box_id: Optional[int] = None
    adx_value: Optional[float] = None
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L352-L370)

### TradeUpdateRequest
Request schema for updating trades.

```python
class TradeUpdateRequest(BaseModel):
    exit_price: Optional[float] = None
    exit_reason: Optional[ExitReason] = None
    status: Optional[TradeStatus] = None
    stop_loss: Optional[float] = None
    target: Optional[float] = None
    breakeven_moved: Optional[bool] = None
```

**Section sources**
- [schemas.py](file://app/models/schemas.py#L373-L385)

## Authentication and Security
The API implements multiple layers of security to protect trading operations and sensitive data.

### API Key Authentication
All endpoints (except health check) require API key authentication via the `X-API-Key` header.

**Example**:
```bash
curl -X GET "http://localhost:8000/system/status" \
  -H "X-API-Key: your-api-key-here"
```

The API key is configured in the `.env` file or environment variables:
```
SECRET_KEY=your-secret-key-change-in-production
```

### Input Validation
All request data is validated using Pydantic models with comprehensive validation rules:

- **Type validation**: Ensure correct data types
- **Range validation**: Enforce numeric ranges and string lengths
- **Business logic validation**: Validate trading rules (e.g., stop loss below entry for long trades)
- **Symbol validation**: Verify symbols are in the NIFTY 50 list

### Security Considerations
- **Rate limiting**: Prevent abuse and protect system resources
- **Input sanitization**: Prevent injection attacks
- **Sensitive data protection**: Never expose API secrets in responses
- **Environment-specific configuration**: Different security settings for development vs production
- **Error handling**: Generic error messages to prevent information disclosure

### Configuration Security
The system enforces security best practices through configuration validation:

- **Production checks**: Validate that default secrets are changed
- **Database security**: Require passwords in production
- **Credential validation**: Ensure Zerodha credentials are properly configured

**Section sources**
- [config.py](file://app/core/config.py#L1-L445)
- [schemas.py](file://app/models/schemas.py#L1-L493)

## Rate Limiting and Versioning
The API implements rate limiting and follows backward compatibility practices.

### Rate Limiting Policy
The system implements rate limiting to prevent abuse and ensure fair usage:

- **Control endpoints**: 5-10 requests/minute (critical operations)
- **Strategies endpoints**: 10-30 requests/minute (frequent monitoring)
- **System endpoints**: 10-60 requests/minute (status and configuration)
- **Trades endpoints**: 20-60 requests/minute (trade management)
- **Zerodha endpoints**: 5-30 requests/minute (external API integration)

Rate limits are configured in the settings:
```python
ZERODHA_RATE_LIMIT: int = 100  # Requests per minute
```

### Versioning Strategy
The current API uses a simple versioning approach:

- **URL-based versioning**: Future versions will use `/v1/`, `/v2/` prefixes
- **Backward compatibility**: Maintain existing endpoints when adding new features
- **Deprecation policy**: Mark endpoints as deprecated before removal
- **Semantic versioning**: Follow MAJOR.MINOR.PATCH versioning for releases

The current version is 1.0.0, indicated in system responses:
```json
{
  "version": "1.0.0"
}
```

### Backward Compatibility
The system maintains backward compatibility through:

- **Non-breaking changes**: Adding new fields to responses
- **Optional parameters**: Making new query parameters optional
- **Deprecation headers**: Using `Deprecated` HTTP headers for soon-to-be-removed endpoints
- **Long deprecation period**: 6 months notice before removing endpoints

**Section sources**
- [config.py](file://app/core/config.py#L1-L445)
- [system.py](file://app/api/endpoints/system.py#L15-L700)

## Client Examples
This section provides practical examples for interacting with the API.

### Starting Strategy
Start strategy execution.

**cURL**:
```bash
curl -X POST "http://localhost:8000/strategies/start" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json"
```

**Python**:
```python
import requests

response = requests.post(
    "http://localhost:8000/strategies/start",
    headers={"X-API-Key": "your-api-key"}
)

if response.status_code == 200:
    print("Strategy started successfully")
else:
    print(f"Error: {response.json()}")
```

**JavaScript**:
```javascript
fetch('http://localhost:8000/strategies/start', {
    method: 'POST',
    headers: {
        'X-API-Key': 'your-api-key',
        'Content-Type': 'application/json'
    }
})
.then(response => response.json())
.then(data => console.log('Strategy started:', data))
.catch(error => console.error('Error:', error));
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L52-L85)

### Stopping Strategy
Stop strategy execution.

**cURL**:
```bash
curl -X POST "http://localhost:8000/strategies/stop" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json"
```

**Python**:
```python
import requests

response = requests.post(
    "http://localhost:8000/strategies/stop",
    headers={"X-API-Key": "your-api-key"}
)

if response.status_code == 200:
    print("Strategy stopped successfully")
else:
    print(f"Error: {response.json()}")
```

**JavaScript**:
```javascript
fetch('http://localhost:8000/strategies/stop', {
    method: 'POST',
    headers: {
        'X-API-Key': 'your-api-key',
        'Content-Type': 'application/json'
    }
})
.then(response => response.json())
.then(data => console.log('Strategy stopped:', data))
.catch(error => console.error('Error:', error));
```

**Section sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L87-L120)

### Retrieving Trade Status
Get active trades and their status.

**cURL**:
```bash
curl -X GET "http://localhost:8000/trades/active" \
  -H "X-API-Key: your-api-key"
```

**Python**:
```python
import requests

response = requests.get(
    "http://localhost:8000/trades/active",
    headers={"X-API-Key": "your-api-key"}
)

if response.status_code == 200:
    data = response.json()
    print(f"Active trades: {data['total_positions']}")
    for trade in data['active_trades']:
        print(f"{trade['symbol']}: PnL = {trade['unrealized_pnl']}")
else:
    print(f"Error: {response.json()}")
```

**JavaScript**:
```javascript
fetch('http://localhost:8000/trades/active', {
    headers: {
        'X-API-Key': 'your-api-key'
    }
})
.then(response => response.json())
.then(data => {
    console.log(`Active trades: ${data.total_positions}`);
    data.active_trades.forEach(trade => {
        console.log(`${trade.symbol}: PnL = ${trade.unrealized_pnl}`);
    });
})
.catch(error => console.error('Error:', error));
```

**Section sources**
- [trades.py](file://app/api/endpoints/trades.py#L15-L100)

### Fetching System Metrics
Get system performance metrics.

**cURL**:
```bash
curl -X GET "http://localhost:8000/system/performance" \
  -H "X-API-Key: your-api-key"
```

**Python**:
```python
import requests

response = requests.get(
    "http://localhost:8000/system/performance",
    headers={"X-API-Key": "your-api-key"}
)

if response.status_code == 200:
    data = response.json()
    stats = data['performance']['trading_performance']['1_day']
    print(f"Today's performance:")
    print(f"Win rate: {stats['win_rate']}%")
    print(f"Total PnL: {stats['total_pnl']}")
else:
    print(f"Error: {response.json()}")
```

**JavaScript**:
```javascript
fetch('http://localhost:8000/system/performance', {
    headers: {
        'X-API-Key': 'your-api-key'
    }
})
.then(response => response.json())
.then(data => {
    const stats = data.performance.trading_performance['1_day'];
    console.log(`Today's performance:`);
    console.log(`Win rate: ${stats.win_rate}%`);
    console.log(`Total PnL: ${stats.total_pnl}`);
})
.catch(error => console.error('Error:', error));
```

**Section sources**
- [system.py](file://app/api/endpoints/system.py#L469-L550)

### Interacting with Zerodha Integration
Get real-time data from Zerodha.

**cURL**:
```bash
curl -X GET "http://localhost:8000/zerodha/market-data/nifty50" \
  -H "X-API-Key: your-api-key"
```

**Python**:
```python
import requests

response = requests.get(
    "http://localhost:8000/zerodha/market-data/nifty50",
    headers={"X-API-Key": "your-api-key"}
)

if response.status_code == 200:
    data = response.json()
    print(f"Got data for {data['stocks_count']} stocks")
    for stock in data['data']:
        print(f"{stock['symbol']}: {stock['last_price']}")
else:
    print(f"Error: {response.json()}")
```

**JavaScript**:
```javascript
fetch('http://localhost:8000/zerodha/market-data/nifty50', {
    headers: {
        'X-API-Key': 'your-api-key'
    }
})
.then(response => response.json())
.then(data => {
    console.log(`Got data for ${data.stocks_count} stocks`);
    data.data.forEach(stock => {
        console.log(`${stock.symbol}: ${stock.last_price}`);
    });
})
.catch(error => console.error('Error:', error));
```

**Section sources**
- [zerodha.py](file://app/api/endpoints/zerodha.py#L202-L250)
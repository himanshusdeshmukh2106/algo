"""
System API endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for system control,
monitoring, and configuration management.
"""

from fastapi import APIRouter, HTTPException, Body
from typing import List, Dict, Any, Optional
from datetime import datetime

from app.core.logging import get_logger
from app.core.config import settings
from app.services.trade_manager import trade_manager
from app.services.risk_manager import risk_manager
from app.services.pattern_detection import pattern_manager
from app.services.signal_generator import signal_generator
from app.services.indicator_manager import indicator_manager
from app.websocket.broadcaster import real_time_broadcaster
from app.database.operations import db_service
from app.models.schemas import ExitReason
from datetime import timedelta

logger = get_logger(__name__)

router = APIRouter()

@router.get("/status")
async def get_system_status():
    """Get overall system status"""
    try:
        # Get component statuses
        components = {}
        
        # Trading system status
        components["trading"] = {
            "enabled": settings.TRADING_ENABLED,
            "active_positions": len(trade_manager.get_active_positions()),
            "position_monitoring": trade_manager.position_monitoring_active,
            "risk_monitoring": risk_manager.monitoring_active,
            "emergency_stop": risk_manager.emergency_stop_active
        }
        
        # Pattern detection status
        try:
            pattern_stats = pattern_manager.get_pattern_statistics()
            components["pattern_detection"] = {
                "status": "active",
                "active_patterns": pattern_stats.get("total_active", 0),
                "monitored_symbols": len(settings.nifty50_symbols_list)
            }
        except Exception as e:
            components["pattern_detection"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Signal generation status
        try:
            signal_stats = signal_generator.get_signal_statistics()
            components["signal_generation"] = {
                "status": "active",
                "total_signals": signal_stats.get("total_generated", 0),
                "recent_signals": signal_stats.get("recent_count", 0)
            }
        except Exception as e:
            components["signal_generation"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Indicator calculation status
        try:
            components["indicators"] = {
                "status": "active",
                "monitored_symbols": len(settings.nifty50_symbols_list)
            }
        except Exception as e:
            components["indicators"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Database status
        try:
            # Simple database health check
            await db_service.health_check()
            components["database"] = {
                "status": "connected",
                "connection_pool": "active"
            }
        except Exception as e:
            components["database"] = {
                "status": "error",
                "error": str(e)
            }
        
        # Determine overall status
        overall_status = "healthy"
        for component, status in components.items():
            if status.get("status") == "error" or (component == "trading" and status.get("emergency_stop")):
                overall_status = "degraded"
                break
        
        return {
            "timestamp": datetime.now(),
            "overall_status": overall_status,
            "components": components,
            "uptime": "N/A",  # Would need to track startup time
            "version": "1.0.0"
        }
    
    except Exception as e:
        logger.error("Failed to get system status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve system status")

@router.post("/trading/start")
async def start_trading():
    """Start the trading system"""
    try:
        if not settings.TRADING_ENABLED:
            raise HTTPException(status_code=400, detail="Trading is disabled in configuration")
        
        if risk_manager.emergency_stop_active:
            raise HTTPException(status_code=400, detail="Emergency stop is active. Reset it first.")
        
        # Start position monitoring
        await trade_manager.start_position_monitoring()
        
        # Start risk monitoring
        await risk_manager.start_risk_monitoring()
        
        # Log system event
        await db_service.log_system_event(
            "TRADING_STARTED",
            "Trading system started manually",
            {"timestamp": datetime.now()}
        )
        
        return {
            "message": "Trading system started successfully",
            "timestamp": datetime.now(),
            "position_monitoring": True,
            "risk_monitoring": True
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to start trading system", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to start trading system")

@router.post("/trading/stop")
async def stop_trading():
    """Stop the trading system"""
    try:
        # Stop position monitoring
        trade_manager.stop_position_monitoring()
        
        # Stop risk monitoring
        risk_manager.stop_risk_monitoring()
        
        # Log system event
        await db_service.log_system_event(
            "TRADING_STOPPED",
            "Trading system stopped manually",
            {"timestamp": datetime.now()}
        )
        
        return {
            "message": "Trading system stopped successfully",
            "timestamp": datetime.now(),
            "position_monitoring": False,
            "risk_monitoring": False
        }
    
    except Exception as e:
        logger.error("Failed to stop trading system", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to stop trading system")

@router.post("/trading/emergency-stop")
async def emergency_stop():
    """Emergency stop - close all positions and halt trading"""
    try:
        # Activate emergency stop
        risk_manager.emergency_stop_active = True
        
        # Close all active positions
        active_positions = trade_manager.get_active_positions()
        closed_positions = []
        
        for trade_id in list(active_positions.keys()):
            success = await trade_manager.close_position(trade_id, ExitReason.EMERGENCY_STOP)
            if success:
                closed_positions.append(trade_id)
        
        # Stop all monitoring
        trade_manager.stop_position_monitoring()
        risk_manager.stop_risk_monitoring()
        
        # Log emergency event
        await db_service.log_system_event(
            "EMERGENCY_STOP",
            "Emergency stop activated - all positions closed",
            {
                "timestamp": datetime.now(),
                "closed_positions": closed_positions,
                "total_closed": len(closed_positions)
            },
            "CRITICAL"
        )
        
        return {
            "message": "Emergency stop activated successfully",
            "timestamp": datetime.now(),
            "closed_positions": closed_positions,
            "total_closed": len(closed_positions),
            "emergency_stop_active": True
        }
    
    except Exception as e:
        logger.error("Failed to execute emergency stop", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to execute emergency stop")

@router.get("/logs")
async def get_system_logs(
    level: Optional[str] = None,
    limit: int = 100,
    hours: int = 24
):
    """Get system logs"""
    try:
        # Calculate time range
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours)
        
        # Get logs from database
        logs = await db_service.get_system_events(start_time, end_time, level, limit)
        
        # Format logs
        formatted_logs = []
        for log in logs:
            log_entry = {
                "id": str(log.id),
                "event_type": log.event_type,
                "message": log.message,
                "level": log.level,
                "timestamp": log.timestamp,
                "details": log.details
            }
            formatted_logs.append(log_entry)
        
        return {
            "logs": formatted_logs,
            "total_count": len(formatted_logs),
            "time_range": {
                "start": start_time,
                "end": end_time,
                "hours": hours
            },
            "filters": {
                "level": level,
                "limit": limit
            }
        }
    
    except Exception as e:
        logger.error("Failed to get system logs", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve system logs")

@router.get("/config")
async def get_system_config():
    """Get current system configuration"""
    try:
        config_data = {
            "trading": {
                "enabled": settings.TRADING_ENABLED,
                "trading_start_time": settings.trading.TRADING_START_TIME,
                "trading_end_time": settings.trading.TRADING_END_TIME,
                "market_close_time": settings.trading.MARKET_CLOSE_TIME,
                "max_position_size": settings.trading.MAX_POSITION_SIZE,
                "max_daily_loss": settings.trading.MAX_DAILY_LOSS,
                "default_position_size": settings.trading.DEFAULT_POSITION_SIZE,
                "risk_per_trade_percent": settings.trading.RISK_PER_TRADE_PERCENT,
                "position_size_method": settings.trading.POSITION_SIZE_METHOD,
                "breakeven_threshold": settings.trading.BREAKEVEN_THRESHOLD
            },
            "data": {
                "data_provider": settings.DATA_PROVIDER,
                "update_interval": settings.DATA_UPDATE_INTERVAL,
                "historical_days": settings.HISTORICAL_DATA_DAYS
            },
            "monitoring": {
                "monitored_symbols": len(settings.nifty50_symbols_list),
                "symbols": settings.nifty50_symbols_list[:10]  # First 10 for display
            },
            "database": {
                "host": settings.database.DATABASE_HOST,
                "port": settings.database.DATABASE_PORT,
                "name": settings.database.DATABASE_NAME
            }
        }
        
        return {
            "timestamp": datetime.now(),
            "config": config_data
        }
    
    except Exception as e:
        logger.error("Failed to get system config", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve system configuration")

@router.get("/performance")
async def get_system_performance():
    """Get system performance metrics"""
    try:
        # Get trading statistics
        stats_30d = await db_service.get_trading_statistics(30)
        stats_7d = await db_service.get_trading_statistics(7)
        stats_1d = await db_service.get_trading_statistics(1)
        
        # Get component performance
        performance_data = {
            "trading_performance": {
                "30_days": stats_30d,
                "7_days": stats_7d,
                "1_day": stats_1d
            },
            "system_metrics": {
                "active_positions": len(trade_manager.get_active_positions()),
                "monitoring_active": trade_manager.position_monitoring_active,
                "risk_monitoring_active": risk_manager.monitoring_active,
                "emergency_stop_active": risk_manager.emergency_stop_active
            },
            "pattern_detection": pattern_manager.get_pattern_statistics(),
            "signal_generation": signal_generator.get_signal_statistics()
        }
        
        return {
            "timestamp": datetime.now(),
            "performance": performance_data
        }
    
    except Exception as e:
        logger.error("Failed to get system performance", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve system performance")

@router.post("/maintenance/cleanup")
async def run_maintenance_cleanup():
    """Run maintenance cleanup tasks"""
    try:
        cleanup_results = {}
        
        # Clean up old patterns
        try:
            cleanup_results["patterns"] = await pattern_manager.cleanup_expired_patterns()
        except Exception as e:
            cleanup_results["patterns"] = {"error": str(e)}
        
        # Clean up old signals
        try:
            cleanup_results["signals"] = signal_generator.cleanup_old_signals()
        except Exception as e:
            cleanup_results["signals"] = {"error": str(e)}
        
        # Clean up old logs (keep last 30 days)
        try:
            cutoff_date = datetime.now() - timedelta(days=30)
            cleanup_results["logs"] = await db_service.cleanup_old_events(cutoff_date)
        except Exception as e:
            cleanup_results["logs"] = {"error": str(e)}
        
        # Log maintenance event
        await db_service.log_system_event(
            "MAINTENANCE_CLEANUP",
            "Maintenance cleanup completed",
            cleanup_results
        )
        
        return {
            "message": "Maintenance cleanup completed",
            "timestamp": datetime.now(),
            "results": cleanup_results
        }
    
    except Exception as e:
        logger.error("Failed to run maintenance cleanup", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to run maintenance cleanup")

@router.get("/candles/{symbol}")
async def get_candles(symbol: str, count: int = 100):
    """Get recent 1-minute candles for a symbol"""
    try:
        # Get candles from the broadcaster's candle aggregator
        candles = real_time_broadcaster.get_recent_candles(symbol, count)
        
        return {
            "symbol": symbol,
            "candles": candles,
            "count": len(candles),
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error(f"Failed to get candles for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve candles")

@router.get("/candles/{symbol}/latest")
async def get_latest_candle(symbol: str):
    """Get the latest 1-minute candle for a symbol"""
    try:
        # Get latest candle from the broadcaster
        candle = real_time_broadcaster.get_latest_candle(symbol)
        
        if candle:
            return {
                "symbol": symbol,
                "candle": candle,
                "timestamp": datetime.now()
            }
        else:
            return {
                "symbol": symbol,
                "candle": None,
                "message": "No candle data available",
                "timestamp": datetime.now()
            }
    
    except Exception as e:
        logger.error(f"Failed to get latest candle for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve latest candle")

@router.get("/health")
async def health_check():
    """Simple health check endpoint"""
    try:
        # Basic health checks
        health_data = {
            "status": "healthy",
            "timestamp": datetime.now(),
            "checks": {}
        }
        
        # Database check
        try:
            await db_service.health_check()
            health_data["checks"]["database"] = "ok"
        except Exception as e:
            health_data["checks"]["database"] = "error"
            health_data["status"] = "degraded"
        
        # Trading system check
        if risk_manager.emergency_stop_active:
            health_data["checks"]["trading"] = "emergency_stop"
            health_data["status"] = "degraded"
        else:
            health_data["checks"]["trading"] = "ok"
        
        return health_data
    
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        return {
            "status": "error",
            "timestamp": datetime.now(),
            "error": str(e)
        }
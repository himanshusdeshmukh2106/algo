"""
Strategy API endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for strategy status,
pattern information, and signal monitoring.
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from app.core.logging import get_logger
from app.services.pattern_detection import pattern_manager
from app.services.pattern_lifecycle import pattern_lifecycle_manager, PatternState
from app.services.signal_generator import signal_generator
from app.services.indicator_manager import indicator_manager
from app.core.config import settings

logger = get_logger(__name__)

router = APIRouter()

@router.get("/status")
async def get_strategy_status():
    """Get overall strategy status and statistics"""
    try:
        # Get pattern statistics
        pattern_stats = pattern_manager.get_pattern_statistics()
        
        # Get lifecycle statistics
        lifecycle_stats = pattern_lifecycle_manager.get_lifecycle_statistics()
        
        # Get signal statistics
        signal_stats = signal_generator.get_signal_statistics()
        
        # Get indicator summary for a few key symbols
        key_symbols = settings.nifty50_symbols_list[:5]  # First 5 symbols
        indicator_summary = await indicator_manager.get_indicator_summary(key_symbols)
        
        return {
            "timestamp": datetime.now(),
            "strategy_enabled": settings.TRADING_ENABLED,
            "monitored_symbols": len(settings.nifty50_symbols_list),
            "patterns": pattern_stats,
            "lifecycle": lifecycle_stats,
            "signals": signal_stats,
            "indicators": indicator_summary,
            "trading_window": {
                "start": settings.trading.TRADING_START_TIME,
                "end": settings.trading.TRADING_END_TIME,
                "market_close": settings.trading.MARKET_CLOSE_TIME
            }
        }
    
    except Exception as e:
        logger.error("Failed to get strategy status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve strategy status")

@router.get("/patterns")
async def get_consolidation_patterns(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    active_only: bool = Query(True, description="Return only active patterns"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of patterns to return")
):
    """Get consolidation patterns"""
    try:
        if active_only:
            patterns = await pattern_manager.get_active_consolidations(symbol)
        else:
            # Get all patterns (would need additional database query)
            patterns = await pattern_manager.get_active_consolidations(symbol)
        
        # Convert to API response format
        pattern_list = []
        for symbol_key, symbol_patterns in patterns.items():
            for pattern in symbol_patterns[:limit]:
                pattern_data = {
                    "symbol": pattern.symbol,
                    "start_time": pattern.start_time,
                    "end_time": pattern.end_time,
                    "high": pattern.high,
                    "low": pattern.low,
                    "box_height": pattern.box_height,
                    "box_midpoint": pattern.box_midpoint,
                    "confidence_score": pattern.confidence_score,
                    "avg_body_size_percent": pattern.avg_body_size_percent,
                    "duration_minutes": pattern.duration_minutes,
                    "is_valid": pattern.is_valid
                }
                pattern_list.append(pattern_data)
        
        return {
            "patterns": pattern_list[:limit],
            "total_count": len(pattern_list),
            "filtered_by_symbol": symbol,
            "active_only": active_only
        }
    
    except Exception as e:
        logger.error(f"Failed to get patterns for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve patterns")

@router.get("/patterns/{symbol}")
async def get_symbol_patterns(symbol: str):
    """Get patterns for a specific symbol"""
    try:
        # Validate symbol
        if symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {symbol}")
        
        # Get active patterns
        active_patterns = await pattern_manager.get_active_consolidations(symbol)
        
        # Get lifecycle data
        lifecycle_patterns = pattern_lifecycle_manager.get_active_patterns(symbol)
        
        # Combine data
        symbol_data = {
            "symbol": symbol,
            "active_patterns": [],
            "lifecycle_patterns": []
        }
        
        # Add active patterns
        if symbol in active_patterns:
            for pattern in active_patterns[symbol]:
                pattern_data = {
                    "start_time": pattern.start_time,
                    "end_time": pattern.end_time,
                    "high": pattern.high,
                    "low": pattern.low,
                    "confidence_score": pattern.confidence_score,
                    "box_height": pattern.box_height,
                    "is_valid": pattern.is_valid
                }
                symbol_data["active_patterns"].append(pattern_data)
        
        # Add lifecycle patterns
        for pattern_id, pattern_data in lifecycle_patterns.items():
            lifecycle_data = {
                "pattern_id": pattern_id,
                "state": pattern_data["state"].value,
                "created_at": pattern_data["created_at"],
                "last_updated": pattern_data["last_updated"],
                "metadata": pattern_data.get("metadata", {})
            }
            symbol_data["lifecycle_patterns"].append(lifecycle_data)
        
        return symbol_data
    
    except Exception as e:
        logger.error(f"Failed to get patterns for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve patterns for {symbol}")

@router.get("/signals")
async def get_trading_signals(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    signal_type: Optional[str] = Query(None, description="Filter by signal type (BREAKOUT_LONG, BREAKOUT_SHORT, REVERSAL_LONG, REVERSAL_SHORT)"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of signals to return")
):
    """Get recent trading signals"""
    try:
        # Get recent signals from signal generator
        recent_signals = signal_generator.get_recent_signals(limit * 2)  # Get more to allow filtering
        
        # Filter signals
        filtered_signals = []
        for signal_data in recent_signals:
            signal = signal_data["signal"]
            
            # Apply symbol filter
            if symbol and signal.symbol != symbol:
                continue
            
            # Apply signal type filter
            if signal_type and signal.signal_type.value != signal_type:
                continue
            
            signal_info = {
                "symbol": signal.symbol,
                "signal_type": signal.signal_type.value,
                "entry_price": signal.entry_price,
                "stop_loss": signal.stop_loss,
                "target": signal.target,
                "risk_amount": signal.risk_amount,
                "reward_amount": signal.reward_amount,
                "risk_reward_ratio": signal.risk_reward_ratio,
                "adx_value": signal.adx_value,
                "consolidation_box_id": signal.consolidation_box_id,
                "generated_at": signal_data["timestamp"],
                "confidence": signal_data.get("confidence", 0.0)
            }
            filtered_signals.append(signal_info)
            
            if len(filtered_signals) >= limit:
                break
        
        return {
            "signals": filtered_signals,
            "total_count": len(filtered_signals),
            "filters": {
                "symbol": symbol,
                "signal_type": signal_type
            }
        }
    
    except Exception as e:
        logger.error("Failed to get trading signals", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trading signals")

@router.get("/indicators/{symbol}")
async def get_symbol_indicators(symbol: str):
    """Get indicator values for a specific symbol"""
    try:
        # Validate symbol
        if symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {symbol}")
        
        # Get current indicators
        indicators = await indicator_manager.get_current_indicators([symbol])
        
        if symbol not in indicators:
            return {
                "symbol": symbol,
                "indicators": {},
                "message": "No indicator data available"
            }
        
        symbol_indicators = indicators[symbol]
        
        return {
            "symbol": symbol,
            "indicators": {
                "adx": {
                    "value": symbol_indicators.get("adx"),
                    "timestamp": symbol_indicators.get("adx_timestamp"),
                    "trend_strength": "Strong" if symbol_indicators.get("adx", 0) > 25 else "Weak"
                },
                "plus_di": symbol_indicators.get("plus_di"),
                "minus_di": symbol_indicators.get("minus_di"),
                "last_updated": symbol_indicators.get("last_updated")
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get indicators for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve indicators for {symbol}")

@router.get("/market-data/{symbol}")
async def get_symbol_market_data(symbol: str):
    """Get current market data for a specific symbol"""
    try:
        # Validate symbol
        if symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {symbol}")
        
        # Get current market data
        from app.services.market_data import market_data_service
        market_data = await market_data_service.fetch_live_data([symbol])
        
        if symbol not in market_data:
            return {
                "symbol": symbol,
                "data": None,
                "message": "No market data available"
            }
        
        candle = market_data[symbol]
        
        return {
            "symbol": symbol,
            "data": {
                "timestamp": candle.timestamp,
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
                "volume": candle.volume,
                "body_size_percent": candle.body_size_percent
            }
        }
    
    except Exception as e:
        logger.error(f"Failed to get market data for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve market data for {symbol}")

@router.get("/health")
async def get_strategy_health():
    """Get strategy health status"""
    try:
        # Check various system components
        health_status = {
            "timestamp": datetime.now(),
            "overall_status": "healthy",
            "components": {}
        }
        
        # Check pattern manager
        try:
            pattern_stats = pattern_manager.get_pattern_statistics()
            health_status["components"]["pattern_manager"] = {
                "status": "healthy",
                "active_patterns": pattern_stats.get("total_active", 0)
            }
        except Exception as e:
            health_status["components"]["pattern_manager"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["overall_status"] = "degraded"
        
        # Check signal generator
        try:
            signal_stats = signal_generator.get_signal_statistics()
            health_status["components"]["signal_generator"] = {
                "status": "healthy",
                "recent_signals": signal_stats.get("total_generated", 0)
            }
        except Exception as e:
            health_status["components"]["signal_generator"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["overall_status"] = "degraded"
        
        # Check indicator manager
        try:
            key_symbols = settings.nifty50_symbols_list[:3]
            indicators = await indicator_manager.get_current_indicators(key_symbols)
            health_status["components"]["indicator_manager"] = {
                "status": "healthy",
                "symbols_with_data": len(indicators)
            }
        except Exception as e:
            health_status["components"]["indicator_manager"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["overall_status"] = "degraded"
        
        return health_status
    
    except Exception as e:
        logger.error("Failed to get strategy health", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve strategy health")
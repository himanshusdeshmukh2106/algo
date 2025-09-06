"""
Strategy Management API endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for strategy management,
signal monitoring, and consolidation box tracking.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from app.core.logging import get_logger
from app.services.strategy_manager import strategy_manager
from app.strategies.consolidation_breakout import consolidation_breakout_strategy

logger = get_logger(__name__)

router = APIRouter()

@router.get("/status")
async def get_strategy_status():
    """Get overall strategy execution status"""
    try:
        status = await strategy_manager.get_strategy_status()
        return {
            "timestamp": datetime.now(),
            "strategy_status": status
        }
    
    except Exception as e:
        logger.error("Failed to get strategy status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve strategy status")

@router.post("/start")
async def start_strategy_execution():
    """Start strategy execution"""
    try:
        await strategy_manager.start_strategy_execution()
        
        return {
            "message": "Strategy execution started successfully",
            "timestamp": datetime.now(),
            "status": "active"
        }
    
    except Exception as e:
        logger.error("Failed to start strategy execution", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to start strategy execution")

@router.post("/stop")
async def stop_strategy_execution():
    """Stop strategy execution"""
    try:
        strategy_manager.stop_strategy_execution()
        
        return {
            "message": "Strategy execution stopped successfully",
            "timestamp": datetime.now(),
            "status": "inactive"
        }
    
    except Exception as e:
        logger.error("Failed to stop strategy execution", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to stop strategy execution")

@router.get("/signals")
async def get_recent_signals(limit: int = Query(20, ge=1, le=100)):
    """Get recent trading signals"""
    try:
        signals = strategy_manager.get_recent_signals(limit)
        
        # Convert signals to API response format
        signal_data = []
        for signal in signals:
            signal_info = {
                "symbol": signal.symbol,
                "direction": signal.direction.value,
                "trade_type": signal.trade_type.value,
                "entry_price": signal.entry_price,
                "stop_loss": signal.stop_loss,
                "target": signal.target,
                "risk_reward_ratio": signal.risk_reward_ratio,
                "adx_value": signal.adx_value,
                "confidence": signal.confidence.value,
                "timestamp": signal.breakout_candle.timestamp,
                "consolidation_box": {
                    "resistance_level": signal.consolidation_box.resistance_level,
                    "support_level": signal.consolidation_box.support_level,
                    "box_height": signal.consolidation_box.box_height,
                    "start_time": signal.consolidation_box.start_time,
                    "end_time": signal.consolidation_box.end_time,
                    "avg_body_percent": signal.consolidation_box.avg_body_percent
                }
            }
            signal_data.append(signal_info)
        
        return {
            "signals": signal_data,
            "count": len(signal_data),
            "limit": limit,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get recent signals", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve recent signals")

@router.get("/signals/{symbol}")
async def get_symbol_signals(symbol: str, limit: int = Query(10, ge=1, le=50)):
    """Get trading signals for a specific symbol"""
    try:
        signals = strategy_manager.get_symbol_signals(symbol)
        
        # Apply limit and sort by timestamp (most recent first)
        signals = sorted(signals, key=lambda x: x.breakout_candle.timestamp, reverse=True)[:limit]
        
        # Convert to API response format
        signal_data = []
        for signal in signals:
            signal_info = {
                "symbol": signal.symbol,
                "direction": signal.direction.value,
                "trade_type": signal.trade_type.value,
                "entry_price": signal.entry_price,
                "stop_loss": signal.stop_loss,
                "target": signal.target,
                "risk_reward_ratio": signal.risk_reward_ratio,
                "adx_value": signal.adx_value,
                "confidence": signal.confidence.value,
                "timestamp": signal.breakout_candle.timestamp,
                "consolidation_box": {
                    "resistance_level": signal.consolidation_box.resistance_level,
                    "support_level": signal.consolidation_box.support_level,
                    "box_height": signal.consolidation_box.box_height,
                    "start_time": signal.consolidation_box.start_time,
                    "end_time": signal.consolidation_box.end_time
                }
            }
            signal_data.append(signal_info)
        
        return {
            "symbol": symbol,
            "signals": signal_data,
            "count": len(signal_data),
            "limit": limit,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error(f"Failed to get signals for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve signals for {symbol}")

@router.get("/reversal-monitoring")
async def get_reversal_monitoring_status():
    """Get active reversal monitoring status for all symbols"""
    try:
        monitoring_status = strategy_manager.get_reversal_monitoring_status()
        
        # Convert to API response format
        monitoring_data = []
        for symbol, status in monitoring_status.items():
            monitoring_info = {
                "symbol": symbol,
                "initial_breakout_direction": status["initial_breakout_direction"],
                "initial_adx": status["initial_adx"],
                "candles_monitored": status["candles_monitored"],
                "max_monitoring_candles": status["max_monitoring_candles"],
                "reversal_attempts": status["reversal_attempts"],
                "max_reversal_attempts": status["max_reversal_attempts"],
                "start_time": status["start_time"],
                "box_range": status["box_range"],
                "monitoring_progress": f"{status['candles_monitored']}/{status['max_monitoring_candles']}",
                "attempts_progress": f"{status['reversal_attempts']}/{status['max_reversal_attempts']}"
            }
            monitoring_data.append(monitoring_info)
        
        # Sort by most recent start time
        monitoring_data.sort(key=lambda x: x["start_time"], reverse=True)
        
        return {
            "reversal_monitoring": monitoring_data,
            "count": len(monitoring_data),
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get reversal monitoring status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve reversal monitoring status")

@router.get("/reversal-monitoring/{symbol}")
async def get_symbol_reversal_monitoring(symbol: str):
    """Get reversal monitoring status for a specific symbol"""
    try:
        monitoring_status = strategy_manager.get_reversal_monitoring_status()
        
        if symbol not in monitoring_status:
            raise HTTPException(status_code=404, detail=f"No active reversal monitoring found for {symbol}")
        
        status = monitoring_status[symbol]
        
        monitoring_info = {
            "symbol": symbol,
            "initial_breakout_direction": status["initial_breakout_direction"],
            "initial_adx": status["initial_adx"],
            "candles_monitored": status["candles_monitored"],
            "max_monitoring_candles": status["max_monitoring_candles"],
            "reversal_attempts": status["reversal_attempts"],
            "max_reversal_attempts": status["max_reversal_attempts"],
            "start_time": status["start_time"],
            "box_range": status["box_range"],
            "monitoring_progress_percentage": (status['candles_monitored'] / status['max_monitoring_candles']) * 100,
            "attempts_progress_percentage": (status['reversal_attempts'] / status['max_reversal_attempts']) * 100,
            "time_elapsed_minutes": int((datetime.now() - status["start_time"]).total_seconds() / 60)
        }
        
        return {
            "reversal_monitoring": monitoring_info,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get reversal monitoring for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve reversal monitoring for {symbol}")

@router.get("/consolidation-boxes")
async def get_active_consolidation_boxes():
    """Get all active consolidation boxes"""
    try:
        boxes = strategy_manager.get_active_consolidation_boxes()
        
        # Convert boxes to API response format
        box_data = []
        for symbol, box in boxes.items():
            box_info = {
                "symbol": symbol,
                "resistance_level": box.resistance_level,
                "support_level": box.support_level,
                "box_height": box.box_height,
                "start_time": box.start_time,
                "end_time": box.end_time,
                "candle_count": box.candle_count,
                "avg_body_percent": box.avg_body_percent,
                "is_valid": box.is_valid,
                "age_minutes": int((datetime.now() - box.end_time).total_seconds() / 60)
            }
            box_data.append(box_info)
        
        # Sort by most recent
        box_data.sort(key=lambda x: x["end_time"], reverse=True)
        
        return {
            "consolidation_boxes": box_data,
            "count": len(box_data),
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get active consolidation boxes", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve active consolidation boxes")

@router.get("/consolidation-boxes/{symbol}")
async def get_symbol_consolidation_box(symbol: str):
    """Get active consolidation box for a specific symbol"""
    try:
        boxes = strategy_manager.get_active_consolidation_boxes()
        
        if symbol not in boxes:
            raise HTTPException(status_code=404, detail=f"No active consolidation box found for {symbol}")
        
        box = boxes[symbol]
        
        # Include detailed candle information
        candle_details = []
        for candle in box.candles:
            candle_info = {
                "timestamp": candle.timestamp,
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
                "volume": candle.volume,
                "body_size": abs(candle.close - candle.open),
                "body_percent": abs(candle.close - candle.open) / candle.close * 100
            }
            candle_details.append(candle_info)
        
        box_info = {
            "symbol": symbol,
            "resistance_level": box.resistance_level,
            "support_level": box.support_level,
            "box_height": box.box_height,
            "start_time": box.start_time,
            "end_time": box.end_time,
            "candle_count": box.candle_count,
            "avg_body_percent": box.avg_body_percent,
            "is_valid": box.is_valid,
            "age_minutes": int((datetime.now() - box.end_time).total_seconds() / 60),
            "candles": candle_details
        }
        
        return {
            "consolidation_box": box_info,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get consolidation box for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve consolidation box for {symbol}")

@router.get("/statistics")
async def get_strategy_statistics():
    """Get comprehensive strategy performance statistics"""
    try:
        # Get consolidation breakout strategy statistics
        cb_stats = await consolidation_breakout_strategy.get_strategy_statistics()
        
        # Get overall strategy manager statistics
        status = await strategy_manager.get_strategy_status()
        
        return {
            "timestamp": datetime.now(),
            "consolidation_breakout": cb_stats,
            "overall": status.get("statistics", {}),
            "recent_activity": status.get("recent_activity", {}),
            "strategy_parameters": status.get("strategy_parameters", {})
        }
    
    except Exception as e:
        logger.error("Failed to get strategy statistics", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve strategy statistics")

@router.get("/performance")
async def get_strategy_performance(
    days: int = Query(7, ge=1, le=30, description="Number of days for performance analysis")
):
    """Get strategy performance analysis"""
    try:
        # Get recent signals for performance analysis
        all_signals = strategy_manager.get_recent_signals(1000)  # Get more for analysis
        
        # Filter signals by date range
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_signals = [
            s for s in all_signals 
            if s.breakout_candle.timestamp > cutoff_date
        ]
        
        if not recent_signals:
            return {
                "message": f"No signals found in the last {days} days",
                "days": days,
                "signal_count": 0,
                "timestamp": datetime.now()
            }
        
        # Analyze signal patterns
        upward_signals = sum(1 for s in recent_signals if s.direction.value == "UPWARD")
        downward_signals = sum(1 for s in recent_signals if s.direction.value == "DOWNWARD")
        
        # Confidence distribution
        high_conf = sum(1 for s in recent_signals if s.confidence.value == "HIGH")
        medium_conf = sum(1 for s in recent_signals if s.confidence.value == "MEDIUM")
        low_conf = sum(1 for s in recent_signals if s.confidence.value == "LOW")
        
        # ADX analysis
        adx_values = [s.adx_value for s in recent_signals]
        avg_adx = sum(adx_values) / len(adx_values) if adx_values else 0
        
        # Daily signal distribution
        daily_signals = {}
        for signal in recent_signals:
            date_str = signal.breakout_candle.timestamp.date().isoformat()
            daily_signals[date_str] = daily_signals.get(date_str, 0) + 1
        
        performance_data = {
            "analysis_period": {
                "days": days,
                "start_date": cutoff_date.date().isoformat(),
                "end_date": datetime.now().date().isoformat()
            },
            "signal_summary": {
                "total_signals": len(recent_signals),
                "upward_breakouts": upward_signals,
                "downward_breakouts": downward_signals,
                "upward_percentage": round((upward_signals / len(recent_signals)) * 100, 1),
                "downward_percentage": round((downward_signals / len(recent_signals)) * 100, 1)
            },
            "confidence_analysis": {
                "high_confidence": high_conf,
                "medium_confidence": medium_conf,
                "low_confidence": low_conf,
                "high_confidence_percentage": round((high_conf / len(recent_signals)) * 100, 1)
            },
            "adx_analysis": {
                "average_adx": round(avg_adx, 2),
                "min_adx": min(adx_values) if adx_values else 0,
                "max_adx": max(adx_values) if adx_values else 0
            },
            "daily_distribution": daily_signals,
            "avg_signals_per_day": round(len(recent_signals) / days, 2)
        }
        
        return {
            "performance": performance_data,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get strategy performance", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve strategy performance")
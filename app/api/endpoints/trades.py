"""
Trades API endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for trade management,
position monitoring, and trade history.
"""

from fastapi import APIRouter, HTTPException, Query, Body
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import uuid

from app.core.logging import get_logger
from app.services.trade_manager import trade_manager
from app.services.risk_manager import risk_manager
from app.database.connection import database_manager
from app.database.operations import DatabaseService
from app.models.schemas import TradeStatus, ExitReason, SignalType, TradeCreateRequest, TradeUpdateRequest
from app.core.config import settings

logger = get_logger(__name__)

router = APIRouter()

@router.get("/active")
async def get_active_trades():
    """Get all active trades and positions"""
    try:
        # Get active positions from trade manager
        active_positions = trade_manager.get_active_positions()
        
        # Get current market data for PnL calculation
        if active_positions:
            symbols = list(set(pos.trade.symbol for pos in active_positions.values()))
            from app.services.market_data import market_data_service
            market_data = await market_data_service.fetch_live_data(symbols)
        else:
            market_data = {}
        
        # Format active trades
        trades_data = []
        for trade_id, position in active_positions.items():
            trade = position.trade
            current_price = market_data.get(trade.symbol, {}).close if trade.symbol in market_data else trade.entry_price
            
            trade_info = {
                "id": trade_id,
                "symbol": trade.symbol,
                "trade_type": trade.trade_type.value,
                "entry_price": trade.entry_price,
                "entry_time": trade.entry_time,
                "stop_loss": trade.stop_loss,
                "target": trade.target,
                "quantity": trade.quantity,
                "current_price": current_price,
                "unrealized_pnl": position.calculate_unrealized_pnl(current_price),
                "position_value": position.calculate_position_value(current_price),
                "risk_amount": position.get_risk_amount(),
                "reward_amount": position.get_reward_amount(),
                "breakeven_moved": position.breakeven_moved,
                "adx_value": trade.adx_value,
                "consolidation_box_id": trade.consolidation_box_id
            }
            trades_data.append(trade_info)
        
        # Get position summary
        position_summary = trade_manager.get_position_summary()
        
        return {
            "active_trades": trades_data,
            "summary": position_summary,
            "total_positions": len(trades_data),
            "monitoring_active": position_summary.get("monitoring_active", False)
        }
    
    except Exception as e:
        logger.error("Failed to get active trades", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve active trades")

@router.get("/history")
async def get_trade_history(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    status: Optional[str] = Query(None, description="Filter by status (OPEN, CLOSED)"),
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of trades to return")
):
    """Get trade history"""
    try:
        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # Get trades from database
        trades = await db_service.get_trades_by_date_range(start_date, end_date, symbol, status, limit)
        
        # Format trade data
        trades_data = []
        for trade in trades:
            trade_info = {
                "id": str(trade.id),
                "symbol": trade.symbol,
                "trade_type": trade.trade_type,
                "entry_price": float(trade.entry_price),
                "entry_time": trade.entry_time,
                "exit_price": float(trade.exit_price) if trade.exit_price else None,
                "exit_time": trade.exit_time,
                "stop_loss": float(trade.stop_loss),
                "target": float(trade.target),
                "quantity": trade.quantity,
                "status": trade.status,
                "exit_reason": trade.exit_reason,
                "pnl": float(trade.pnl) if trade.pnl else None,
                "adx_value": float(trade.adx_value) if trade.adx_value else None,
                "consolidation_box_id": trade.consolidation_box_id,
                "created_at": trade.created_at,
                "updated_at": trade.updated_at
            }
            trades_data.append(trade_info)
        
        return {
            "trades": trades_data,
            "total_count": len(trades_data),
            "filters": {
                "symbol": symbol,
                "status": status,
                "days": days
            },
            "date_range": {
                "start": start_date,
                "end": end_date
            }
        }
    
    except Exception as e:
        logger.error("Failed to get trade history", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trade history")

@router.get("/statistics")
async def get_trade_statistics(
    days: int = Query(30, ge=1, le=365, description="Number of days for statistics")
):
    """Get trading statistics"""
    try:
        # Get statistics from database
        async with database_manager.get_session() as session:
            db_service = DatabaseService(session)
            stats = await db_service.get_trading_statistics(days=days)
        
        # Get additional metrics
        active_positions = trade_manager.get_active_positions()
        risk_metrics = await risk_manager.calculate_risk_metrics()
        
        return {
            "period_days": days,
            "timestamp": datetime.now(),
            "trading_stats": stats,
            "current_positions": {
                "count": len(active_positions),
                "symbols": [pos.trade.symbol for pos in active_positions.values()]
            },
            "risk_metrics": {
                "daily_pnl": risk_metrics.daily_pnl,
                "daily_loss_utilization": risk_metrics.daily_loss_utilization,
                "position_utilization": risk_metrics.position_utilization,
                "current_drawdown": risk_metrics.current_drawdown,
                "risk_level": risk_metrics.risk_level.value
            }
        }
    
    except Exception as e:
        logger.error("Failed to get trade statistics", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trade statistics")

@router.get("/{trade_id}")
async def get_trade_details(trade_id: str):
    """Get details for a specific trade"""
    try:
        # Validate trade ID format
        try:
            trade_uuid = uuid.UUID(trade_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid trade ID format")
        
        # Check if trade is active
        if trade_id in trade_manager.get_active_positions():
            position = trade_manager.get_active_positions()[trade_id]
            trade = position.trade
            
            # Get current market data
            from app.services.market_data import market_data_service
            market_data = await market_data_service.fetch_live_data([trade.symbol])
            current_price = market_data.get(trade.symbol, {}).close if trade.symbol in market_data else trade.entry_price
            
            return {
                "id": trade_id,
                "symbol": trade.symbol,
                "trade_type": trade.trade_type.value,
                "status": "ACTIVE",
                "entry_price": trade.entry_price,
                "entry_time": trade.entry_time,
                "stop_loss": trade.stop_loss,
                "target": trade.target,
                "quantity": trade.quantity,
                "current_price": current_price,
                "unrealized_pnl": position.calculate_unrealized_pnl(current_price),
                "position_value": position.calculate_position_value(current_price),
                "breakeven_moved": position.breakeven_moved,
                "adx_value": trade.adx_value,
                "consolidation_box_id": trade.consolidation_box_id
            }
        
        # Get from database if not active
        trade = await db_service.get_trade_by_id(trade_uuid)
        
        if not trade:
            raise HTTPException(status_code=404, detail="Trade not found")
        
        return {
            "id": str(trade.id),
            "symbol": trade.symbol,
            "trade_type": trade.trade_type,
            "status": trade.status,
            "entry_price": float(trade.entry_price),
            "entry_time": trade.entry_time,
            "exit_price": float(trade.exit_price) if trade.exit_price else None,
            "exit_time": trade.exit_time,
            "stop_loss": float(trade.stop_loss),
            "target": float(trade.target),
            "quantity": trade.quantity,
            "exit_reason": trade.exit_reason,
            "pnl": float(trade.pnl) if trade.pnl else None,
            "adx_value": float(trade.adx_value) if trade.adx_value else None,
            "consolidation_box_id": trade.consolidation_box_id,
            "created_at": trade.created_at,
            "updated_at": trade.updated_at
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get trade details for {trade_id}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trade details")

@router.post("/{trade_id}/close")
async def close_trade(
    trade_id: str,
    close_data: Dict[str, Any] = Body(...)
):
    """Manually close a trade"""
    try:
        # Validate trade ID format
        try:
            trade_uuid = uuid.UUID(trade_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid trade ID format")
        
        # Check if trade is active
        if trade_id not in trade_manager.get_active_positions():
            raise HTTPException(status_code=400, detail="Trade is not active or does not exist")
        
        # Get exit reason from request
        exit_reason_str = close_data.get("exit_reason", "MANUAL_CLOSE")
        try:
            exit_reason = ExitReason(exit_reason_str)
        except ValueError:
            exit_reason = ExitReason.MANUAL_CLOSE
        
        # Get custom exit price if provided
        custom_price = close_data.get("exit_price")
        
        # Close the position
        success = await trade_manager.close_position(trade_id, exit_reason, custom_price)
        
        if success:
            return {
                "message": "Trade closed successfully",
                "trade_id": trade_id,
                "exit_reason": exit_reason.value,
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to close trade")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to close trade {trade_id}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to close trade")

@router.post("/{trade_id}/move-to-breakeven")
async def move_trade_to_breakeven(trade_id: str):
    """Manually move trade to breakeven"""
    try:
        # Validate trade ID format
        try:
            trade_uuid = uuid.UUID(trade_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid trade ID format")
        
        # Check if trade is active
        if trade_id not in trade_manager.get_active_positions():
            raise HTTPException(status_code=400, detail="Trade is not active or does not exist")
        
        # Move to breakeven
        success = await trade_manager.move_to_breakeven(trade_id)
        
        if success:
            return {
                "message": "Trade moved to breakeven successfully",
                "trade_id": trade_id,
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to move trade to breakeven")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to move trade to breakeven {trade_id}", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to move trade to breakeven")

@router.post("/execute")
async def execute_manual_trade(
    trade_request: TradeCreateRequest = Body(...)
):
    """Execute a manual trade"""
    try:
        # Validate the trade request with risk management
        validation = await risk_manager.validate_new_trade(
            symbol=trade_request.symbol,
            entry_price=trade_request.entry_price,
            stop_loss=trade_request.stop_loss,
            quantity=trade_request.quantity
        )
        
        if not validation["approved"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Trade validation failed",
                    "reasons": validation["reasons"],
                    "recommended_quantity": validation["recommended_quantity"]
                }
            )
        
        # Create a trading signal from the request
        from app.models.schemas import TradingSignalSchema
        signal = TradingSignalSchema(
            symbol=trade_request.symbol,
            signal_type=trade_request.trade_type,
            timestamp=datetime.now(),
            entry_price=trade_request.entry_price,
            stop_loss=trade_request.stop_loss,
            target=trade_request.target,
            adx_value=trade_request.adx_value or 0.0,
            consolidation_box_id=trade_request.consolidation_box_id
        )
        
        # Execute the trade
        trade_id = await trade_manager.execute_signal(signal)
        
        if trade_id:
            return {
                "message": "Trade executed successfully",
                "trade_id": trade_id,
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(status_code=400, detail="Failed to execute trade")
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to execute manual trade", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to execute trade")

@router.get("/risk/status")
async def get_risk_status():
    """Get current risk management status"""
    try:
        # Get comprehensive risk summary
        risk_summary = await risk_manager.get_risk_summary()
        
        return {
            "status": "healthy" if not risk_summary["trading_halted"] else "halted",
            "risk_metrics": risk_summary["risk_metrics"],
            "risk_alerts": risk_summary["risk_alerts"],
            "trading_halted": risk_summary["trading_halted"],
            "can_open_positions": risk_summary["can_open_positions"],
            "timestamp": risk_summary["timestamp"]
        }
    
    except Exception as e:
        logger.error("Failed to get risk status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve risk status")
        risk_metrics = await risk_manager.calculate_risk_metrics()
        
        # Get recent alerts
        recent_alerts = risk_manager.get_recent_alerts(10)
        
        # Get risk summary
        risk_summary = risk_manager.get_risk_summary()
        
        return {
            "timestamp": datetime.now(),
            "risk_metrics": {
                "daily_pnl": risk_metrics.daily_pnl,
                "daily_loss_limit": risk_metrics.daily_loss_limit,
                "daily_loss_utilization": risk_metrics.daily_loss_utilization,
                "position_count": risk_metrics.position_count,
                "max_positions": risk_metrics.max_positions,
                "position_utilization": risk_metrics.position_utilization,
                "total_exposure": risk_metrics.total_exposure,
                "max_exposure": risk_metrics.max_exposure,
                "exposure_utilization": risk_metrics.exposure_utilization,
                "current_drawdown": risk_metrics.current_drawdown,
                "max_drawdown": risk_metrics.max_drawdown,
                "largest_position_percent": risk_metrics.largest_position_percent,
                "risk_level": risk_metrics.risk_level.value
            },
            "recent_alerts": [
                {
                    "event_type": alert.event_type.value,
                    "severity": alert.severity.value,
                    "message": alert.message,
                    "timestamp": alert.timestamp,
                    "auto_action_taken": alert.auto_action_taken
                }
                for alert in recent_alerts
            ],
            "risk_summary": risk_summary
        }
    
    except Exception as e:
        logger.error("Failed to get risk status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve risk status")

@router.post("/risk/reset-emergency-stop")
async def reset_emergency_stop():
    """Reset emergency stop (requires manual intervention)"""
    try:
        success = risk_manager.reset_emergency_stop()
        
        if success:
            return {
                "message": "Emergency stop reset successfully",
                "timestamp": datetime.now()
            }
        else:
            return {
                "message": "Emergency stop was not active",
                "timestamp": datetime.now()
            }
    
    except Exception as e:
        logger.error("Failed to reset emergency stop", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to reset emergency stop")
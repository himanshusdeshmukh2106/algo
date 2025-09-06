"""
Real-time Data Broadcaster for the NIFTY 50 Trading System

This module handles broadcasting of real-time data to WebSocket clients
including price updates, signals, trades, and system events.
"""

import asyncio
import json
import math
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum

from app.core.logging import get_logger
from app.websocket.manager import websocket_manager, MessageType, SubscriptionType
from app.services.zerodha_market_data import zerodha_market_data_service
from app.services.trade_manager import trade_manager
from app.services.risk_manager import risk_manager
from app.services.pattern_detection import pattern_manager
from app.services.signal_generator import signal_generator
from app.services.candle_aggregator import candle_aggregator
from app.core.config import settings

logger = get_logger(__name__)

def sanitize_json_data(data):
    """Sanitize data to ensure JSON serialization compatibility"""
    if isinstance(data, dict):
        return {k: sanitize_json_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [sanitize_json_data(item) for item in data]
    elif isinstance(data, float):
        if math.isnan(data) or math.isinf(data):
            return None
        return data
    else:
        return data

class BroadcastType(Enum):
    """Types of broadcasts"""
    PRICE_UPDATE = "price_update"
    SIGNAL_ALERT = "signal_alert"
    TRADE_UPDATE = "trade_update"
    PATTERN_UPDATE = "pattern_update"
    SYSTEM_EVENT = "system_event"
    RISK_ALERT = "risk_alert"
    # RL-specific broadcast types
    RL_DECISION = "rl_decision"
    RL_TRAINING_UPDATE = "rl_training_update"
    RL_MODEL_UPDATE = "rl_model_update"
    RL_PERFORMANCE_UPDATE = "rl_performance_update"

class RealTimeBroadcaster:
    """Manages real-time data broadcasting to WebSocket clients"""
    
    def __init__(self):
        self.is_broadcasting = False
        self.broadcast_tasks: Dict[str, asyncio.Task] = {}
        self.latest_candles: Dict[str, Any] = {}  # Store latest completed candles
        self.broadcast_intervals = {
            "tick_processing": 5,  # 5 seconds for tick data processing
            "system_status": 30,  # 30 seconds
            "statistics": 60,  # 1 minute
        }
        
        # Subscribe to candle aggregator for completed candles
        candle_aggregator.subscribe_to_candles(self._on_candle_completed)
    
    async def start_broadcasting(self):
        """Start all broadcasting tasks"""
        if self.is_broadcasting:
            return
        
        self.is_broadcasting = True
        logger.info("Starting real-time broadcasting")
        
        # Start individual broadcast tasks
        self.broadcast_tasks["tick_processing"] = asyncio.create_task(
            self._tick_processing_loop()
        )
        self.broadcast_tasks["system_status"] = asyncio.create_task(
            self._system_status_loop()
        )
        self.broadcast_tasks["statistics"] = asyncio.create_task(
            self._statistics_loop()
        )
        
        # Start RL broadcasting if available
        if RL_WEBSOCKET_AVAILABLE and rl_websocket_extension:
            try:
                await rl_websocket_extension.start_rl_broadcasting()
                logger.info("RL WebSocket broadcasting started")
            except Exception as e:
                logger.error("Failed to start RL broadcasting", error=str(e))
    
    def stop_broadcasting(self):
        """Stop all broadcasting tasks"""
        if not self.is_broadcasting:
            return
        
        self.is_broadcasting = False
        logger.info("Stopping real-time broadcasting")
        
        # Stop RL broadcasting if available
        if RL_WEBSOCKET_AVAILABLE and rl_websocket_extension:
            try:
                rl_websocket_extension.stop_rl_broadcasting()
                logger.info("RL WebSocket broadcasting stopped")
            except Exception as e:
                logger.error("Failed to stop RL broadcasting", error=str(e))
        
        # Cancel all broadcast tasks
        for task_name, task in self.broadcast_tasks.items():
            if not task.done():
                task.cancel()
        
        self.broadcast_tasks.clear()
    
    async def _on_candle_completed(self, candle):
        """Callback when a 1-minute candle is completed"""
        try:
            # Store the latest candle
            self.latest_candles[candle.symbol] = candle
            
            # Broadcast the completed candle to clients
            await self.broadcast_candle_update(candle)
            
        except Exception as e:
            logger.error(f"Failed to handle completed candle for {candle.symbol}", error=str(e))
    
    async def broadcast_candle_update(self, candle):
        """Broadcast a completed 1-minute candle update"""
        try:
            message = {
                "type": "candle_update",
                "symbol": candle.symbol,
                "candle": candle.to_dict(),
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to price updates
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.PRICE_UPDATES.value
            )
            
            logger.debug(f"Broadcasted 1-min candle for {candle.symbol}: "
                        f"O:{candle.open:.2f} H:{candle.high:.2f} L:{candle.low:.2f} C:{candle.close:.2f}")
        
        except Exception as e:
            logger.error(f"Failed to broadcast candle update for {candle.symbol}", error=str(e))
    
    async def broadcast_signal_alert(self, signal_data: Dict[str, Any]):
        """Broadcast trading signal alert"""
        try:
            message = {
                "type": MessageType.SIGNAL_ALERT.value,
                "signal": signal_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to signals
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.SIGNALS.value
            )
            
            logger.info(f"Broadcasted signal alert for {signal_data.get('symbol', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast signal alert", error=str(e))
    
    async def broadcast_trade_update(self, trade_data: Dict[str, Any]):
        """Broadcast trade update"""
        try:
            message = {
                "type": MessageType.TRADE_UPDATE.value,
                "trade": trade_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to trades
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.TRADES.value
            )
            
            logger.info(f"Broadcasted trade update for {trade_data.get('symbol', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast trade update", error=str(e))
    
    async def broadcast_pattern_update(self, pattern_data: Dict[str, Any]):
        """Broadcast pattern update"""
        try:
            message = {
                "type": MessageType.PATTERN_UPDATE.value,
                "pattern": pattern_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to patterns
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.PATTERNS.value
            )
            
            logger.info(f"Broadcasted pattern update for {pattern_data.get('symbol', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast pattern update", error=str(e))
    
    async def broadcast_system_event(self, event_type: str, message: str, details: Optional[Dict[str, Any]] = None):
        """Broadcast system event"""
        try:
            broadcast_message = {
                "type": MessageType.SYSTEM_STATUS.value,
                "event_type": event_type,
                "message": message,
                "details": details or {},
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to system events
            await websocket_manager.broadcast(
                broadcast_message,
                subscription_filter=SubscriptionType.SYSTEM.value
            )
            
            logger.info(f"Broadcasted system event: {event_type}")
        
        except Exception as e:
            logger.error(f"Failed to broadcast system event: {event_type}", error=str(e))
    
    async def broadcast_risk_alert(self, alert_data: Dict[str, Any]):
        """Broadcast risk management alert"""
        try:
            message = {
                "type": "risk_alert",
                "alert": alert_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to all clients (risk alerts are important)
            await websocket_manager.broadcast(message)
            
            logger.warning(f"Broadcasted risk alert: {alert_data.get('event_type', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast risk alert", error=str(e))
    
    async def broadcast_rl_decision(self, decision_data: Dict[str, Any]):
        """Broadcast RL trading decision"""
        try:
            message = {
                "type": MessageType.RL_DECISION.value,
                "decision": decision_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL decisions
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_DECISIONS.value
            )
            
            logger.info(f"Broadcasted RL decision for {decision_data.get('symbol', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast RL decision", error=str(e))
    
    async def broadcast_rl_training_update(self, training_data: Dict[str, Any]):
        """Broadcast RL training progress update"""
        try:
            message = {
                "type": MessageType.RL_TRAINING_UPDATE.value,
                "training": training_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL training
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_TRAINING.value
            )
            
            logger.info(f"Broadcasted RL training update: {training_data.get('status', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast RL training update", error=str(e))
    
    async def broadcast_rl_model_update(self, model_data: Dict[str, Any]):
        """Broadcast RL model status update"""
        try:
            message = {
                "type": MessageType.RL_MODEL_UPDATE.value,
                "model": model_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL models
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_MODELS.value
            )
            
            logger.info(f"Broadcasted RL model update: {model_data.get('model_id', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast RL model update", error=str(e))
    
    async def broadcast_rl_performance_update(self, performance_data: Dict[str, Any]):
        """Broadcast RL performance metrics update"""
        try:
            message = {
                "type": MessageType.RL_PERFORMANCE_UPDATE.value,
                "performance": performance_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL performance
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_PERFORMANCE.value
            )
            
            logger.info(f"Broadcasted RL performance update for {performance_data.get('symbol', 'unknown')}")
        
        except Exception as e:
            logger.error("Failed to broadcast RL performance update", error=str(e))
    
    async def _tick_processing_loop(self):
        """Tick data processing loop - fetches data every 5 seconds and feeds to candle aggregator"""
        try:
            while self.is_broadcasting:
                try:
                    # Get all NIFTY 50 symbols for tick data
                    target_symbols = settings.nifty50_symbols_list
                    market_data = await zerodha_market_data_service.fetch_live_data(target_symbols)
                    
                    # Process each symbol's tick data through the candle aggregator
                    for symbol, tick_data in market_data.items():
                        try:
                            # Process tick data through candle aggregator
                            # The aggregator will automatically generate 1-min candles when minute boundaries are crossed
                            await candle_aggregator.process_tick_data(tick_data)
                            
                        except Exception as e:
                            logger.error(f"Failed to process tick data for {symbol}", error=str(e))
                            continue
                    
                    if market_data:
                        logger.debug(f"Processed tick data for {len(market_data)} symbols")
                    else:
                        logger.warning("No tick data received from market data service")
                
                except Exception as e:
                    logger.error("Tick processing loop error", error=str(e))
                
                await asyncio.sleep(self.broadcast_intervals["tick_processing"])
        
        except asyncio.CancelledError:
            logger.info("Tick processing loop cancelled")
        except Exception as e:
            logger.error("Tick processing loop failed", error=str(e))
    
    async def _system_status_loop(self):
        """System status broadcasting loop"""
        try:
            while self.is_broadcasting:
                try:
                    # Get system status
                    system_status = {
                        "trading_enabled": settings.TRADING_ENABLED,
                        "active_positions": len(trade_manager.get_active_positions()),
                        "position_monitoring": trade_manager.position_monitoring_active,
                        "risk_monitoring": risk_manager.monitoring_active,
                        "emergency_stop": risk_manager.emergency_stop_active,
                        "websocket_connections": len(websocket_manager.connections)
                    }
                    
                    await self.broadcast_system_event(
                        "SYSTEM_STATUS_UPDATE",
                        "System status update",
                        system_status
                    )
                
                except Exception as e:
                    logger.error("System status loop error", error=str(e))
                
                await asyncio.sleep(self.broadcast_intervals["system_status"])
        
        except asyncio.CancelledError:
            logger.info("System status loop cancelled")
        except Exception as e:
            logger.error("System status loop failed", error=str(e))
    
    async def _statistics_loop(self):
        """Statistics broadcasting loop"""
        try:
            while self.is_broadcasting:
                try:
                    # Get various statistics
                    from app.database.operations import database_manager, DatabaseService
                    
                    # Use proper database service instance
                    async with database_manager.get_session() as session:
                        db_service = DatabaseService(session)
                        trading_stats = await db_service.get_trading_statistics(days=1)  # Last 24 hours
                    
                    pattern_stats = pattern_manager.get_pattern_statistics()
                    signal_stats = signal_generator.get_signal_statistics()
                    websocket_stats = websocket_manager.get_statistics()
                    
                    # Sanitize statistics to handle infinity values
                    statistics = sanitize_json_data({
                        "trading": trading_stats,
                        "patterns": pattern_stats,
                        "signals": signal_stats,
                        "websocket": websocket_stats
                    })
                    
                    await self.broadcast_system_event(
                        "STATISTICS_UPDATE",
                        "Statistics update",
                        statistics
                    )
                
                except Exception as e:
                    logger.error("Statistics loop error", error=str(e))
                
                await asyncio.sleep(self.broadcast_intervals["statistics"])
        
        except asyncio.CancelledError:
            logger.info("Statistics loop cancelled")
        except Exception as e:
            logger.error("Statistics loop failed", error=str(e))
    
    async def broadcast_portfolio_update(self):
        """Broadcast portfolio and PnL update"""
        try:
            # Get active positions
            active_positions = trade_manager.get_active_positions()
            
            # Get current market data for position valuation
            if active_positions:
                symbols = list(set(pos.trade.symbol for pos in active_positions.values()))
                market_data = await zerodha_market_data_service.fetch_live_data(symbols)
            else:
                market_data = {}
            
            # Calculate portfolio metrics
            total_unrealized_pnl = 0.0
            total_position_value = 0.0
            position_details = []
            
            for trade_id, position in active_positions.items():
                trade = position.trade
                current_price = market_data.get(trade.symbol, {}).close if trade.symbol in market_data else trade.entry_price
                
                unrealized_pnl = position.calculate_unrealized_pnl(current_price)
                position_value = position.calculate_position_value(current_price)
                
                total_unrealized_pnl += unrealized_pnl
                total_position_value += abs(position_value)
                
                position_details.append({
                    "trade_id": trade_id,
                    "symbol": trade.symbol,
                    "current_price": current_price,
                    "unrealized_pnl": unrealized_pnl,
                    "position_value": position_value
                })
            
            # Get risk metrics
            risk_metrics = await risk_manager.calculate_risk_metrics()
            
            portfolio_data = {
                "total_positions": len(active_positions),
                "total_unrealized_pnl": total_unrealized_pnl,
                "total_position_value": total_position_value,
                "daily_pnl": risk_metrics.daily_pnl,
                "risk_level": risk_metrics.risk_level.value,
                "position_details": position_details
            }
            
            message = {
                "type": "portfolio_update",
                "portfolio": portfolio_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to trades
            await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.TRADES.value
            )
        
        except Exception as e:
            logger.error("Failed to broadcast portfolio update", error=str(e))
    
    def get_broadcast_status(self) -> Dict[str, Any]:
        """Get broadcasting status including RL components"""
        status = {
            "is_broadcasting": self.is_broadcasting,
            "active_tasks": list(self.broadcast_tasks.keys()),
            "broadcast_intervals": self.broadcast_intervals,
            "latest_candles_symbols": list(self.latest_candles.keys()),
            "candle_aggregator_stats": candle_aggregator.get_statistics(),
            "websocket_connections": len(websocket_manager.connections)
        }
        
        # Add RL broadcasting status if available
        if RL_WEBSOCKET_AVAILABLE and rl_websocket_extension:
            try:
                rl_status = rl_websocket_extension.get_rl_broadcast_status()
                status["rl_broadcasting"] = rl_status
            except Exception as e:
                logger.error("Failed to get RL broadcast status", error=str(e))
                status["rl_broadcasting"] = {"error": str(e)}
        else:
            status["rl_broadcasting"] = {"available": False}
        
        return status
    
    def get_recent_candles(self, symbol: str, count: int = 100) -> List[Dict[str, Any]]:
        """Get recent candles for a symbol"""
        try:
            candles = candle_aggregator.get_recent_candles(symbol, count)
            return [candle.to_dict() for candle in candles]
        except Exception as e:
            logger.error(f"Failed to get recent candles for {symbol}", error=str(e))
            return []
    
    def get_latest_candle(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get the latest candle for a symbol"""
        try:
            if symbol in self.latest_candles:
                return self.latest_candles[symbol].to_dict()
            return None
        except Exception as e:
            logger.error(f"Failed to get latest candle for {symbol}", error=str(e))
            return None

# Global broadcaster instance
real_time_broadcaster = RealTimeBroadcaster()

# Import and initialize RL WebSocket extension if available
try:
    from app.websocket.rl_broadcaster import rl_websocket_extension
    RL_WEBSOCKET_AVAILABLE = True
except ImportError:
    rl_websocket_extension = None
    RL_WEBSOCKET_AVAILABLE = False
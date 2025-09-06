"""
Trade Management Service for the NIFTY 50 Trading System

This module handles trade execution, position management, and trade lifecycle
including entry, exit, stop-loss, and target management with comprehensive error handling.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from enum import Enum
from decimal import Decimal
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor, log_trading_event
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity,
    with_retry, RetryConfig, safe_execute_async
)
from app.models.schemas import TradingSignalSchema, TradeSchema, TradeStatus, ExitReason, SignalType
from app.database.connection import database_manager
from app.database.operations import DatabaseService
from app.services.zerodha_market_data import zerodha_market_data_service

logger = get_logger(__name__)

# Trade execution retry configuration
TRADE_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=0.5,
    max_delay=5.0,
    exponential_base=2.0
)

@dataclass
class Position:
    """Active trading position"""
    trade: TradeSchema
    current_price: float
    unrealized_pnl: float
    last_update: datetime
    breakeven_moved: bool = False
    
    def calculate_unrealized_pnl(self, current_price: float) -> float:
        """Calculate unrealized PnL"""
        if self.trade.trade_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
            return (current_price - self.trade.entry_price) * self.trade.quantity
        else:
            return (self.trade.entry_price - current_price) * self.trade.quantity
    
    def should_move_to_breakeven(self, current_price: float) -> bool:
        """Check if position should be moved to breakeven"""
        if self.breakeven_moved:
            return False
        
        # Calculate profit percentage
        if self.trade.trade_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
            target_distance = self.trade.target - self.trade.entry_price
            current_profit = current_price - self.trade.entry_price
        else:
            target_distance = self.trade.entry_price - self.trade.target
            current_profit = self.trade.entry_price - current_price
        
        if target_distance > 0:
            profit_percentage = current_profit / target_distance
            return profit_percentage >= settings.trading.BREAKEVEN_THRESHOLD
        
        return False

class TradeExecutor:
    """Handles trade execution logic"""
    
    async def execute_trade_from_signal(self, signal: TradingSignalSchema) -> Optional[TradeSchema]:
        """Execute a trade based on a trading signal"""
        try:
            # Calculate position size
            position_size = self._calculate_position_size(signal)
            
            # Create trade object
            trade = TradeSchema(
                id=uuid.uuid4(),
                symbol=signal.symbol,
                trade_type=signal.signal_type,
                entry_price=signal.entry_price,
                entry_time=datetime.now(),
                stop_loss=signal.stop_loss,
                target=signal.target,
                quantity=position_size,
                status=TradeStatus.OPEN,
                consolidation_box_id=signal.consolidation_box_id,
                adx_value=signal.adx_value,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            
            # Store in database
            async with database_manager.get_session() as session:
                db_service = DatabaseService(session)
                
                trade_data = trade.dict()
                saved_trade = await db_service.save_trade(trade_data)
                
                if saved_trade:
                    trade.id = saved_trade.id
                    logger.info(f"Trade executed: {signal.symbol} {signal.signal_type.value} at {signal.entry_price}")
                    return trade
            
            return None
        
        except Exception as e:
            logger.error(f"Failed to execute trade for {signal.symbol}", error=str(e))
            return None
    
    def _calculate_position_size(self, signal: TradingSignalSchema) -> int:
        """Calculate position size based on risk management"""
        # Simple fixed position size for now
        # Could be enhanced with percentage-based or volatility-based sizing
        base_size = settings.trading.DEFAULT_POSITION_SIZE
        price = signal.entry_price
        
        # Calculate number of shares/units
        quantity = int(base_size / price)
        return max(1, quantity)  # Minimum 1 unit

class TradeManager:
    """Main trade management service"""
    
    def __init__(self):
        self.active_positions: Dict[str, Position] = {}
        self.trade_executor = TradeExecutor()
        self.monitoring_active = False
        self.monitoring_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()  # Lock for position updates
    
    async def execute_signal(self, signal: TradingSignalSchema) -> Optional[str]:
        """Execute a trading signal with error recovery"""
        try:
            # Check if already have position in this symbol
            existing_positions = [
                pos for pos in self.active_positions.values()
                if pos.trade.symbol == signal.symbol
            ]
            
            if existing_positions:
                logger.warning(f"Already have position in {signal.symbol}, skipping new trade")
                return None
            
            # Execute the trade
            trade = await self.trade_executor.execute_trade_from_signal(signal)
            
            if trade:
                # Create position
                position = Position(
                    trade=trade,
                    current_price=signal.entry_price,
                    unrealized_pnl=0.0,
                    last_update=datetime.now()
                )
                
                self.active_positions[str(trade.id)] = position
                
                # Start monitoring if not already active
                if not self.monitoring_active:
                    await self.start_monitoring()
                
                return str(trade.id)
            
            return None
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "TradeManager", "execute_signal",
                {"signal": signal.dict()}
            )
            return None
    
    async def close_trade(self, trade_id: str, exit_price: float, exit_reason: ExitReason) -> bool:
        """Close an active trade with error recovery"""
        try:
            if trade_id not in self.active_positions:
                logger.warning(f"Trade {trade_id} not found in active positions")
                return False
            
            position = self.active_positions[trade_id]
            trade = position.trade
            
            # Calculate final PnL
            final_pnl = position.calculate_unrealized_pnl(exit_price)
            
            # Update trade in database
            async with database_manager.get_session() as session:
                db_service = DatabaseService(session)
                
                updates = {
                    "status": TradeStatus.CLOSED,
                    "exit_price": exit_price,
                    "exit_time": datetime.now(),
                    "exit_reason": exit_reason,
                    "pnl": final_pnl,
                    "updated_at": datetime.now()
                }
                
                success = await db_service.update_trade(trade.id, updates)
                
                if success:
                    # Remove from active positions
                    del self.active_positions[trade_id]
                    logger.info(f"Trade closed: {trade.symbol} PnL: {final_pnl:.2f}")
                    return True
            
            return False
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "TradeManager", "close_trade",
                {"trade_id": trade_id}
            )
            return False
    
    async def move_to_breakeven(self, trade_id: str) -> bool:
        """Move trade stop-loss to breakeven with error recovery"""
        try:
            if trade_id not in self.active_positions:
                return False
            
            position = self.active_positions[trade_id]
            trade = position.trade
            
            # Update stop-loss to entry price
            async with database_manager.get_session() as session:
                db_service = DatabaseService(session)
                
                updates = {
                    "stop_loss": trade.entry_price,
                    "breakeven_moved": True,
                    "updated_at": datetime.now()
                }
                
                success = await db_service.update_trade(trade.id, updates)
                
                if success:
                    position.breakeven_moved = True
                    trade.stop_loss = trade.entry_price
                    trade.breakeven_moved = True
                    logger.info(f"Moved trade {trade_id} to breakeven")
                    return True
            
            return False
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
                "TradeManager", "move_to_breakeven",
                {"trade_id": trade_id}
            )
            return False
    
    async def start_monitoring(self) -> None:
        """Start monitoring active positions"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("Started trade monitoring")
    
    def stop_monitoring(self) -> None:
        """Stop monitoring active positions"""
        self.monitoring_active = False
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
        logger.info("Stopped trade monitoring")
    
    async def _monitoring_loop(self) -> None:
        """Main monitoring loop for active positions"""
        try:
            while self.monitoring_active:
                if self.active_positions:
                    await self._update_positions()
                    await self._check_exit_conditions()
                
                await asyncio.sleep(10)  # Check every 10 seconds
    
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "TradeManager", "_monitoring_loop"
            )
        finally:
            self.monitoring_active = False
    
    async def _update_positions(self) -> None:
        """Update position prices and PnL with error recovery"""
        if not self.active_positions:
            return
        
        # Get symbols for active positions
        symbols = list(set(pos.trade.symbol for pos in self.active_positions.values()))
        
        try:
            # Fetch current market data
            market_data = await zerodha_market_data_service.fetch_live_data(symbols)
            
            for position in self.active_positions.values():
                symbol = position.trade.symbol
                
                if symbol in market_data:
                    current_price = market_data[symbol].get('close', market_data[symbol].get('last_price', 0))
                    position.current_price = current_price
                    position.unrealized_pnl = position.calculate_unrealized_pnl(current_price)
                    position.last_update = datetime.now()
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.MARKET_DATA, ErrorSeverity.MEDIUM,
                "TradeManager", "_update_positions",
                {"symbols": symbols}
            )
    
    async def _check_exit_conditions(self) -> None:
        """Check exit conditions for all active positions"""
        positions_to_close = []
        
        for trade_id, position in self.active_positions.items():
            trade = position.trade
            current_price = position.current_price
            
            # Check stop-loss
            if self._should_trigger_stop_loss(trade, current_price):
                positions_to_close.append((trade_id, current_price, ExitReason.STOP_LOSS))
            
            # Check target
            elif self._should_trigger_target(trade, current_price):
                positions_to_close.append((trade_id, current_price, ExitReason.TARGET_HIT))
            
            # Check breakeven move
            elif position.should_move_to_breakeven(current_price):
                await self.move_to_breakeven(trade_id)
        
        # Close positions that hit exit conditions
        for trade_id, exit_price, exit_reason in positions_to_close:
            await self.close_trade(trade_id, exit_price, exit_reason)
    
    def _should_trigger_stop_loss(self, trade: TradeSchema, current_price: float) -> bool:
        """Check if stop-loss should be triggered"""
        if trade.trade_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
            return current_price <= trade.stop_loss
        else:
            return current_price >= trade.stop_loss
    
    def _should_trigger_target(self, trade: TradeSchema, current_price: float) -> bool:
        """Check if target should be triggered"""
        if trade.trade_type in [SignalType.BREAKOUT_LONG, SignalType.REVERSAL_LONG]:
            return current_price >= trade.target
        else:
            return current_price <= trade.target
    
    @property
    def position_monitoring_active(self) -> bool:
        """Alias for monitoring_active for backward compatibility"""
        return self.monitoring_active
    
    def get_active_positions(self) -> Dict[str, Position]:
        """Get all active positions"""
        return self.active_positions.copy()
    
    def get_position(self, trade_id: str) -> Optional[Position]:
        """Get specific position by trade ID"""
        return self.active_positions.get(trade_id)
    
    async def get_trade_statistics(self) -> Dict[str, Any]:
        """Get trading statistics with error recovery"""
        try:
            async with database_manager.get_session() as session:
                db_service = DatabaseService(session)
                stats = await db_service.get_trading_statistics()
                
                # Add current position info
                active_count = len(self.active_positions)
                total_unrealized_pnl = sum(pos.unrealized_pnl for pos in self.active_positions.values())
                
                stats.update({
                    "active_positions": active_count,
                    "total_unrealized_pnl": total_unrealized_pnl,
                    "monitoring_active": self.monitoring_active
                })
                
                return stats
    
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.DATABASE, ErrorSeverity.MEDIUM,
                "TradeManager", "get_trade_statistics"
            )
            return {"error": str(e)}

# Global trade manager instance
trade_manager = TradeManager()
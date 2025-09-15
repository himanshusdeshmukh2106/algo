"""
Trade Simulator for backtesting environment
"""

from typing import List, Dict, Optional
from datetime import datetime, time
from decimal import Decimal

from app.backtesting.models import Position, PositionStatus, TradeResult
from app.models.schemas import TradeType
from app.core.logging import get_logger

logger = get_logger(__name__)

class TradeSimulator:
    """Simulates trade execution and tracks position performance"""
    
    def __init__(self, initial_capital: float = 100000.0):
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.open_positions: List[Position] = []
        self.closed_positions: List[Position] = []
        self.trade_history: List[TradeResult] = []
    
    def execute_trade(self, signal, quantity: int = 1) -> Optional[Position]:
        """
        Execute a trade based on a strategy signal
        
        Args:
            signal: Trading signal from strategy
            quantity: Number of shares/contracts to trade
            
        Returns:
            Position object if trade executed, None otherwise
        """
        try:
            position = Position(
                symbol=signal.symbol,
                entry_time=signal.breakout_candle.timestamp,
                entry_price=signal.entry_price,
                direction=signal.trade_type,
                quantity=quantity,
                stop_loss=signal.stop_loss,
                target=signal.target
            )
            
            self.open_positions.append(position)
            self.current_capital -= signal.entry_price * quantity
            
            logger.info(f"Executed {signal.trade_type.value} trade for {signal.symbol}",
                       entry_price=signal.entry_price,
                       stop_loss=signal.stop_loss,
                       target=signal.target,
                       quantity=quantity)
            
            return position
            
        except Exception as e:
            logger.error(f"Error executing trade for {signal.symbol}", error=str(e))
            return None
    
    def update_positions(self, symbol: str, current_price: float, timestamp: datetime) -> List[Position]:
        """
        Update all open positions with current market price and check for exits
        
        Args:
            symbol: Stock symbol
            current_price: Current market price
            timestamp: Current timestamp
            
        Returns:
            List of positions that were closed
        """
        closed_positions = []
        
        # Check if we're still in trading hours (9:15 AM to 3:30 PM)
        if not self._is_trading_time(timestamp.time()):
            # Close all positions at market close
            for position in self.open_positions[:]:  # Create a copy to iterate over
                if position.symbol == symbol:
                    self._close_position(position, current_price, timestamp, "MARKET_CLOSE")
                    closed_positions.append(position)
            return closed_positions
        
        # Check each open position for stop loss or target hits
        for position in self.open_positions[:]:  # Create a copy to iterate over
            if position.symbol == symbol and position.status == PositionStatus.OPEN:
                # Check for stop loss hit
                if self._is_stop_loss_hit(position, current_price):
                    self._close_position(position, position.stop_loss, timestamp, "STOP_LOSS")
                    closed_positions.append(position)
                
                # Check for target hit
                elif self._is_target_hit(position, current_price):
                    self._close_position(position, position.target, timestamp, "TARGET_HIT")
                    closed_positions.append(position)
        
        return closed_positions
    
    def _is_stop_loss_hit(self, position: Position, current_price: float) -> bool:
        """Check if stop loss has been hit"""
        if position.direction == TradeType.BUY:
            return current_price <= position.stop_loss
        else:  # SELL
            return current_price >= position.stop_loss
    
    def _is_target_hit(self, position: Position, current_price: float) -> bool:
        """Check if target has been hit"""
        if position.direction == TradeType.BUY:
            return current_price >= position.target
        else:  # SELL
            return current_price <= position.target
    
    def _close_position(self, position: Position, exit_price: float, exit_time: datetime, reason: str):
        """Close a position and calculate PnL"""
        try:
            position.status = PositionStatus.CLOSED
            position.exit_price = exit_price
            position.exit_time = exit_time
            
            # Calculate PnL
            if position.direction == TradeType.BUY:
                position.pnl = (exit_price - position.entry_price) * position.quantity
            else:  # SELL
                position.pnl = (position.entry_price - exit_price) * position.quantity
            
            # Calculate PnL percentage
            if position.entry_price > 0:
                position.pnl_percentage = (position.pnl / (position.entry_price * position.quantity)) * 100
            
            # Update capital
            self.current_capital += position.entry_price * position.quantity + position.pnl
            
            # Create trade result
            trade_result = TradeResult(
                symbol=position.symbol,
                entry_time=position.entry_time,
                exit_time=position.exit_time,
                entry_price=position.entry_price,
                exit_price=position.exit_price,
                direction=position.direction,
                quantity=position.quantity,
                pnl=position.pnl,
                pnl_percentage=position.pnl_percentage,
                status="WIN" if position.pnl > 0 else "LOSS"
            )
            
            self.trade_history.append(trade_result)
            
            # Remove from open positions and add to closed positions
            if position in self.open_positions:
                self.open_positions.remove(position)
            self.closed_positions.append(position)
            
            logger.info(f"Closed {position.direction.value} position for {position.symbol}",
                       reason=reason,
                       pnl=position.pnl,
                       pnl_percentage=f"{position.pnl_percentage:.2f}%")
            
        except Exception as e:
            logger.error(f"Error closing position for {position.symbol}", error=str(e))
    
    def _is_trading_time(self, current_time: time) -> bool:
        """Check if current time is within trading hours (9:15 AM to 3:30 PM)"""
        market_open = time(9, 15)
        market_close = time(15, 30)
        return market_open <= current_time <= market_close
    
    def get_current_exposure(self, symbol: str) -> float:
        """Get current exposure for a symbol"""
        exposure = 0.0
        for position in self.open_positions:
            if position.symbol == symbol and position.status == PositionStatus.OPEN:
                exposure += position.entry_price * position.quantity
        return exposure
    
    def reset(self):
        """Reset the trade simulator for a new backtest"""
        self.current_capital = self.initial_capital
        self.open_positions.clear()
        self.closed_positions.clear()
        self.trade_history.clear()
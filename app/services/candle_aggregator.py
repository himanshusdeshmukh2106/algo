"""
Candle Aggregator Service for the NIFTY 50 Trading System

This module aggregates real-time tick data into 1-minute OHLCV candles
for streaming to the frontend and trading system components.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
from dataclasses import dataclass
import math

from app.core.logging import get_logger
from app.core.config import settings
from app.models.schemas import CandleDataSchema

logger = get_logger(__name__)

@dataclass
class TickData:
    """Represents a single tick of market data"""
    symbol: str
    price: float
    volume: int
    timestamp: datetime
    
    def __post_init__(self):
        if math.isnan(self.price) or math.isinf(self.price):
            self.price = 0.0

@dataclass 
class CandleData:
    """Represents a completed 1-minute OHLCV candle"""
    symbol: str
    timestamp: datetime  # Start time of the candle
    open: float
    high: float
    low: float
    close: float
    volume: int
    tick_count: int
    body_size_percent: float = 0.0
    
    def __post_init__(self):
        # Calculate body size percentage
        if self.high > self.low:
            body_size = abs(self.close - self.open)
            total_range = self.high - self.low
            self.body_size_percent = (body_size / total_range) * 100 if total_range > 0 else 0.0
        else:
            self.body_size_percent = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert candle to dictionary format"""
        return {
            "symbol": self.symbol,
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "tick_count": self.tick_count,
            "body_size_percent": round(self.body_size_percent, 2),
            "candle_type": "1min"
        }

class CandleBuilder:
    """Builds 1-minute candles from tick data"""
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.current_candle_start: Optional[datetime] = None
        self.open_price: Optional[float] = None
        self.high_price: float = 0.0
        self.low_price: float = float('inf')
        self.close_price: Optional[float] = None
        self.volume: int = 0
        self.tick_count: int = 0
        self.last_tick_time: Optional[datetime] = None
    
    def add_tick(self, tick: TickData) -> Optional[CandleData]:
        """Add a tick and return completed candle if minute boundary crossed"""
        completed_candle = None
        
        # Get the minute boundary for this tick
        tick_minute = tick.timestamp.replace(second=0, microsecond=0)
        
        # If this is a new minute, complete the previous candle
        if (self.current_candle_start is not None and 
            tick_minute > self.current_candle_start):
            completed_candle = self._complete_current_candle()
            self._start_new_candle(tick_minute, tick)
        
        # If no current candle, start a new one
        elif self.current_candle_start is None:
            self._start_new_candle(tick_minute, tick)
        
        # Add tick to current candle
        else:
            self._update_current_candle(tick)
        
        return completed_candle
    
    def _start_new_candle(self, minute_start: datetime, tick: TickData):
        """Start a new candle"""
        self.current_candle_start = minute_start
        self.open_price = tick.price
        self.high_price = tick.price
        self.low_price = tick.price
        self.close_price = tick.price
        self.volume = tick.volume
        self.tick_count = 1
        self.last_tick_time = tick.timestamp
    
    def _update_current_candle(self, tick: TickData):
        """Update the current candle with new tick"""
        if tick.price > self.high_price:
            self.high_price = tick.price
        if tick.price < self.low_price:
            self.low_price = tick.price
        
        self.close_price = tick.price
        self.volume += tick.volume
        self.tick_count += 1
        self.last_tick_time = tick.timestamp
    
    def _complete_current_candle(self) -> CandleData:
        """Complete and return the current candle"""
        if self.current_candle_start is None:
            raise ValueError("No current candle to complete")
        
        candle = CandleData(
            symbol=self.symbol,
            timestamp=self.current_candle_start,
            open=self.open_price or 0.0,
            high=self.high_price,
            low=self.low_price if self.low_price != float('inf') else 0.0,
            close=self.close_price or 0.0,
            volume=self.volume,
            tick_count=self.tick_count
        )
        
        logger.debug(f"Completed 1-min candle for {self.symbol}: "
                    f"O:{candle.open:.2f} H:{candle.high:.2f} L:{candle.low:.2f} C:{candle.close:.2f} "
                    f"V:{candle.volume} Ticks:{candle.tick_count}")
        
        return candle
    
    def force_complete_candle(self) -> Optional[CandleData]:
        """Force complete the current candle (for shutdown/cleanup)"""
        if self.current_candle_start is not None:
            return self._complete_current_candle()
        return None

class CandleAggregatorService:
    """Service for aggregating tick data into 1-minute candles"""
    
    def __init__(self):
        self.candle_builders: Dict[str, CandleBuilder] = {}
        self.completed_candles: deque = deque(maxlen=1000)  # Keep last 1000 candles
        self.subscribers: List[callable] = []
        self.is_running = False
        
        # Statistics
        self.stats = {
            "total_ticks_processed": 0,
            "total_candles_generated": 0,
            "symbols_active": 0,
            "last_candle_time": None
        }
    
    def subscribe_to_candles(self, callback: callable):
        """Subscribe to receive completed candles"""
        self.subscribers.append(callback)
        logger.info(f"Added candle subscriber: {callback.__name__}")
    
    def unsubscribe_from_candles(self, callback: callable):
        """Unsubscribe from candle updates"""
        if callback in self.subscribers:
            self.subscribers.remove(callback)
            logger.info(f"Removed candle subscriber: {callback.__name__}")
    
    async def process_tick_data(self, tick_data: Dict[str, Any]) -> Optional[CandleData]:
        """Process incoming tick data and return completed candle if any"""
        try:
            # Convert tick data to TickData object
            tick = TickData(
                symbol=tick_data.get("symbol", ""),
                price=float(tick_data.get("close", tick_data.get("last_price", 0))),
                volume=int(tick_data.get("volume", 0)),
                timestamp=tick_data.get("timestamp", datetime.now())
            )
            
            if isinstance(tick.timestamp, str):
                tick.timestamp = datetime.fromisoformat(tick.timestamp.replace('Z', '+00:00'))
            
            # Get or create candle builder for this symbol
            if tick.symbol not in self.candle_builders:
                self.candle_builders[tick.symbol] = CandleBuilder(tick.symbol)
                logger.info(f"Created new candle builder for {tick.symbol}")
            
            # Process the tick
            completed_candle = self.candle_builders[tick.symbol].add_tick(tick)
            
            # Update statistics
            self.stats["total_ticks_processed"] += 1
            self.stats["symbols_active"] = len(self.candle_builders)
            
            # If we have a completed candle, process it
            if completed_candle:
                await self._handle_completed_candle(completed_candle)
                return completed_candle
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to process tick data: {str(e)}", tick_data=tick_data)
            return None
    
    async def _handle_completed_candle(self, candle: CandleData):
        """Handle a completed candle"""
        # Store the candle
        self.completed_candles.append(candle)
        
        # Update statistics
        self.stats["total_candles_generated"] += 1
        self.stats["last_candle_time"] = candle.timestamp
        
        logger.info(f"Generated 1-min candle for {candle.symbol}: "
                   f"O:{candle.open:.2f} H:{candle.high:.2f} L:{candle.low:.2f} C:{candle.close:.2f} "
                   f"V:{candle.volume}")
        
        # Process candle through trading strategies
        await self._process_candle_for_strategies(candle)
        
        # Notify all subscribers
        for subscriber in self.subscribers:
            try:
                if asyncio.iscoroutinefunction(subscriber):
                    await subscriber(candle)
                else:
                    subscriber(candle)
            except Exception as e:
                logger.error(f"Error notifying candle subscriber {subscriber.__name__}: {str(e)}")
    
    def get_recent_candles(self, symbol: str, count: int = 100) -> List[CandleData]:
        """Get recent candles for a symbol"""
        symbol_candles = [
            candle for candle in self.completed_candles 
            if candle.symbol == symbol
        ]
        return list(symbol_candles)[-count:]
    
    def get_latest_candle(self, symbol: str) -> Optional[CandleData]:
        """Get the latest completed candle for a symbol"""
        for candle in reversed(self.completed_candles):
            if candle.symbol == symbol:
                return candle
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get aggregator statistics"""
        return {
            **self.stats,
            "active_builders": len(self.candle_builders),
            "completed_candles_stored": len(self.completed_candles),
            "subscribers": len(self.subscribers)
        }
    
    async def force_complete_all_candles(self) -> List[CandleData]:
        """Force complete all current candles (useful for shutdown)"""
        completed_candles = []
        
        for builder in self.candle_builders.values():
            candle = builder.force_complete_candle()
            if candle:
                await self._handle_completed_candle(candle)
                completed_candles.append(candle)
        
        return completed_candles
    
    def clear_old_data(self, hours: int = 24):
        """Clear candles older than specified hours"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        # Filter out old candles
        old_count = len(self.completed_candles)
        self.completed_candles = deque(
            (candle for candle in self.completed_candles 
             if candle.timestamp > cutoff_time),
            maxlen=1000
        )
        
        removed_count = old_count - len(self.completed_candles)
        if removed_count > 0:
            logger.info(f"Cleared {removed_count} old candles (older than {hours} hours)")
    
    async def _process_candle_for_strategies(self, candle: CandleData):
        """Process completed candle through trading strategies"""
        try:
            # Convert CandleData to CandleDataSchema for strategy processing
            candle_schema = CandleDataSchema(
                symbol=candle.symbol,
                timestamp=candle.timestamp,
                open=candle.open,
                high=candle.high,
                low=candle.low,
                close=candle.close,
                volume=candle.volume
            )
            
            # Import strategy manager here to avoid circular imports
            from app.services.strategy_manager import strategy_manager
            
            # Process candle through strategy manager
            signals = await strategy_manager.process_candle_data(candle.symbol, candle_schema)
            
            if signals:
                logger.info(f"Generated {len(signals)} trading signals from candle for {candle.symbol}")
                
        except Exception as e:
            logger.error(f"Error processing candle for strategies: {candle.symbol}", error=str(e))

# Global candle aggregator instance
candle_aggregator = CandleAggregatorService()
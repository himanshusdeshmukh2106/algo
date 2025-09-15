"""
Strategy Manager Service for NIFTY 50 Trading System

This service orchestrates trading strategy execution, signal generation,
and integration with the real-time data processing pipeline.
"""

import asyncio
from datetime import datetime, time, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque

from app.core.logging import get_logger, log_trading_event
from app.core.config import settings
from app.models.schemas import CandleDataSchema, TradingSignalSchema, TradeType, SignalStrength
from app.database.operations import db_service
from app.strategies.consolidation_breakout import (
    consolidation_breakout_strategy,
    BreakoutSignal,
    ConsolidationBox,
    BoxBreakoutDirection
)
from app.strategies.ema_trap_strategy import (
    ema_trap_strategy,
    TrapSignal,
    TrapDirection
)

logger = get_logger(__name__)

class StrategyManager:
    """
    Manages trading strategy execution and signal generation
    
    This service:
    1. Receives real-time candle data from the market data pipeline
    2. Feeds data to active trading strategies
    3. Collects and validates trading signals
    4. Manages strategy performance tracking
    5. Coordinates with trade execution systems
    """
    
    def __init__(self):
        self.is_active = False
        self.processed_symbols: Dict[str, datetime] = {}
        self.symbol_candle_history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=50))
        self.active_strategies = {
            "consolidation_breakout": consolidation_breakout_strategy,
            "ema_trap": ema_trap_strategy
        }
        self.generated_signals = []
        self.strategy_statistics = {}
        
        # Strategy execution parameters
        self.min_candles_required = 25  # Minimum candles needed for strategy analysis
        self.max_signals_per_symbol = 3  # Maximum signals per symbol per day
        self.signal_cooldown_minutes = 15  # Cooldown between signals for same symbol
        
        logger.info("Strategy Manager initialized",
                   active_strategies=list(self.active_strategies.keys()),
                   min_candles=self.min_candles_required)
    
    async def start_strategy_execution(self):
        """Start strategy execution and monitoring"""
        try:
            if self.is_active:
                logger.warning("Strategy execution already active")
                return
            
            self.is_active = True
            logger.info("Starting strategy execution")
            
            # Initialize strategy statistics
            await self._update_strategy_statistics()
            
            logger.info("Strategy execution started successfully")
            
        except Exception as e:
            logger.error("Failed to start strategy execution", error=str(e))
            self.is_active = False
    
    def stop_strategy_execution(self):
        """Stop strategy execution"""
        try:
            if not self.is_active:
                logger.warning("Strategy execution not active")
                return
            
            self.is_active = False
            logger.info("Strategy execution stopped")
            
        except Exception as e:
            logger.error("Error stopping strategy execution", error=str(e))
    
    async def process_candle_data(self, symbol: str, candle: CandleDataSchema) -> List[Any]:
        """
        Process new candle data through active trading strategies
        
        Args:
            symbol: Stock symbol
            candle: New candle data
            
        Returns:
            List of generated trading signals
        """
        try:
            if not self.is_active:
                return []
            
            # Add candle to symbol history
            self.symbol_candle_history[symbol].append(candle)
            self.processed_symbols[symbol] = datetime.now()
            
            # Check if we have sufficient data for analysis
            candle_history = list(self.symbol_candle_history[symbol])
            if len(candle_history) < self.min_candles_required:
                logger.debug(f"Insufficient candle history for {symbol}", 
                           count=len(candle_history), 
                           required=self.min_candles_required)
                return []
            
            # Check trading time window
            if not self._is_trading_time_active():
                return []
            
            # Check signal cooldown for this symbol
            if not self._check_signal_cooldown(symbol):
                return []
            
            generated_signals = []
            
            # Process through consolidation breakout strategy
            try:
                breakout_signal = await consolidation_breakout_strategy.analyze_symbol(symbol, candle_history)
                
                if breakout_signal:
                    # Validate and store the signal
                    if await self._validate_breakout_signal(breakout_signal):
                        generated_signals.append(breakout_signal)
                        self.generated_signals.append(breakout_signal)
                        
                        # Log signal generation
                        log_trading_event(
                            logger, "STRATEGY_SIGNAL_GENERATED",
                            symbol, {
                                "strategy": "consolidation_breakout",
                                "entry_type": breakout_signal.entry_type.value,
                                "direction": breakout_signal.direction.value,
                                "entry_price": breakout_signal.entry_price,
                                "confidence": breakout_signal.confidence.value,
                                "adx": breakout_signal.adx_value
                            }
                        )
                        
                        logger.info(f"Strategy signal generated for {symbol}",
                                   strategy="consolidation_breakout",
                                   entry_type=breakout_signal.entry_type.value,
                                   direction=breakout_signal.direction.value,
                                   entry=breakout_signal.entry_price,
                                   confidence=breakout_signal.confidence.value)
                
                # Check for reversal target updates
                target_update = consolidation_breakout_strategy.update_reversal_targets(symbol, candle.close)
                if target_update:
                    logger.info(f"Updated reversal targets for {symbol}",
                               target_state=target_update.target_state.value,
                               new_target=target_update.target)
                
            except Exception as e:
                logger.error(f"Error in consolidation breakout strategy for {symbol}", error=str(e))
            
            # Process through EMA trap strategy
            try:
                trap_signal = await ema_trap_strategy.analyze_symbol(symbol, candle_history)
                
                if trap_signal:
                    # Validate and store the signal
                    if await self._validate_trap_signal(trap_signal):
                        generated_signals.append(trap_signal)
                        self.generated_signals.append(trap_signal)
                        
                        # Log signal generation
                        log_trading_event(
                            logger, "STRATEGY_SIGNAL_GENERATED",
                            symbol, {
                                "strategy": "ema_trap",
                                "entry_type": trap_signal.entry_type.value,
                                "direction": trap_signal.direction.value,
                                "entry_price": trap_signal.entry_price,
                                "confidence": trap_signal.confidence.value,
                                "adx": trap_signal.adx_value
                            }
                        )
                        
                        logger.info(f"Strategy signal generated for {symbol}",
                                   strategy="ema_trap",
                                   entry_type=trap_signal.entry_type.value,
                                   direction=trap_signal.direction.value,
                                   entry=trap_signal.entry_price,
                                   confidence=trap_signal.confidence.value)
                
            except Exception as e:
                logger.error(f"Error in EMA trap strategy for {symbol}", error=str(e))
            
            return generated_signals
            
        except Exception as e:
            logger.error(f"Error processing candle data for {symbol}", error=str(e))
            return []
    
    def _is_trading_time_active(self) -> bool:
        """Check if current time is within active trading window"""
        current_time = datetime.now().time()
        
        # Strategy is active from 9:18 AM to 10:30 AM for consolidation breakout
        strategy_start = time(9, 18)
        strategy_end = time(10, 30)
        
        # EMA trap strategy has different time windows
        # Slot 1: 9:15-9:30 AM
        # Slot 2: 10:00-11:00 AM
        ema_trap_slot_1 = time(9, 15) <= current_time <= time(9, 30)
        ema_trap_slot_2 = time(10, 0) <= current_time <= time(11, 0)
        ema_trap_active = ema_trap_slot_1 or ema_trap_slot_2
        
        return strategy_start <= current_time <= strategy_end or ema_trap_active
    
    def _check_signal_cooldown(self, symbol: str) -> bool:
        """
        Check if enough time has passed since last signal for this symbol
        
        Args:
            symbol: Stock symbol to check
            
        Returns:
            True if cooldown period has passed, False otherwise
        """
        try:
            # Get recent signals for this symbol
            recent_signals = [s for s in self.generated_signals 
                            if hasattr(s, 'symbol') and s.symbol == symbol and 
                            hasattr(s, 'breakout_candle') and s.breakout_candle.timestamp > datetime.now() - timedelta(minutes=self.signal_cooldown_minutes)]
            
            # Check daily signal limit
            today_signals = [s for s in self.generated_signals 
                           if hasattr(s, 'symbol') and s.symbol == symbol and 
                           hasattr(s, 'breakout_candle') and s.breakout_candle.timestamp.date() == datetime.now().date()]
            
            if len(today_signals) >= self.max_signals_per_symbol:
                logger.debug(f"Daily signal limit reached for {symbol}", 
                           count=len(today_signals), 
                           limit=self.max_signals_per_symbol)
                return False
            
            if recent_signals:
                logger.debug(f"Signal cooldown active for {symbol}", 
                           recent_count=len(recent_signals),
                           cooldown_minutes=self.signal_cooldown_minutes)
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking signal cooldown for {symbol}", error=str(e))
            return True  # Allow signal on error
    
    async def _validate_breakout_signal(self, signal: BreakoutSignal) -> bool:
        """
        Validate breakout trading signal before acceptance
        
        Args:
            signal: BreakoutSignal to validate
            
        Returns:
            True if signal is valid, False otherwise
        """
        try:
            # Basic signal validation
            if signal.entry_price <= 0 or signal.stop_loss <= 0 or signal.target <= 0:
                logger.warning(f"Invalid signal prices for {signal.symbol}",
                             entry=signal.entry_price,
                             stop_loss=signal.stop_loss,
                             target=signal.target)
                return False
            
            # Risk-reward validation
            if signal.direction == BoxBreakoutDirection.UPWARD:
                risk = signal.entry_price - signal.stop_loss
                reward = signal.target - signal.entry_price
            else:
                risk = signal.stop_loss - signal.entry_price
                reward = signal.entry_price - signal.target
            
            if risk <= 0 or reward <= 0:
                logger.warning(f"Invalid risk-reward calculation for {signal.symbol}",
                             risk=risk, reward=reward)
                return False
            
            actual_rr_ratio = reward / risk
            if abs(actual_rr_ratio - signal.risk_reward_ratio) > 0.1:  # Allow 10% tolerance
                logger.warning(f"Risk-reward ratio mismatch for {signal.symbol}",
                             expected=signal.risk_reward_ratio,
                             actual=actual_rr_ratio)
                return False
            
            # ADX validation
            if not (21 <= signal.adx_value <= 28):
                logger.warning(f"ADX out of range for {signal.symbol}",
                             adx=signal.adx_value,
                             required="21-28")
                return False
            
            # Additional validation can be added here
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating breakout signal for {signal.symbol}", error=str(e))
            return False
    
    async def _validate_trap_signal(self, signal: TrapSignal) -> bool:
        """
        Validate trap trading signal before acceptance
        
        Args:
            signal: TrapSignal to validate
            
        Returns:
            True if signal is valid, False otherwise
        """
        try:
            # Basic signal validation
            if signal.entry_price <= 0 or signal.stop_loss <= 0 or signal.target <= 0:
                logger.warning(f"Invalid signal prices for {signal.symbol}",
                             entry=signal.entry_price,
                             stop_loss=signal.stop_loss,
                             target=signal.target)
                return False
            
            # Risk-reward validation
            if signal.direction == TrapDirection.UPWARD:
                risk = signal.entry_price - signal.stop_loss
                reward = signal.target - signal.entry_price
            else:
                risk = signal.stop_loss - signal.entry_price
                reward = signal.entry_price - signal.target
            
            if risk <= 0 or reward <= 0:
                logger.warning(f"Invalid risk-reward calculation for {signal.symbol}",
                             risk=risk, reward=reward)
                return False
            
            actual_rr_ratio = reward / risk
            if abs(actual_rr_ratio - signal.risk_reward_ratio) > 0.1:  # Allow 10% tolerance
                logger.warning(f"Risk-reward ratio mismatch for {signal.symbol}",
                             expected=signal.risk_reward_ratio,
                             actual=actual_rr_ratio)
                return False
            
            # ADX validation
            if not (20 <= signal.adx_value <= 36):
                logger.warning(f"ADX out of range for {signal.symbol}",
                             adx=signal.adx_value,
                             required="20-36")
                return False
            
            # Additional validation can be added here
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating trap signal for {signal.symbol}", error=str(e))
            return False
    
    async def _update_strategy_statistics(self):
        """Update strategy performance statistics"""
        try:
            # Get statistics from consolidation breakout strategy
            cb_stats = await consolidation_breakout_strategy.get_strategy_statistics()
            
            # Get statistics from EMA trap strategy
            et_stats = await ema_trap_strategy.get_strategy_statistics()
            
            self.strategy_statistics = {
                "consolidation_breakout": cb_stats,
                "ema_trap": et_stats,
                "overall": {
                    "total_symbols_processed": len(self.processed_symbols),
                    "total_signals_generated": len(self.generated_signals),
                    "active_strategies": len(self.active_strategies),
                    "last_update": datetime.now().isoformat()
                }
            }
            
        except Exception as e:
            logger.error("Error updating strategy statistics", error=str(e))
    
    async def get_strategy_status(self) -> Dict[str, Any]:
        """Get comprehensive strategy execution status"""
        try:
            await self._update_strategy_statistics()
            
            # Recent activity summary
            recent_signals = [s for s in self.generated_signals 
                            if hasattr(s, 'breakout_candle') and s.breakout_candle.timestamp > datetime.now() - timedelta(hours=1)]
            
            active_boxes = consolidation_breakout_strategy.get_active_boxes()
            
            status = {
                "is_active": self.is_active,
                "trading_time_active": self._is_trading_time_active(),
                "statistics": self.strategy_statistics,
                "recent_activity": {
                    "signals_last_hour": len(recent_signals),
                    "active_consolidation_boxes": len(active_boxes),
                    "symbols_processed_today": len([
                        s for s, t in self.processed_symbols.items() 
                        if t.date() == datetime.now().date()
                    ])
                },
                "active_strategies": list(self.active_strategies.keys()),
                "strategy_parameters": {
                    "min_candles_required": self.min_candles_required,
                    "max_signals_per_symbol": self.max_signals_per_symbol,
                    "signal_cooldown_minutes": self.signal_cooldown_minutes
                }
            }
            
            return status
            
        except Exception as e:
            logger.error("Error getting strategy status", error=str(e))
            return {
                "is_active": self.is_active,
                "error": "Failed to generate status",
                "timestamp": datetime.now().isoformat()
            }
    
    def get_recent_signals(self, limit: int = 20) -> List[Any]:
        """Get most recent trading signals"""
        return self.generated_signals[-limit:] if self.generated_signals else []
    
    def get_symbol_signals(self, symbol: str) -> List[Any]:
        """Get all signals for a specific symbol"""
        return [s for s in self.generated_signals if hasattr(s, 'symbol') and s.symbol == symbol]
    
    def get_active_consolidation_boxes(self) -> Dict[str, ConsolidationBox]:
        """Get all active consolidation boxes across strategies"""
        return consolidation_breakout_strategy.get_active_boxes()
    
    def get_reversal_monitoring_status(self) -> Dict[str, Dict[str, Any]]:
        """Get current reversal monitoring status across all symbols"""
        return consolidation_breakout_strategy.get_reversal_monitoring_status()

# Global strategy manager instance
strategy_manager = StrategyManager()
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
from app.strategies.regime_detection_strategy import (
    regime_detection_strategy,
    RegimeSignal,
    MarketRegime,
    ActiveModule
)
from app.strategies.vwap_crossover_strategy import (
    vwap_crossover_strategy,
    VWAPCrossoverSignal,
    VWAPCrossoverSignalType
)
from app.strategies.vwap_mean_reversion_strategy import (
    vwap_mean_reversion_strategy,
    VWAPMeanReversionSignal,
    VWAPMeanReversionSignalType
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
        
        # Include all strategies: regime detection, VWAP crossover, VWAP mean reversion, consolidation breakout, and EMA trap
        self.active_strategies = {
            "regime_detection": regime_detection_strategy,
            "vwap_crossover": vwap_crossover_strategy,
            "vwap_mean_reversion": vwap_mean_reversion_strategy,
            "consolidation_breakout": consolidation_breakout_strategy,
            "ema_trap": ema_trap_strategy
        }
        
        self.generated_signals = []
        self.strategy_statistics = {}
        
        # Strategy execution parameters
        self.min_candles_required = 50  # Increased for regime detection (needs 50 candles for EMA)
        self.max_signals_per_symbol = 3  # Maximum signals per symbol per day
        self.signal_cooldown_minutes = 15  # Cooldown between signals for same symbol
        
        logger.info("Strategy Manager initialized with regime detection",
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
        Process new candle data through active trading strategies with regime detection
        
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
            
            # STEP 1: First run regime detection to determine active module
            try:
                regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candle_history)
                
                if regime_signal:
                    logger.info(f"Regime detected for {symbol}",
                               regime=regime_signal.regime.value,
                               active_module=regime_signal.active_module.value,
                               strength=regime_signal.regime_strength,
                               confidence=regime_signal.confidence.value)
                    
                    # Log regime signal
                    log_trading_event(
                        logger, "REGIME_DETECTION_SIGNAL",
                        symbol, {
                            "regime": regime_signal.regime.value,
                            "active_module": regime_signal.active_module.value,
                            "vwap": regime_signal.vwap_value,
                            "ema50": regime_signal.ema50_value,
                            "separation": regime_signal.vwap_ema_separation,
                            "strength": regime_signal.regime_strength,
                            "confidence": regime_signal.confidence.value
                        }
                    )
                    
            except Exception as e:
                logger.error(f"Error in regime detection for {symbol}", error=str(e))
                # Continue with other strategies even if regime detection fails
            
            # STEP 2: Process through VWAP crossover strategy (CROSSOVER MODULE - Module 1)
            # This is the pure VWAP crossover strategy based on price-VWAP relationship
            # Only run if crossover module is active or regime detection unavailable
            if (regime_detection_strategy.is_crossover_module_active(symbol) or 
                regime_detection_strategy.get_active_module(symbol) is None):
                
                try:
                    vwap_signal = await vwap_crossover_strategy.analyze_symbol(symbol, candle_history)
                    
                    if vwap_signal:
                        # Validate and store the signal
                        if await self._validate_vwap_crossover_signal(vwap_signal):
                            generated_signals.append(vwap_signal)
                            self.generated_signals.append(vwap_signal)
                            
                            # Log signal generation
                            log_trading_event(
                                logger, "STRATEGY_SIGNAL_GENERATED",
                                symbol, {
                                    "strategy": "vwap_crossover",
                                    "module": "crossover",
                                    "strategy_type": "VWAP_CROSSOVER_MODULE_1",
                                    "regime": regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown",
                                    "signal_type": vwap_signal.signal_type.value,
                                    "entry_price": vwap_signal.entry_price,
                                    "vwap": vwap_signal.vwap_value,
                                    "ema5": vwap_signal.ema5_value,
                                    "volume_ratio": f"{vwap_signal.volume_ratio*100:.0f}%"
                                }
                            )
                            
                            logger.info(f"VWAP Crossover Module 1 signal generated for {symbol}",
                                       strategy="vwap_crossover_module_1",
                                       signal_type=vwap_signal.signal_type.value,
                                       entry_price=vwap_signal.entry_price,
                                       vwap=vwap_signal.vwap_value,
                                       volume_ratio=f"{vwap_signal.volume_ratio*100:.0f}%",
                                       regime=regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown")
                    
                except Exception as e:
                    logger.error(f"Error in VWAP crossover strategy for {symbol}", error=str(e))
            else:
                logger.debug(f"Crossover module not active for {symbol} - skipping VWAP crossover strategy")

            # STEP 3: Process through consolidation breakout strategy (SEPARATE STRATEGY)
            # This is a different strategy that detects consolidation patterns and breakouts
            # It runs independently and is NOT part of the VWAP crossover system
            # Only run if crossover module is active or regime detection unavailable
            if (regime_detection_strategy.is_crossover_module_active(symbol) or 
                regime_detection_strategy.get_active_module(symbol) is None):
                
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
                                    "module": "crossover",
                                    "regime": regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown",
                                    "entry_type": breakout_signal.entry_type.value,
                                    "direction": breakout_signal.direction.value,
                                    "entry_price": breakout_signal.entry_price,
                                    "confidence": breakout_signal.confidence.value,
                                    "adx": breakout_signal.adx_value
                                }
                            )
                            
                            logger.info(f"Consolidation Breakout strategy signal generated for {symbol}",
                                       strategy="consolidation_breakout",
                                       entry_type=breakout_signal.entry_type.value,
                                       direction=breakout_signal.direction.value,
                                       entry=breakout_signal.entry_price,
                                       confidence=breakout_signal.confidence.value,
                                       regime=regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown")
                    
                    # Check for reversal target updates
                    target_update = consolidation_breakout_strategy.update_reversal_targets(symbol, candle.close)
                    if target_update:
                        logger.info(f"Updated reversal targets for {symbol}",
                                   target_state=target_update.target_state.value,
                                   new_target=target_update.target)
                    
                except Exception as e:
                    logger.error(f"Error in consolidation breakout strategy for {symbol}", error=str(e))
            else:
                logger.debug(f"Crossover module not active for {symbol} - skipping consolidation breakout strategy")
            
            # STEP 4: Process through VWAP mean reversion strategy (MEAN REVERSION MODULE - Module 2)
            # This is the VWAP mean reversion strategy based on volatility bands
            # Only run if mean reversion module is active or regime detection unavailable
            if (regime_detection_strategy.is_mean_reversion_module_active(symbol) or 
                regime_detection_strategy.get_active_module(symbol) is None):
                
                try:
                    mean_reversion_signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candle_history)
                    
                    if mean_reversion_signal:
                        # Validate and store the signal
                        if await self._validate_vwap_mean_reversion_signal(mean_reversion_signal):
                            generated_signals.append(mean_reversion_signal)
                            self.generated_signals.append(mean_reversion_signal)
                            
                            # Log signal generation
                            log_trading_event(
                                logger, "STRATEGY_SIGNAL_GENERATED",
                                symbol, {
                                    "strategy": "vwap_mean_reversion",
                                    "module": "mean_reversion",
                                    "strategy_type": "VWAP_MEAN_REVERSION_MODULE_2",
                                    "regime": regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown",
                                    "signal_type": mean_reversion_signal.signal_type.value,
                                    "condition": mean_reversion_signal.condition.value,
                                    "entry_price": mean_reversion_signal.entry_price,
                                    "vwap": mean_reversion_signal.vwap_value,
                                    "profit_target": mean_reversion_signal.profit_target,
                                    "atr_multiplier": f"{mean_reversion_signal.atr_multiplier}x"
                                }
                            )
                            
                            logger.info(f"VWAP Mean Reversion Module 2 signal generated for {symbol}",
                                       strategy="vwap_mean_reversion_module_2",
                                       signal_type=mean_reversion_signal.signal_type.value,
                                       condition=mean_reversion_signal.condition.value,
                                       entry_price=mean_reversion_signal.entry_price,
                                       vwap=mean_reversion_signal.vwap_value,
                                       profit_target=mean_reversion_signal.profit_target,
                                       regime=regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown")
                    
                except Exception as e:
                    logger.error(f"Error in VWAP mean reversion strategy for {symbol}", error=str(e))
            else:
                logger.debug(f"Mean reversion module not active for {symbol} - skipping VWAP mean reversion strategy")

            # STEP 5: Process through EMA trap strategy (MEAN REVERSION MODULE)
            # Only run if mean reversion module is active or regime detection unavailable
            if (regime_detection_strategy.is_mean_reversion_module_active(symbol) or 
                regime_detection_strategy.get_active_module(symbol) is None):
                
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
                                    "module": "mean_reversion",
                                    "regime": regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown",
                                    "entry_type": trap_signal.entry_type.value,
                                    "direction": trap_signal.direction.value,
                                    "entry_price": trap_signal.entry_price,
                                    "confidence": trap_signal.confidence.value,
                                    "adx": trap_signal.adx_value
                                }
                            )
                            
                            logger.info(f"Mean reversion module signal generated for {symbol}",
                                       strategy="ema_trap",
                                       entry_type=trap_signal.entry_type.value,
                                       direction=trap_signal.direction.value,
                                       entry=trap_signal.entry_price,
                                       confidence=trap_signal.confidence.value,
                                       regime=regime_detection_strategy.get_current_regime(symbol).value if regime_detection_strategy.get_current_regime(symbol) else "unknown")
                    
                except Exception as e:
                    logger.error(f"Error in EMA trap strategy for {symbol}", error=str(e))
            else:
                logger.debug(f"Mean reversion module not active for {symbol} - skipping EMA trap strategy")
            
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
    
    async def _validate_vwap_crossover_signal(self, signal: VWAPCrossoverSignal) -> bool:
        """
        Validate VWAP crossover trading signal before acceptance
        
        Args:
            signal: VWAPCrossoverSignal to validate
            
        Returns:
            True if signal is valid, False otherwise
        """
        try:
            # Basic signal validation
            if signal.entry_price <= 0 or signal.vwap_value <= 0 or signal.ema5_value <= 0:
                logger.warning(f"Invalid signal values for {signal.symbol}",
                             entry_price=signal.entry_price,
                             vwap=signal.vwap_value,
                             ema5=signal.ema5_value)
                return False
            
            # Confirmation filters validation
            if not signal.ema_confirmation:
                logger.warning(f"EMA confirmation failed for {signal.symbol}")
                return False
                
            if not signal.volume_confirmation:
                logger.warning(f"Volume confirmation failed for {signal.symbol}",
                             volume_ratio=f"{signal.volume_ratio*100:.0f}%",
                             required=">150%")
                return False
            
            # Volume surge validation
            if signal.volume_ratio < 1.5:  # Should be at least 150% of volume MA
                logger.warning(f"Insufficient volume surge for {signal.symbol}",
                             volume_ratio=f"{signal.volume_ratio*100:.0f}%",
                             required="≥150%")
                return False
            
            # Signal type validation
            if signal.signal_type == VWAPCrossoverSignalType.NO_SIGNAL:
                logger.warning(f"Invalid signal type for {signal.symbol}")
                return False
            
            # Price-VWAP relationship validation
            if (signal.signal_type == VWAPCrossoverSignalType.LONG_ENTRY and 
                signal.entry_price <= signal.vwap_value):
                logger.warning(f"Long entry price not above VWAP for {signal.symbol}",
                             entry_price=signal.entry_price,
                             vwap=signal.vwap_value)
                return False
                
            if (signal.signal_type == VWAPCrossoverSignalType.SHORT_ENTRY and 
                signal.entry_price >= signal.vwap_value):
                logger.warning(f"Short entry price not below VWAP for {signal.symbol}",
                             entry_price=signal.entry_price,
                             vwap=signal.vwap_value)
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating VWAP crossover signal for {symbol}", error=str(e))
            return False
    
    async def _validate_vwap_mean_reversion_signal(self, signal: VWAPMeanReversionSignal) -> bool:
        """
        Validate VWAP mean reversion trading signal before acceptance
        
        Args:
            signal: VWAPMeanReversionSignal to validate
            
        Returns:
            True if signal is valid, False otherwise
        """
        try:
            # Basic signal validation
            if signal.entry_price <= 0 or signal.vwap_value <= 0 or signal.atr_value <= 0:
                logger.warning(f"Invalid signal values for {signal.symbol}",
                             entry_price=signal.entry_price,
                             vwap=signal.vwap_value,
                             atr=signal.atr_value)
                return False
            
            # Volatility band validation
            if signal.upper_band <= signal.lower_band:
                logger.warning(f"Invalid volatility bands for {signal.symbol}",
                             upper_band=signal.upper_band,
                             lower_band=signal.lower_band)
                return False
                
            if signal.lower_band <= 0 or signal.upper_band <= 0:
                logger.warning(f"Invalid band values for {signal.symbol}",
                             upper_band=signal.upper_band,
                             lower_band=signal.lower_band)
                return False
            
            # Signal type validation
            if signal.signal_type == VWAPMeanReversionSignalType.NO_SIGNAL:
                logger.warning(f"Invalid signal type for {signal.symbol}")
                return False
            
            # Long signal validation (oversold condition)
            if (signal.signal_type == VWAPMeanReversionSignalType.LONG_ENTRY and 
                signal.entry_price > signal.lower_band):
                logger.warning(f"Long entry price not at/below lower band for {signal.symbol}",
                             entry_price=signal.entry_price,
                             lower_band=signal.lower_band)
                return False
                
            # Short signal validation (overbought condition)
            if (signal.signal_type == VWAPMeanReversionSignalType.SHORT_ENTRY and 
                signal.entry_price < signal.upper_band):
                logger.warning(f"Short entry price not at/above upper band for {signal.symbol}",
                             entry_price=signal.entry_price,
                             upper_band=signal.upper_band)
                return False
            
            # Profit target validation (should be VWAP)
            if abs(signal.profit_target - signal.vwap_value) > (signal.vwap_value * 0.001):  # 0.1% tolerance
                logger.warning(f"Profit target not set to VWAP for {signal.symbol}",
                             profit_target=signal.profit_target,
                             vwap=signal.vwap_value)
                return False
            
            # Distance validation
            if signal.distance_from_vwap <= 0:
                logger.warning(f"Invalid distance from VWAP for {signal.symbol}",
                             distance=signal.distance_from_vwap)
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating VWAP mean reversion signal for {signal.symbol}", error=str(e))
            return False
    
    async def _update_strategy_statistics(self):
        """Update strategy performance statistics including regime detection"""
        try:
            # Get statistics from VWAP crossover strategy
            vwap_crossover_stats = await vwap_crossover_strategy.get_crossover_statistics()
            
            # Get statistics from VWAP mean reversion strategy
            vwap_mean_reversion_stats = await vwap_mean_reversion_strategy.get_mean_reversion_statistics()
            
            # Get statistics from consolidation breakout strategy
            cb_stats = await consolidation_breakout_strategy.get_strategy_statistics()
            
            # Get statistics from EMA trap strategy
            et_stats = await ema_trap_strategy.get_strategy_statistics()
            
            # Get statistics from regime detection strategy
            regime_stats = await regime_detection_strategy.get_regime_statistics()
            
            self.strategy_statistics = {
                "vwap_crossover": vwap_crossover_stats,
                "vwap_mean_reversion": vwap_mean_reversion_stats,
                "consolidation_breakout": cb_stats,
                "ema_trap": et_stats,
                "regime_detection": regime_stats,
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
    
    # Regime Detection Methods
    def get_current_regime(self, symbol: str) -> Optional[MarketRegime]:
        """Get current market regime for a symbol"""
        return regime_detection_strategy.get_current_regime(symbol)
    
    def get_active_module(self, symbol: str) -> Optional[ActiveModule]:
        """Get currently active trading module for a symbol"""
        return regime_detection_strategy.get_active_module(symbol)
    
    def get_all_current_regimes(self) -> Dict[str, MarketRegime]:
        """Get current regimes for all symbols"""
        return regime_detection_strategy.current_regimes
    
    def get_all_active_modules(self) -> Dict[str, ActiveModule]:
        """Get active modules for all symbols"""
        return regime_detection_strategy.active_modules
    
    def is_crossover_module_active(self, symbol: str) -> bool:
        """Check if crossover module should be active for this symbol"""
        return regime_detection_strategy.is_crossover_module_active(symbol)
    
    def is_mean_reversion_module_active(self, symbol: str) -> bool:
        """Check if mean reversion module should be active for this symbol"""
        return regime_detection_strategy.is_mean_reversion_module_active(symbol)
    
    def get_regime_history(self, symbol: str) -> List[RegimeSignal]:
        """Get regime history for a specific symbol"""
        return regime_detection_strategy.regime_history.get(symbol, [])

# Global strategy manager instance
strategy_manager = StrategyManager()
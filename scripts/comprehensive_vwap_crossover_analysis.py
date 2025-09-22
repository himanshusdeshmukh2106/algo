#!/usr/bin/env python3
"""
Comprehensive VWAP Crossover Strategy Analysis Script
Analyzes a full year of NIFTY 50 stock data with detailed logging for the VWAP Crossover Strategy

Features:
- Fetches data from Zerodha for 5-minute timeframe
- Checks market regime (trending vs ranging) using regime detection
- Tests VWAP Crossover Strategy only when CROSSOVER module is active
- Logs all technical indicators: ATR, buy/sell prices, volume, EMA, VWAP
- Comprehensive trade simulation with trailing stops
- Detailed outcome analysis and reporting
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, time
from typing import List, Dict, Any, Optional
import pandas as pd
import json
import numpy as np

# Add the app directory to the path
sys.path.append('.')

# Import logging from app core
from app.core.logging import setup_logging, get_logger
setup_logging(log_level="DEBUG")  # Set to DEBUG to see all log messages

from app.strategies.vwap_crossover_strategy import VWAPCrossoverStrategy, VWAPCrossoverSignal
from app.strategies.regime_detection_strategy import RegimeDetectionStrategy, MarketRegime, ActiveModule
from app.strategies.slope_based_regime_filter import slope_based_regime_filter, SlopeRegime, ModuleActivity
from app.models.schemas import CandleDataSchema, TradeType
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class VWAPCrossoverPerformanceAnalyzer:
    """Comprehensive analyzer for VWAP Crossover strategy performance"""
    
    def __init__(self):
        self.vwap_strategy = VWAPCrossoverStrategy()
        self.regime_strategy = RegimeDetectionStrategy()  # Keep for compatibility (deprecated)
        self.slope_regime_filter = slope_based_regime_filter  # New slope-based regime filter
        self.successful_trades = []
        self.failed_trades = []
        self.no_signals = []
        self.regime_filtered = []  # Signals filtered out due to wrong regime
        # Focus on RELIANCE stock only for analysis
        self.nifty50_stocks = ["RELIANCE"]
        self.logger = get_logger(__name__)
    
    async def fetch_chunk_data(self, symbol: str, start_date: datetime, end_date: datetime, interval: str = "5minute") -> List[CandleDataSchema]:
        """Fetch historical data chunk from Zerodha (max 100 days)"""
        try:
            # Ensure Zerodha is initialized
            if not zerodha_integration.initialized:
                self.logger.info("Initializing Zerodha integration...")
                success = await zerodha_integration.initialize()
                if not success:
                    self.logger.error("Failed to initialize Zerodha integration")
                    return []
            
            # Fetch historical data
            self.logger.info(f"Fetching 3-month data for {symbol} from {start_date} to {end_date}...")
            candles = await zerodha_integration.client.get_historical_data(
                symbol, start_date, end_date, interval
            )
            
            # Convert to CandleDataSchema format
            candle_data = []
            for candle in candles:
                candle_schema = CandleDataSchema(
                    symbol=symbol,
                    timestamp=candle["timestamp"],
                    open=candle["open"],
                    high=candle["high"],
                    low=candle["low"],
                    close=candle["close"],
                    volume=candle["volume"]
                )
                candle_data.append(candle_schema)
            
            self.logger.info(f"Fetched {len(candle_data)} candles for {symbol}")
            return candle_data
            
        except Exception as e:
            self.logger.error(f"Error fetching historical data for {symbol}", error=str(e))
            return []
    
    async def fetch_three_month_data(self, symbol: str, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """Fetch 3 months of 5-minute data from Zerodha (single chunk for 3 months)"""
        try:
            # For 3 months, we can fetch in a single call (less than 100 days)
            candles = await self.fetch_chunk_data(symbol, start_date, end_date)
            
            # Remove duplicates and sort by timestamp
            unique_candles = {}
            for candle in candles:
                unique_candles[candle.timestamp] = candle
            
            sorted_candles = sorted(unique_candles.values(), key=lambda x: x.timestamp)
            self.logger.info(f"Total unique candles fetched for {symbol}: {len(sorted_candles)}")
            return sorted_candles
            
        except Exception as e:
            self.logger.error(f"Error fetching 3-month data for {symbol}", error=str(e))
            return []
    
    def _validate_candle_data(self, candles: List[CandleDataSchema]) -> List[CandleDataSchema]:
        """Validate and clean candle data according to project specifications"""
        try:
            valid_candles = []
            
            for candle in candles:
                # Data validation rules from memory
                if (candle.high >= candle.low and 
                    candle.high >= candle.open and 
                    candle.high >= candle.close and
                    candle.low <= candle.open and 
                    candle.low <= candle.close and
                    candle.volume >= 0):
                    valid_candles.append(candle)
                else:
                    self.logger.debug(f"Invalid candle data removed: {candle.timestamp}")
            
            # Sort by timestamp
            valid_candles.sort(key=lambda x: x.timestamp)
            
            # Check for unique timestamps
            seen_timestamps = set()
            unique_candles = []
            for candle in valid_candles:
                if candle.timestamp not in seen_timestamps:
                    seen_timestamps.add(candle.timestamp)
                    unique_candles.append(candle)
            
            self.logger.info(f"Data validation: {len(candles)} -> {len(unique_candles)} candles")
            return unique_candles
            
        except Exception as e:
            self.logger.error("Error validating candle data", error=str(e))
            return candles
    
    def _classify_volume(self, current_volume: float, average_volume: float) -> str:
        """Classify volume with anti-climactic volume detection (1.5 <= ratio < 4.0 optimal)"""
        if average_volume <= 0:
            return "UNKNOWN"
        
        ratio = current_volume / average_volume
        
        if ratio < 0.5:
            return "VERY_LOW"
        elif ratio < 1.0:
            return "LOW"
        elif ratio < 1.5:
            return "NORMAL"
        elif ratio < 4.0:
            return "OPTIMAL_HIGH"  # Acceptable breakout volume range (1.5-4.0)
        elif ratio < 6.0:
            return "CLIMACTIC"  # Potentially reversal-indicating volume
        else:
            return "EXTREME_CLIMACTIC"  # Very high reversal probability
    
    def _get_context_candles(self, all_candles: List[CandleDataSchema], current_index: int, count: int = 10) -> List[CandleDataSchema]:
        """Get context candles for detailed logging"""
        start_index = max(0, current_index - count)
        end_index = current_index
        return all_candles[start_index:end_index]
    
    def _create_enhanced_trade_record(self, vwap_signal: VWAPCrossoverSignal, outcome: Dict[str, Any], 
                                     candles: List[CandleDataSchema], candle_index: int, 
                                     slope_regime_signal, avg_volume_20: float, volume_ratio: float, 
                                     volume_classification: str, risk_amount: float, reward_1_1: float, 
                                     reward_1_2: float, risk_reward_1_1: float, risk_reward_1_2: float,
                                     context_candles: List[CandleDataSchema], current_candle: CandleDataSchema) -> Dict[str, Any]:
        """Create enhanced trade record with slope regime data"""
        return {
            # Basic trade information
            "symbol": vwap_signal.symbol,
            "timestamp": current_candle.timestamp.isoformat(),
            "signal_type": vwap_signal.signal_type.value,
            "trade_type": vwap_signal.trade_type.value,
            "is_bounce_signal": vwap_signal.is_bounce_signal,
            
            # Entry and exit levels
            "entry_price": vwap_signal.entry_price,
            "initial_stop_loss": vwap_signal.initial_stop_loss,
            "current_stop_loss": vwap_signal.current_stop_loss,
            "target_1_1": vwap_signal.target_1_1,
            "target_1_2": vwap_signal.target_1_2,
            
            # Technical indicators
            "vwap_value": vwap_signal.vwap_value,
            "ema5_value": vwap_signal.ema5_value,
            "atr_value": vwap_signal.atr_value,
            "atr_multiplier": 1.5,  # From strategy parameters
            
            # Chandelier Exit information
            "chandelier_active": vwap_signal.chandelier_active,
            "chandelier_atr_multiplier": vwap_signal.chandelier_atr_multiplier,
            "profit_threshold_1r": vwap_signal.profit_threshold_1r,
            "highest_high_since_entry": vwap_signal.highest_high_since_entry,
            "lowest_low_since_entry": vwap_signal.lowest_low_since_entry,
            "trailing_stop_mechanism": "Chandelier_Exit_ATR_Based",
            
            # Volume analysis
            "entry_candle_volume": current_candle.volume,
            "breakout_volume": vwap_signal.breakout_volume,
            "volume_ma20": vwap_signal.volume_ma20,
            "volume_ratio": vwap_signal.volume_ratio,
            "average_volume_20": avg_volume_20,
            "volume_classification": volume_classification,
            "volume_confirmation": vwap_signal.volume_confirmation,
            
            # Confirmation filters
            "ema_confirmation": vwap_signal.ema_confirmation,
            "momentum_confirmation": vwap_signal.momentum_confirmation,
            "pullback_confirmation": vwap_signal.pullback_confirmation,
            
            # Bounce-specific information
            "proximity_distance": vwap_signal.proximity_distance,
            "previous_candle_close": vwap_signal.previous_candle.close if vwap_signal.previous_candle else None,
            "proximity_atr_multiplier": getattr(self.vwap_strategy, 'proximity_atr_multiplier', 0.5),
            "use_dynamic_proximity": getattr(self.vwap_strategy, 'use_dynamic_proximity', True),
            "pullback_method": "dynamic_atr_proximity" if vwap_signal.is_bounce_signal else "N/A",
            
            # Risk management
            "risk_amount": risk_amount,
            "reward_1_1": reward_1_1,
            "reward_1_2": reward_1_2,
            "risk_reward_1_1": risk_reward_1_1,
            "risk_reward_1_2": risk_reward_1_2,
            "position_size_calculation": "ATR_based",
            
            # Enhanced Slope Regime Information (replaces old binary regime)
            "slope_regime": slope_regime_signal.regime.value,
            "module_activity": slope_regime_signal.module_activity.value,
            "normalized_slope": slope_regime_signal.normalized_slope,
            "slope_strength": slope_regime_signal.slope_strength,
            "ema50_value_regime": slope_regime_signal.ema50_value,
            "ema50_slope": slope_regime_signal.ema50_slope,
            "atr14_value_regime": slope_regime_signal.atr14_value,
            "slope_lookback_periods": slope_regime_signal.slope_lookback_periods,
            "strong_trend_threshold": slope_regime_signal.strong_trend_threshold,
            "range_threshold": slope_regime_signal.range_threshold,
            "regime_confidence": slope_regime_signal.confidence.value,
            "regime_filter_type": "slope_based_multi_state",
            
            # Legacy regime fields for compatibility (deprecated)
            "regime": slope_regime_signal.regime.value,  # Map slope regime to old format
            "regime_strength": slope_regime_signal.slope_strength,
            
            # Candle information
            "entry_candle": {
                "timestamp": current_candle.timestamp.isoformat(),
                "open": current_candle.open,
                "high": current_candle.high,
                "low": current_candle.low,
                "close": current_candle.close,
                "volume": current_candle.volume
            },
            "context_candles": [
                {
                    "timestamp": ctx_candle.timestamp.isoformat(),
                    "open": ctx_candle.open,
                    "high": ctx_candle.high,
                    "low": ctx_candle.low,
                    "close": ctx_candle.close,
                    "volume": ctx_candle.volume
                } for ctx_candle in context_candles
            ],
            
            # Trade outcome with Chandelier Exit details
            "outcome": outcome["outcome"],
            "hit_price": outcome["hit_price"],
            "hit_time": outcome["hit_time"].isoformat() if outcome["hit_time"] else None,
            "candles_to_result": outcome["candles_to_result"],
            "profit_level": outcome["profit_level"],
            "chandelier_moves": outcome.get("chandelier_moves", []),
            "chandelier_moves_count": len(outcome.get("chandelier_moves", [])),
            "final_stop_loss": outcome.get("final_stop_loss"),
            "chandelier_was_active": outcome.get("chandelier_active", False),
            "highest_high_achieved": outcome.get("highest_high_achieved"),
            "lowest_low_achieved": outcome.get("lowest_low_achieved")
        }
    
    def _simulate_vwap_crossover_outcome(self, signal: VWAPCrossoverSignal, 
                                       future_candles: List[CandleDataSchema]) -> Dict[str, Any]:
        """
        Simulate VWAP crossover trade outcome with detailed tracking
        
        Args:
            signal: VWAP crossover signal with position management
            future_candles: Future candles after the entry
            
        Returns:
            Dictionary with detailed outcome information
        """
        if not future_candles:
            return {
                "outcome": "ONGOING",
                "hit_price": None,
                "hit_time": None,
                "candles_to_result": None,
                "chandelier_moves": [],
                "profit_level": "ONGOING"
            }
        
        # Track Chandelier Exit movements
        chandelier_moves = []
        current_signal = signal  # Copy signal for simulation
        
        for i, candle in enumerate(future_candles[:100]):  # Check next 100 candles (8+ hours)
            # Calculate current ATR for Chandelier Exit
            if i + 1 < len(future_candles):
                # Use a sliding window to calculate ATR for each candle
                atr_window_start = max(0, i - 13)  # Need 14 candles for ATR
                atr_candles = future_candles[atr_window_start:i+1]
                if len(atr_candles) >= 14:
                    current_atr = self._calculate_current_atr(atr_candles)
                else:
                    current_atr = current_signal.atr_value  # Use initial ATR
            else:
                current_atr = current_signal.atr_value
            
            # Update Chandelier Exit based on current candle
            current_signal = self.vwap_strategy.update_chandelier_exit(
                current_signal, candle.high, candle.low, candle.close, current_atr
            )
            
            # Check exit conditions
            should_exit, exit_reason = self.vwap_strategy.check_exit_conditions(current_signal, candle.close)
            
            if should_exit:
                # Determine profit level based on exit reason
                profit_level = "LOSS"
                if exit_reason == "CHANDELIER_STOP_HIT":
                    # Calculate actual profit/loss when Chandelier exit occurs
                    if signal.trade_type == TradeType.BUY:
                        profit_loss = candle.close - signal.entry_price
                    else:  # SHORT
                        profit_loss = signal.entry_price - candle.close
                    
                    if profit_loss > 0:
                        profit_level = "CHANDELIER_EXIT_PROFIT"
                    else:
                        profit_level = "CHANDELIER_EXIT_LOSS"
                elif exit_reason == "INITIAL_STOP_LOSS_HIT":
                    profit_level = "INITIAL_STOP_LOSS"
                
                return {
                    "outcome": exit_reason,
                    "hit_price": candle.close,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "chandelier_moves": chandelier_moves,
                    "profit_level": profit_level,
                    "final_stop_loss": current_signal.current_stop_loss,
                    "chandelier_active": current_signal.chandelier_active,
                    "highest_high_achieved": current_signal.highest_high_since_entry,
                    "lowest_low_achieved": current_signal.lowest_low_since_entry
                }
            
            # Track Chandelier Exit movements
            if current_signal.current_stop_loss != signal.current_stop_loss or current_signal.chandelier_active != signal.chandelier_active:
                chandelier_moves.append({
                    "candle_index": i,
                    "timestamp": candle.timestamp.isoformat(),
                    "candle_high": candle.high,
                    "candle_low": candle.low,
                    "candle_close": candle.close,
                    "current_atr": current_atr,
                    "new_stop_loss": current_signal.current_stop_loss,
                    "chandelier_active": current_signal.chandelier_active,
                    "highest_high": current_signal.highest_high_since_entry,
                    "lowest_low": current_signal.lowest_low_since_entry
                })
        
        # If neither target nor stop loss is hit within 100 candles
        last_candle = future_candles[99] if len(future_candles) > 99 else future_candles[-1]
        return {
            "outcome": "TIME_EXPIRED",
            "hit_price": last_candle.close,
            "hit_time": last_candle.timestamp,
            "candles_to_result": min(100, len(future_candles)),
            "chandelier_moves": chandelier_moves,
            "profit_level": "EXPIRED",
            "final_stop_loss": current_signal.current_stop_loss,
            "chandelier_active": current_signal.chandelier_active,
            "highest_high_achieved": current_signal.highest_high_since_entry,
            "lowest_low_achieved": current_signal.lowest_low_since_entry
        }
    
    def _calculate_current_atr(self, candles: List[CandleDataSchema], period: int = 14) -> float:
        """Calculate ATR for current candles window"""
        try:
            if len(candles) < period:
                return 0.0
            
            import talib
            import numpy as np
            
            # Extract OHLC data
            high_prices = np.array([candle.high for candle in candles], dtype=np.float64)
            low_prices = np.array([candle.low for candle in candles], dtype=np.float64)
            close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
            
            # Calculate ATR using TA-Lib
            atr_values = talib.ATR(high_prices, low_prices, close_prices, timeperiod=period)
            
            # Get the latest ATR value
            latest_atr = atr_values[-1]
            if np.isnan(latest_atr):
                return 0.0
            
            return float(latest_atr)
            
        except Exception as e:
            self.logger.error("Error calculating current ATR", error=str(e))
            return 0.0
    
    async def analyze_three_month_performance(self, start_date: str, end_date: str):
        """Analyze VWAP Crossover strategy performance over 3 months"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Process each stock
            for symbol in self.nifty50_stocks:
                self.logger.info(f"=== ANALYZING VWAP CROSSOVER STRATEGY FOR {symbol} (3 MONTHS) ===")
                
                # Fetch 3-month data for this stock
                candles = await self.fetch_three_month_data(symbol, start_dt, end_dt)
                
                if not candles:
                    self.logger.warning(f"No data fetched for {symbol}")
                    continue
                
                # Validate candle data
                candles = self._validate_candle_data(candles)
                
                if len(candles) < 50:
                    self.logger.warning(f"Insufficient valid candles for {symbol}: {len(candles)}")
                    continue
                
                self.logger.info(f"Analyzing data from {candles[0].timestamp} to {candles[-1].timestamp}")
                self.logger.info(f"Total valid candles: {len(candles)}")
                
                # Process each candle with sufficient history
                processed_candles = 0
                signals_generated = 0
                regime_crossover_active = 0
                regime_mean_reversion_active = 0
                
                self.logger.info("Processing candles for VWAP crossover analysis (3-month period)...")
                
                for i in range(64, len(candles)):  # Need at least 64 candles for slope regime detection
                    current_candle = candles[i]
                    current_time = current_candle.timestamp.time()
                    
                    # Market hours check (9:15 AM to 3:30 PM)
                    if current_time < time(9, 15) or current_time > time(15, 30):
                        continue
                    
                    processed_candles += 1
                    
                    # Get analysis candles (last 64 candles for slope regime + current)
                    analysis_candles = candles[i-63:i+1]
                    
                    # Get context candles for detailed logging
                    context_candles = self._get_context_candles(candles, i, 10)
                    
                    # STEP 1: Slope-Based Regime Detection (replaces binary regime detection)
                    slope_regime_signal = await self.slope_regime_filter.analyze_symbol(symbol, analysis_candles)
                    
                    if not slope_regime_signal:
                        self.logger.debug(f"No slope regime signal for {symbol} at {current_candle.timestamp}")
                        continue
                    
                    # Check module activity based on slope regime
                    module_activity = slope_regime_signal.module_activity
                    
                    if module_activity in [ModuleActivity.FULL_ACTIVE, ModuleActivity.BOUNCE_ONLY]:
                        if module_activity == ModuleActivity.FULL_ACTIVE:
                            regime_crossover_active += 1
                        else:  # BOUNCE_ONLY
                            regime_crossover_active += 1  # Count bounce-only as crossover active
                        
                        # STEP 2: VWAP Analysis (both crossover and bounce signals)
                        # Determine trending direction from slope regime
                        regime_trending_up = slope_regime_signal.regime in [SlopeRegime.STRONG_TREND_UP, SlopeRegime.WEAK_TREND_UP]
                        regime_trending_down = slope_regime_signal.regime in [SlopeRegime.STRONG_TREND_DOWN, SlopeRegime.WEAK_TREND_DOWN]
                        
                        vwap_signal = await self.vwap_strategy.analyze_symbol(
                            symbol, analysis_candles, regime_trending_up, regime_trending_down
                        )
                        
                        if vwap_signal:
                            signals_generated += 1
                            self.logger.info(f"VWAP Crossover Signal #{signals_generated} for {symbol} at {current_candle.timestamp}")
                            
                            # Calculate additional technical indicators for logging
                            avg_volume_20 = 0.0
                            volume_ratio = 0.0
                            volume_classification = "UNKNOWN"
                            
                            if len(analysis_candles) >= 20:
                                volumes = [c.volume for c in analysis_candles[-20:]]
                                avg_volume_20 = sum(volumes) / len(volumes)
                                volume_ratio = current_candle.volume / avg_volume_20 if avg_volume_20 > 0 else 0
                                volume_classification = self._classify_volume(current_candle.volume, avg_volume_20)
                            
                            # Calculate additional metrics
                            risk_amount = abs(vwap_signal.entry_price - vwap_signal.initial_stop_loss)
                            reward_1_1 = abs(vwap_signal.target_1_1 - vwap_signal.entry_price)
                            reward_1_2 = abs(vwap_signal.target_1_2 - vwap_signal.entry_price)
                            risk_reward_1_1 = reward_1_1 / risk_amount if risk_amount > 0 else 0
                            risk_reward_1_2 = reward_1_2 / risk_amount if risk_amount > 0 else 0
                            
                            # Simulate trade outcome
                            future_candles = candles[i+1:i+101]  # Next 100 candles
                            outcome = self._simulate_vwap_crossover_outcome(vwap_signal, future_candles)
                            
                            # Create comprehensive trade record with slope regime data
                            trade_record = self._create_enhanced_trade_record(
                                vwap_signal, outcome, candles, i, slope_regime_signal, 
                                avg_volume_20, volume_ratio, volume_classification, 
                                risk_amount, reward_1_1, reward_1_2, risk_reward_1_1, risk_reward_1_2,
                                context_candles, current_candle
                            )
                            
                            # Categorize trade based on outcome
                            if outcome["profit_level"] in ["CHANDELIER_EXIT_PROFIT"]:
                                self.successful_trades.append(trade_record)
                            else:
                                self.failed_trades.append(trade_record)
                        
                        else:
                            # No VWAP signal generated during active module
                            no_signal_record = {
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
                                "slope_regime": slope_regime_signal.regime.value,
                                "module_activity": slope_regime_signal.module_activity.value,
                                "normalized_slope": slope_regime_signal.normalized_slope,
                                "slope_strength": slope_regime_signal.slope_strength,
                                "ema50_value": slope_regime_signal.ema50_value,
                                "ema50_slope": slope_regime_signal.ema50_slope,
                                "atr14_value": slope_regime_signal.atr14_value,
                                "vwap_value": self.vwap_strategy._calculate_vwap(symbol, analysis_candles),
                                "entry_candle_volume": current_candle.volume,
                                "average_volume_20": avg_volume_20 if 'avg_volume_20' in locals() else None,
                                "volume_ratio": volume_ratio if 'volume_ratio' in locals() else None,
                                "volume_classification": volume_classification if 'volume_classification' in locals() else "UNKNOWN",
                                "reason": f"No VWAP signal in {module_activity.value} regime",
                                "entry_candle": {
                                    "timestamp": current_candle.timestamp.isoformat(),
                                    "open": current_candle.open,
                                    "high": current_candle.high,
                                    "low": current_candle.low,
                                    "close": current_candle.close,
                                    "volume": current_candle.volume
                                }
                            }
                            self.no_signals.append(no_signal_record)
                    
                    elif module_activity == ModuleActivity.MEAN_REVERSION:
                        regime_mean_reversion_active += 1
                        
                        # VWAP crossover strategy is not active during mean reversion regime
                        regime_filtered_record = {
                            "symbol": symbol,
                            "timestamp": current_candle.timestamp.isoformat(),
                            "slope_regime": slope_regime_signal.regime.value,
                            "module_activity": slope_regime_signal.module_activity.value,
                            "normalized_slope": slope_regime_signal.normalized_slope,
                            "slope_strength": slope_regime_signal.slope_strength,
                            "ema50_value": slope_regime_signal.ema50_value,
                            "ema50_slope": slope_regime_signal.ema50_slope,
                            "atr14_value": slope_regime_signal.atr14_value,
                            "vwap_value": self.vwap_strategy._calculate_vwap(symbol, analysis_candles),
                            "filter_reason": "CROSSOVER module not active - MEAN_REVERSION regime detected",
                            "entry_candle": {
                                "timestamp": current_candle.timestamp.isoformat(),
                                "open": current_candle.open,
                                "high": current_candle.high,
                                "low": current_candle.low,
                                "close": current_candle.close,
                                "volume": current_candle.volume
                            }
                        }
                        self.regime_filtered.append(regime_filtered_record)
                    
                    else:
                        # Module is NONE - no active modules
                        regime_filtered_record = {
                            "symbol": symbol,
                            "timestamp": current_candle.timestamp.isoformat(),
                            "slope_regime": slope_regime_signal.regime.value,
                            "module_activity": slope_regime_signal.module_activity.value,
                            "normalized_slope": slope_regime_signal.normalized_slope,
                            "slope_strength": slope_regime_signal.slope_strength,
                            "filter_reason": "No modules active - UNKNOWN regime",
                            "entry_candle": {
                                "timestamp": current_candle.timestamp.isoformat(),
                                "open": current_candle.open,
                                "high": current_candle.high,
                                "low": current_candle.low,
                                "close": current_candle.close,
                                "volume": current_candle.volume
                            }
                        }
                        self.regime_filtered.append(regime_filtered_record)
                
                self.logger.info(f"Results for {symbol}:")
                self.logger.info(f"  Total candles processed: {processed_candles}")
                self.logger.info(f"  Crossover regime active: {regime_crossover_active}")
                self.logger.info(f"  Mean reversion regime active: {regime_mean_reversion_active}")
                self.logger.info(f"  VWAP crossover signals generated: {signals_generated}")
            
            # Generate comprehensive summary
            self._generate_comprehensive_summary()
            
        except Exception as e:
            self.logger.error("Error in yearly VWAP crossover analysis", error=str(e))
            import traceback
            self.logger.error("Traceback", traceback=traceback.format_exc())
    
    def _generate_comprehensive_summary(self):
        """Generate comprehensive analysis summary"""
        try:
            total_signals = len(self.successful_trades) + len(self.failed_trades)
            success_rate = (len(self.successful_trades) / total_signals * 100) if total_signals > 0 else 0
            
            self.logger.info("=== COMPREHENSIVE VWAP CROSSOVER STRATEGY ANALYSIS RESULTS (3 MONTHS - RELIANCE) ===")
            self.logger.info(f"Total VWAP crossover signals: {total_signals}")
            self.logger.info(f"Successful trades: {len(self.successful_trades)}")
            self.logger.info(f"Failed trades: {len(self.failed_trades)}")
            self.logger.info(f"Success rate: {success_rate:.2f}%")
            self.logger.info(f"No signals (trending regime): {len(self.no_signals)}")
            self.logger.info(f"Regime filtered (mean reversion): {len(self.regime_filtered)}")
            self.logger.info("")
            self.logger.info("=== CHANDELIER EXIT BEHAVIOR: INFINITE TRAILING ===\n")
            self.logger.info("Exit Strategy: Trailing stop-loss only (no fixed profit targets)")
            self.logger.info("Chandelier activates at 1R profit and trails indefinitely")
            self.logger.info("Only exit condition: Trailing stop-loss hit")
            self.logger.info("")
            # Calculate profit level distribution
            if self.successful_trades:
                profit_levels = {}
                for trade in self.successful_trades:
                    level = trade["profit_level"]
                    profit_levels[level] = profit_levels.get(level, 0) + 1
                
                self.logger.info("Successful trade distribution:")
                for level, count in profit_levels.items():
                    percentage = (count / len(self.successful_trades)) * 100
                    self.logger.info(f"  {level}: {count} ({percentage:.1f}%)")
            
            # Calculate loss distribution
            if self.failed_trades:
                loss_levels = {}
                for trade in self.failed_trades:
                    level = trade["profit_level"]
                    loss_levels[level] = loss_levels.get(level, 0) + 1
                
                self.logger.info("Failed trade distribution:")
                for level, count in loss_levels.items():
                    percentage = (count / len(self.failed_trades)) * 100
                    self.logger.info(f"  {level}: {count} ({percentage:.1f}%)")
            
            # Save detailed results
            self._save_comprehensive_results()
            
        except Exception as e:
            self.logger.error("Error generating comprehensive summary", error=str(e))
    
    def _save_comprehensive_results(self):
        """Save comprehensive results to CSV and JSON files"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Save successful trades
            if self.successful_trades:
                successful_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_type": trade["signal_type"],
                        "trade_type": trade["trade_type"],
                        "is_bounce_signal": trade.get("is_bounce_signal", False),
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "target_1_1": trade["target_1_1"],
                        "target_1_2": trade["target_1_2"],
                        "vwap_value": trade["vwap_value"],
                        "ema5_value": trade["ema5_value"],
                        "atr_value": trade["atr_value"],
                        "chandelier_active": trade.get("chandelier_active", False),
                        "chandelier_atr_multiplier": trade.get("chandelier_atr_multiplier", 2.5),
                        "profit_threshold_1r": trade.get("profit_threshold_1r"),
                        "highest_high_since_entry": trade.get("highest_high_since_entry"),
                        "lowest_low_since_entry": trade.get("lowest_low_since_entry"),
                        "trailing_stop_mechanism": trade.get("trailing_stop_mechanism", "Chandelier_Exit"),
                        "volume_ratio": trade["volume_ratio"],
                        "volume_classification": trade["volume_classification"],
                        "volume_confirmation": trade["volume_confirmation"],
                        "volume_ratio_valid": 1.5 <= trade["volume_ratio"] < 4.0,
                        "ema_confirmation": trade["ema_confirmation"],
                        "momentum_confirmation": trade.get("momentum_confirmation", False),
                        "pullback_confirmation": trade.get("pullback_confirmation", False),
                        "proximity_distance": trade.get("proximity_distance", 0.0),
                        "proximity_atr_multiplier": trade.get("proximity_atr_multiplier", 0.5),
                        "use_dynamic_proximity": trade.get("use_dynamic_proximity", True),
                        "pullback_method": trade.get("pullback_method", "N/A"),
                        "risk_amount": trade["risk_amount"],
                        "risk_reward_1_2": trade["risk_reward_1_2"],
                        # Enhanced slope regime fields
                        "slope_regime": trade.get("slope_regime", trade["regime"]),
                        "module_activity": trade.get("module_activity", "UNKNOWN"),
                        "normalized_slope": trade.get("normalized_slope", 0.0),
                        "slope_strength": trade.get("slope_strength", 0.0),
                        "ema50_slope": trade.get("ema50_slope", 0.0),
                        "atr14_value_regime": trade.get("atr14_value_regime", 0.0),
                        "regime_filter_type": trade.get("regime_filter_type", "slope_based_multi_state"),
                        # Legacy fields for compatibility
                        "regime": trade["regime"],
                        "regime_strength": trade["regime_strength"],
                        "outcome": trade["outcome"],
                        "profit_level": trade["profit_level"],
                        "candles_to_result": trade["candles_to_result"],
                        "chandelier_moves_count": trade.get("chandelier_moves_count", 0),
                        "final_stop_loss": trade.get("final_stop_loss"),
                        "chandelier_was_active": trade.get("chandelier_was_active", False),
                        "highest_high_achieved": trade.get("highest_high_achieved"),
                        "lowest_low_achieved": trade.get("lowest_low_achieved")
                    }
                    for trade in self.successful_trades
                ])
                successful_df.to_csv(f"vwap_crossover_successful_trades_{timestamp}.csv", index=False)
                self.logger.info(f"Saved {len(self.successful_trades)} successful trades to vwap_crossover_successful_trades_{timestamp}.csv")
            
            # Save failed trades
            if self.failed_trades:
                failed_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_type": trade["signal_type"],
                        "trade_type": trade["trade_type"],
                        "is_bounce_signal": trade.get("is_bounce_signal", False),
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "target_1_1": trade["target_1_1"],
                        "target_1_2": trade["target_1_2"],
                        "vwap_value": trade["vwap_value"],
                        "ema5_value": trade["ema5_value"],
                        "atr_value": trade["atr_value"],
                        "chandelier_active": trade.get("chandelier_active", False),
                        "chandelier_atr_multiplier": trade.get("chandelier_atr_multiplier", 2.5),
                        "profit_threshold_1r": trade.get("profit_threshold_1r"),
                        "highest_high_since_entry": trade.get("highest_high_since_entry"),
                        "lowest_low_since_entry": trade.get("lowest_low_since_entry"),
                        "trailing_stop_mechanism": trade.get("trailing_stop_mechanism", "Chandelier_Exit"),
                        "volume_ratio": trade["volume_ratio"],
                        "volume_classification": trade["volume_classification"],
                        "volume_confirmation": trade["volume_confirmation"],
                        "volume_ratio_valid": 1.5 <= trade["volume_ratio"] < 4.0,
                        "ema_confirmation": trade["ema_confirmation"],
                        "momentum_confirmation": trade.get("momentum_confirmation", False),
                        "pullback_confirmation": trade.get("pullback_confirmation", False),
                        "proximity_distance": trade.get("proximity_distance", 0.0),
                        "proximity_atr_multiplier": trade.get("proximity_atr_multiplier", 0.5),
                        "use_dynamic_proximity": trade.get("use_dynamic_proximity", True),
                        "pullback_method": trade.get("pullback_method", "N/A"),
                        "risk_amount": trade["risk_amount"],
                        "risk_reward_1_2": trade["risk_reward_1_2"],
                        # Enhanced slope regime fields
                        "slope_regime": trade.get("slope_regime", trade["regime"]),
                        "module_activity": trade.get("module_activity", "UNKNOWN"),
                        "normalized_slope": trade.get("normalized_slope", 0.0),
                        "slope_strength": trade.get("slope_strength", 0.0),
                        "ema50_slope": trade.get("ema50_slope", 0.0),
                        "atr14_value_regime": trade.get("atr14_value_regime", 0.0),
                        "regime_filter_type": trade.get("regime_filter_type", "slope_based_multi_state"),
                        # Legacy fields for compatibility
                        "regime": trade["regime"],
                        "regime_strength": trade["regime_strength"],
                        "outcome": trade["outcome"],
                        "profit_level": trade["profit_level"],
                        "candles_to_result": trade["candles_to_result"],
                        "chandelier_moves_count": trade.get("chandelier_moves_count", 0),
                        "final_stop_loss": trade.get("final_stop_loss"),
                        "chandelier_was_active": trade.get("chandelier_was_active", False),
                        "highest_high_achieved": trade.get("highest_high_achieved"),
                        "lowest_low_achieved": trade.get("lowest_low_achieved")
                    }
                    for trade in self.failed_trades
                ])
                failed_df.to_csv(f"vwap_crossover_failed_trades_{timestamp}.csv", index=False)
                self.logger.info(f"Saved {len(self.failed_trades)} failed trades to vwap_crossover_failed_trades_{timestamp}.csv")
            
            # Save no signals data with slope regime information
            if self.no_signals:
                no_signals_df = pd.DataFrame([
                    {
                        "symbol": record["symbol"],
                        "timestamp": record["timestamp"],
                        # Updated slope regime fields
                        "slope_regime": record.get("slope_regime", record.get("regime", "UNKNOWN")),
                        "module_activity": record.get("module_activity", "UNKNOWN"),
                        "normalized_slope": record.get("normalized_slope", 0.0),
                        "slope_strength": record.get("slope_strength", 0.0),
                        "ema50_slope": record.get("ema50_slope", 0.0),
                        "atr14_value": record.get("atr14_value", 0.0),
                        "vwap_value": record.get("vwap_value", 0.0),
                        "ema50_value": record.get("ema50_value", 0.0),
                        "volume_ratio": record.get("volume_ratio"),
                        "volume_classification": record.get("volume_classification", "UNKNOWN"),
                        "reason": record["reason"],
                        # Legacy fields for compatibility
                        "regime": record.get("slope_regime", record.get("regime", "UNKNOWN")),
                        "regime_strength": record.get("slope_strength", 0.0)
                    }
                    for record in self.no_signals
                ])
                no_signals_df.to_csv(f"vwap_crossover_no_signals_{timestamp}.csv", index=False)
                self.logger.info(f"Saved {len(self.no_signals)} no-signal instances to vwap_crossover_no_signals_{timestamp}.csv")
            
            # Save regime filtered data with enhanced slope regime information
            if self.regime_filtered:
                regime_filtered_df = pd.DataFrame([
                    {
                        "symbol": record["symbol"],
                        "timestamp": record["timestamp"],
                        # Updated slope regime fields
                        "slope_regime": record.get("slope_regime", record.get("regime", "UNKNOWN")),
                        "module_activity": record.get("module_activity", record.get("active_module", "UNKNOWN")),
                        "normalized_slope": record.get("normalized_slope", 0.0),
                        "slope_strength": record.get("slope_strength", 0.0),
                        "ema50_slope": record.get("ema50_slope", 0.0),
                        "atr14_value": record.get("atr14_value", 0.0),
                        "vwap_value": record.get("vwap_value", 0.0),
                        "ema50_value": record.get("ema50_value", 0.0),
                        "filter_reason": record.get("filter_reason", record.get("reason", "Unknown")),
                        # Legacy fields for compatibility
                        "regime": record.get("slope_regime", record.get("regime", "UNKNOWN")),
                        "active_module": record.get("module_activity", record.get("active_module", "UNKNOWN")),
                        "regime_strength": record.get("slope_strength", 0.0)
                    }
                    for record in self.regime_filtered
                ])
                regime_filtered_df.to_csv(f"vwap_crossover_regime_filtered_{timestamp}.csv", index=False)
                self.logger.info(f"Saved {len(self.regime_filtered)} regime-filtered instances to vwap_crossover_regime_filtered_{timestamp}.csv")
            
            # Save summary CSV file
            summary_data = {
                "strategy": "VWAP Crossover Strategy",
                "analysis_date": datetime.now().isoformat(),
                "symbol": "RELIANCE",
                "period": "3_months",
                "total_signals": len(self.successful_trades) + len(self.failed_trades),
                "successful_trades": len(self.successful_trades),
                "failed_trades": len(self.failed_trades),
                "success_rate_percent": (len(self.successful_trades) / (len(self.successful_trades) + len(self.failed_trades)) * 100) if (len(self.successful_trades) + len(self.failed_trades)) > 0 else 0,
                "no_signals_count": len(self.no_signals),
                "regime_filtered_count": len(self.regime_filtered)
            }
            
            summary_df = pd.DataFrame([summary_data])
            summary_df.to_csv(f"vwap_crossover_analysis_summary_{timestamp}.csv", index=False)
            self.logger.info(f"Saved analysis summary to vwap_crossover_analysis_summary_{timestamp}.csv")
            
        except Exception as e:
            self.logger.error("Error saving comprehensive results", error=str(e))

async def initialize_zerodha():
    """Initialize Zerodha integration for analysis"""
    logger.info("Initializing Zerodha integration...")
    
    # Check if Zerodha is enabled and credentials are configured
    if not settings.ZERODHA_ENABLED:
        logger.error("Zerodha is not enabled in settings")
        return False
    
    if not settings.zerodha_credentials_configured:
        logger.error("Zerodha credentials are not properly configured")
        return False
    
    # Initialize Zerodha integration
    success = await zerodha_integration.initialize()
    
    if success:
        logger.info("Zerodha integration initialized successfully")
        status = await zerodha_integration.get_integration_status()
        logger.info("Zerodha integration status", 
                   user_id=settings.ZERODHA_USER_ID,
                   paper_trading=settings.ZERODHA_PAPER_TRADING)
    else:
        logger.error("Failed to initialize Zerodha integration")
        return False
    
    return True

async def run_vwap_crossover_analysis(start_date: str, end_date: str):
    """Run comprehensive VWAP crossover analysis for 3 months"""
    try:
        # Create analyzer
        analyzer = VWAPCrossoverPerformanceAnalyzer()
        
        # Run 3-month analysis
        logger.info("Running comprehensive VWAP crossover strategy analysis for 3 months...")
        await analyzer.analyze_three_month_performance(start_date, end_date)
        
        return True
            
    except Exception as e:
        logger.error("Error running VWAP crossover analysis", error=str(e))
        return False

async def main():
    parser = argparse.ArgumentParser(description="VWAP Crossover Strategy Analysis - RELIANCE 3 Months")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    logger.info("Starting comprehensive VWAP crossover strategy analysis for RELIANCE (3 months)")
    logger.info("Date range", start_date=args.start_date, end_date=args.end_date)
    
    # Initialize Zerodha integration
    zerodha_initialized = await initialize_zerodha()
    if not zerodha_initialized:
        logger.error("Zerodha integration is required for this analysis")
        return
    
    # Run VWAP crossover analysis
    success = await run_vwap_crossover_analysis(args.start_date, args.end_date)
    
    if not success:
        sys.exit(1)
    
    logger.info("Analysis completed successfully")

if __name__ == "__main__":
    asyncio.run(main())
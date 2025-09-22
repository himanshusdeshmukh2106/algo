#!/usr/bin/env python3
"""
Comprehensive VWAP Mean Reversion Strategy Test Script
Provides extremely detailed analysis and logging for the VWAP Mean Reversion Strategy

This script performs exhaustive testing of the VWAP Mean Reversion Strategy with:
- Detailed signal analysis and logging
- Comprehensive metrics tracking
- Trade simulation with multiple profit levels
- Volume analysis and context evaluation
- Risk management validation
- Performance statistics across different market conditions
- CSV output files for all data analysis
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd
import json
import numpy as np
from dataclasses import asdict

# Add the app directory to the path
sys.path.append('.')

# Import logging from app core
from app.core.logging import setup_logging, get_logger
setup_logging(log_level="DEBUG")  # Set to DEBUG to see all log messages

from app.strategies.vwap_mean_reversion_strategy import (
    VWAPMeanReversionStrategy, 
    VWAPMeanReversionSignal,
    VWAPMeanReversionSignalType,
    MeanReversionCondition,
    VWAPBandMetrics
)
from app.strategies.regime_detection_strategy import (
    RegimeDetectionStrategy,
    MarketRegime,
    ActiveModule
)
from app.models.schemas import CandleDataSchema, TradeType
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class VWAPMeanReversionAnalyzer:
    """Comprehensive analyzer for VWAP Mean Reversion strategy performance"""
    
    def __init__(self, atr_multiplier: float = 2.5, stop_loss_atr_multiplier: float = 3.0):
        self.strategy = VWAPMeanReversionStrategy(
            atr_multiplier=atr_multiplier,
            stop_loss_atr_multiplier=stop_loss_atr_multiplier
        )
        self.regime_strategy = RegimeDetectionStrategy()
        self.successful_trades = []
        self.failed_trades = []
        self.no_signals = []
        self.detailed_metrics = []
        self.regime_filtered_out = []  # Track signals filtered out by regime
        
        # Test symbols - focusing on RELIANCE only for detailed analysis
        self.test_symbols = ["RELIANCE"]
        self.logger = get_logger(__name__)
        
        # Performance tracking
        self.total_signals = 0
        self.total_candles_processed = 0
        self.vwap_calculations = 0
        self.band_calculations = 0
        self.signal_validations = 0
        
        # Market condition tracking
        self.oversold_conditions = 0
        self.overbought_conditions = 0
        self.neutral_conditions = 0
        self.at_mean_conditions = 0
        
        # Regime detection tracking
        self.regime_checks = 0
        self.mean_reversion_active_periods = 0
        self.crossover_active_periods = 0
        self.regime_filtered_signals = 0
        
        # Risk management tracking
        self.dynamic_stop_losses = 0
        self.risk_calculations = 0
        
        logger.info("Initialized VWAP Mean Reversion Analyzer - RELIANCE Focus with Regime Detection", 
                   atr_multiplier=atr_multiplier,
                   stop_loss_atr_multiplier=stop_loss_atr_multiplier,
                   test_symbols=self.test_symbols,
                   focus="Single stock detailed analysis",
                   regime_integration="ENABLED - Only trades when MEAN_REVERSION module is active")
    
    async def fetch_chunk_data(self, symbol: str, start_date: datetime, end_date: datetime, interval: str = "5minute") -> List[CandleDataSchema]:
        """Fetch historical data chunk from Zerodha with detailed logging"""
        try:
            # Ensure Zerodha is initialized
            if not zerodha_integration.initialized:
                self.logger.info("Initializing Zerodha integration for data fetch...")
                success = await zerodha_integration.initialize()
                if not success:
                    self.logger.error("Failed to initialize Zerodha integration")
                    return []
            
            # Fetch historical data
            self.logger.info(f"Fetching {interval} data for {symbol}",
                           start_date=start_date.strftime("%Y-%m-%d"),
                           end_date=end_date.strftime("%Y-%m-%d"),
                           days_requested=(end_date - start_date).days)
            
            candles = await zerodha_integration.client.get_historical_data(
                symbol, start_date, end_date, interval
            )
            
            # Convert to CandleDataSchema format with validation
            candle_data = []
            invalid_candles = 0
            
            for candle in candles:
                try:
                    # Validate candle data
                    if (candle["high"] >= candle["low"] and 
                        candle["high"] >= candle["open"] and 
                        candle["high"] >= candle["close"] and
                        candle["low"] <= candle["open"] and 
                        candle["low"] <= candle["close"] and
                        candle["volume"] >= 0):
                        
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
                    else:
                        invalid_candles += 1
                        self.logger.debug(f"Invalid candle data for {symbol}",
                                        timestamp=candle["timestamp"],
                                        ohlc=[candle["open"], candle["high"], candle["low"], candle["close"]],
                                        volume=candle["volume"])
                        
                except Exception as e:
                    invalid_candles += 1
                    self.logger.debug(f"Error processing candle for {symbol}", error=str(e))
            
            self.logger.info(f"Data fetch completed for {symbol}",
                           valid_candles=len(candle_data),
                           invalid_candles=invalid_candles,
                           success_rate=f"{(len(candle_data)/(len(candle_data)+invalid_candles))*100:.1f}%" if (len(candle_data)+invalid_candles) > 0 else "0%")
            
            return candle_data
            
        except Exception as e:
            self.logger.error(f"Error fetching historical data for {symbol}", error=str(e))
            return []
    
    async def fetch_test_data(self, symbol: str, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """Fetch test data in chunks with comprehensive logging"""
        try:
            all_candles = []
            current_start = start_date
            chunk_count = 0
            
            while current_start < end_date:
                chunk_count += 1
                # Calculate end date for this chunk (max 100 days)
                current_end = min(current_start + timedelta(days=100), end_date)
                
                self.logger.info(f"Fetching chunk {chunk_count} for {symbol}",
                               chunk_start=current_start.strftime("%Y-%m-%d"),
                               chunk_end=current_end.strftime("%Y-%m-%d"),
                               chunk_days=(current_end - current_start).days)
                
                # Fetch this chunk
                chunk_candles = await self.fetch_chunk_data(symbol, current_start, current_end)
                all_candles.extend(chunk_candles)
                
                self.logger.info(f"Chunk {chunk_count} completed for {symbol}",
                               chunk_candles=len(chunk_candles),
                               total_candles=len(all_candles))
                
                # Move to next chunk
                current_start = current_end + timedelta(days=1)
            
            # Remove duplicates and sort by timestamp
            unique_candles = {}
            duplicate_count = 0
            
            for candle in all_candles:
                if candle.timestamp in unique_candles:
                    duplicate_count += 1
                else:
                    unique_candles[candle.timestamp] = candle
            
            sorted_candles = sorted(unique_candles.values(), key=lambda x: x.timestamp)
            
            self.logger.info(f"Data consolidation completed for {symbol}",
                           total_fetched=len(all_candles),
                           duplicates_removed=duplicate_count,
                           final_unique_candles=len(sorted_candles),
                           date_range=f"{sorted_candles[0].timestamp.strftime('%Y-%m-%d')} to {sorted_candles[-1].timestamp.strftime('%Y-%m-%d')}" if sorted_candles else "No data")
            
            return sorted_candles
            
        except Exception as e:
            self.logger.error(f"Error fetching test data for {symbol}", error=str(e))
            return []
    
    def _calculate_detailed_vwap_metrics(self, candles: List[CandleDataSchema], current_index: int) -> Dict[str, Any]:
        """Calculate detailed VWAP metrics for comprehensive analysis"""
        try:
            if current_index < 0 or current_index >= len(candles):
                return {}
            
            current_candle = candles[current_index]
            
            # Get today's candles for VWAP calculation
            today_candles = [c for c in candles[:current_index+1] 
                           if c.timestamp.date() == current_candle.timestamp.date()]
            
            if not today_candles:
                return {}
            
            # Calculate VWAP components
            cumulative_pv = 0.0
            cumulative_volume = 0.0
            typical_prices = []
            volumes = []
            
            for candle in today_candles:
                typical_price = (candle.high + candle.low + candle.close) / 3
                pv = typical_price * candle.volume
                
                cumulative_pv += pv
                cumulative_volume += candle.volume
                typical_prices.append(typical_price)
                volumes.append(candle.volume)
            
            vwap = cumulative_pv / cumulative_volume if cumulative_volume > 0 else 0.0
            
            # Calculate VWAP deviation metrics
            price_deviations = [abs(tp - vwap) for tp in typical_prices]
            avg_deviation = sum(price_deviations) / len(price_deviations) if price_deviations else 0.0
            max_deviation = max(price_deviations) if price_deviations else 0.0
            
            # Calculate volume-weighted standard deviation
            if len(typical_prices) > 1 and cumulative_volume > 0:
                weighted_variance = sum(
                    volumes[i] * (typical_prices[i] - vwap) ** 2 
                    for i in range(len(typical_prices))
                ) / cumulative_volume
                vwap_std = weighted_variance ** 0.5
            else:
                vwap_std = 0.0
            
            # Current price position relative to VWAP
            current_price = current_candle.close
            price_distance_from_vwap = current_price - vwap
            price_distance_percent = (price_distance_from_vwap / vwap * 100) if vwap > 0 else 0.0
            
            return {
                "vwap_value": vwap,
                "cumulative_pv": cumulative_pv,
                "cumulative_volume": cumulative_volume,
                "candles_in_session": len(today_candles),
                "current_price": current_price,
                "price_distance_from_vwap": price_distance_from_vwap,
                "price_distance_percent": price_distance_percent,
                "average_deviation": avg_deviation,
                "max_deviation": max_deviation,
                "vwap_std": vwap_std,
                "volume_weighted": True,
                "session_start": today_candles[0].timestamp.isoformat(),
                "session_current": current_candle.timestamp.isoformat()
            }
            
        except Exception as e:
            self.logger.error("Error calculating detailed VWAP metrics", error=str(e))
            return {}
    
    def _calculate_detailed_atr_metrics(self, candles: List[CandleDataSchema], current_index: int, period: int = 14) -> Dict[str, Any]:
        """Calculate detailed ATR metrics for comprehensive analysis"""
        try:
            if current_index < period or current_index >= len(candles):
                return {}
            
            # Get candles for ATR calculation
            atr_candles = candles[current_index-period+1:current_index+1]
            
            if len(atr_candles) < period:
                return {}
            
            # Calculate True Range for each candle
            true_ranges = []
            high_low_ranges = []
            high_close_ranges = []
            low_close_ranges = []
            
            for i in range(1, len(atr_candles)):
                current = atr_candles[i]
                previous = atr_candles[i-1]
                
                high_low = current.high - current.low
                high_close = abs(current.high - previous.close)
                low_close = abs(current.low - previous.close)
                
                true_range = max(high_low, high_close, low_close)
                
                true_ranges.append(true_range)
                high_low_ranges.append(high_low)
                high_close_ranges.append(high_close)
                low_close_ranges.append(low_close)
            
            # Calculate ATR (Simple Moving Average of True Range)
            atr_value = sum(true_ranges) / len(true_ranges) if true_ranges else 0.0
            
            # Calculate additional ATR metrics
            current_true_range = true_ranges[-1] if true_ranges else 0.0
            min_true_range = min(true_ranges) if true_ranges else 0.0
            max_true_range = max(true_ranges) if true_ranges else 0.0
            
            # ATR as percentage of current price
            current_price = atr_candles[-1].close
            atr_percent = (atr_value / current_price * 100) if current_price > 0 else 0.0
            
            # Volatility classification
            if atr_percent < 1.0:
                volatility_class = "LOW"
            elif atr_percent < 2.5:
                volatility_class = "MEDIUM"
            elif atr_percent < 4.0:
                volatility_class = "HIGH"
            else:
                volatility_class = "EXTREME"
            
            return {
                "atr_value": atr_value,
                "atr_period": period,
                "current_true_range": current_true_range,
                "min_true_range": min_true_range,
                "max_true_range": max_true_range,
                "avg_high_low": sum(high_low_ranges) / len(high_low_ranges) if high_low_ranges else 0.0,
                "avg_high_close": sum(high_close_ranges) / len(high_close_ranges) if high_close_ranges else 0.0,
                "avg_low_close": sum(low_close_ranges) / len(low_close_ranges) if low_close_ranges else 0.0,
                "atr_percent": atr_percent,
                "volatility_class": volatility_class,
                "current_price": current_price,
                "calculation_candles": len(atr_candles)
            }
            
        except Exception as e:
            self.logger.error("Error calculating detailed ATR metrics", error=str(e))
            return {}
    
    def _calculate_detailed_band_metrics(self, vwap: float, atr: float, current_price: float, atr_multiplier: float) -> Dict[str, Any]:
        """Calculate detailed volatility band metrics"""
        try:
            # Calculate bands
            band_width = atr_multiplier * atr
            upper_band = vwap + band_width
            lower_band = vwap - band_width
            
            # Distance calculations
            distance_from_vwap = current_price - vwap
            distance_from_upper = current_price - upper_band
            distance_from_lower = current_price - lower_band
            
            # Percentage calculations
            distance_from_vwap_pct = (distance_from_vwap / vwap * 100) if vwap > 0 else 0.0
            distance_from_upper_pct = (distance_from_upper / current_price * 100) if current_price > 0 else 0.0
            distance_from_lower_pct = (distance_from_lower / current_price * 100) if current_price > 0 else 0.0
            
            # Band width as percentage of VWAP
            band_width_pct = (band_width * 2 / vwap * 100) if vwap > 0 else 0.0
            
            # Price position within bands (-1 to 1, where 0 is at VWAP)
            if band_width > 0:
                price_position = distance_from_vwap / band_width
            else:
                price_position = 0.0
            
            # Determine band zone
            if distance_from_lower <= 0:
                band_zone = "BELOW_LOWER"
            elif distance_from_upper >= 0:
                band_zone = "ABOVE_UPPER"
            elif abs(distance_from_vwap) <= (band_width * 0.1):  # Within 10% of VWAP
                band_zone = "AT_VWAP"
            elif distance_from_vwap > 0:
                band_zone = "UPPER_HALF"
            else:
                band_zone = "LOWER_HALF"
            
            # Band penetration analysis
            upper_penetration = max(0, distance_from_upper)
            lower_penetration = max(0, -distance_from_lower)
            
            return {
                "vwap": vwap,
                "atr": atr,
                "atr_multiplier": atr_multiplier,
                "upper_band": upper_band,
                "lower_band": lower_band,
                "band_width": band_width * 2,  # Total width
                "band_width_pct": band_width_pct,
                "current_price": current_price,
                "distance_from_vwap": distance_from_vwap,
                "distance_from_upper": distance_from_upper,
                "distance_from_lower": distance_from_lower,
                "distance_from_vwap_pct": distance_from_vwap_pct,
                "distance_from_upper_pct": distance_from_upper_pct,
                "distance_from_lower_pct": distance_from_lower_pct,
                "price_position": price_position,
                "band_zone": band_zone,
                "upper_penetration": upper_penetration,
                "lower_penetration": lower_penetration,
                "upper_penetration_pct": (upper_penetration / current_price * 100) if current_price > 0 else 0.0,
                "lower_penetration_pct": (lower_penetration / current_price * 100) if current_price > 0 else 0.0
            }
            
        except Exception as e:
            self.logger.error("Error calculating detailed band metrics", error=str(e))
            return {}
    
    def _analyze_volume_profile(self, candles: List[CandleDataSchema], current_index: int, lookback: int = 20) -> Dict[str, Any]:
        """Analyze volume profile for the current candle"""
        try:
            if current_index < lookback or current_index >= len(candles):
                return {}
            
            # Get volume data
            volume_candles = candles[current_index-lookback+1:current_index+1]
            volumes = [candle.volume for candle in volume_candles]
            current_volume = volumes[-1]
            
            # Calculate volume statistics
            avg_volume = sum(volumes) / len(volumes)
            min_volume = min(volumes)
            max_volume = max(volumes)
            
            # Volume percentiles
            sorted_volumes = sorted(volumes)
            volume_25th = sorted_volumes[len(sorted_volumes)//4]
            volume_50th = sorted_volumes[len(sorted_volumes)//2]
            volume_75th = sorted_volumes[3*len(sorted_volumes)//4]
            
            # Current volume analysis
            volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0.0
            volume_percentile = sum(1 for v in volumes if v <= current_volume) / len(volumes) * 100
            
            # Volume classification
            if volume_ratio >= 3.0:
                volume_class = "EXTREME_HIGH"
            elif volume_ratio >= 2.0:
                volume_class = "HIGH"
            elif volume_ratio >= 1.5:
                volume_class = "ABOVE_AVERAGE"
            elif volume_ratio >= 0.8:
                volume_class = "AVERAGE"
            elif volume_ratio >= 0.5:
                volume_class = "BELOW_AVERAGE"
            else:
                volume_class = "LOW"
            
            # Volume trend analysis (last 5 candles)
            if current_index >= 5:
                recent_volumes = [candles[i].volume for i in range(current_index-4, current_index+1)]
                volume_trend = "INCREASING" if recent_volumes[-1] > recent_volumes[0] else "DECREASING"
                volume_momentum = (recent_volumes[-1] - recent_volumes[0]) / recent_volumes[0] if recent_volumes[0] > 0 else 0.0
            else:
                volume_trend = "UNKNOWN"
                volume_momentum = 0.0
            
            return {
                "current_volume": current_volume,
                "average_volume": avg_volume,
                "min_volume": min_volume,
                "max_volume": max_volume,
                "volume_25th": volume_25th,
                "volume_50th": volume_50th,
                "volume_75th": volume_75th,
                "volume_ratio": volume_ratio,
                "volume_percentile": volume_percentile,
                "volume_class": volume_class,
                "volume_trend": volume_trend,
                "volume_momentum": volume_momentum,
                "lookback_period": lookback,
                "is_volume_valid": 1.5 <= volume_ratio <= 3.0  # Strategy's volume validation
            }
            
        except Exception as e:
            self.logger.error("Error analyzing volume profile", error=str(e))
            return {}
    
    def _simulate_trade_outcome_detailed(self, entry_candle: CandleDataSchema, future_candles: List[CandleDataSchema], 
                                       signal: VWAPMeanReversionSignal, max_candles: int = 100) -> Dict[str, Any]:
        """
        Simulate detailed trade outcome with comprehensive tracking
        
        Args:
            entry_candle: The entry candle
            future_candles: Future candles after the entry
            signal: The VWAP mean reversion signal
            max_candles: Maximum candles to simulate
            
        Returns:
            Dictionary with detailed outcome information
        """
        try:
            if not future_candles:
                return {
                    "outcome": "NO_FUTURE_DATA",
                    "reason": "No future candles available for simulation"
                }
            
            # Track trade progress
            trade_progress = []
            max_favorable_move = 0.0
            max_adverse_move = 0.0
            candles_analyzed = 0
            
            # Risk and reward calculations
            entry_price = signal.entry_price
            stop_loss = signal.stop_loss
            profit_target = signal.profit_target  # VWAP
            
            # Calculate risk amount
            if signal.trade_type == TradeType.BUY:
                risk_amount = entry_price - stop_loss
                target_amount = profit_target - entry_price
            else:  # SELL
                risk_amount = stop_loss - entry_price
                target_amount = entry_price - profit_target
            
            # Simulate each future candle
            for i, candle in enumerate(future_candles[:max_candles]):
                candles_analyzed += 1
                current_price = candle.close
                
                # Calculate current P&L
                if signal.trade_type == TradeType.BUY:
                    current_pnl = current_price - entry_price
                    favorable_move = max(0, current_price - entry_price)
                    adverse_move = min(0, current_price - entry_price)
                else:  # SELL
                    current_pnl = entry_price - current_price
                    favorable_move = max(0, entry_price - current_price)
                    adverse_move = min(0, entry_price - current_price)
                
                # Track maximum moves
                max_favorable_move = max(max_favorable_move, favorable_move)
                max_adverse_move = min(max_adverse_move, adverse_move)
                
                # Check exit conditions
                exit_triggered = False
                exit_reason = None
                exit_price = None
                
                # Check stop loss
                if signal.trade_type == TradeType.BUY and candle.low <= stop_loss:
                    exit_triggered = True
                    exit_reason = "STOP_LOSS_HIT"
                    exit_price = stop_loss
                elif signal.trade_type == TradeType.SELL and candle.high >= stop_loss:
                    exit_triggered = True
                    exit_reason = "STOP_LOSS_HIT"
                    exit_price = stop_loss
                
                # Check profit target (VWAP)
                elif signal.trade_type == TradeType.BUY and candle.high >= profit_target:
                    exit_triggered = True
                    exit_reason = "PROFIT_TARGET_HIT"
                    exit_price = profit_target
                elif signal.trade_type == TradeType.SELL and candle.low <= profit_target:
                    exit_triggered = True
                    exit_reason = "PROFIT_TARGET_HIT"
                    exit_price = profit_target
                
                # Record progress
                progress_entry = {
                    "candle_index": i,
                    "timestamp": candle.timestamp.isoformat(),
                    "price": current_price,
                    "pnl": current_pnl,
                    "pnl_percent": (current_pnl / entry_price * 100) if entry_price > 0 else 0.0,
                    "favorable_move": favorable_move,
                    "adverse_move": adverse_move,
                    "distance_to_stop": abs(current_price - stop_loss),
                    "distance_to_target": abs(current_price - profit_target),
                    "exit_triggered": exit_triggered,
                    "exit_reason": exit_reason
                }
                trade_progress.append(progress_entry)
                
                if exit_triggered:
                    # Calculate final trade metrics
                    if signal.trade_type == TradeType.BUY:
                        final_pnl = exit_price - entry_price
                    else:
                        final_pnl = entry_price - exit_price
                    
                    final_pnl_percent = (final_pnl / entry_price * 100) if entry_price > 0 else 0.0
                    risk_reward_ratio = abs(final_pnl / risk_amount) if risk_amount != 0 else 0.0
                    
                    return {
                        "outcome": exit_reason,
                        "exit_price": exit_price,
                        "exit_time": candle.timestamp.isoformat(),
                        "candles_to_exit": candles_analyzed,
                        "final_pnl": final_pnl,
                        "final_pnl_percent": final_pnl_percent,
                        "risk_reward_ratio": risk_reward_ratio,
                        "max_favorable_move": max_favorable_move,
                        "max_adverse_move": max_adverse_move,
                        "max_favorable_percent": (max_favorable_move / entry_price * 100) if entry_price > 0 else 0.0,
                        "max_adverse_percent": (max_adverse_move / entry_price * 100) if entry_price > 0 else 0.0,
                        "trade_progress": trade_progress,
                        "success": exit_reason == "PROFIT_TARGET_HIT"
                    }
            
            # Trade didn't exit within max_candles
            final_candle = future_candles[min(len(future_candles)-1, max_candles-1)]
            final_price = final_candle.close
            
            if signal.trade_type == TradeType.BUY:
                final_pnl = final_price - entry_price
            else:
                final_pnl = entry_price - final_price
            
            final_pnl_percent = (final_pnl / entry_price * 100) if entry_price > 0 else 0.0
            
            return {
                "outcome": "TIME_EXPIRED",
                "exit_price": final_price,
                "exit_time": final_candle.timestamp.isoformat(),
                "candles_to_exit": candles_analyzed,
                "final_pnl": final_pnl,
                "final_pnl_percent": final_pnl_percent,
                "max_favorable_move": max_favorable_move,
                "max_adverse_move": max_adverse_move,
                "max_favorable_percent": (max_favorable_move / entry_price * 100) if entry_price > 0 else 0.0,
                "max_adverse_percent": (max_adverse_move / entry_price * 100) if entry_price > 0 else 0.0,
                "trade_progress": trade_progress,
                "success": False
            }
            
        except Exception as e:
            self.logger.error("Error simulating trade outcome", error=str(e))
            return {
                "outcome": "SIMULATION_ERROR",
                "error": str(e)
            }
    
    def _get_context_candles(self, all_candles: List[CandleDataSchema], current_index: int, count: int = 10) -> List[CandleDataSchema]:
        """Get context candles for detailed logging"""
        start_index = max(0, current_index - count)
        end_index = current_index
        return all_candles[start_index:end_index]
    
    async def analyze_comprehensive_performance(self, start_date: str, end_date: str, max_symbols: int = None):
        """Perform comprehensive VWAP mean reversion strategy analysis"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            self.logger.info("=== COMPREHENSIVE VWAP MEAN REVERSION ANALYSIS WITH REGIME DETECTION ===",
                           start_date=start_date,
                           end_date=end_date,
                           regime_integration="ENABLED",
                           strategy_params={
                               "atr_multiplier": self.strategy.atr_multiplier,
                               "stop_loss_atr_multiplier": self.strategy.stop_loss_atr_multiplier,
                               "min_candles_required": self.strategy.min_candles_required,
                               "proximity_threshold": self.strategy.proximity_threshold,
                               "min_band_separation": self.strategy.min_band_separation
                           })
            
            # Process each symbol
            symbols_to_process = self.test_symbols[:max_symbols] if max_symbols else self.test_symbols
            
            for symbol_index, symbol in enumerate(symbols_to_process):
                self.logger.info(f"=== ANALYZING SYMBOL {symbol_index + 1}/{len(symbols_to_process)}: {symbol} ===")
                
                # Fetch data for this symbol
                candles = await self.fetch_test_data(symbol, start_dt, end_dt)
                
                if not candles:
                    self.logger.warning(f"No data available for {symbol}")
                    continue
                
                # Sort candles by timestamp
                candles.sort(key=lambda x: x.timestamp)
                
                self.logger.info(f"Data analysis starting for {symbol}",
                               total_candles=len(candles),
                               date_range=f"{candles[0].timestamp.strftime('%Y-%m-%d %H:%M')} to {candles[-1].timestamp.strftime('%Y-%m-%d %H:%M')}",
                               timeframe="5-minute")
                
                # Process each candle with sufficient history
                symbol_signals = 0
                symbol_candles_processed = 0
                symbol_vwap_calculations = 0
                symbol_band_calculations = 0
                
                for i in range(max(self.strategy.min_candles_required, 50), len(candles)):  # Need 50 candles for regime detection
                    current_candle = candles[i]
                    self.total_candles_processed += 1
                    symbol_candles_processed += 1
                    
                    # Get analysis candles (sufficient history for indicators)
                    analysis_candles = candles[max(0, i-50):i+1]  # Use more history for better analysis
                    
                    # STEP 1: Check regime detection first
                    regime_signal = await self.regime_strategy.analyze_symbol(symbol, analysis_candles)
                    self.regime_checks += 1
                    
                    if not regime_signal:
                        # No regime detected, skip this candle
                        continue
                    
                    # Check if mean reversion module should be active
                    if regime_signal.active_module != ActiveModule.MEAN_REVERSION:
                        # Mean reversion not active, track and skip
                        if regime_signal.active_module == ActiveModule.CROSSOVER:
                            self.crossover_active_periods += 1
                        
                        # Log regime filtering
                        regime_filtered_record = {
                            "symbol": symbol,
                            "timestamp": current_candle.timestamp.isoformat(),
                            "candle_index": i,
                            "regime": regime_signal.regime.value,
                            "active_module": regime_signal.active_module.value,
                            "vwap_value": regime_signal.vwap_value,
                            "ema50_value": regime_signal.ema50_value,
                            "vwap_ema_separation": regime_signal.vwap_ema_separation,
                            "regime_strength": regime_signal.regime_strength,
                            "reason": "MEAN_REVERSION_MODULE_NOT_ACTIVE"
                        }
                        self.regime_filtered_out.append(regime_filtered_record)
                        continue
                    
                    # Mean reversion module is active, proceed with analysis
                    self.mean_reversion_active_periods += 1
                    
                    # Calculate detailed VWAP metrics
                    vwap_metrics = self._calculate_detailed_vwap_metrics(candles, i)
                    if vwap_metrics:
                        self.vwap_calculations += 1
                        symbol_vwap_calculations += 1
                    
                    # Calculate detailed ATR metrics
                    atr_metrics = self._calculate_detailed_atr_metrics(candles, i)
                    
                    # Get context candles for logging
                    context_candles = self._get_context_candles(candles, i, 10)
                    
                    # Analyze volume profile
                    volume_metrics = self._analyze_volume_profile(candles, i)
                    
                    # STEP 2: Try to generate VWAP mean reversion signal (regime already confirmed)
                    signal = await self.strategy.analyze_symbol(symbol, analysis_candles)
                    
                    if signal:
                        self.total_signals += 1
                        symbol_signals += 1
                        self.signal_validations += 1
                        
                        # Calculate detailed band metrics
                        band_metrics = self._calculate_detailed_band_metrics(
                            signal.vwap_value, signal.atr_value, signal.entry_price, signal.atr_multiplier
                        )
                        self.band_calculations += 1
                        
                        # Track market conditions
                        if signal.condition == MeanReversionCondition.OVERSOLD:
                            self.oversold_conditions += 1
                        elif signal.condition == MeanReversionCondition.OVERBOUGHT:
                            self.overbought_conditions += 1
                        elif signal.condition == MeanReversionCondition.NEUTRAL:
                            self.neutral_conditions += 1
                        elif signal.condition == MeanReversionCondition.AT_MEAN:
                            self.at_mean_conditions += 1
                        
                        # Track risk management
                        self.dynamic_stop_losses += 1
                        self.risk_calculations += 1
                        
                        # Simulate trade outcome
                        future_candles = candles[i+1:i+101]  # Next 100 candles for simulation
                        outcome = self._simulate_trade_outcome_detailed(current_candle, future_candles, signal)
                        
                        # Create comprehensive trade record
                        trade_record = {
                            # Basic trade information
                            "symbol": symbol,
                            "timestamp": current_candle.timestamp.isoformat(),
                            "candle_index": i,
                            "signal_type": signal.signal_type.value,
                            "condition": signal.condition.value,
                            "trade_type": signal.trade_type.value,
                            
                            # Regime detection information
                            "regime_info": {
                                "regime": regime_signal.regime.value,
                                "active_module": regime_signal.active_module.value,
                                "vwap_value": regime_signal.vwap_value,
                                "ema50_value": regime_signal.ema50_value,
                                "vwap_ema_separation": regime_signal.vwap_ema_separation,
                                "regime_strength": regime_signal.regime_strength,
                                "confidence": regime_signal.confidence.value
                            },
                            
                            # Entry and exit levels
                            "entry_price": signal.entry_price,
                            "stop_loss": signal.stop_loss,
                            "initial_stop_loss": signal.initial_stop_loss,
                            "profit_target": signal.profit_target,
                            
                            # VWAP analysis
                            "vwap_value": signal.vwap_value,
                            "vwap_metrics": vwap_metrics,
                            
                            # Volatility band analysis
                            "upper_band": signal.upper_band,
                            "lower_band": signal.lower_band,
                            "band_metrics": band_metrics,
                            
                            # ATR analysis
                            "atr_value": signal.atr_value,
                            "atr_multiplier": signal.atr_multiplier,
                            "atr_metrics": atr_metrics,
                            
                            # Risk management
                            "risk_amount": signal.risk_amount,
                            "risk_atr_units": signal.risk_atr_units,
                            "entry_atr_distance": signal.entry_atr_distance,
                            "entry_distance_from_vwap": signal.entry_distance_from_vwap,
                            "stop_loss_atr_multiplier": signal.stop_loss_atr_multiplier,
                            
                            # Distance analysis
                            "distance_from_vwap": signal.distance_from_vwap,
                            "distance_from_band": signal.distance_from_band,
                            
                            # Volume analysis
                            "volume_metrics": volume_metrics,
                            
                            # Market context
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
                            
                            # Trade outcome simulation
                            "outcome": outcome,
                            
                            # Strategy validation
                            "signal_validation": {
                                "band_separation_valid": band_metrics.get("band_width_pct", 0) >= (self.strategy.min_band_separation * 100),
                                "distance_from_band_valid": signal.distance_from_band <= self.strategy.max_distance_from_band,
                                "volume_valid": volume_metrics.get("is_volume_valid", False),
                                "atr_valid": atr_metrics.get("atr_value", 0) > 0,
                                "vwap_valid": vwap_metrics.get("vwap_value", 0) > 0
                            }
                        }
                        
                        # Categorize trade based on outcome
                        if outcome.get("success", False):
                            self.successful_trades.append(trade_record)
                        else:
                            self.failed_trades.append(trade_record)
                        
                        # Log detailed signal information
                        self.logger.info(f"VWAP Mean Reversion Signal #{symbol_signals} for {symbol}",
                                       signal_type=signal.signal_type.value,
                                       condition=signal.condition.value,
                                       entry_price=signal.entry_price,
                                       vwap=signal.vwap_value,
                                       upper_band=signal.upper_band,
                                       lower_band=signal.lower_band,
                                       stop_loss=signal.stop_loss,
                                       profit_target=signal.profit_target,
                                       risk_atr_units=f"{signal.risk_atr_units:.2f}x",
                                       entry_atr_distance=f"{signal.entry_atr_distance:.2f}x",
                                       volume_ratio=volume_metrics.get("volume_ratio", 0),
                                       outcome=outcome.get("outcome", "UNKNOWN"))
                    
                    else:
                        # No signal generated - create detailed no-signal record (regime was active)
                        no_signal_record = {
                            "symbol": symbol,
                            "timestamp": current_candle.timestamp.isoformat(),
                            "candle_index": i,
                            
                            # Regime detection information
                            "regime_info": {
                                "regime": regime_signal.regime.value,
                                "active_module": regime_signal.active_module.value,
                                "vwap_value": regime_signal.vwap_value,
                                "ema50_value": regime_signal.ema50_value,
                                "vwap_ema_separation": regime_signal.vwap_ema_separation,
                                "regime_strength": regime_signal.regime_strength,
                                "confidence": regime_signal.confidence.value
                            },
                            
                            # VWAP analysis
                            "vwap_metrics": vwap_metrics,
                            
                            # ATR analysis
                            "atr_metrics": atr_metrics,
                            
                            # Volume analysis
                            "volume_metrics": volume_metrics,
                            
                            # Market context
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
                            
                            # Analysis of why no signal was generated
                            "analysis": {
                                "sufficient_candles": len(analysis_candles) >= self.strategy.min_candles_required,
                                "vwap_calculated": vwap_metrics.get("vwap_value", 0) > 0,
                                "atr_calculated": atr_metrics.get("atr_value", 0) > 0,
                                "volume_sufficient": volume_metrics.get("current_volume", 0) > 0,
                                "in_trading_hours": True  # Assuming all data is within trading hours
                            }
                        }
                        
                        self.no_signals.append(no_signal_record)
                
                # Log symbol summary
                self.logger.info(f"Symbol {symbol} analysis completed",
                               candles_processed=symbol_candles_processed,
                               signals_generated=symbol_signals,
                               vwap_calculations=symbol_vwap_calculations,
                               band_calculations=symbol_band_calculations,
                               signal_rate=f"{(symbol_signals/symbol_candles_processed*100):.2f}%" if symbol_candles_processed > 0 else "0%")
            
            # Generate comprehensive summary
            await self._generate_comprehensive_summary()
            
            # Save detailed results
            self._save_comprehensive_results()
            
        except Exception as e:
            self.logger.error("Error in comprehensive performance analysis", error=str(e))
            import traceback
            self.logger.error("Traceback", traceback=traceback.format_exc())
    
    async def _generate_comprehensive_summary(self):
        """Generate comprehensive analysis summary"""
        try:
            total_trades = len(self.successful_trades) + len(self.failed_trades)
            success_rate = (len(self.successful_trades) / total_trades * 100) if total_trades > 0 else 0.0
            
            # Calculate performance metrics
            total_pnl = 0.0
            total_risk = 0.0
            winning_trades = 0
            losing_trades = 0
            
            for trade in self.successful_trades + self.failed_trades:
                outcome = trade.get("outcome", {})
                if outcome.get("final_pnl"):
                    total_pnl += outcome["final_pnl"]
                    if outcome["final_pnl"] > 0:
                        winning_trades += 1
                    else:
                        losing_trades += 1
                
                if trade.get("risk_amount"):
                    total_risk += abs(trade["risk_amount"])
            
            # Market condition analysis
            total_conditions = (self.oversold_conditions + self.overbought_conditions + 
                              self.neutral_conditions + self.at_mean_conditions)
            
            # Generate summary
            summary = {
                "analysis_summary": {
                    "total_candles_processed": self.total_candles_processed,
                    "total_signals_generated": self.total_signals,
                    "successful_trades": len(self.successful_trades),
                    "failed_trades": len(self.failed_trades),
                    "no_signals": len(self.no_signals),
                    "regime_filtered_signals": len(self.regime_filtered_out),
                    "success_rate": success_rate,
                    "signal_rate": (self.total_signals / self.total_candles_processed * 100) if self.total_candles_processed > 0 else 0.0
                },
                
                "regime_analysis": {
                    "total_regime_checks": self.regime_checks,
                    "mean_reversion_active_periods": self.mean_reversion_active_periods,
                    "crossover_active_periods": self.crossover_active_periods,
                    "regime_filtered_signals": len(self.regime_filtered_out),
                    "mean_reversion_activation_rate": (self.mean_reversion_active_periods / self.regime_checks * 100) if self.regime_checks > 0 else 0,
                    "crossover_activation_rate": (self.crossover_active_periods / self.regime_checks * 100) if self.regime_checks > 0 else 0
                },
                "performance_metrics": {
                    "total_pnl": total_pnl,
                    "total_risk": total_risk,
                    "risk_adjusted_return": (total_pnl / total_risk) if total_risk > 0 else 0.0,
                    "winning_trades": winning_trades,
                    "losing_trades": losing_trades,
                    "win_rate": (winning_trades / (winning_trades + losing_trades) * 100) if (winning_trades + losing_trades) > 0 else 0.0
                },
                "market_conditions": {
                    "oversold_signals": self.oversold_conditions,
                    "overbought_signals": self.overbought_conditions,
                    "neutral_conditions": self.neutral_conditions,
                    "at_mean_conditions": self.at_mean_conditions,
                    "oversold_percentage": (self.oversold_conditions / total_conditions * 100) if total_conditions > 0 else 0.0,
                    "overbought_percentage": (self.overbought_conditions / total_conditions * 100) if total_conditions > 0 else 0.0
                },
                "technical_metrics": {
                    "vwap_calculations": self.vwap_calculations,
                    "band_calculations": self.band_calculations,
                    "signal_validations": self.signal_validations,
                    "dynamic_stop_losses": self.dynamic_stop_losses,
                    "risk_calculations": self.risk_calculations
                },
                "strategy_parameters": {
                    "atr_multiplier": self.strategy.atr_multiplier,
                    "stop_loss_atr_multiplier": self.strategy.stop_loss_atr_multiplier,
                    "min_candles_required": self.strategy.min_candles_required,
                    "proximity_threshold": self.strategy.proximity_threshold,
                    "min_band_separation": self.strategy.min_band_separation,
                    "max_distance_from_band": self.strategy.max_distance_from_band
                }
            }
            
            self.logger.info("=== COMPREHENSIVE ANALYSIS SUMMARY ===")
            self.logger.info("Signal Generation", **summary["analysis_summary"])
            self.logger.info("Performance Metrics", **summary["performance_metrics"])
            self.logger.info("Market Conditions", **summary["market_conditions"])
            self.logger.info("Technical Metrics", **summary["technical_metrics"])
            self.logger.info("Strategy Parameters", **summary["strategy_parameters"])
            
            self.detailed_metrics.append(summary)
            
        except Exception as e:
            self.logger.error("Error generating comprehensive summary", error=str(e))
    
    def _save_comprehensive_results(self):
        """Save comprehensive analysis results to CSV files"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Save successful trades as CSV
            if self.successful_trades:
                successful_file = f"vwap_mean_reversion_successful_trades_{timestamp}.csv"
                self._save_trades_to_csv(self.successful_trades, successful_file, "successful")
                self.logger.info(f"Successful trades saved to {successful_file}", count=len(self.successful_trades))
            
            # Save failed trades as CSV
            if self.failed_trades:
                failed_file = f"vwap_mean_reversion_failed_trades_{timestamp}.csv"
                self._save_trades_to_csv(self.failed_trades, failed_file, "failed")
                self.logger.info(f"Failed trades saved to {failed_file}", count=len(self.failed_trades))
            
            # Save no signals as CSV
            if self.no_signals:
                no_signals_file = f"vwap_mean_reversion_no_signals_{timestamp}.csv"
                self._save_no_signals_to_csv(self.no_signals, no_signals_file)
                self.logger.info(f"No signals data saved to {no_signals_file}", count=len(self.no_signals))
            
            # Save regime filtered signals as CSV
            if self.regime_filtered_out:
                regime_filtered_file = f"vwap_mean_reversion_regime_filtered_{timestamp}.csv"
                self._save_regime_filtered_to_csv(self.regime_filtered_out, regime_filtered_file)
                self.logger.info(f"Regime filtered signals saved to {regime_filtered_file}", count=len(self.regime_filtered_out))
            
            # Save comprehensive metrics as CSV
            if self.detailed_metrics:
                metrics_file = f"vwap_mean_reversion_metrics_{timestamp}.csv"
                self._save_metrics_to_csv(self.detailed_metrics, metrics_file)
                self.logger.info(f"Detailed metrics saved to {metrics_file}")
            
            # Create combined CSV summary for easy analysis
            self._create_csv_summary(timestamp)
            
        except Exception as e:
            self.logger.error("Error saving comprehensive results", error=str(e))
    
    def _save_trades_to_csv(self, trades_data: list, filename: str, trade_type: str):
        """Save trades data to CSV format"""
        try:
            if not trades_data:
                return
            
            rows = []
            for trade in trades_data:
                outcome = trade.get("outcome", {})
                regime_info = trade.get("regime_info", {})
                vwap_metrics = trade.get("vwap_metrics", {})
                atr_metrics = trade.get("atr_metrics", {})
                band_metrics = trade.get("band_metrics", {})
                volume_metrics = trade.get("volume_metrics", {})
                entry_candle = trade.get("entry_candle", {})
                signal_validation = trade.get("signal_validation", {})
                
                row = {
                    "symbol": trade.get("symbol", ""),
                    "timestamp": trade.get("timestamp", ""),
                    "candle_index": trade.get("candle_index", 0),
                    "signal_type": trade.get("signal_type", ""),
                    "condition": trade.get("condition", ""),
                    "trade_type": trade.get("trade_type", ""),
                    
                    # Entry and exit levels
                    "entry_price": trade.get("entry_price", 0),
                    "stop_loss": trade.get("stop_loss", 0),
                    "initial_stop_loss": trade.get("initial_stop_loss", 0),
                    "profit_target": trade.get("profit_target", 0),
                    
                    # VWAP analysis
                    "vwap_value": trade.get("vwap_value", 0),
                    "vwap_cumulative_pv": vwap_metrics.get("cumulative_pv", 0),
                    "vwap_cumulative_volume": vwap_metrics.get("cumulative_volume", 0),
                    "vwap_candles_in_session": vwap_metrics.get("candles_in_session", 0),
                    "price_distance_from_vwap": vwap_metrics.get("price_distance_from_vwap", 0),
                    "price_distance_percent": vwap_metrics.get("price_distance_percent", 0),
                    "vwap_std": vwap_metrics.get("vwap_std", 0),
                    
                    # Volatility band analysis
                    "upper_band": trade.get("upper_band", 0),
                    "lower_band": trade.get("lower_band", 0),
                    "band_width": band_metrics.get("band_width", 0),
                    "band_width_pct": band_metrics.get("band_width_pct", 0),
                    "band_zone": band_metrics.get("band_zone", ""),
                    "price_position": band_metrics.get("price_position", 0),
                    "upper_penetration": band_metrics.get("upper_penetration", 0),
                    "lower_penetration": band_metrics.get("lower_penetration", 0),
                    
                    # ATR analysis
                    "atr_value": trade.get("atr_value", 0),
                    "atr_multiplier": trade.get("atr_multiplier", 0),
                    "atr_period": atr_metrics.get("atr_period", 14),
                    "current_true_range": atr_metrics.get("current_true_range", 0),
                    "atr_percent": atr_metrics.get("atr_percent", 0),
                    "volatility_class": atr_metrics.get("volatility_class", ""),
                    
                    # Risk management
                    "risk_amount": trade.get("risk_amount", 0),
                    "risk_atr_units": trade.get("risk_atr_units", 0),
                    "entry_atr_distance": trade.get("entry_atr_distance", 0),
                    "entry_distance_from_vwap": trade.get("entry_distance_from_vwap", 0),
                    "stop_loss_atr_multiplier": trade.get("stop_loss_atr_multiplier", 0),
                    
                    # Distance analysis
                    "distance_from_vwap": trade.get("distance_from_vwap", 0),
                    "distance_from_band": trade.get("distance_from_band", 0),
                    
                    # Volume analysis
                    "current_volume": volume_metrics.get("current_volume", 0),
                    "average_volume": volume_metrics.get("average_volume", 0),
                    "volume_ratio": volume_metrics.get("volume_ratio", 0),
                    "volume_percentile": volume_metrics.get("volume_percentile", 0),
                    "volume_class": volume_metrics.get("volume_class", ""),
                    "volume_trend": volume_metrics.get("volume_trend", ""),
                    "volume_momentum": volume_metrics.get("volume_momentum", 0),
                    "is_volume_valid": volume_metrics.get("is_volume_valid", False),
                    
                    # Regime detection information
                    "regime": regime_info.get("regime", ""),
                    "active_module": regime_info.get("active_module", ""),
                    "regime_vwap_value": regime_info.get("vwap_value", 0),
                    "regime_ema50_value": regime_info.get("ema50_value", 0),
                    "vwap_ema_separation": regime_info.get("vwap_ema_separation", 0),
                    "regime_strength": regime_info.get("regime_strength", 0),
                    "regime_confidence": regime_info.get("confidence", ""),
                    
                    # Market context (entry candle)
                    "entry_candle_open": entry_candle.get("open", 0),
                    "entry_candle_high": entry_candle.get("high", 0),
                    "entry_candle_low": entry_candle.get("low", 0),
                    "entry_candle_close": entry_candle.get("close", 0),
                    "entry_candle_volume": entry_candle.get("volume", 0),
                    
                    # Trade outcome simulation
                    "outcome": outcome.get("outcome", ""),
                    "exit_price": outcome.get("exit_price", 0),
                    "exit_time": outcome.get("exit_time", ""),
                    "candles_to_exit": outcome.get("candles_to_exit", 0),
                    "final_pnl": outcome.get("final_pnl", 0),
                    "final_pnl_percent": outcome.get("final_pnl_percent", 0),
                    "risk_reward_ratio": outcome.get("risk_reward_ratio", 0),
                    "max_favorable_move": outcome.get("max_favorable_move", 0),
                    "max_adverse_move": outcome.get("max_adverse_move", 0),
                    "max_favorable_percent": outcome.get("max_favorable_percent", 0),
                    "max_adverse_percent": outcome.get("max_adverse_percent", 0),
                    "success": outcome.get("success", False),
                    
                    # Strategy validation
                    "band_separation_valid": signal_validation.get("band_separation_valid", False),
                    "distance_from_band_valid": signal_validation.get("distance_from_band_valid", False),
                    "volume_valid": signal_validation.get("volume_valid", False),
                    "atr_valid": signal_validation.get("atr_valid", False),
                    "vwap_valid": signal_validation.get("vwap_valid", False),
                    
                    # Trade type classification
                    "trade_category": trade_type
                }
                
                rows.append(row)
            
            # Create DataFrame and save to CSV
            df = pd.DataFrame(rows)
            df.to_csv(filename, index=False)
            
        except Exception as e:
            self.logger.error(f"Error saving {trade_type} trades to CSV", error=str(e))
    
    def _save_no_signals_to_csv(self, no_signals_data: list, filename: str):
        """Save no signals data to CSV format"""
        try:
            if not no_signals_data:
                return
            
            rows = []
            for record in no_signals_data:
                regime_info = record.get("regime_info", {})
                vwap_metrics = record.get("vwap_metrics", {})
                atr_metrics = record.get("atr_metrics", {})
                volume_metrics = record.get("volume_metrics", {})
                entry_candle = record.get("entry_candle", {})
                analysis = record.get("analysis", {})
                
                row = {
                    "symbol": record.get("symbol", ""),
                    "timestamp": record.get("timestamp", ""),
                    "candle_index": record.get("candle_index", 0),
                    
                    # Regime detection information
                    "regime": regime_info.get("regime", ""),
                    "active_module": regime_info.get("active_module", ""),
                    "regime_vwap_value": regime_info.get("vwap_value", 0),
                    "regime_ema50_value": regime_info.get("ema50_value", 0),
                    "vwap_ema_separation": regime_info.get("vwap_ema_separation", 0),
                    "regime_strength": regime_info.get("regime_strength", 0),
                    "regime_confidence": regime_info.get("confidence", ""),
                    
                    # VWAP analysis
                    "vwap_value": vwap_metrics.get("vwap_value", 0),
                    "vwap_cumulative_pv": vwap_metrics.get("cumulative_pv", 0),
                    "vwap_cumulative_volume": vwap_metrics.get("cumulative_volume", 0),
                    "vwap_candles_in_session": vwap_metrics.get("candles_in_session", 0),
                    "price_distance_from_vwap": vwap_metrics.get("price_distance_from_vwap", 0),
                    "price_distance_percent": vwap_metrics.get("price_distance_percent", 0),
                    "vwap_std": vwap_metrics.get("vwap_std", 0),
                    
                    # ATR analysis
                    "atr_value": atr_metrics.get("atr_value", 0),
                    "atr_period": atr_metrics.get("atr_period", 14),
                    "current_true_range": atr_metrics.get("current_true_range", 0),
                    "atr_percent": atr_metrics.get("atr_percent", 0),
                    "volatility_class": atr_metrics.get("volatility_class", ""),
                    
                    # Volume analysis
                    "current_volume": volume_metrics.get("current_volume", 0),
                    "average_volume": volume_metrics.get("average_volume", 0),
                    "volume_ratio": volume_metrics.get("volume_ratio", 0),
                    "volume_percentile": volume_metrics.get("volume_percentile", 0),
                    "volume_class": volume_metrics.get("volume_class", ""),
                    "volume_trend": volume_metrics.get("volume_trend", ""),
                    "volume_momentum": volume_metrics.get("volume_momentum", 0),
                    "is_volume_valid": volume_metrics.get("is_volume_valid", False),
                    
                    # Market context (entry candle)
                    "entry_candle_open": entry_candle.get("open", 0),
                    "entry_candle_high": entry_candle.get("high", 0),
                    "entry_candle_low": entry_candle.get("low", 0),
                    "entry_candle_close": entry_candle.get("close", 0),
                    "entry_candle_volume": entry_candle.get("volume", 0),
                    
                    # Analysis of why no signal was generated
                    "sufficient_candles": analysis.get("sufficient_candles", False),
                    "vwap_calculated": analysis.get("vwap_calculated", False),
                    "atr_calculated": analysis.get("atr_calculated", False),
                    "volume_sufficient": analysis.get("volume_sufficient", False),
                    "in_trading_hours": analysis.get("in_trading_hours", True)
                }
                
                rows.append(row)
            
            # Create DataFrame and save to CSV
            df = pd.DataFrame(rows)
            df.to_csv(filename, index=False)
            
        except Exception as e:
            self.logger.error("Error saving no signals data to CSV", error=str(e))
    
    def _save_regime_filtered_to_csv(self, regime_filtered_data: list, filename: str):
        """Save regime filtered signals to CSV format"""
        try:
            if not regime_filtered_data:
                return
            
            rows = []
            for record in regime_filtered_data:
                row = {
                    "symbol": record.get("symbol", ""),
                    "timestamp": record.get("timestamp", ""),
                    "candle_index": record.get("candle_index", 0),
                    "regime": record.get("regime", ""),
                    "active_module": record.get("active_module", ""),
                    "vwap_value": record.get("vwap_value", 0),
                    "ema50_value": record.get("ema50_value", 0),
                    "vwap_ema_separation": record.get("vwap_ema_separation", 0),
                    "regime_strength": record.get("regime_strength", 0),
                    "reason": record.get("reason", "")
                }
                
                rows.append(row)
            
            # Create DataFrame and save to CSV
            df = pd.DataFrame(rows)
            df.to_csv(filename, index=False)
            
        except Exception as e:
            self.logger.error("Error saving regime filtered data to CSV", error=str(e))
    
    def _save_metrics_to_csv(self, metrics_data: list, filename: str):
        """Save detailed metrics to CSV format"""
        try:
            if not metrics_data:
                return
            
            rows = []
            for metrics in metrics_data:
                analysis_summary = metrics.get("analysis_summary", {})
                regime_analysis = metrics.get("regime_analysis", {})
                performance_metrics = metrics.get("performance_metrics", {})
                market_conditions = metrics.get("market_conditions", {})
                technical_metrics = metrics.get("technical_metrics", {})
                strategy_params = metrics.get("strategy_parameters", {})
                
                row = {
                    # Analysis summary
                    "total_candles_processed": analysis_summary.get("total_candles_processed", 0),
                    "total_signals_generated": analysis_summary.get("total_signals_generated", 0),
                    "successful_trades": analysis_summary.get("successful_trades", 0),
                    "failed_trades": analysis_summary.get("failed_trades", 0),
                    "no_signals": analysis_summary.get("no_signals", 0),
                    "regime_filtered_signals": analysis_summary.get("regime_filtered_signals", 0),
                    "success_rate": analysis_summary.get("success_rate", 0),
                    "signal_rate": analysis_summary.get("signal_rate", 0),
                    
                    # Regime analysis
                    "total_regime_checks": regime_analysis.get("total_regime_checks", 0),
                    "mean_reversion_active_periods": regime_analysis.get("mean_reversion_active_periods", 0),
                    "crossover_active_periods": regime_analysis.get("crossover_active_periods", 0),
                    "mean_reversion_activation_rate": regime_analysis.get("mean_reversion_activation_rate", 0),
                    "crossover_activation_rate": regime_analysis.get("crossover_activation_rate", 0),
                    
                    # Performance metrics
                    "total_pnl": performance_metrics.get("total_pnl", 0),
                    "total_risk": performance_metrics.get("total_risk", 0),
                    "risk_adjusted_return": performance_metrics.get("risk_adjusted_return", 0),
                    "winning_trades": performance_metrics.get("winning_trades", 0),
                    "losing_trades": performance_metrics.get("losing_trades", 0),
                    "win_rate": performance_metrics.get("win_rate", 0),
                    
                    # Market conditions
                    "oversold_signals": market_conditions.get("oversold_signals", 0),
                    "overbought_signals": market_conditions.get("overbought_signals", 0),
                    "neutral_conditions": market_conditions.get("neutral_conditions", 0),
                    "at_mean_conditions": market_conditions.get("at_mean_conditions", 0),
                    "oversold_percentage": market_conditions.get("oversold_percentage", 0),
                    "overbought_percentage": market_conditions.get("overbought_percentage", 0),
                    
                    # Technical metrics
                    "vwap_calculations": technical_metrics.get("vwap_calculations", 0),
                    "band_calculations": technical_metrics.get("band_calculations", 0),
                    "signal_validations": technical_metrics.get("signal_validations", 0),
                    "dynamic_stop_losses": technical_metrics.get("dynamic_stop_losses", 0),
                    "risk_calculations": technical_metrics.get("risk_calculations", 0),
                    
                    # Strategy parameters
                    "atr_multiplier": strategy_params.get("atr_multiplier", 0),
                    "stop_loss_atr_multiplier": strategy_params.get("stop_loss_atr_multiplier", 0),
                    "min_candles_required": strategy_params.get("min_candles_required", 0),
                    "proximity_threshold": strategy_params.get("proximity_threshold", 0),
                    "min_band_separation": strategy_params.get("min_band_separation", 0),
                    "max_distance_from_band": strategy_params.get("max_distance_from_band", 0)
                }
                
                rows.append(row)
            
            # Create DataFrame and save to CSV
            df = pd.DataFrame(rows)
            df.to_csv(filename, index=False)
            
        except Exception as e:
            self.logger.error("Error saving metrics data to CSV", error=str(e))
        """Create CSV summary of all trades for easy analysis"""
        try:
            all_trades = []
            
            # Process successful trades
            for trade in self.successful_trades:
                outcome = trade.get("outcome", {})
                regime_info = trade.get("regime_info", {})
                all_trades.append({
                    "symbol": trade["symbol"],
                    "timestamp": trade["timestamp"],
                    "signal_type": trade["signal_type"],
                    "condition": trade["condition"],
                    "trade_type": trade["trade_type"],
                    "entry_price": trade["entry_price"],
                    "stop_loss": trade["stop_loss"],
                    "profit_target": trade["profit_target"],
                    "vwap_value": trade["vwap_value"],
                    "atr_value": trade["atr_value"],
                    "risk_amount": trade["risk_amount"],
                    "risk_atr_units": trade["risk_atr_units"],
                    "entry_atr_distance": trade["entry_atr_distance"],
                    "distance_from_vwap": trade["distance_from_vwap"],
                    "volume_ratio": trade.get("volume_metrics", {}).get("volume_ratio", 0),
                    "regime": regime_info.get("regime", "UNKNOWN"),
                    "active_module": regime_info.get("active_module", "UNKNOWN"),
                    "vwap_ema_separation": regime_info.get("vwap_ema_separation", 0),
                    "regime_strength": regime_info.get("regime_strength", 0),
                    "regime_confidence": regime_info.get("confidence", "UNKNOWN"),
                    "outcome": outcome.get("outcome", "UNKNOWN"),
                    "final_pnl": outcome.get("final_pnl", 0),
                    "final_pnl_percent": outcome.get("final_pnl_percent", 0),
                    "candles_to_exit": outcome.get("candles_to_exit", 0),
                    "max_favorable_move": outcome.get("max_favorable_move", 0),
                    "max_adverse_move": outcome.get("max_adverse_move", 0),
                    "success": True
                })
            
            # Process failed trades
            for trade in self.failed_trades:
                outcome = trade.get("outcome", {})
                regime_info = trade.get("regime_info", {})
                all_trades.append({
                    "symbol": trade["symbol"],
                    "timestamp": trade["timestamp"],
                    "signal_type": trade["signal_type"],
                    "condition": trade["condition"],
                    "trade_type": trade["trade_type"],
                    "entry_price": trade["entry_price"],
                    "stop_loss": trade["stop_loss"],
                    "profit_target": trade["profit_target"],
                    "vwap_value": trade["vwap_value"],
                    "atr_value": trade["atr_value"],
                    "risk_amount": trade["risk_amount"],
                    "risk_atr_units": trade["risk_atr_units"],
                    "entry_atr_distance": trade["entry_atr_distance"],
                    "distance_from_vwap": trade["distance_from_vwap"],
                    "volume_ratio": trade.get("volume_metrics", {}).get("volume_ratio", 0),
                    "regime": regime_info.get("regime", "UNKNOWN"),
                    "active_module": regime_info.get("active_module", "UNKNOWN"),
                    "vwap_ema_separation": regime_info.get("vwap_ema_separation", 0),
                    "regime_strength": regime_info.get("regime_strength", 0),
                    "regime_confidence": regime_info.get("confidence", "UNKNOWN"),
                    "outcome": outcome.get("outcome", "UNKNOWN"),
                    "final_pnl": outcome.get("final_pnl", 0),
                    "final_pnl_percent": outcome.get("final_pnl_percent", 0),
                    "candles_to_exit": outcome.get("candles_to_exit", 0),
                    "max_favorable_move": outcome.get("max_favorable_move", 0),
                    "max_adverse_move": outcome.get("max_adverse_move", 0),
                    "success": False
                })
            
            if all_trades:
                df = pd.DataFrame(all_trades)
                csv_file = f"vwap_mean_reversion_summary_{timestamp}.csv"
                df.to_csv(csv_file, index=False)
                self.logger.info(f"CSV summary saved to {csv_file}", total_trades=len(all_trades))
            
        except Exception as e:
            self.logger.error("Error creating CSV summary", error=str(e))

async def main():
    """Main function to run the comprehensive VWAP mean reversion analysis"""
    parser = argparse.ArgumentParser(description="Comprehensive VWAP Mean Reversion Strategy Test - RELIANCE Focus")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--atr-multiplier", type=float, default=2.5, help="ATR multiplier for bands (default: 2.5)")
    parser.add_argument("--stop-loss-multiplier", type=float, default=3.0, help="Stop loss ATR multiplier (default: 3.0)")
    parser.add_argument("--max-symbols", type=int, help="Maximum number of symbols to analyze")
    
    args = parser.parse_args()
    
    # Create analyzer
    analyzer = VWAPMeanReversionAnalyzer(
        atr_multiplier=args.atr_multiplier,
        stop_loss_atr_multiplier=args.stop_loss_multiplier
    )
    
    # Run comprehensive analysis
    await analyzer.analyze_comprehensive_performance(
        args.start_date, 
        args.end_date,
        args.max_symbols
    )

if __name__ == "__main__":
    asyncio.run(main())
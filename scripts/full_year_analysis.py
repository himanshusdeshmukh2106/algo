#!/usr/bin/env python3
"""
Full Year Analysis Script for the EMA Trap Strategy
Analyzes a full year of NIFTY 50 stock data and logs detailed information for AI analysis
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
import pandas as pd
import json

# Add the app directory to the path
sys.path.append('.')

# Import logging from app core
from app.core.logging import setup_logging, get_logger
setup_logging(log_level="DEBUG")  # Set to DEBUG to see all log messages

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class YearlyPerformanceAnalyzer:
    """Analyzer for yearly EMA trap strategy performance"""
    
    def __init__(self):
        self.strategy = EMATrapStrategy()
        self.successful_trades = []
        self.failed_trades = []
        self.no_signals = []
        # Focus on RELIANCE stock for this analysis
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
            self.logger.info(f"Fetching data for {symbol} from {start_date} to {end_date}...")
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
    
    async def fetch_yearly_data(self, symbol: str, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """Fetch a full year of 5-minute data from Zerodha in 100-day chunks"""
        try:
            all_candles = []
            current_start = start_date
            
            while current_start < end_date:
                # Calculate end date for this chunk (max 100 days)
                current_end = min(current_start + timedelta(days=100), end_date)
                
                # Fetch this chunk
                chunk_candles = await self.fetch_chunk_data(symbol, current_start, current_end)
                all_candles.extend(chunk_candles)
                
                # Move to next chunk
                current_start = current_end + timedelta(days=1)  # Add 1 day to avoid overlap
            
            # Remove duplicates and sort by timestamp
            unique_candles = {}
            for candle in all_candles:
                unique_candles[candle.timestamp] = candle
            
            sorted_candles = sorted(unique_candles.values(), key=lambda x: x.timestamp)
            self.logger.info(f"Total unique candles fetched for {symbol}: {len(sorted_candles)}")
            return sorted_candles
            
        except Exception as e:
            self.logger.error(f"Error fetching yearly data for {symbol}", error=str(e))
            return []
    
    def _get_context_candles(self, all_candles: List[CandleDataSchema], current_index: int, count: int = 5) -> List[CandleDataSchema]:
        """Get context candles for detailed logging"""
        start_index = max(0, current_index - count)
        end_index = current_index
        return all_candles[start_index:end_index]
    
    def _simulate_trade_outcome(self, entry_candle: CandleDataSchema, future_candles: List[CandleDataSchema], 
                               entry_price: float, stop_loss: float, target: float, trade_type: str) -> Dict[str, Any]:
        """
        Simulate trade outcome based on future price data
        
        Args:
            entry_candle: The entry candle
            future_candles: Future candles after the entry
            entry_price: Entry price
            stop_loss: Stop loss price
            target: Target price
            trade_type: BUY or SELL
            
        Returns:
            Dictionary with outcome details
        """
        if not future_candles:
            return {
                "outcome": "ONGOING",
                "hit_price": None,
                "hit_time": None,
                "candles_to_result": None
            }
        
        # For a more realistic simulation, we would need access to the actual trailing stop levels
        # from the strategy. For now, we'll use a simplified approach with profit levels.
        
        for i, candle in enumerate(future_candles[:50]):  # Check next 50 candles
            # Check if initial stop loss is hit
            if trade_type == "BUY" and candle.low <= stop_loss:
                return {
                    "outcome": "INITIAL_STOP_LOSS_HIT",
                    "hit_price": stop_loss,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "INITIAL",
                    "profit_level": "LOSS"
                }
            elif trade_type == "SELL" and candle.high >= stop_loss:
                return {
                    "outcome": "INITIAL_STOP_LOSS_HIT",
                    "hit_price": stop_loss,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "INITIAL",
                    "profit_level": "LOSS"
                }
            
            # Check if breakeven level is hit (1:1 risk-reward)
            breakeven_price = entry_price  # For BUY: breakeven is entry price, for SELL: breakeven is entry price
            if trade_type == "BUY" and candle.high >= breakeven_price:
                # Hit breakeven, now trailing stop would be at entry price
                return {
                    "outcome": "BREAKEVEN_LEVEL_HIT",
                    "hit_price": breakeven_price,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "TRAILING_READY",
                    "profit_level": "BREAKEVEN"
                }
            elif trade_type == "SELL" and candle.low <= breakeven_price:
                # Hit breakeven, now trailing stop would be at entry price
                return {
                    "outcome": "BREAKEVEN_LEVEL_HIT",
                    "hit_price": breakeven_price,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "TRAILING_READY",
                    "profit_level": "BREAKEVEN"
                }
            
            # Check if 1:2 target is hit
            risk = abs(entry_price - stop_loss)
            target_1_2 = entry_price + (risk * 2) if trade_type == "BUY" else entry_price - (risk * 2)
            if trade_type == "BUY" and candle.close >= target_1_2:
                return {
                    "outcome": "TARGET_HIT_1_2_CLOSE",
                    "hit_price": target_1_2,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_2",
                    "trailing_stop_moved": "1:1_LEVEL"
                }
            elif trade_type == "SELL" and candle.close <= target_1_2:
                return {
                    "outcome": "TARGET_HIT_1_2_CLOSE",
                    "hit_price": target_1_2,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_2",
                    "trailing_stop_moved": "1:1_LEVEL"
                }
            
            # Check if 1:3 target is hit
            target_1_3 = entry_price + (risk * 3) if trade_type == "BUY" else entry_price - (risk * 3)
            if trade_type == "BUY" and candle.close >= target_1_3:
                return {
                    "outcome": "TARGET_HIT_1_3_CLOSE",
                    "hit_price": target_1_3,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_3",
                    "trailing_stop_moved": "1:2_LEVEL"
                }
            elif trade_type == "SELL" and candle.close <= target_1_3:
                return {
                    "outcome": "TARGET_HIT_1_3_CLOSE",
                    "hit_price": target_1_3,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_3",
                    "trailing_stop_moved": "1:2_LEVEL"
                }
            
            # Check if 1:4 target is hit
            target_1_4 = entry_price + (risk * 4) if trade_type == "BUY" else entry_price - (risk * 4)
            if trade_type == "BUY" and candle.close >= target_1_4:
                return {
                    "outcome": "TARGET_HIT_1_4_CLOSE",
                    "hit_price": target_1_4,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_4",
                    "trailing_stop_moved": "1:3_LEVEL"
                }
            elif trade_type == "SELL" and candle.close <= target_1_4:
                return {
                    "outcome": "TARGET_HIT_1_4_CLOSE",
                    "hit_price": target_1_4,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_4",
                    "trailing_stop_moved": "1:3_LEVEL"
                }
        
        # If neither target nor stop loss is hit within 50 candles
        last_candle = future_candles[49] if len(future_candles) > 49 else future_candles[-1]
        return {
            "outcome": "TIME_EXPIRED",
            "hit_price": last_candle.close,
            "hit_time": last_candle.timestamp,
            "candles_to_result": min(50, len(future_candles)),
            "profit_level": "EXPIRED"
        }
    
    async def analyze_yearly_performance(self, start_date: str, end_date: str):
        """Analyze strategy performance over a year for multiple NIFTY 50 stocks"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Process each stock
            for symbol in self.nifty50_stocks:
                self.logger.info(f"=== ANALYZING {symbol} ===")
                
                # Fetch yearly data for this stock
                candles = await self.fetch_yearly_data(symbol, start_dt, end_dt)
                
                if not candles:
                    self.logger.warning(f"No data fetched for {symbol}")
                    continue
                
                # Sort candles by timestamp
                candles.sort(key=lambda x: x.timestamp)
                self.logger.info(f"Analyzing data from {candles[0].timestamp} to {candles[-1].timestamp}")
                self.logger.info(f"Total candles: {len(candles)}")
                
                # Process each candle with sufficient history
                processed_candles = 0
                signals_generated = 0
                
                self.logger.info("Processing candles...")
                
                for i in range(28, len(candles)):  # Need at least 28 candles for indicators
                    current_candle = candles[i]
                    current_time = current_candle.timestamp.time()
                    
                    # Check if in entry window
                    in_entry_window = self.strategy._is_in_entry_window(current_time)
                    
                    if in_entry_window:
                        processed_candles += 1
                        analysis_candles = candles[i-28:i+1]  # Last 28 candles + current
                        
                        # Get context candles for detailed logging
                        context_candles = self._get_context_candles(candles, i, 5)
                        
                        # Try to generate signal
                        signal = await self.strategy.analyze_symbol(symbol, analysis_candles, bypass_monday_check=True)
                        
                        if signal:
                            signals_generated += 1
                            self.logger.info(f"Signal #{signals_generated} for {symbol} at {current_candle.timestamp}")
                            
                            # Simulate trade outcome
                            future_candles = candles[i+1:i+51]  # Next 50 candles
                            outcome = self._simulate_trade_outcome(
                                current_candle, future_candles,
                                signal.entry_price, signal.stop_loss, signal.target, 
                                signal.trade_type.value
                            )
                            
                            # Create detailed trade record
                            # Calculate volume information
                            avg_volume = None
                            volume_ratio = None
                            if len(analysis_candles) >= 20:
                                volumes = [candle.volume for candle in analysis_candles[-20:]]
                                avg_volume = sum(volumes) / len(volumes)
                                volume_ratio = current_candle.volume / avg_volume if avg_volume > 0 else 0
                            
                            # Find swing levels for logging
                            swing_low = None
                            swing_high = None
                            try:
                                if signal.trade_type == "BUY" and len(analysis_candles) >= 3:
                                    # For BUY trades, find swing low
                                    swing_low_candle = self.strategy._find_swing_low(analysis_candles, len(analysis_candles) - 1)
                                    if swing_low_candle:
                                        swing_low = swing_low_candle.low
                                elif signal.trade_type == "SELL" and len(analysis_candles) >= 3:
                                    # For SELL trades, find swing high
                                    swing_high_candle = self.strategy._find_swing_high(analysis_candles, len(analysis_candles) - 1)
                                    if swing_high_candle:
                                        swing_high = swing_high_candle.high
                            except Exception as e:
                                self.logger.debug(f"Error finding swing levels for logging: {e}")
                            
                            # Calculate risk and reward amounts for detailed logging
                            risk_amount = abs(signal.entry_price - signal.initial_stop_loss)
                            reward_1_2 = abs(signal.target - signal.entry_price)
                            risk_reward_ratio = reward_1_2 / risk_amount if risk_amount > 0 else 0
                            
                            # Calculate all target levels for detailed logging
                            target_1_1 = signal.breakeven_price
                            target_1_3 = signal.target_1_3
                            target_1_4 = signal.target_1_4
                            
                            trade_record = {
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
                                "signal_direction": signal.direction.value,
                                "trade_type": signal.trade_type.value,
                                "entry_price": signal.entry_price,
                                "initial_stop_loss": signal.initial_stop_loss,
                                "current_stop_loss": signal.current_stop_loss,
                                "target_1_2": signal.target,  # This is the 1:2 target
                                "breakeven_price": signal.breakeven_price,  # This is the 1:1 target
                                "target_1_3": signal.target_1_3,
                                "target_1_4": signal.target_1_4,
                                "adx": signal.adx_value,
                                "ema": signal.ema_value,
                                "confidence": signal.confidence.value,
                                "average_true_range": signal.average_true_range,  # ATR data
                                "signal_true_range": signal.signal_true_range,    # ATR data
                                "atr_filter_result": signal.signal_true_range <= (signal.average_true_range * 2) if signal.average_true_range > 0 else True,  # ATR filter result
                                "trailing_stop_levels": signal.trailing_stop_levels,  # Trailing stop levels
                                "risk_amount": risk_amount,
                                "reward_1_2": reward_1_2,
                                "risk_reward_ratio": risk_reward_ratio,
                                "entry_candle_volume": current_candle.volume,  # Volume data
                                "average_volume_20": avg_volume,  # Average volume data
                                "volume_ratio": volume_ratio,  # Volume ratio data
                                "swing_low": swing_low,  # Swing low for BUY trades
                                "swing_high": swing_high,  # Swing high for SELL trades
                                "stop_loss_method": "1.5x_ATR",  # Updated stop loss calculation method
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
                                "outcome": outcome["outcome"],
                                "hit_price": outcome["hit_price"],
                                "hit_time": outcome["hit_time"].isoformat() if outcome["hit_time"] else None,
                                "candles_to_result": outcome["candles_to_result"],
                                "trailing_stop_moved": outcome.get("trailing_stop_moved", None)
                            }
                            
                            # Add to appropriate list based on outcome
                            if outcome["profit_level"] in ["PROFIT_1_2", "PROFIT_1_3", "PROFIT_1_4"]:
                                self.successful_trades.append(trade_record)
                            else:
                                self.failed_trades.append(trade_record)
                        else:
                            # No signal generated - log detailed information
                            ema_value = self.strategy._calculate_ema(analysis_candles)
                            adx_value = self.strategy._calculate_adx(analysis_candles)
                            
                            # Check why no signal was generated
                            is_definitive = self.strategy._is_definitive_candle(current_candle)
                            trap_direction = self.strategy._detect_ema_trap(analysis_candles, ema_value) if ema_value else None
                            
                            # Perform context safety checks to get detailed logging
                            is_context_safe = True
                            average_true_range = 0.0
                            signal_true_range = 0.0
                            # Always perform context safety checks to get detailed logging, regardless of ADX validity
                            if ema_value and len(analysis_candles) >= 21:
                                is_context_safe, average_true_range, signal_true_range = self.strategy._is_context_safe(analysis_candles, trap_direction)
                            
                            # Log detailed information about why no signal was generated
                            self.logger.debug(f"No signal generated for {symbol} at {current_candle.timestamp}")
                            self.logger.debug(f"  EMA Value: {ema_value}")
                            self.logger.debug(f"  ADX Value: {adx_value}")
                            self.logger.debug(f"  ADX Valid: {self.strategy._is_adx_valid(adx_value) if adx_value else False}")
                            self.logger.debug(f"  Is Definitive Candle: {is_definitive}")
                            self.logger.debug(f"  Trap Direction: {trap_direction}")
                            self.logger.debug(f"  Is Context Safe: {is_context_safe}")
                            self.logger.debug(f"  Average True Range: {average_true_range}")
                            self.logger.debug(f"  Signal True Range: {signal_true_range}")
                            self.logger.debug(f"  ATR Filter Result: {signal_true_range <= (average_true_range * 2) if average_true_range > 0 else True}")
                            self.logger.debug(f"  Entry Candle Volume: {current_candle.volume}")
                            
                            # Calculate average volume for logging
                            if len(analysis_candles) >= 20:
                                volumes = [candle.volume for candle in analysis_candles[-20:]]
                                avg_volume = sum(volumes) / len(volumes)
                                volume_ratio = current_candle.volume / avg_volume if avg_volume > 0 else 0
                                self.logger.debug(f"  Average Volume (20 candles): {avg_volume}")
                                self.logger.debug(f"  Volume Ratio: {volume_ratio}")
                                self.logger.debug(f"  Volume Valid: {volume_ratio >= 1.5}")
                            
                            # Calculate additional trap detection details
                            ema_cross_count = 0
                            if len(analysis_candles) >= 16:
                                # Count EMA crossings for detailed logging
                                try:
                                    close_prices = [float(candle.close) for candle in analysis_candles[-16:]]
                                    ema_values = [self.strategy._calculate_ema(analysis_candles[:i+1]) for i in range(15, len(analysis_candles))]
                                    valid_ema = [ema for ema in ema_values if ema is not None]
                                    if len(valid_ema) > 1:
                                        price_positions = []
                                        for i, ema in enumerate(valid_ema):
                                            if i < len(close_prices):
                                                price_positions.append(1 if close_prices[i+1] > ema else -1 if close_prices[i+1] < ema else 0)
                                        position_changes = [price_positions[i] != price_positions[i-1] for i in range(1, len(price_positions))]
                                        ema_cross_count = sum(position_changes)
                                except Exception as e:
                                    self.logger.debug(f"Error calculating EMA crosses for logging: {e}")
                            
                            no_signal_record = {
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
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
                                "ema": ema_value,
                                "adx": adx_value,
                                "adx_valid": self.strategy._is_adx_valid(adx_value) if adx_value else False,
                                "is_definitive": is_definitive,
                                "trap_direction": trap_direction.value if trap_direction else None,
                                "in_entry_window": True,
                                "is_context_safe": is_context_safe,
                                "ema_clean": self.strategy._check_ema_cleanliness(analysis_candles) if len(analysis_candles) >= 16 else True,
                                "ema_cross_count": ema_cross_count,
                                "average_true_range": average_true_range,
                                "signal_true_range": signal_true_range,
                                "atr_filter_result": signal_true_range <= (average_true_range * 2) if average_true_range > 0 else True,
                                "entry_candle_volume": current_candle.volume,  # Volume data
                                "average_volume_20": avg_volume if 'avg_volume' in locals() else None,  # Average volume data
                                "volume_ratio": volume_ratio if 'volume_ratio' in locals() else None,  # Volume ratio data
                                "volume_valid": 1.5 <= volume_ratio <= 3.0 if 'volume_ratio' in locals() and volume_ratio else False  # Volume validation result
                            }
                            
                            self.no_signals.append(no_signal_record)
                
                self.logger.info(f"Results for {symbol}:")
                self.logger.info(f"  Total candles processed: {processed_candles}")
                self.logger.info(f"  Signals generated: {signals_generated}")
            
            self.logger.info("=== YEARLY ANALYSIS RESULTS (ALL STOCKS) ===")
            self.logger.info(f"Successful trades (target hit): {len(self.successful_trades)}")
            self.logger.info(f"Failed trades (stop loss hit or time expired): {len(self.failed_trades)}")
            self.logger.info(f"No signals generated: {len(self.no_signals)}")
            
            # Save detailed results
            self._save_detailed_results()
            
        except Exception as e:
            self.logger.error("Error in yearly analysis", error=str(e))
            import traceback
            self.logger.error("Traceback", traceback=traceback.format_exc())
    
    def _save_detailed_results(self):
        """Save detailed results to CSV and JSON files for AI analysis"""
        try:
            # Save successful trades
            if self.successful_trades:
                successful_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_direction": trade["signal_direction"],
                        "trade_type": trade["trade_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "current_stop_loss": trade["current_stop_loss"],
                        "target_1_2": trade["target_1_2"],
                        "breakeven_price": trade["breakeven_price"],
                        "target_1_3": trade["target_1_3"],
                        "target_1_4": trade["target_1_4"],
                        "adx": trade["adx"],
                        "ema": trade["ema"],
                        "confidence": trade["confidence"],
                        "average_true_range": trade["average_true_range"],  # ATR data
                        "signal_true_range": trade["signal_true_range"],    # ATR data
                        "atr_filter_result": trade["atr_filter_result"],    # ATR filter result
                        "risk_amount": trade["risk_amount"],
                        "reward_1_2": trade["reward_1_2"],
                        "risk_reward_ratio": trade["risk_reward_ratio"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],  # Add volume data
                        "average_volume_20": trade["average_volume_20"] if "average_volume_20" in trade else None,  # Add average volume data
                        "volume_ratio": trade["volume_ratio"] if "volume_ratio" in trade else None,  # Add volume ratio data
                        "swing_low": trade["swing_low"] if "swing_low" in trade else None,  # Add swing low data
                        "swing_high": trade["swing_high"] if "swing_high" in trade else None,  # Add swing high data
                        "stop_loss_method": trade["stop_loss_method"] if "stop_loss_method" in trade else None,  # Add stop loss method
                        "outcome": trade["outcome"],
                        "hit_price": trade["hit_price"],
                        "hit_time": trade["hit_time"],
                        "candles_to_result": trade["candles_to_result"],
                        "trailing_stop_moved": trade["trailing_stop_moved"]
                    }
                    for trade in self.successful_trades
                ])
                successful_df.to_csv("successful_trades.csv", index=False)
                self.logger.info(f"Saved {len(self.successful_trades)} successful trades to successful_trades.csv")
            
            # Save failed trades
            if self.failed_trades:
                failed_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_direction": trade["signal_direction"],
                        "trade_type": trade["trade_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "current_stop_loss": trade["current_stop_loss"],
                        "target_1_2": trade["target_1_2"],
                        "breakeven_price": trade["breakeven_price"],
                        "target_1_3": trade["target_1_3"],
                        "target_1_4": trade["target_1_4"],
                        "adx": trade["adx"],
                        "ema": trade["ema"],
                        "confidence": trade["confidence"],
                        "average_true_range": trade["average_true_range"],  # ATR data
                        "signal_true_range": trade["signal_true_range"],    # ATR data
                        "atr_filter_result": trade["atr_filter_result"],    # ATR filter result
                        "risk_amount": trade["risk_amount"],
                        "reward_1_2": trade["reward_1_2"],
                        "risk_reward_ratio": trade["risk_reward_ratio"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],  # Add volume data
                        "average_volume_20": trade["average_volume_20"] if "average_volume_20" in trade else None,  # Add average volume data
                        "volume_ratio": trade["volume_ratio"] if "volume_ratio" in trade else None,  # Add volume ratio data
                        "swing_low": trade["swing_low"] if "swing_low" in trade else None,  # Add swing low data
                        "swing_high": trade["swing_high"] if "swing_high" in trade else None,  # Add swing high data
                        "stop_loss_method": trade["stop_loss_method"] if "stop_loss_method" in trade else None,  # Add stop loss method
                        "outcome": trade["outcome"],
                        "hit_price": trade["hit_price"],
                        "hit_time": trade["hit_time"],
                        "candles_to_result": trade["candles_to_result"],
                        "trailing_stop_moved": trade["trailing_stop_moved"]
                    }
                    for trade in self.failed_trades
                ])
                failed_df.to_csv("failed_trades.csv", index=False)
                self.logger.info(f"Saved {len(self.failed_trades)} failed trades to failed_trades.csv")
            
            # Save no signals data
            if self.no_signals:
                no_signals_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "ema": trade["ema"],
                        "adx": trade["adx"],
                        "adx_valid": trade["adx_valid"],
                        "is_definitive": trade["is_definitive"],
                        "trap_direction": trade["trap_direction"],
                        "is_context_safe": trade["is_context_safe"],
                        "ema_clean": trade["ema_clean"],
                        "ema_cross_count": trade["ema_cross_count"],
                        "average_true_range": trade["average_true_range"],
                        "signal_true_range": trade["signal_true_range"],
                        "atr_filter_result": trade["atr_filter_result"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],  # Add volume data
                        "average_volume_20": trade["average_volume_20"],  # Add average volume data
                        "volume_ratio": trade["volume_ratio"],  # Add volume ratio data
                        "volume_valid": trade["volume_valid"]  # Add volume validation result
                    }
                    for trade in self.no_signals
                ])
                no_signals_df.to_csv("no_signals.csv", index=False)
                self.logger.info(f"Saved {len(self.no_signals)} no-signal instances to no_signals.csv")
            
            # Save full detailed data to JSON
            full_analysis = {
                "successful_trades": self.successful_trades,
                "failed_trades": self.failed_trades,
                "no_signals": self.no_signals
            }
            
            with open("yearly_analysis.json", "w") as f:
                json.dump(full_analysis, f, indent=2)
            self.logger.info(f"Saved full analysis to yearly_analysis.json")
            
        except Exception as e:
            self.logger.error("Error saving results", error=str(e))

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

async def run_yearly_analysis(start_date: str, end_date: str):
    """Run yearly analysis for NIFTY 50 stocks"""
    try:
        # Create analyzer
        analyzer = YearlyPerformanceAnalyzer()
        
        # Run yearly analysis for NIFTY 50 stocks
        logger.info("Running yearly performance analysis for NIFTY 50 stocks...")
        await analyzer.analyze_yearly_performance(start_date, end_date)
        
        return True
            
    except Exception as e:
        logger.error("Error running yearly analysis for NIFTY 50 stocks", error=str(e))
        return False

async def main():
    parser = argparse.ArgumentParser(description="Yearly Analysis for the EMA Trap Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    logger.info("Starting yearly EMA Trap Strategy analysis")
    logger.info("Date range", start_date=args.start_date, end_date=args.end_date)
    
    # Initialize Zerodha integration
    zerodha_initialized = await initialize_zerodha()
    if not zerodha_initialized:
        logger.warning("Zerodha integration is required for this analysis")
        return
    
    # Run yearly analysis for NIFTY 50 stocks
    success = await run_yearly_analysis(args.start_date, args.end_date)
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
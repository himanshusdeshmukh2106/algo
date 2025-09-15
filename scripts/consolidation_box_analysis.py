#!/usr/bin/env python3
"""
Consolidation Box Strategy Analysis Script
Analyzes a full year of NIFTY 50 stock data using the consolidation box strategy and logs detailed information for AI analysis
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

from app.strategies.consolidation_breakout import ConsolidationBreakoutStrategy
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class ConsolidationBoxAnalyzer:
    """Analyzer for consolidation box strategy performance"""
    
    def __init__(self):
        self.strategy = ConsolidationBreakoutStrategy()
        self.successful_trades = []
        self.failed_trades = []
        self.no_signals = []
        # Focus on RELIANCE stock for this analysis
        self.nifty50_stocks = ["RELIANCE"]
        self.logger = get_logger(__name__)
    
    async def fetch_chunk_data(self, symbol: str, start_date: datetime, end_date: datetime, interval: str = "minute") -> List[CandleDataSchema]:
        """Fetch historical data chunk from Zerodha (max 60 days to comply with API limits)"""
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
        """Fetch a full year of 1-minute data from Zerodha in 60-day chunks (API limit)"""
        try:
            all_candles = []
            current_start = start_date
            
            while current_start < end_date:
                # Calculate end date for this chunk (max 60 days to comply with Zerodha API limits)
                current_end = min(current_start + timedelta(days=59), end_date)  # Using 59 days to ensure we're under the 60-day limit
                
                # Fetch this chunk
                chunk_candles = await self.fetch_chunk_data(symbol, current_start, current_end, "minute")
                all_candles.extend(chunk_candles)
                
                # Move to next chunk
                # If we've reached the end date, break
                if current_end >= end_date:
                    break
                # Otherwise, move to the next day
                current_start = current_end + timedelta(days=1)
            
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
                self.logger.info(f"=== ANALYZING {symbol} WITH CONSOLIDATION BOX STRATEGY ===")
                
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
                
                # We need to process 1-minute candles starting from 9:18 AM
                for i in range(50, len(candles)):  # Need at least 50 candles for robust ADX calculation
                    current_candle = candles[i]
                    current_time = current_candle.timestamp.time()
                    
                    # Check if in entry window (9:18 AM to 10:30 AM)
                    if self.strategy.trading_start_time <= current_time <= self.strategy.strategy_end_time:
                        processed_candles += 1
                        analysis_candles = candles[i-49:i+1]  # Last 50 candles for analysis
                        
                        # Get context candles for detailed logging
                        context_candles = self._get_context_candles(candles, i, 5)
                        
                        # Try to generate signal
                        signal = await self.strategy.analyze_symbol(symbol, analysis_candles)
                        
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
                            
                            # Calculate risk and reward amounts for detailed logging
                            risk_amount = abs(signal.entry_price - signal.stop_loss)
                            reward_1_2 = abs(signal.target - signal.entry_price)
                            risk_reward_ratio = reward_1_2 / risk_amount if risk_amount > 0 else 0
                            
                            # Calculate all target levels for detailed logging
                            target_1_1 = signal.breakeven_price
                            target_1_3 = signal.extended_target if hasattr(signal, 'extended_target') else signal.entry_price + (risk_amount * 3) if signal.trade_type == "BUY" else signal.entry_price - (risk_amount * 3)
                            target_1_4 = signal.entry_price + (risk_amount * 4) if signal.trade_type == "BUY" else signal.entry_price - (risk_amount * 4)
                            
                            # Get consolidation box details
                            box_height = signal.consolidation_box.box_height
                            resistance_level = signal.consolidation_box.resistance_level
                            support_level = signal.consolidation_box.support_level
                            avg_body_percent = signal.consolidation_box.avg_body_percent
                            
                            # Get swing reference if available
                            swing_price = signal.swing_reference.price if signal.swing_reference else None
                            
                            trade_record = {
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
                                "signal_direction": signal.direction.value,
                                "trade_type": signal.trade_type.value,
                                "entry_type": signal.entry_type.value,
                                "entry_price": signal.entry_price,
                                "initial_stop_loss": signal.initial_stop_loss if hasattr(signal, 'initial_stop_loss') else signal.stop_loss,
                                "current_stop_loss": signal.stop_loss,
                                "target_1_2": signal.target,  # This is the 1:2 target
                                "breakeven_price": signal.breakeven_price,  # This is the 1:1 target
                                "target_1_3": target_1_3,
                                "target_1_4": target_1_4,
                                "adx": signal.adx_value,
                                "confidence": signal.confidence.value,
                                "risk_amount": risk_amount,
                                "reward_1_2": reward_1_2,
                                "risk_reward_ratio": risk_reward_ratio,
                                "entry_candle_volume": current_candle.volume,  # Volume data
                                "average_volume_20": avg_volume,  # Average volume data
                                "volume_ratio": volume_ratio,  # Volume ratio data
                                "box_height": box_height,
                                "resistance_level": resistance_level,
                                "support_level": support_level,
                                "avg_body_percent": avg_body_percent,
                                "swing_reference": swing_price,
                                "stop_loss_buffer": self.strategy.stop_loss_buffer,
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
                            adx_value = self.strategy._calculate_adx(analysis_candles)
                            
                            # Log detailed consolidation box detection process
                            self.logger.debug(f"=== CONSOLIDATION BOX DETECTION ANALYSIS FOR {symbol} AT {current_candle.timestamp} ===")
                            self.logger.debug(f"Checking for consolidation pattern starting from 9:18 AM")
                            
                            # Find eligible candles from 9:18 AM onwards
                            eligible_candles = []
                            for candle in analysis_candles[-15:]:  # Check last 15 candles for patterns
                                candle_time = candle.timestamp.time()
                                if candle_time >= self.strategy.trading_start_time:
                                    eligible_candles.append(candle)
                            
                            self.logger.debug(f"Found {len(eligible_candles)} eligible candles from 9:18 AM onwards")
                            
                            if len(eligible_candles) < self.strategy.consolidation_candles:
                                self.logger.debug(f"Insufficient eligible candles for consolidation pattern detection")
                                self.logger.debug(f"Required: {self.strategy.consolidation_candles}, Available: {len(eligible_candles)}")
                            else:
                                # Check the last 3 eligible candles for consolidation pattern
                                consolidation_candles = eligible_candles[-self.strategy.consolidation_candles:]
                                self.logger.debug(f"Analyzing last {len(consolidation_candles)} eligible candles for consolidation pattern")
                                
                                # Log each candle's details
                                for i, candle in enumerate(consolidation_candles):
                                    body_size = abs(candle.close - candle.open)
                                    stock_price = candle.close
                                    body_percent = body_size / stock_price if stock_price > 0 else 0
                                    
                                    self.logger.debug(f"  Candle {i+1}: {candle.timestamp.strftime('%H:%M:%S')} - "
                                                     f"O:{candle.open:.2f}, H:{candle.high:.2f}, L:{candle.low:.2f}, C:{candle.close:.2f} - "
                                                     f"Body Size: {body_size:.4f} ({body_percent*100:.3f}%)")
                                
                                # Validate body size for each candle (≤ 0.05%)
                                valid_candles = []
                                total_body_percent = 0.0
                                
                                for i, candle in enumerate(consolidation_candles):
                                    body_size = abs(candle.close - candle.open)
                                    stock_price = candle.close  # Use closing price as reference
                                    body_percent = body_size / stock_price if stock_price > 0 else 0
                                    
                                    # Check if body size is ≤ 0.05% (corrected specification)
                                    if body_percent <= self.strategy.body_size_threshold:
                                        valid_candles.append(candle)
                                        total_body_percent += body_percent
                                        self.logger.debug(f"  ✓ Valid consolidation candle {i+1} - "
                                                         f"Body {body_percent*100:.3f}% ≤ {self.strategy.body_size_threshold*100:.3f}% threshold")
                                    else:
                                        self.logger.debug(f"  ✗ Invalid consolidation candle {i+1} - "
                                                         f"Body {body_percent*100:.3f}% > {self.strategy.body_size_threshold*100:.3f}% threshold")
                                
                                if len(valid_candles) == self.strategy.consolidation_candles:
                                    # All 3 candles are valid, create consolidation box
                                    resistance_level = max(candle.high for candle in valid_candles)
                                    support_level = min(candle.low for candle in valid_candles)
                                    avg_body_percent = total_body_percent / len(valid_candles)
                                    box_height = resistance_level - support_level
                                    
                                    self.logger.debug(f"Consolidation box formation criteria met:")
                                    self.logger.debug(f"  Resistance Level (highest high): {resistance_level:.2f}")
                                    self.logger.debug(f"  Support Level (lowest low): {support_level:.2f}")
                                    self.logger.debug(f"  Box Height: {box_height:.4f}")
                                    self.logger.debug(f"  Average Body Percent: {avg_body_percent*100:.3f}%")
                                else:
                                    self.logger.debug(f"Consolidation pattern not formed - "
                                                     f"{len(valid_candles)}/{self.strategy.consolidation_candles} candles meet body size criteria")
                            
                            # Check for consolidation pattern using strategy method
                            consolidation_box = await self.strategy._detect_consolidation_pattern(symbol, analysis_candles)
                            
                            # Log detailed information about why no signal was generated
                            self.logger.debug(f"No signal generated for {symbol} at {current_candle.timestamp}")
                            self.logger.debug(f"  ADX Value: {adx_value}")
                            self.logger.debug(f"  ADX Valid: {self.strategy._is_adx_valid(adx_value) if adx_value else False}")
                            self.logger.debug(f"  Consolidation Box Found: {consolidation_box is not None and consolidation_box.is_valid}")
                            
                            if consolidation_box and consolidation_box.is_valid:
                                self.logger.debug(f"  Box Resistance: {consolidation_box.resistance_level}")
                                self.logger.debug(f"  Box Support: {consolidation_box.support_level}")
                                self.logger.debug(f"  Box Height: {consolidation_box.box_height}")
                                self.logger.debug(f"  Avg Body Percent: {consolidation_box.avg_body_percent}")
                            
                            # Calculate average volume for logging
                            if len(analysis_candles) >= 20:
                                volumes = [candle.volume for candle in analysis_candles[-20:]]
                                avg_volume = sum(volumes) / len(volumes)
                                volume_ratio = current_candle.volume / avg_volume if avg_volume > 0 else 0
                                self.logger.debug(f"  Average Volume (20 candles): {avg_volume}")
                                self.logger.debug(f"  Volume Ratio: {volume_ratio}")
                            
                            no_signal_record = {
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
                                "adx": adx_value,
                                "adx_valid": self.strategy._is_adx_valid(adx_value) if adx_value else False,
                                "consolidation_box_found": consolidation_box is not None and consolidation_box.is_valid,
                                "box_details": {
                                    "resistance": consolidation_box.resistance_level if consolidation_box and consolidation_box.is_valid else None,
                                    "support": consolidation_box.support_level if consolidation_box and consolidation_box.is_valid else None,
                                    "height": consolidation_box.box_height if consolidation_box and consolidation_box.is_valid else None,
                                    "avg_body_percent": consolidation_box.avg_body_percent if consolidation_box and consolidation_box.is_valid else None
                                } if consolidation_box else None,
                                "entry_candle_volume": current_candle.volume,  # Volume data
                                "average_volume_20": avg_volume if 'avg_volume' in locals() else None,  # Average volume data
                                "volume_ratio": volume_ratio if 'volume_ratio' in locals() else None,  # Volume ratio data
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
                        "entry_type": trade["entry_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "current_stop_loss": trade["current_stop_loss"],
                        "target_1_2": trade["target_1_2"],
                        "breakeven_price": trade["breakeven_price"],
                        "target_1_3": trade["target_1_3"],
                        "target_1_4": trade["target_1_4"],
                        "adx": trade["adx"],
                        "confidence": trade["confidence"],
                        "risk_amount": trade["risk_amount"],
                        "reward_1_2": trade["reward_1_2"],
                        "risk_reward_ratio": trade["risk_reward_ratio"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],  # Add volume data
                        "average_volume_20": trade["average_volume_20"] if "average_volume_20" in trade else None,  # Add average volume data
                        "volume_ratio": trade["volume_ratio"] if "volume_ratio" in trade else None,  # Add volume ratio data
                        "box_height": trade["box_height"],
                        "resistance_level": trade["resistance_level"],
                        "support_level": trade["support_level"],
                        "avg_body_percent": trade["avg_body_percent"],
                        "swing_reference": trade["swing_reference"],
                        "outcome": trade["outcome"],
                        "hit_price": trade["hit_price"],
                        "hit_time": trade["hit_time"],
                        "candles_to_result": trade["candles_to_result"],
                        "trailing_stop_moved": trade["trailing_stop_moved"]
                    }
                    for trade in self.successful_trades
                ])
                successful_df.to_csv("successful_trades_consolidation.csv", index=False)
                self.logger.info(f"Saved {len(self.successful_trades)} successful trades to successful_trades_consolidation.csv")
            
            # Save failed trades
            if self.failed_trades:
                failed_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_direction": trade["signal_direction"],
                        "trade_type": trade["trade_type"],
                        "entry_type": trade["entry_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "current_stop_loss": trade["current_stop_loss"],
                        "target_1_2": trade["target_1_2"],
                        "breakeven_price": trade["breakeven_price"],
                        "target_1_3": trade["target_1_3"],
                        "target_1_4": trade["target_1_4"],
                        "adx": trade["adx"],
                        "confidence": trade["confidence"],
                        "risk_amount": trade["risk_amount"],
                        "reward_1_2": trade["reward_1_2"],
                        "risk_reward_ratio": trade["risk_reward_ratio"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],  # Add volume data
                        "average_volume_20": trade["average_volume_20"] if "average_volume_20" in trade else None,  # Add average volume data
                        "volume_ratio": trade["volume_ratio"] if "volume_ratio" in trade else None,  # Add volume ratio data
                        "box_height": trade["box_height"],
                        "resistance_level": trade["resistance_level"],
                        "support_level": trade["support_level"],
                        "avg_body_percent": trade["avg_body_percent"],
                        "swing_reference": trade["swing_reference"],
                        "outcome": trade["outcome"],
                        "hit_price": trade["hit_price"],
                        "hit_time": trade["hit_time"],
                        "candles_to_result": trade["candles_to_result"],
                        "trailing_stop_moved": trade["trailing_stop_moved"]
                    }
                    for trade in self.failed_trades
                ])
                failed_df.to_csv("failed_trades_consolidation.csv", index=False)
                self.logger.info(f"Saved {len(self.failed_trades)} failed trades to failed_trades_consolidation.csv")
            
            # Save no signals data
            if self.no_signals:
                no_signals_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "adx": trade["adx"],
                        "adx_valid": trade["adx_valid"],
                        "consolidation_box_found": trade["consolidation_box_found"],
                        "box_resistance": trade["box_details"]["resistance"] if trade["box_details"] else None,
                        "box_support": trade["box_details"]["support"] if trade["box_details"] else None,
                        "box_height": trade["box_details"]["height"] if trade["box_details"] else None,
                        "avg_body_percent": trade["box_details"]["avg_body_percent"] if trade["box_details"] else None,
                        "entry_candle_volume": trade["entry_candle"]["volume"] if "entry_candle" in trade and trade["entry_candle"] else None,  # Add volume data
                        "average_volume_20": trade["average_volume_20"] if "average_volume_20" in trade else None,  # Add average volume data
                        "volume_ratio": trade["volume_ratio"] if "volume_ratio" in trade else None,  # Add volume ratio data
                    }
                    for trade in self.no_signals
                ])
                no_signals_df.to_csv("no_signals_consolidation.csv", index=False)
                self.logger.info(f"Saved {len(self.no_signals)} no-signal instances to no_signals_consolidation.csv")
            
            # Save full detailed data to JSON
            full_analysis = {
                "successful_trades": self.successful_trades,
                "failed_trades": self.failed_trades,
                "no_signals": self.no_signals
            }
            
            with open("yearly_analysis_consolidation.json", "w") as f:
                json.dump(full_analysis, f, indent=2)
            self.logger.info(f"Saved full analysis to yearly_analysis_consolidation.json")
            
        except Exception as e:
            self.logger.error("Error saving results", error=str(e))
            import traceback
            self.logger.error("Traceback", traceback=traceback.format_exc())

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
        analyzer = ConsolidationBoxAnalyzer()
        
        # Run yearly analysis for NIFTY 50 stocks
        logger.info("Running yearly performance analysis for NIFTY 50 stocks with consolidation box strategy...")
        await analyzer.analyze_yearly_performance(start_date, end_date)
        
        return True
            
    except Exception as e:
        logger.error("Error running yearly analysis for NIFTY 50 stocks", error=str(e))
        return False

async def main():
    parser = argparse.ArgumentParser(description="Yearly Analysis for the Consolidation Box Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    logger.info("Starting yearly Consolidation Box Strategy analysis")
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
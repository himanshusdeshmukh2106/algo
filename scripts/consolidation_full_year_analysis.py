#!/usr/bin/env python3
"""
Full Year Analysis Script for the Consolidation Breakout Strategy (BREAKOUT-ONLY)

STRICT SIGNAL GENERATION:
- Signals are generated ONLY when ALL conditions are met
- No partial signals, no low confidence signals, no reversal entries
- Either generate a signal or don't - no in-between states

Required Conditions for Signal Generation:
1. Consolidation Pattern: 3 candles with body ≤ 0.05% of stock price
2. Breakout Detection: Candle closes above/below consolidation box
3. ADX Validation: ADX(14) between 21-45
4. Volume Conviction: Breakout volume > 1.5x 20-period MA
5. RSI Filter: BUY needs RSI > 50, SELL needs RSI < 50
6. RSI Range: RSI must be between 30-70 (not oversold/overbought)
7. Time Window: 9:18 AM to 10:30 AM
8. ATR Validation: Valid ATR for risk management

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

from app.strategies.consolidation_breakout import ConsolidationBreakoutStrategy
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class ConsolidationYearlyPerformanceAnalyzer:
    """Analyzer for yearly Consolidation Breakout strategy performance"""
    
    def __init__(self):
        self.strategy = ConsolidationBreakoutStrategy()
        self.successful_trades = []
        self.failed_trades = []
        self.no_signals = []
        # Focus on RELIANCE stock only for targeted analysis
        self.nifty50_stocks = ["RELIANCE"]
        self.logger = get_logger(__name__)
    
    async def fetch_chunk_data(self, symbol: str, start_date: datetime, end_date: datetime, interval: str = "minute") -> List[CandleDataSchema]:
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
        """Fetch a full year of 1-minute data from Zerodha in 100-day chunks"""
        try:
            all_candles = []
            current_start = start_date
            
            while current_start < end_date:
                # Calculate end date for this chunk (max 60 days for minute data)
                current_end = min(current_start + timedelta(days=60), end_date)
                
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
    
    def _get_context_candles(self, all_candles: List[CandleDataSchema], current_index: int, count: int = 10) -> List[CandleDataSchema]:
        """Get context candles for detailed logging"""
        start_index = max(0, current_index - count)
        end_index = current_index
        return all_candles[start_index:end_index]
    
    def _simulate_trade_outcome(self, entry_candle: CandleDataSchema, future_candles: List[CandleDataSchema], 
                               entry_price: float, stop_loss: float, target: float, trade_type: str) -> Dict[str, Any]:
        """Simulate trade outcome with trailing stop loss based on future price data"""
        if not future_candles:
            return {"outcome": "ONGOING", "hit_price": None, "hit_time": None, "candles_to_result": None}
        
        # Initialize trailing stop variables
        current_stop_loss = stop_loss
        risk_amount = abs(entry_price - stop_loss)
        target_state = "INITIAL"
        trailing_history = []
        
        # Calculate profit levels
        if trade_type == "BUY":
            profit_1_1 = entry_price + risk_amount
            profit_1_2 = entry_price + (risk_amount * 2)
            profit_1_3 = entry_price + (risk_amount * 3)
            profit_1_4 = entry_price + (risk_amount * 4)
            profit_1_5 = entry_price + (risk_amount * 5)
        else:
            profit_1_1 = entry_price - risk_amount
            profit_1_2 = entry_price - (risk_amount * 2)
            profit_1_3 = entry_price - (risk_amount * 3)
            profit_1_4 = entry_price - (risk_amount * 4)
            profit_1_5 = entry_price - (risk_amount * 5)
        
        # Monitor for up to 180 candles
        max_candles = min(180, len(future_candles))
        
        for i, candle in enumerate(future_candles[:max_candles]):
            current_price = candle.close
            
            # Check if stop loss is hit
            stop_loss_hit = False
            if trade_type == "BUY" and current_price <= current_stop_loss:
                stop_loss_hit = True
            elif trade_type == "SELL" and current_price >= current_stop_loss:
                stop_loss_hit = True
            
            if stop_loss_hit:
                return {
                    "outcome": "TRAILING_STOP_HIT",
                    "hit_price": current_stop_loss,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": target_state,
                    "trailing_history": trailing_history,
                    "final_profit_loss": current_stop_loss - entry_price if trade_type == "BUY" else entry_price - current_stop_loss
                }
            
            # Check for trailing stop updates
            trailing_update = None
            
            if target_state == "INITIAL":
                if (trade_type == "BUY" and current_price >= profit_1_1) or (trade_type == "SELL" and current_price <= profit_1_1):
                    current_stop_loss = entry_price
                    target_state = "BREAKEVEN"
                    trailing_update = "1:1 - Move to Breakeven"
            
            elif target_state == "BREAKEVEN":
                if (trade_type == "BUY" and current_price >= profit_1_2) or (trade_type == "SELL" and current_price <= profit_1_2):
                    current_stop_loss = profit_1_1
                    target_state = "TRAIL_1_2"
                    trailing_update = "1:2 - Move to 1:1"
            
            elif target_state == "TRAIL_1_2":
                if (trade_type == "BUY" and current_price >= profit_1_3) or (trade_type == "SELL" and current_price <= profit_1_3):
                    current_stop_loss = profit_1_2
                    target_state = "TRAIL_1_3"
                    trailing_update = "1:3 - Move to 1:2"
            
            elif target_state == "TRAIL_1_3":
                if (trade_type == "BUY" and current_price >= profit_1_4) or (trade_type == "SELL" and current_price <= profit_1_4):
                    current_stop_loss = profit_1_3
                    target_state = "TRAIL_1_4"
                    trailing_update = "1:4 - Move to 1:3"
            
            elif target_state == "TRAIL_1_4":
                if (trade_type == "BUY" and current_price >= profit_1_5) or (trade_type == "SELL" and current_price <= profit_1_5):
                    current_stop_loss = profit_1_4
                    target_state = "TRAIL_1_5"
                    trailing_update = "1:5 - Move to 1:4"
            
            # Record trailing update
            if trailing_update:
                trailing_history.append({
                    "candle_index": i + 1,
                    "timestamp": candle.timestamp.isoformat(),
                    "price": current_price,
                    "new_stop_loss": current_stop_loss,
                    "update_description": trailing_update
                })
                
                self.logger.info(f"Trailing stop updated: {trailing_update} at candle {i+1}, price: {current_price:.2f}, new stop: {current_stop_loss:.2f}")
        
        # If we reach here, neither stop loss nor target was hit within 180 candles
        final_candle = future_candles[max_candles-1] if max_candles > 0 else future_candles[-1]
        final_profit_loss = current_stop_loss - entry_price if trade_type == "BUY" else entry_price - current_stop_loss
        
        return {
            "outcome": "TIME_EXPIRED",
            "hit_price": final_candle.close,
            "hit_time": final_candle.timestamp,
            "candles_to_result": max_candles,
            "profit_level": target_state,
            "trailing_history": trailing_history,
            "final_profit_loss": final_profit_loss
        }
    
    async def _analyze_consolidation_details(self, symbol: str, candles: List[CandleDataSchema], current_index: int) -> Dict[str, Any]:
        """Analyze consolidation pattern details for logging"""
        try:
            analysis_candles = candles[max(0, current_index-50):current_index+1]
            consolidation_box = await self.strategy._detect_consolidation_pattern(symbol, analysis_candles)
            
            if consolidation_box:
                box_range = consolidation_box.resistance_level - consolidation_box.support_level
                current_candle = candles[current_index]
                return {
                    "consolidation_detected": True,
                    "box_high": consolidation_box.resistance_level,
                    "box_low": consolidation_box.support_level,
                    "box_range": box_range,
                    "consolidation_length": consolidation_box.candle_count,
                    "distance_to_high": abs(current_candle.close - consolidation_box.resistance_level),
                    "distance_to_low": abs(current_candle.close - consolidation_box.support_level),
                    "avg_body_percent": consolidation_box.avg_body_percent * 100,  # Convert to percentage
                    "box_height": consolidation_box.box_height
                }
            else:
                return {"consolidation_detected": False, "box_high": None, "box_low": None}
        except Exception as e:
            return {"consolidation_detected": False, "analysis_error": str(e)}
    
    def _analyze_adx_details(self, candles: List[CandleDataSchema]) -> Dict[str, Any]:
        """Analyze ADX details for logging"""
        try:
            adx_value = self.strategy._calculate_adx(candles)
            if adx_value and adx_value > 0:
                return {
                    "adx_value": adx_value,
                    "adx_valid": adx_value >= 21,
                    "trend_strength": "Strong" if adx_value >= 30 else "Moderate" if adx_value >= 21 else "Weak"
                }
            else:
                return {"adx_value": None, "adx_valid": False, "trend_strength": "Unknown"}
        except Exception as e:
            return {"adx_value": None, "analysis_error": str(e)}
    
    def _analyze_rsi_details(self, candles: List[CandleDataSchema]) -> Dict[str, Any]:
        """Analyze RSI details for logging"""
        try:
            rsi_value = self.strategy._calculate_rsi(candles)
            if rsi_value and rsi_value > 0:
                return {
                    "rsi_value": rsi_value,
                    "rsi_condition": "Bullish" if rsi_value > 50 else "Bearish",
                    "rsi_strength": "Overbought" if rsi_value >= 70 else "Oversold" if rsi_value <= 30 else "Neutral"
                }
            else:
                return {"rsi_value": None, "rsi_condition": "Unknown", "rsi_strength": "Unknown"}
        except Exception as e:
            return {"rsi_value": None, "analysis_error": str(e)}
    
    def _analyze_volume_details(self, breakout_candle: CandleDataSchema, candles: List[CandleDataSchema]) -> Dict[str, Any]:
        """Analyze volume conviction details for logging"""
        try:
            volume_ma = self.strategy._calculate_volume_ma(candles, 20)
            volume_conviction = self.strategy._check_volume_conviction(breakout_candle, candles)
            
            if volume_ma and volume_ma > 0:
                volume_ratio = breakout_candle.volume / volume_ma
                return {
                    "volume_ma_20": volume_ma,
                    "breakout_volume": breakout_candle.volume,
                    "volume_ratio": volume_ratio,
                    "volume_conviction": volume_conviction,
                    "volume_strength": "High" if volume_ratio >= 2.0 else "Moderate" if volume_ratio >= 1.5 else "Low"
                }
            else:
                return {
                    "volume_ma_20": None,
                    "breakout_volume": breakout_candle.volume,
                    "volume_ratio": None,
                    "volume_conviction": False,
                    "volume_strength": "Unknown"
                }
        except Exception as e:
            return {"volume_analysis_error": str(e)}
    
    async def analyze_yearly_performance(self, start_date: str, end_date: str):
        """Analyze strategy performance over a year for multiple NIFTY 50 stocks"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Process each stock
            for symbol in self.nifty50_stocks:
                self.logger.info(f"=== ANALYZING {symbol} FOR CONSOLIDATION BREAKOUT STRATEGY ===")
                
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
                breakout_signals = 0
                # No reversal signals in breakout-only strategy
                reversal_signals = 0
                
                self.logger.info("Processing candles for consolidation breakout signals...")
                
                for i in range(50, len(candles)):  # Need at least 50 candles for pattern detection
                    current_candle = candles[i]
                    current_time = current_candle.timestamp.time()
                    
                    # Check if in trading window (9:18 AM to 10:30 AM for consolidation strategy)
                    in_trading_window = (current_time >= datetime.strptime("09:18", "%H:%M").time() and 
                                       current_time <= datetime.strptime("10:30", "%H:%M").time())
                    
                    if in_trading_window:
                        processed_candles += 1
                        analysis_candles = candles[max(0, i-50):i+1]  # Last 50 candles + current
                        
                        # Get context candles for detailed logging
                        context_candles = self._get_context_candles(candles, i, 10)
                        
                        # Analyze consolidation pattern details
                        consolidation_details = await self._analyze_consolidation_details(symbol, candles, i)
                        
                        # Analyze ADX details
                        adx_details = self._analyze_adx_details(analysis_candles)
                        
                        # Analyze RSI details
                        rsi_details = self._analyze_rsi_details(analysis_candles)
                        
                        # STRICT BREAKOUT-ONLY STRATEGY: Try to generate breakout signal
                        # All conditions must be met or no signal is generated
                        breakout_signal = await self.strategy.analyze_symbol(symbol, analysis_candles)
                        
                        # NO REVERSAL ENTRY CHECKING - BREAKOUT ONLY STRATEGY AS REQUESTED
                        reversal_signal = None
                        
                        if breakout_signal:
                            breakout_signals += 1
                            self.logger.info(f"BREAKOUT Signal #{breakout_signals} for {symbol} at {current_candle.timestamp}")
                            
                            # Analyze volume details for this breakout
                            volume_details = self._analyze_volume_details(current_candle, analysis_candles)
                            
                            # Simulate trade outcome
                            future_candles = candles[i+1:i+101]  # Next 100 candles
                            outcome = self._simulate_trade_outcome(
                                current_candle, future_candles,
                                breakout_signal.entry_price, breakout_signal.stop_loss, breakout_signal.target, 
                                breakout_signal.trade_type.value
                            )
                            
                            # Calculate risk and reward amounts for detailed logging
                            risk_amount = abs(breakout_signal.entry_price - breakout_signal.stop_loss)
                            reward_amount = abs(breakout_signal.target - breakout_signal.entry_price)
                            risk_reward_ratio = reward_amount / risk_amount if risk_amount > 0 else 0
                            
                            # Create detailed trade record with trailing stop information
                            trade_record = {
                                "signal_type": "BREAKOUT",
                                "symbol": symbol,
                                "timestamp": current_candle.timestamp.isoformat(),
                                "signal_direction": breakout_signal.direction.value,
                                "trade_type": breakout_signal.trade_type.value,
                                "entry_price": breakout_signal.entry_price,
                                "initial_stop_loss": breakout_signal.initial_stop_loss,
                                "initial_target": breakout_signal.target,
                                "confidence": breakout_signal.confidence.value,
                                "risk_amount": risk_amount,
                                "reward_amount": reward_amount,
                                "risk_reward_ratio": risk_reward_ratio,
                                "consolidation_details": consolidation_details,
                                "adx_details": adx_details,
                                "rsi_details": rsi_details,
                                "volume_details": volume_details,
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
                                # Trailing stop loss outcome
                                "outcome": outcome["outcome"],
                                "final_exit_price": outcome["hit_price"],
                                "exit_time": outcome["hit_time"].isoformat() if outcome["hit_time"] else None,
                                "candles_to_exit": outcome["candles_to_result"],
                                "final_trailing_level": outcome.get("profit_level", "INITIAL"),
                                "trailing_history": outcome.get("trailing_history", []),
                                "final_profit_loss": outcome.get("final_profit_loss", 0),
                                "is_profitable": outcome.get("final_profit_loss", 0) > 0
                            }
                            
                            # Add to appropriate list based on profitability (not just outcome)
                            if outcome.get("final_profit_loss", 0) > 0:
                                self.successful_trades.append(trade_record)
                                self.logger.info(f"Profitable trade: {outcome.get('final_profit_loss', 0):.2f} profit, exited at {outcome.get('profit_level', 'UNKNOWN')} trailing level")
                            else:
                                self.failed_trades.append(trade_record)
                                self.logger.info(f"Loss trade: {outcome.get('final_profit_loss', 0):.2f} loss, exited at {outcome.get('profit_level', 'UNKNOWN')} trailing level")
                        
                        # elif reversal_signal:
                        #     reversal_signals += 1
                        #     self.logger.info(f"REVERSAL Signal #{reversal_signals} for {symbol} at {current_candle.timestamp}")
                        #     
                        #     # Create reversal signal record from BreakoutSignal object
                        #     trade_record = {
                        #         "signal_type": "REVERSAL",
                        #         "symbol": symbol,
                        #         "timestamp": current_candle.timestamp.isoformat(),
                        #         "signal_direction": reversal_signal.direction.value,
                        #         "trade_type": reversal_signal.trade_type.value,
                        #         "entry_price": reversal_signal.entry_price,
                        #         "initial_stop_loss": reversal_signal.initial_stop_loss,
                        #         "initial_target": reversal_signal.initial_target,
                        #         "stop_loss": reversal_signal.stop_loss,
                        #         "target": reversal_signal.target,
                        #         "confidence": reversal_signal.confidence.value,
                        #         "consolidation_details": consolidation_details,
                        #         "adx_details": adx_details,
                        #         "entry_candle": {
                        #             "timestamp": current_candle.timestamp.isoformat(),
                        #             "open": current_candle.open,
                        #             "high": current_candle.high,
                        #             "low": current_candle.low,
                        #             "close": current_candle.close,
                        #             "volume": current_candle.volume
                        #         }
                        #     }
                        #     
                        #     # Add reversal signals to successful trades for analysis
                        #     self.successful_trades.append(trade_record)
                        
                        else:
                            # NO SIGNAL GENERATED - All conditions were NOT met
                            # Log detailed information for debugging why no signal was generated
                            candle_above_box = False
                            candle_below_box = False
                            breakout_detected = False
                            adx_sufficient = adx_details.get("adx_valid", False)
                            volume_conviction_met = False
                            rsi_condition_met = False
                            
                            # Debug logging for each condition
                            logger.debug(f"Analyzing why no signal for {symbol} at {current_candle.timestamp}")
                            
                            if consolidation_details.get("consolidation_detected"):
                                box_high = consolidation_details["box_high"]
                                box_low = consolidation_details["box_low"]
                                
                                candle_above_box = current_candle.close > box_high
                                candle_below_box = current_candle.close < box_low
                                breakout_detected = candle_above_box or candle_below_box
                                
                                # Check volume conviction
                                volume_conviction_met = self.strategy._check_volume_conviction(current_candle, analysis_candles)
                                
                                # Check RSI condition based on potential trade direction
                                rsi_value = rsi_details.get("rsi_value", 0)
                                rsi_in_range = 30 <= rsi_value <= 70 if rsi_value > 0 else False
                                if candle_above_box:
                                    rsi_condition_met = rsi_value > 50 and rsi_in_range  # BUY signal needs RSI > 50 AND in range
                                elif candle_below_box:
                                    rsi_condition_met = rsi_value < 50 and rsi_in_range  # SELL signal needs RSI < 50 AND in range
                                else:
                                    rsi_condition_met = rsi_in_range
                                
                                logger.debug(f"Condition Analysis for {symbol}:")
                                logger.debug(f"  Consolidation: {consolidation_details.get('consolidation_detected', False)}")
                                logger.debug(f"  Breakout: {breakout_detected} (above: {candle_above_box}, below: {candle_below_box})")
                                logger.debug(f"  ADX: {adx_details.get('adx_value', 'N/A')} (valid: {adx_sufficient})")
                                logger.debug(f"  Volume conviction: {volume_conviction_met}")
                                logger.debug(f"  RSI condition: {rsi_condition_met} (RSI: {rsi_value}, in range 30-70: {locals().get('rsi_in_range', False)})")
                            else:
                                logger.debug(f"No consolidation pattern detected for {symbol} at {current_candle.timestamp}")
                            
                            # Store no-signal record with detailed condition analysis
                            volume_details = self._analyze_volume_details(current_candle, analysis_candles)
                            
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
                                "conditions_analysis": {
                                    "consolidation_detected": consolidation_details.get("consolidation_detected", False),
                                    "breakout_detected": breakout_detected,
                                    "adx_sufficient": adx_sufficient,
                                    "volume_conviction_met": locals().get('volume_conviction_met', False),
                                    "rsi_condition_met": locals().get('rsi_condition_met', False),
                                    "rsi_in_range_30_70": locals().get('rsi_in_range', False),
                                    "all_conditions_met": False  # Obviously false since no signal generated
                                },
                                "consolidation_details": consolidation_details,
                                "adx_details": adx_details,
                                "rsi_details": rsi_details,
                                "volume_details": volume_details,
                                "candle_above_box": candle_above_box,
                                "candle_below_box": candle_below_box,
                                "in_trading_window": in_trading_window,
                                "time_of_day": current_time.strftime('%H:%M:%S')
                            }
                            
                            self.no_signals.append(no_signal_record)
                
                self.logger.info(f"Results for {symbol} (BREAKOUT-ONLY):")
                self.logger.info(f"  Total candles processed: {processed_candles}")
                self.logger.info(f"  Breakout signals generated: {breakout_signals}")
                self.logger.info(f"  Reversal signals generated: 0 (disabled by user request)")
                self.logger.info(f"  Total signals: {breakout_signals}")
                self.logger.info(f"  Signals only generated when ALL conditions met")
            
            self.logger.info("=== CONSOLIDATION BREAKOUT YEARLY ANALYSIS RESULTS (BREAKOUT-ONLY STRATEGY) ===")
            self.logger.info(f"Total profitable trades: {len(self.successful_trades)}")
            self.logger.info(f"Total losing trades: {len(self.failed_trades)}")
            self.logger.info(f"Total signals generated: {len(self.successful_trades) + len(self.failed_trades)}")
            self.logger.info(f"No signals (conditions not met): {len(self.no_signals)}")
            self.logger.info("")
            self.logger.info("STRICT SIGNAL GENERATION ENFORCED:")
            self.logger.info("- Signals generated ONLY when ALL 8 conditions are met")
            self.logger.info("- No partial signals, no reversal entries")
            self.logger.info("- RSI must be between 30-70 (not oversold/overbought)")
            self.logger.info("- Either generate a signal or don't - no in-between states")
            
            # Save detailed results
            self._save_detailed_results()
            
        except Exception as e:
            self.logger.error("Error in consolidation yearly analysis", error=str(e))
            import traceback
            self.logger.error("Traceback", traceback=traceback.format_exc())
    
    def _save_detailed_results(self):
        """Save detailed results to CSV and JSON files for AI analysis"""
        try:
            # Save successful trades
            if self.successful_trades:
                successful_df = pd.DataFrame([
                    {
                        "signal_type": trade["signal_type"],
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_direction": trade["signal_direction"],
                        "trade_type": trade["trade_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "initial_target": trade["initial_target"],
                        "confidence": trade["confidence"],
                        "risk_amount": trade.get("risk_amount", 0),
                        "reward_amount": trade.get("reward_amount", 0),
                        "risk_reward_ratio": trade.get("risk_reward_ratio", 0),
                        "consolidation_detected": trade["consolidation_details"].get("consolidation_detected", False),
                        "box_high": trade["consolidation_details"].get("box_high"),
                        "box_low": trade["consolidation_details"].get("box_low"),
                        "box_range": trade["consolidation_details"].get("box_range"),
                        "consolidation_length": trade["consolidation_details"].get("consolidation_length", 0),
                        "adx_value": trade["adx_details"].get("adx_value"),
                        "trend_strength": trade["adx_details"].get("trend_strength", "Unknown"),
                        "rsi_value": trade["rsi_details"].get("rsi_value"),
                        "rsi_condition": trade["rsi_details"].get("rsi_condition", "Unknown"),
                        "rsi_strength": trade["rsi_details"].get("rsi_strength", "Unknown"),
                        "volume_ma_20": trade["volume_details"].get("volume_ma_20"),
                        "breakout_volume": trade["volume_details"].get("breakout_volume"),
                        "volume_ratio": trade["volume_details"].get("volume_ratio"),
                        "volume_conviction": trade["volume_details"].get("volume_conviction", False),
                        "volume_strength": trade["volume_details"].get("volume_strength", "Unknown"),
                        "entry_candle_volume": trade["entry_candle"]["volume"],
                        "outcome": trade.get("outcome", "UNKNOWN"),
                        "final_exit_price": trade.get("final_exit_price"),
                        "exit_time": trade.get("exit_time"),
                        "candles_to_exit": trade.get("candles_to_exit"),
                        "final_trailing_level": trade.get("final_trailing_level", "INITIAL"),
                        "trailing_updates_count": len(trade.get("trailing_history", [])),
                        "final_profit_loss": trade.get("final_profit_loss", 0),
                        "is_profitable": trade.get("is_profitable", False)
                    }
                    for trade in self.successful_trades
                ])
                successful_df.to_csv("consolidation_successful_trades.csv", index=False)
                self.logger.info(f"Saved {len(self.successful_trades)} successful trades to consolidation_successful_trades.csv")
            
            # Save failed trades
            if self.failed_trades:
                failed_df = pd.DataFrame([
                    {
                        "signal_type": trade["signal_type"],
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "signal_direction": trade["signal_direction"],
                        "trade_type": trade["trade_type"],
                        "entry_price": trade["entry_price"],
                        "initial_stop_loss": trade["initial_stop_loss"],
                        "initial_target": trade["initial_target"],
                        "confidence": trade["confidence"],
                        "risk_amount": trade.get("risk_amount", 0),
                        "reward_amount": trade.get("reward_amount", 0),
                        "risk_reward_ratio": trade.get("risk_reward_ratio", 0),
                        "consolidation_detected": trade["consolidation_details"].get("consolidation_detected", False),
                        "box_high": trade["consolidation_details"].get("box_high"),
                        "box_low": trade["consolidation_details"].get("box_low"),
                        "box_range": trade["consolidation_details"].get("box_range"),
                        "consolidation_length": trade["consolidation_details"].get("consolidation_length", 0),
                        "adx_value": trade["adx_details"].get("adx_value"),
                        "trend_strength": trade["adx_details"].get("trend_strength", "Unknown"),
                        "rsi_value": trade["rsi_details"].get("rsi_value"),
                        "rsi_condition": trade["rsi_details"].get("rsi_condition", "Unknown"),
                        "rsi_strength": trade["rsi_details"].get("rsi_strength", "Unknown"),
                        "volume_ma_20": trade["volume_details"].get("volume_ma_20"),
                        "breakout_volume": trade["volume_details"].get("breakout_volume"),
                        "volume_ratio": trade["volume_details"].get("volume_ratio"),
                        "volume_conviction": trade["volume_details"].get("volume_conviction", False),
                        "volume_strength": trade["volume_details"].get("volume_strength", "Unknown"),
                        "entry_candle_volume": trade["entry_candle"]["volume"],
                        "outcome": trade.get("outcome", "UNKNOWN"),
                        "final_exit_price": trade.get("final_exit_price"),
                        "exit_time": trade.get("exit_time"),
                        "candles_to_exit": trade.get("candles_to_exit"),
                        "final_trailing_level": trade.get("final_trailing_level", "INITIAL"),
                        "trailing_updates_count": len(trade.get("trailing_history", [])),
                        "final_profit_loss": trade.get("final_profit_loss", 0),
                        "is_profitable": trade.get("is_profitable", False)
                    }
                    for trade in self.failed_trades
                ])
                failed_df.to_csv("consolidation_failed_trades.csv", index=False)
                self.logger.info(f"Saved {len(self.failed_trades)} failed trades to consolidation_failed_trades.csv")
            
            # Save no signals data with condition analysis
            if self.no_signals:
                no_signals_df = pd.DataFrame([
                    {
                        "symbol": trade["symbol"],
                        "timestamp": trade["timestamp"],
                        "consolidation_detected": trade["conditions_analysis"].get("consolidation_detected", False),
                        "breakout_detected": trade["conditions_analysis"].get("breakout_detected", False),
                        "adx_sufficient": trade["conditions_analysis"].get("adx_sufficient", False),
                        "volume_conviction_met": trade["conditions_analysis"].get("volume_conviction_met", False),
                        "rsi_condition_met": trade["conditions_analysis"].get("rsi_condition_met", False),
                        "rsi_in_range_30_70": trade["conditions_analysis"].get("rsi_in_range_30_70", False),
                        "all_conditions_met": trade["conditions_analysis"].get("all_conditions_met", False),
                        "box_high": trade["consolidation_details"].get("box_high"),
                        "box_low": trade["consolidation_details"].get("box_low"),
                        "adx_value": trade["adx_details"].get("adx_value"),
                        "adx_valid": trade["adx_details"].get("adx_valid", False),
                        "trend_strength": trade["adx_details"].get("trend_strength", "Unknown"),
                        "rsi_value": trade["rsi_details"].get("rsi_value"),
                        "rsi_condition": trade["rsi_details"].get("rsi_condition", "Unknown"),
                        "rsi_strength": trade["rsi_details"].get("rsi_strength", "Unknown"),
                        "volume_ma_20": trade["volume_details"].get("volume_ma_20"),
                        "breakout_volume": trade["volume_details"].get("breakout_volume"),
                        "volume_ratio": trade["volume_details"].get("volume_ratio"),
                        "volume_conviction": trade["volume_details"].get("volume_conviction", False),
                        "volume_strength": trade["volume_details"].get("volume_strength", "Unknown"),
                        "candle_above_box": trade["candle_above_box"],
                        "candle_below_box": trade["candle_below_box"],
                        "entry_candle_volume": trade["entry_candle"]["volume"],
                        "time_of_day": trade["time_of_day"]
                    }
                    for trade in self.no_signals
                ])
                no_signals_df.to_csv("consolidation_no_signals.csv", index=False)
                self.logger.info(f"Saved {len(self.no_signals)} no-signal instances to consolidation_no_signals.csv")
            
            # Save full detailed data to JSON
            full_analysis = {
                "successful_trades": self.successful_trades,
                "failed_trades": self.failed_trades,
                "no_signals": self.no_signals
            }
            
            with open("consolidation_yearly_analysis.json", "w") as f:
                json.dump(full_analysis, f, indent=2)
            self.logger.info(f"Saved full analysis to consolidation_yearly_analysis.json")
            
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
        analyzer = ConsolidationYearlyPerformanceAnalyzer()
        
        # Run yearly analysis for NIFTY 50 stocks
        logger.info("Running yearly performance analysis for NIFTY 50 stocks...")
        await analyzer.analyze_yearly_performance(start_date, end_date)
        
        return True
            
    except Exception as e:
        logger.error("Error running yearly analysis for NIFTY 50 stocks", error=str(e))
        return False

async def main():
    parser = argparse.ArgumentParser(description="Yearly Analysis for the Consolidation Breakout Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    logger.info("Starting yearly Consolidation Breakout Strategy analysis")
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
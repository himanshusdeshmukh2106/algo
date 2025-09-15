#!/usr/bin/env python3
"""
Comprehensive Yearly Analysis Script for EMA Trap Strategy
Runs the strategy on a full year of NIFTY 50 data and logs detailed information
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
import csv
import json

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy, TrapDirection
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

class ComprehensiveYearlyAnalyzer:
    """Analyzes EMA Trap Strategy performance over a full year"""
    
    def __init__(self):
        self.strategy = EMATrapStrategy()
        self.successful_trades = []
        self.failed_trades = []
        self.no_signal_candles = []
    
    async def fetch_yearly_data(self, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """Fetch a full year of NIFTY 50 data from Zerodha in chunks due to 100-day limit"""
        try:
            # Initialize Zerodha if not already done
            if not zerodha_integration.initialized:
                print("Initializing Zerodha integration...")
                success = await zerodha_integration.initialize()
                if not success:
                    print("Failed to initialize Zerodha integration")
                    return []
            
            # Fetch data in 100-day chunks
            all_candles = []
            current_start = start_date
            chunk_days = 100
            
            print(f"Fetching NIFTY 50 data from {start_date} to {end_date} in chunks...")
            
            while current_start < end_date:
                # Calculate end date for this chunk (max 100 days)
                chunk_end = min(current_start + timedelta(days=chunk_days), end_date)
                
                print(f"Fetching chunk: {current_start} to {chunk_end}...")
                candles = await zerodha_integration.client.get_historical_data(
                    "NIFTY 50", current_start, chunk_end, "5minute"
                )
                
                if candles:
                    all_candles.extend(candles)
                    print(f"  Fetched {len(candles)} candles for this chunk")
                else:
                    print(f"  No candles fetched for chunk {current_start} to {chunk_end}")
                
                # Move to next chunk
                current_start = chunk_end + timedelta(minutes=5)  # Start from next 5-minute interval
            
            # Convert to CandleDataSchema format
            candle_data = []
            for candle in all_candles:
                candle_schema = CandleDataSchema(
                    symbol="NIFTY 50",
                    timestamp=candle["timestamp"],
                    open=candle["open"],
                    high=candle["high"],
                    low=candle["low"],
                    close=candle["close"],
                    volume=candle["volume"]
                )
                candle_data.append(candle_schema)
            
            print(f"Total fetched {len(candle_data)} candles")
            return candle_data
            
        except Exception as e:
            print(f"Error fetching data: {str(e)}")
            import traceback
            traceback.print_exc()
            return []
    
    def _get_context_candles(self, candles: List[CandleDataSchema], index: int, count: int = 5) -> List[CandleDataSchema]:
        """Get context candles around a specific index"""
        start = max(0, index - count)
        end = min(len(candles), index + count + 1)
        return candles[start:end]
    
    def _simulate_trade_outcome(self, entry_candle: CandleDataSchema, future_candles: List[CandleDataSchema], 
                               entry_price: float, stop_loss: float, target: float, trade_type: str) -> Dict[str, Any]:
        """
        Simulate trade outcome based on future price data
        
        Returns:
            Dict with outcome information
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
        
        for i, candle in enumerate(future_candles[:50]):  # Check next 50 candles (about 4 hours)
            # Check if initial stop loss is hit
            if trade_type == "BUY" and candle.low <= stop_loss:
                return {
                    "outcome": "INITIAL_STOP_LOSS",
                    "hit_price": stop_loss,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "INITIAL",
                    "profit_level": "LOSS"
                }
            elif trade_type == "SELL" and candle.high >= stop_loss:
                return {
                    "outcome": "INITIAL_STOP_LOSS",
                    "hit_price": stop_loss,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "stop_loss_type": "INITIAL",
                    "profit_level": "LOSS"
                }
            
            # Check if breakeven level is hit (1:1 risk-reward)
            breakeven_price = entry_price  #         For BUY: breakeven is entry price, for SELL: breakeven is entry price
            if trade_type == "BUY" and candle.high >= breakeven_price and candle.low <= stop_loss:
                # Hit breakeven, now trailing stop would be at entry price
                if candle.low <= breakeven_price:
                    return {
                        "outcome": "BREAKEVEN_STOP_LOSS",
                        "hit_price": breakeven_price,
                        "hit_time": candle.timestamp,
                        "candles_to_result": i + 1,
                        "stop_loss_type": "TRAILING",
                        "profit_level": "BREAKEVEN"
                    }
            elif trade_type == "SELL" and candle.low <= breakeven_price and candle.high >= stop_loss:
                # Hit breakeven, now trailing stop would be at entry price
                if candle.high >= breakeven_price:
                    return {
                        "outcome": "BREAKEVEN_STOP_LOSS",
                        "hit_price": breakeven_price,
                        "hit_time": candle.timestamp,
                        "candles_to_result": i + 1,
                        "stop_loss_type": "TRAILING",
                        "profit_level": "BREAKEVEN"
                    }
            
            # Check if 1:2 target is hit
            risk = abs(entry_price - stop_loss)
            target_1_2 = entry_price + (risk * 2) if trade_type == "BUY" else entry_price - (risk * 2)
            if trade_type == "BUY" and candle.high >= target_1_2:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_2,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_2"
                }
            elif trade_type == "SELL" and candle.low <= target_1_2:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_2,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_2"
                }
            
            # Check if 1:3 target is hit
            target_1_3 = entry_price + (risk * 3) if trade_type == "BUY" else entry_price - (risk * 3)
            if trade_type == "BUY" and candle.high >= target_1_3:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_3,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_3"
                }
            elif trade_type == "SELL" and candle.low <= target_1_3:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_3,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_3"
                }
            
            # Check if 1:4 target is hit
            target_1_4 = entry_price + (risk * 4) if trade_type == "BUY" else entry_price - (risk * 4)
            if trade_type == "BUY" and candle.high >= target_1_4:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_4,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_4"
                }
            elif trade_type == "SELL" and candle.low <= target_1_4:
                return {
                    "outcome": "TARGET",
                    "hit_price": target_1_4,
                    "hit_time": candle.timestamp,
                    "candles_to_result": i + 1,
                    "profit_level": "PROFIT_1_4"
                }
        
        return {
            "outcome": "ONGOING",
            "hit_price": None,
            "hit_time": None,
            "candles_to_result": None,
            "profit_level": "ONGOING"
        }
    
    async def analyze_yearly_performance(self, start_date: str, end_date: str):
        """Analyze strategy performance over a year"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Fetch yearly data
            candles = await self.fetch_yearly_data(start_dt, end_dt)
            
            if not candles:
                print("No data fetched")
                return
            
            # Sort candles by timestamp
            candles.sort(key=lambda x: x.timestamp)
            print(f"Analyzing data from {candles[0].timestamp} to {candles[-1].timestamp}")
            print(f"Total candles: {len(candles)}")
            
            # Process each candle with sufficient history
            processed_candles = 0
            signals_generated = 0
            
            print("Processing candles...")
            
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
                    signal = await self.strategy.analyze_symbol("NIFTY 50", analysis_candles, bypass_monday_check=True)
                    
                    if signal:
                        signals_generated += 1
                        print(f"Signal #{signals_generated} at {current_candle.timestamp}")
                        
                        # Simulate trade outcome
                        future_candles = candles[i+1:i+51]  # Next 50 candles
                        outcome = self._simulate_trade_outcome(
                            current_candle, future_candles,
                            signal.entry_price, signal.stop_loss, signal.target, 
                            signal.trade_type.value
                        )
                        
                        # Create detailed trade record
                        trade_record = {
                            "timestamp": current_candle.timestamp.isoformat(),
                            "signal_direction": signal.direction.value,
                            "entry_price": signal.entry_price,
                            "initial_stop_loss": signal.initial_stop_loss,
                            "current_stop_loss": signal.current_stop_loss,
                            "stop_loss": signal.stop_loss,
                            "target": signal.target,
                            "breakeven_price": signal.breakeven_price,
                            "target_1_3": signal.target_1_3,
                            "target_1_4": signal.target_1_4,
                            "adx": signal.adx_value,
                            "ema": signal.ema_value,
                            "confidence": signal.confidence.value,
                            "average_true_range": signal.average_true_range,  # ATR data
                            "signal_true_range": signal.signal_true_range,    # ATR data
                            "atr_filter_result": signal.signal_true_range <= (signal.average_true_range * 2) if signal.average_true_range > 0 else True,  # ATR filter result
                            "trailing_stop_levels": signal.trailing_stop_levels,  # Trailing stop levels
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
                                    "close": ctx_candle.close
                                } for ctx_candle in context_candles
                            ],
                            "outcome": outcome["outcome"],
                            "hit_price": outcome["hit_price"],
                            "hit_time": outcome["hit_time"].isoformat() if outcome["hit_time"] else None,
                            "candles_to_result": outcome["candles_to_result"]
                        }
                        
                        # Calculate profit/loss
                        if outcome["profit_level"] in ["PROFIT_1_2", "PROFIT_1_3", "PROFIT_1_4"]:
                            trade_record["pnl"] = abs(outcome["hit_price"] - signal.entry_price) if outcome["hit_price"] else abs(signal.target - signal.entry_price)
                            trade_record["pnl_percentage"] = (trade_record["pnl"] / signal.entry_price) * 100
                        elif outcome["profit_level"] in ["LOSS", "BREAKEVEN"]:
                            trade_record["pnl"] = -abs(outcome["hit_price"] - signal.entry_price) if outcome["hit_price"] else -abs(signal.stop_loss - signal.entry_price)
                            trade_record["pnl_percentage"] = (trade_record["pnl"] / signal.entry_price) * 100
                        else:
                            trade_record["pnl"] = 0
                            trade_record["pnl_percentage"] = 0
                        
                        # Add to appropriate list
                        if outcome["profit_level"] in ["PROFIT_1_2", "PROFIT_1_3", "PROFIT_1_4"]:
                            self.successful_trades.append(trade_record)
                        elif outcome["profit_level"] in ["LOSS", "BREAKEVEN"]:
                            self.failed_trades.append(trade_record)
                        else:
                            self.successful_trades.append(trade_record)  # Ongoing trades
                    
                    else:
                        # Log failed signal attempt
                        ema_value = self.strategy._calculate_ema(analysis_candles)
                        adx_value = self.strategy._calculate_adx(analysis_candles)
                        trap_direction = self.strategy._detect_ema_trap(analysis_candles, ema_value) if ema_value else TrapDirection.NONE
                        is_definitive = self.strategy._is_definitive_candle(current_candle)
                        
                        failed_record = {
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
                                    "close": ctx_candle.close
                                } for ctx_candle in context_candles
                            ],
                            "ema": ema_value,
                            "adx": adx_value,
                            "trap_direction": trap_direction.value,
                            "is_definitive": is_definitive,
                            "failure_reasons": []
                        }
                        
                        # Determine failure reasons
                        if not is_definitive:
                            failed_record["failure_reasons"].append("Not definitive candle")
                        if ema_value is None:
                            failed_record["failure_reasons"].append("EMA calculation failed")
                        if adx_value is not None and not self.strategy._is_adx_valid(adx_value):
                            failed_record["failure_reasons"].append("ADX not in valid range")
                        if trap_direction == TrapDirection.NONE:
                            failed_record["failure_reasons"].append("No trap pattern detected")
                        
                        self.no_signal_candles.append(failed_record)
            
            print(f"\n=== ANALYSIS COMPLETE ===")
            print(f"Processed candles in entry windows: {processed_candles}")
            print(f"Signals generated: {signals_generated}")
            print(f"Successful trades (hit target): {len(self.successful_trades)}")
            print(f"Failed trades (hit stop loss): {len(self.failed_trades)}")
            print(f"No signals generated: {len(self.no_signal_candles)}")
            
            # Save detailed results
            self._save_detailed_results()
            
        except Exception as e:
            print(f"Error in analysis: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def _save_detailed_results(self):
        """Save detailed results to CSV and JSON files"""
        print("\nSaving detailed results...")
        
        # Save successful trades
        if self.successful_trades:
            with open('successful_trades.csv', 'w', newline='') as csvfile:
                fieldnames = ['timestamp', 'signal_direction', 'entry_price', 'initial_stop_loss', 'current_stop_loss', 'stop_loss', 'target', 
                             'breakeven_price', 'target_1_3', 'target_1_4', 'adx', 'ema', 'confidence', 'average_true_range', 
                             'signal_true_range', 'atr_filter_result', 'outcome', 'pnl', 'pnl_percentage']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                for trade in self.successful_trades:
                    writer.writerow({k: v for k, v in trade.items() if k in fieldnames})
        
        # Save failed trades
        if self.failed_trades:
            with open('failed_trades.csv', 'w', newline='') as csvfile:
                fieldnames = ['timestamp', 'signal_direction', 'entry_price', 'initial_stop_loss', 'current_stop_loss', 'stop_loss', 'target', 
                             'breakeven_price', 'target_1_3', 'target_1_4', 'adx', 'ema', 'confidence', 'average_true_range', 
                             'signal_true_range', 'atr_filter_result', 'outcome', 'pnl', 'pnl_percentage']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                for trade in self.failed_trades:
                    writer.writerow({k: v for k, v in trade.items() if k in fieldnames})
        
        # Save no signal data
        if self.no_signal_candles:
            with open('no_signals.csv', 'w', newline='') as csvfile:
                fieldnames = ['timestamp', 'ema', 'adx', 'trap_direction', 'is_definitive', 'failure_reasons']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                for record in self.no_signal_candles:
                    row = {k: v for k, v in record.items() if k in fieldnames}
                    row['failure_reasons'] = '; '.join(row['failure_reasons']) if isinstance(row['failure_reasons'], list) else row['failure_reasons']
                    writer.writerow(row)
        
        # Save all data in JSON format for detailed analysis
        all_data = {
            "successful_trades": self.successful_trades,
            "failed_trades": self.failed_trades,
            "no_signals": self.no_signal_candles,
            "summary": {
                "total_successful": len(self.successful_trades),
                "total_failed": len(self.failed_trades),
                "total_no_signals": len(self.no_signal_candles),
                "win_rate": len(self.successful_trades) / (len(self.successful_trades) + len(self.failed_trades)) if (len(self.successful_trades) + len(self.failed_trades)) > 0 else 0,
                "avg_win": sum(t['pnl_percentage'] for t in self.successful_trades) / len(self.successful_trades) if self.successful_trades else 0,
                "avg_loss": sum(t['pnl_percentage'] for t in self.failed_trades) / len(self.failed_trades) if self.failed_trades else 0
            }
        }
        
        with open('yearly_analysis.json', 'w') as jsonfile:
            json.dump(all_data, jsonfile, indent=2)
        
        print("Results saved to:")
        print("  - successful_trades.csv")
        print("  - failed_trades.csv") 
        print("  - no_signals.csv")
        print("  - yearly_analysis.json")
        
        # Print summary
        self._print_summary()
    
    def _print_summary(self):
        """Print performance summary"""
        print("\n=== PERFORMANCE SUMMARY ===")
        print(f"Successful trades: {len(self.successful_trades)}")
        print(f"Failed trades: {len(self.failed_trades)}")
        print(f"No signals: {len(self.no_signal_candles)}")
        
        if self.successful_trades or self.failed_trades:
            win_rate = len(self.successful_trades) / (len(self.successful_trades) + len(self.failed_trades)) * 100
            print(f"Win rate: {win_rate:.2f}%")
        
        if self.successful_trades:
            avg_win = sum(t['pnl_percentage'] for t in self.successful_trades) / len(self.successful_trades)
            print(f"Average win: {avg_win:.2f}%")
        
        if self.failed_trades:
            avg_loss = sum(t['pnl_percentage'] for t in self.failed_trades) / len(self.failed_trades)
            print(f"Average loss: {avg_loss:.2f}%")

async def initialize_zerodha():
    """Initialize Zerodha integration"""
    print("Initializing Zerodha integration...")
    
    if not settings.ZERODHA_ENABLED:
        print("❌ Zerodha is not enabled in settings")
        return False
    
    if not settings.zerodha_credentials_configured:
        print("❌ Zerodha credentials are not properly configured")
        return False
    
    success = await zerodha_integration.initialize()
    
    if success:
        print("✅ Zerodha integration initialized successfully")
    else:
        print("❌ Failed to initialize Zerodha integration")
        return False
    
    return True

async def main():
    parser = argparse.ArgumentParser(description="Comprehensive Yearly Analysis of EMA Trap Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    print("Comprehensive Yearly Analysis of EMA Trap Strategy")
    print(f"Date range: {args.start_date} to {args.end_date}")
    
    # Initialize Zerodha
    zerodha_initialized = await initialize_zerodha()
    if not zerodha_initialized:
        return
    
    # Create analyzer and run analysis
    analyzer = ComprehensiveYearlyAnalyzer()
    await analyzer.analyze_yearly_performance(args.start_date, args.end_date)

if __name__ == "__main__":
    asyncio.run(main())
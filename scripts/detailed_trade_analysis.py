#!/usr/bin/env python3
"""
Detailed Trade Analysis Script for the EMA Trap Strategy
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any
import pandas as pd

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

class DetailedTradeAnalyzer:
    """Analyzer for detailed EMA trap strategy trade information"""
    
    def __init__(self):
        self.strategy = EMATrapStrategy()
    
    async def fetch_historical_data(self, symbol: str, start_date: datetime, end_date: datetime, interval: str = "5minute") -> List[CandleDataSchema]:
        """Fetch historical 5-minute data from Zerodha"""
        try:
            # Ensure Zerodha is initialized
            if not zerodha_integration.initialized:
                print("Initializing Zerodha integration...")
                success = await zerodha_integration.initialize()
                if not success:
                    print("Failed to initialize Zerodha integration")
                    return []
            
            # Fetch historical data
            print(f"Fetching historical data for {symbol}...")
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
            
            print(f"Fetched {len(candle_data)} candles for {symbol}")
            return candle_data
            
        except Exception as e:
            print(f"Error fetching historical data for {symbol}: {str(e)}")
            return []
    
    async def analyze_trades_in_detail(self, symbol: str, start_date: datetime, end_date: datetime):
        """Analyze trades with detailed information about EMA crossovers and entry conditions"""
        try:
            # Fetch historical data
            candles = await self.fetch_historical_data(symbol, start_date, end_date, "5minute")
            
            if not candles:
                print(f"No data available for {symbol}")
                return
            
            # Sort candles by timestamp
            candles.sort(key=lambda x: x.timestamp)
            
            print(f"Analyzing {len(candles)} candles for {symbol}")
            print("=" * 100)
            
            # Run strategy on each candle
            trade_count = 0
            for i in range(28, len(candles)):  # Need at least 28 candles for ADX
                # Get last 28 candles for analysis (or more if available)
                analysis_candles = candles[i-28:i+1] if i >= 28 else candles[:i+1]
                
                # Check if we're in an entry time window
                current_time = analysis_candles[-1].timestamp.time()
                in_entry_window = self.strategy._is_in_entry_window(current_time)
                
                if in_entry_window:
                    print(f"\n[TRADE ANALYSIS #{trade_count + 1}]")
                    print(f"Time: {analysis_candles[-1].timestamp}")
                    print("-" * 50)
                    
                    # Show the latest few candles for context
                    print("Recent candle data:")
                    for j in range(-3, 1):  # Show last 3 candles + current
                        if len(analysis_candles) > abs(j):
                            candle = analysis_candles[j]
                            body_size = abs(candle.close - candle.open)
                            candle_range = candle.high - candle.low
                            body_pct = (body_size / candle_range * 100) if candle_range > 0 else 0
                            print(f"  {candle.timestamp.strftime('%H:%M')} - O:{candle.open:.1f} H:{candle.high:.1f} L:{candle.low:.1f} C:{candle.close:.1f} (Body:{body_pct:.1f}%)")
                    
                    # Calculate indicators
                    ema_value = self.strategy._calculate_ema(analysis_candles)
                    adx_value = self.strategy._calculate_adx(analysis_candles)
                    
                    print(f"\nIndicators:")
                    print(f"  EMA(21): {ema_value:.2f}" if ema_value else "  EMA(21): Unable to calculate")
                    print(f"  ADX(14): {adx_value:.2f}" if adx_value else "  ADX(14): Unable to calculate")
                    
                    # Check EMA crossover conditions
                    if ema_value and len(analysis_candles) >= 2:
                        latest_candle = analysis_candles[-1]
                        previous_candle = analysis_candles[-2]
                        
                        print(f"\nEMA Crossover Analysis:")
                        print(f"  Previous candle close: {previous_candle.close:.2f}")
                        print(f"  Latest candle close: {latest_candle.close:.2f}")
                        print(f"  EMA value: {ema_value:.2f}")
                        
                        # Check for upward breakout (price below EMA -> above EMA)
                        if previous_candle.close < ema_value and latest_candle.close > ema_value:
                            print(f"  → UPWARD BREAKOUT DETECTED")
                        # Check for downward breakout (price above EMA -> below EMA)
                        elif previous_candle.close > ema_value and latest_candle.close < ema_value:
                            print(f"  → DOWNWARD BREAKOUT DETECTED")
                        else:
                            print(f"  → No breakout detected")
                        
                        # Check for trap confirmation
                        print(f"\nTrap Confirmation Analysis:")
                        if previous_candle.close > ema_value and latest_candle.close < previous_candle.close:
                            print(f"  → Bearish trap confirmed (price above EMA, then pulled back)")
                        elif previous_candle.close < ema_value and latest_candle.close > previous_candle.close:
                            print(f"  → Bullish trap confirmed (price below EMA, then pulled back)")
                        else:
                            print(f"  → No trap confirmation")
                    
                    # Check if this is a definitive candle
                    latest_candle = analysis_candles[-1]
                    is_definitive = self.strategy._is_definitive_candle(latest_candle)
                    
                    candle_range = latest_candle.high - latest_candle.low
                    body_size = abs(latest_candle.close - latest_candle.open)
                    body_percentage = (body_size / candle_range * 100) if candle_range > 0 else 0
                    body_percent_of_price = (body_size / latest_candle.close * 100) if latest_candle.close > 0 else 0
                    
                    print(f"\nDefinitive Candle Check:")
                    print(f"  Body size: {body_size:.2f} ({body_percent_of_price:.3f}% of price)")
                    print(f"  Body as % of range: {body_percentage:.1f}%")
                    print(f"  Is definitive: {is_definitive}")
                    print(f"    - Body ≥ 50% of range: {body_percentage >= 50}")
                    print(f"    - Body ≥ 0.05% of price: {body_percent_of_price >= 0.05}")
                    print(f"    - Body ≤ 0.20% of price: {body_percent_of_price <= 0.20}")
                    
                    # Check ADX validity
                    if adx_value:
                        is_adx_valid = self.strategy._is_adx_valid(adx_value)
                        print(f"\nADX Validity Check:")
                        print(f"  ADX in range [20-36]: {is_adx_valid}")
                        print(f"  ADX value: {adx_value:.2f}")
                    
                    # Analyze with EMA Trap Strategy (bypass Monday check for backtesting)
                    signal = await self.strategy.analyze_symbol(symbol, analysis_candles, bypass_monday_check=True)
                    
                    if signal:
                        trade_count += 1
                        print(f"\n[SIGNAL GENERATED] #{trade_count}")
                        print(f"  Direction: {signal.direction.value}")
                        print(f"  Entry price: {signal.entry_price:.2f}")
                        print(f"  Stop loss: {signal.stop_loss:.2f}")
                        print(f"  Target: {signal.target:.2f}")
                        print(f"  ADX: {signal.adx_value:.2f}")
                        print(f"  EMA: {signal.ema_value:.2f}")
                        print(f"  Confidence: {signal.confidence.value}")
                        
                        # Simulate trade outcome
                        trade_result = self._simulate_trade_outcome(signal, candles[i+1:] if i+1 < len(candles) else [])
                        print(f"  Trade result: {trade_result}")
                        
                        # Calculate risk/reward
                        risk = abs(signal.entry_price - signal.stop_loss)
                        reward = abs(signal.target - signal.entry_price)
                        rr_ratio = reward / risk if risk > 0 else 0
                        print(f"  Risk/Reward: 1:{rr_ratio:.2f}")
                        
                        print("\n" + "=" * 100)
            
            print(f"\nTotal signals generated: {trade_count}")
            
        except Exception as e:
            print(f"Error analyzing trades for {symbol}: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def _simulate_trade_outcome(self, signal, future_candles):
        """
        Simulate trade outcome based on future price data
        
        Args:
            signal: The generated signal
            future_candles: Future candles after the signal
            
        Returns:
            "SUCCESS" if target is hit first, "FAILED" if stop loss is hit first, "ONGOING" if neither
        """
        if not future_candles:
            return "ONGOING"
        
        for candle in future_candles[:20]:  # Check next 20 candles
            # Check if stop loss is hit
            if signal.trade_type == "BUY" and candle.low <= signal.stop_loss:
                return "FAILED (SL Hit)"
            elif signal.trade_type == "SELL" and candle.high >= signal.stop_loss:
                return "FAILED (SL Hit)"
            
            # Check if target is hit
            if signal.trade_type == "BUY" and candle.high >= signal.target:
                return "SUCCESS (Target Hit)"
            elif signal.trade_type == "SELL" and candle.low <= signal.target:
                return "SUCCESS (Target Hit)"
        
        return "ONGOING (No result in 20 candles)"

async def initialize_zerodha():
    """Initialize Zerodha integration for analysis"""
    print("Initializing Zerodha integration...")
    
    # Check if Zerodha is enabled and credentials are configured
    if not settings.ZERODHA_ENABLED:
        print("❌ Zerodha is not enabled in settings")
        return False
    
    if not settings.zerodha_credentials_configured:
        print("❌ Zerodha credentials are not properly configured")
        return False
    
    # Initialize Zerodha integration
    success = await zerodha_integration.initialize()
    
    if success:
        print("✅ Zerodha integration initialized successfully")
        status = await zerodha_integration.get_integration_status()
        print(f"   User ID: {settings.ZERODHA_USER_ID}")
        print(f"   Paper Trading: {settings.ZERODHA_PAPER_TRADING}")
    else:
        print("❌ Failed to initialize Zerodha integration")
        return False
    
    return True

async def run_detailed_analysis(start_date: str, end_date: str):
    """Run detailed analysis for NIFTY 50 Index"""
    try:
        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Create analyzer
        analyzer = DetailedTradeAnalyzer()
        
        # Run detailed analysis for NIFTY 50 Index
        print("Running detailed trade analysis for NIFTY 50 Index...")
        await analyzer.analyze_trades_in_detail("NIFTY 50", start_dt, end_dt)
        
        return True
            
    except Exception as e:
        print(f"Error running detailed analysis for NIFTY 50 Index: {str(e)}")
        return False

async def main():
    parser = argparse.ArgumentParser(description="Detailed Trade Analysis for the EMA Trap Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    print("Starting detailed EMA Trap Strategy analysis")
    print(f"Date range: {args.start_date} to {args.end_date}")
    
    # Initialize Zerodha integration
    zerodha_initialized = await initialize_zerodha()
    if not zerodha_initialized:
        print("⚠️  Zerodha integration is required for this analysis")
        return
    
    # Run detailed analysis for NIFTY 50 Index
    success = await run_detailed_analysis(args.start_date, args.end_date)
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
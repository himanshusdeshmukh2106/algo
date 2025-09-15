#!/usr/bin/env python3
"""
NIFTY 50 Signal Debug Script
Analyzes why the EMA Trap Strategy isn't generating signals with real data
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, time
from typing import List

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

class Nifty50SignalDebugger:
    """Debugs why EMA Trap Strategy isn't generating signals with real NIFTY 50 data"""
    
    def __init__(self):
        self.strategy = EMATrapStrategy()
    
    async def fetch_real_data(self, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """Fetch real NIFTY 50 data from Zerodha"""
        try:
            # Initialize Zerodha if not already done
            if not zerodha_integration.initialized:
                print("Initializing Zerodha integration...")
                success = await zerodha_integration.initialize()
                if not success:
                    print("Failed to initialize Zerodha integration")
                    return []
            
            print(f"Fetching NIFTY 50 data from {start_date} to {end_date}...")
            candles = await zerodha_integration.client.get_historical_data(
                "NIFTY 50", start_date, end_date, "5minute"
            )
            
            # Convert to CandleDataSchema format
            candle_data = []
            for candle in candles:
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
            
            print(f"Fetched {len(candle_data)} candles")
            return candle_data
            
        except Exception as e:
            print(f"Error fetching data: {str(e)}")
            return []
    
    async def debug_signal_generation(self, start_date: str, end_date: str):
        """Debug signal generation with real data"""
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Fetch real data
            candles = await self.fetch_real_data(start_dt, end_dt)
            
            if not candles:
                print("No data fetched")
                return
            
            # Sort candles by timestamp
            candles.sort(key=lambda x: x.timestamp)
            print(f"Analyzing data from {candles[0].timestamp} to {candles[-1].timestamp}")
            
            # Show all candle times to understand the data
            print(f"\nAll candle timestamps:")
            for i, candle in enumerate(candles):
                if i % 5 == 0:  # Show every 5th candle to keep output manageable
                    print(f"  {candle.timestamp.strftime('%Y-%m-%d %H:%M')}")
            
            # Check data sufficiency
            print(f"\nData Check:")
            print(f"  Total candles: {len(candles)}")
            print(f"  Required for EMA: {self.strategy.ema_period} ({self.strategy.ema_period})")
            print(f"  Required for ADX: 28")
            print(f"  Sufficient for indicators: {len(candles) >= 28}")
            
            # Find all candles in entry windows
            entry_window_candles = []
            for candle in candles:
                current_time = candle.timestamp.time()
                in_entry_window = self.strategy._is_in_entry_window(current_time)
                if in_entry_window:
                    entry_window_candles.append(candle)
            
            print(f"\nFound {len(entry_window_candles)} candles in entry windows:")
            for candle in entry_window_candles:
                print(f"  {candle.timestamp.strftime('%Y-%m-%d %H:%M')} ({candle.timestamp.time()})")
            
            if len(entry_window_candles) == 0:
                print("No candles found in entry windows. Let's check why...")
                # Check if we have any candles around the entry window times
                for candle in candles:
                    current_time = candle.timestamp.time()
                    # Check if within 30 minutes of entry windows
                    if ((time(9, 0) <= current_time <= time(10, 0)) or 
                        (time(9, 45) <= current_time <= time(11, 30))):
                        print(f"  Near entry window: {candle.timestamp.strftime('%Y-%m-%d %H:%M')} ({current_time})")
                return
            
            # Analyze candles in entry windows with sufficient history
            signals_generated = 0
            
            print(f"\nAnalyzing candles in entry windows with sufficient history...")
            
            # For each candle, we need to have at least 28 previous candles for proper analysis
            for i in range(len(candles)):
                current_candle = candles[i]
                current_time = current_candle.timestamp.time()
                
                # Check if in entry window
                in_entry_window = self.strategy._is_in_entry_window(current_time)
                
                if in_entry_window:
                    # Check if we have enough history (need at least 28 candles)
                    if i >= 28:
                        analysis_candles = candles[i-28:i+1]  # Last 28 candles + current
                    else:
                        # Not enough history, skip this candle
                        print(f"\nSkipping {current_candle.timestamp} - insufficient history ({i+1} candles available, need 28)")
                        continue
                    
                    print(f"\n--- ANALYZING CANDLE IN ENTRY WINDOW ---")
                    print(f"Timestamp: {current_candle.timestamp}")
                    print(f"Price: O:{current_candle.open:.2f} H:{current_candle.high:.2f} L:{current_candle.low:.2f} C:{current_candle.close:.2f}")
                    
                    # Show previous few candles for context
                    print(f"Previous candles:")
                    for j in range(-3, 0):
                        if len(analysis_candles) > abs(j):
                            prev_candle = analysis_candles[j]
                            print(f"  {prev_candle.timestamp.strftime('%H:%M')} - C:{prev_candle.close:.2f}")
                    
                    # Calculate indicators
                    ema_value = self.strategy._calculate_ema(analysis_candles)
                    adx_value = self.strategy._calculate_adx(analysis_candles)
                    
                    print(f"\nIndicators:")
                    print(f"  EMA(21): {ema_value:.2f}" if ema_value else "  EMA(21): Could not calculate")
                    print(f"  ADX(14): {adx_value:.2f}" if adx_value else "  ADX(14): Could not calculate")
                    
                    # Check EMA crossover
                    if ema_value and len(analysis_candles) >= 2:
                        latest_candle = analysis_candles[-1]
                        previous_candle = analysis_candles[-2]
                        
                        print(f"\nEMA Analysis:")
                        print(f"  Previous close: {previous_candle.close:.2f}")
                        print(f"  Latest close: {latest_candle.close:.2f}")
                        print(f"  EMA: {ema_value:.2f}")
                        print(f"  Previous vs EMA: {previous_candle.close > ema_value}")
                        print(f"  Latest vs EMA: {latest_candle.close > ema_value}")
                        
                        # Check for breakouts
                        upward_breakout = previous_candle.close < ema_value and latest_candle.close > ema_value
                        downward_breakout = previous_candle.close > ema_value and latest_candle.close < ema_value
                        
                        if upward_breakout:
                            print(f"  → UPWARD BREAKOUT DETECTED")
                        elif downward_breakout:
                            print(f"  → DOWNWARD BREAKOUT DETECTED")
                        else:
                            print(f"  → No breakout")
                    
                    # Check trap confirmation
                    if ema_value:
                        trap_direction = self.strategy._detect_ema_trap(analysis_candles, ema_value)
                        print(f"  Trap direction: {trap_direction.value}")
                    
                    # Check definitive candle
                    is_definitive = self.strategy._is_definitive_candle(current_candle)
                    print(f"  Definitive candle: {is_definitive}")
                    
                    if is_definitive:
                        candle_range = current_candle.high - current_candle.low
                        body_size = abs(current_candle.close - current_candle.open)
                        body_percentage = (body_size / candle_range * 100) if candle_range > 0 else 0
                        body_percent_of_price = (body_size / current_candle.close * 100) if current_candle.close > 0 else 0
                        print(f"    - Body % of price: {body_percent_of_price:.3f}% (≥0.05%: {body_percent_of_price >= 0.05}, ≤0.20%: {body_percent_of_price <= 0.20})")
                    
                    # Check ADX validity
                    if adx_value:
                        is_adx_valid = self.strategy._is_adx_valid(adx_value)
                        print(f"  ADX valid: {is_adx_valid} (value: {adx_value:.2f}, range: 20-36)")
                    
                    # Try to generate signal
                    signal = await self.strategy.analyze_symbol("NIFTY 50", analysis_candles, bypass_monday_check=True)
                    
                    if signal:
                        signals_generated += 1
                        print(f"  → ✅ SIGNAL GENERATED!")
                        print(f"    Direction: {signal.direction.value}")
                        print(f"    Entry: {signal.entry_price:.2f}")
                        print(f"    Stop Loss: {signal.stop_loss:.2f}")
                        print(f"    Target: {signal.target:.2f}")
                    else:
                        print(f"  → ❌ No signal generated")
                        
                        # Diagnose why
                        if not is_definitive:
                            print(f"    Reason: Not a definitive candle")
                        if ema_value is None:
                            print(f"    Reason: EMA could not be calculated")
                        if adx_value is not None and not self.strategy._is_adx_valid(adx_value):
                            print(f"    Reason: ADX not in valid range")
            
            print(f"\n=== SUMMARY ===")
            print(f"Total candles: {len(candles)}")
            print(f"Candles in entry windows: {len(entry_window_candles)}")
            print(f"Signals generated: {signals_generated}")
            
            if signals_generated == 0 and len(entry_window_candles) > 0:
                print(f"\n🔍 POTENTIAL ISSUES:")
                print(f"1. Definitive candle criteria may be too strict")
                print(f"2. EMA crossover conditions may not be met")
                print(f"3. Trap confirmation conditions may be too strict")
                print(f"4. ADX values may not be in the required range")
                print(f"5. All conditions must be met simultaneously")
            elif len(entry_window_candles) == 0:
                print(f"\n🔍 NO CANDLES FOUND IN ENTRY WINDOWS")
                print(f"This could be because:")
                print(f"1. The data doesn't cover the entry window times")
                print(f"2. There might be a timezone issue")
                print(f"3. The market might have been closed during those times")
            
        except Exception as e:
            print(f"Error in debug: {str(e)}")
            import traceback
            traceback.print_exc()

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
    parser = argparse.ArgumentParser(description="Debug NIFTY 50 Signal Generation")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    print("NIFTY 50 Signal Debug Tool")
    print(f"Date range: {args.start_date} to {args.end_date}")
    
    # Initialize Zerodha
    zerodha_initialized = await initialize_zerodha()
    if not zerodha_initialized:
        return
    
    # Create debugger and run analysis
    debugger = Nifty50SignalDebugger()
    await debugger.debug_signal_generation(args.start_date, args.end_date)

if __name__ == "__main__":
    asyncio.run(main())
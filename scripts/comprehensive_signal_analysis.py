#!/usr/bin/env python3
"""
Comprehensive Signal Analysis Script for the EMA Trap Strategy
Analyzes a specific case with sufficient historical data
"""

import sys
from datetime import datetime, time
from typing import List
import numpy as np
import talib

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema

# Generate comprehensive sample data with 30 candles to ensure we have enough for indicators
def generate_sample_data():
    """Generate sample data with sufficient candles for analysis"""
    base_price = 18000.0
    candles = []
    
    # Generate 30 candles of data
    for i in range(30):
        # Simulate price movement
        open_price = base_price + (i * 20) + np.random.normal(0, 10)
        close_price = open_price + np.random.normal(0, 30)
        high_price = max(open_price, close_price) + abs(np.random.normal(0, 15))
        low_price = min(open_price, close_price) - abs(np.random.normal(0, 15))
        
        # Create more realistic price movements for the last few candles to show a trap pattern
        if i >= 25:  # Last 5 candles
            if i == 25:
                # Strong upward movement (potential breakout)
                open_price = 18100.0
                close_price = 18150.0
                high_price = 18160.0
                low_price = 18090.0
            elif i == 26:
                # Pullback after breakout (trap confirmation)
                open_price = 18150.0
                close_price = 18140.0
                high_price = 18155.0
                low_price = 18130.0
            elif i == 27:
                # Consolidation
                open_price = 18140.0
                close_price = 18145.0
                high_price = 18150.0
                low_price = 18135.0
            elif i == 28:
                # Strong candle for entry (definitive candle)
                open_price = 18145.0
                close_price = 18135.0  # Bearish close
                high_price = 18160.0
                low_price = 18120.0
            else:  # i == 29 (entry candle)
                open_price = 18135.0
                close_price = 18125.0  # Bearish close
                high_price = 18140.0
                low_price = 18110.0
        
        # Fix datetime calculation
        from datetime import timedelta
        timestamp = datetime(2023, 1, 24, 9, 30) + timedelta(minutes=i*5)  # 5-minute intervals
        
        candle = CandleDataSchema(
            symbol="NIFTY 50",
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=1000 + i * 100
        )
        candles.append(candle)
    
    return candles

def detailed_ema_analysis(candles: List[CandleDataSchema]):
    """Perform detailed analysis of EMA calculations and trap detection"""
    print("COMPREHENSIVE EMA TRAP STRATEGY ANALYSIS")
    print("=" * 70)
    
    strategy = EMATrapStrategy()
    
    # Check if we're in entry window
    current_time = candles[-1].timestamp.time()
    in_entry_window = strategy._is_in_entry_window(current_time)
    print(f"Current time: {current_time}")
    print(f"In entry window (10:00-11:00): {in_entry_window}")
    print()
    
    # Show candle data
    print("CANDLE DATA (Last 10 candles):")
    for i in range(max(0, len(candles)-10), len(candles)):
        candle = candles[i]
        body_size = abs(candle.close - candle.open)
        candle_range = candle.high - candle.low
        body_pct = (body_size / candle_range * 100) if candle_range > 0 else 0
        body_pct_of_price = (body_size / candle.close * 100) if candle.close > 0 else 0
        marker = " ← ENTRY CANDLE" if i == len(candles) - 1 else ""
        print(f"  {candle.timestamp.strftime('%H:%M')} - O:{candle.open:8.1f} H:{candle.high:8.1f} L:{candle.low:8.1f} C:{candle.close:8.1f} "
              f"(Body:{body_pct:5.1f}% of range, {body_pct_of_price:6.3f}% of price){marker}")
    print()
    
    # Calculate EMA
    print("EMA CALCULATION:")
    ema_value = strategy._calculate_ema(candles)
    if ema_value:
        print(f"  EMA(21): {ema_value:.2f}")
    else:
        print("  EMA(21): Unable to calculate")
    print()
    
    # Calculate ADX
    print("ADX CALCULATION:")
    adx_value = strategy._calculate_adx(candles)
    if adx_value:
        print(f"  ADX(14): {adx_value:.2f}")
        is_adx_valid = strategy._is_adx_valid(adx_value)
        print(f"  ADX in valid range [20-36]: {is_adx_valid}")
    else:
        print("  ADX(14): Unable to calculate")
    print()
    
    # EMA crossover analysis
    print("EMA CROSSOVER ANALYSIS:")
    if ema_value and len(candles) >= 2:
        latest_candle = candles[-1]
        previous_candle = candles[-2]
        
        print(f"  Previous candle close: {previous_candle.close:.2f}")
        print(f"  Latest candle close: {latest_candle.close:.2f}")
        print(f"  EMA value: {ema_value:.2f}")
        print(f"  Previous close vs EMA: {previous_candle.close:.2f} vs {ema_value:.2f} = {previous_candle.close > ema_value}")
        print(f"  Latest close vs EMA: {latest_candle.close:.2f} vs {ema_value:.2f} = {latest_candle.close > ema_value}")
        
        # Check for breakouts
        if previous_candle.close < ema_value and latest_candle.close > ema_value:
            print(f"  → UPWARD BREAKOUT DETECTED")
        elif previous_candle.close > ema_value and latest_candle.close < ema_value:
            print(f"  → DOWNWARD BREAKOUT DETECTED")
        else:
            print(f"  → No breakout detected")
        
        # Check for trap confirmation
        print(f"\nTRAP CONFIRMATION ANALYSIS:")
        print(f"  Previous close vs EMA: {previous_candle.close:.2f} vs {ema_value:.2f} = {previous_candle.close > ema_value}")
        print(f"  Latest close vs Previous close: {latest_candle.close:.2f} vs {previous_candle.close:.2f} = {latest_candle.close < previous_candle.close}")
        
        if previous_candle.close > ema_value and latest_candle.close < previous_candle.close:
            print(f"  → Bearish trap confirmed (price above EMA, then pulled back)")
        elif previous_candle.close < ema_value and latest_candle.close > previous_candle.close:
            print(f"  → Bullish trap confirmed (price below EMA, then pulled back)")
        else:
            print(f"  → No trap confirmation")
    print()
    
    # Definitive candle check
    print("DEFINITIVE CANDLE CHECK:")
    latest_candle = candles[-1]
    is_definitive = strategy._is_definitive_candle(latest_candle)
    
    candle_range = latest_candle.high - latest_candle.low
    body_size = abs(latest_candle.close - latest_candle.open)
    body_percentage = (body_size / candle_range * 100) if candle_range > 0 else 0
    body_percent_of_price = (body_size / latest_candle.close * 100) if latest_candle.close > 0 else 0
    
    print(f"  Body size: {body_size:.2f}")
    print(f"  Candle range: {candle_range:.2f}")
    print(f"  Body as % of range: {body_percentage:.1f}%")
    print(f"  Body as % of price: {body_percent_of_price:.3f}%")
    print(f"  Is definitive: {is_definitive}")
    print(f"    - Body ≥ 0.05% of price: {body_percent_of_price >= 0.05} ({body_percent_of_price:.3f}% >= 0.05%)")
    print(f"    - Body ≤ 0.20% of price: {body_percent_of_price <= 0.20} ({body_percent_of_price:.3f}% <= 0.20%)")
    print()
    
    # Full strategy analysis
    print("FULL STRATEGY ANALYSIS:")
    signal = None
    try:
        # We need to run this in an async context
        import asyncio
        async def analyze():
            return await strategy.analyze_symbol("NIFTY 50", candles, bypass_monday_check=True)
        
        signal = asyncio.run(analyze())
    except Exception as e:
        print(f"  Error in strategy analysis: {e}")
    
    if signal:
        print(f"  → SIGNAL GENERATED")
        print(f"    Direction: {signal.direction.value}")
        print(f"    Entry price: {signal.entry_price:.2f}")
        print(f"    Stop loss: {signal.stop_loss:.2f}")
        print(f"    Target: {signal.target:.2f}")
        print(f"    ADX: {signal.adx_value:.2f}")
        print(f"    EMA: {signal.ema_value:.2f}")
        print(f"    Confidence: {signal.confidence.value}")
        
        # Calculate risk/reward
        risk = abs(signal.entry_price - signal.stop_loss)
        reward = abs(signal.target - signal.entry_price)
        rr_ratio = reward / risk if risk > 0 else 0
        print(f"    Risk/Reward: 1:{rr_ratio:.2f}")
    else:
        print(f"  → No signal generated")
        
        # Let's check why no signal was generated by checking each step
        print(f"  Checking individual conditions:")
        if not in_entry_window:
            print(f"    - Not in entry window")
        if not is_definitive:
            print(f"    - Not a definitive candle")
        if ema_value is None:
            print(f"    - EMA could not be calculated")
        
        # Check trap detection even if no signal was generated
        if ema_value:
            trap_direction = strategy._detect_ema_trap(candles, ema_value)
            print(f"    - Trap direction: {trap_direction.value}")

def show_indicator_details(candles: List[CandleDataSchema]):
    """Show detailed indicator calculations"""
    print("\nDETAILED INDICATOR CALCULATIONS:")
    print("=" * 50)
    
    # Show EMA calculation step by step
    print("EMA(21) Calculation Details:")
    if len(candles) >= 21:
        closes = np.array([float(candle.close) for candle in candles[-21:]])
        print(f"  Using last 21 closing prices:")
        for i, close in enumerate(closes):
            print(f"    [{i+1:2d}] {close:8.2f}")
        
        # Calculate EMA using TA-Lib
        ema_values = talib.EMA(closes, timeperiod=21)
        print(f"  EMA values (last 5):")
        for i in range(max(0, len(ema_values)-5), len(ema_values)):
            if not np.isnan(ema_values[i]):
                print(f"    [{i+1:2d}] {ema_values[i]:8.2f}")
        
        print(f"  Current EMA(21): {ema_values[-1]:.2f}")
    
    print()
    
    # Show ADX calculation step by step
    print("ADX(14) Calculation Details:")
    if len(candles) >= 28:
        highs = np.array([float(candle.high) for candle in candles[-28:]])
        lows = np.array([float(candle.low) for candle in candles[-28:]])
        closes = np.array([float(candle.close) for candle in candles[-28:]])
        
        print(f"  Using last 28 candles for ADX calculation")
        print(f"  Highs (last 5): {[f'{h:8.2f}' for h in highs[-5:]]}")
        print(f"  Lows (last 5):  {[f'{l:8.2f}' for l in lows[-5:]]}")
        print(f"  Closes (last 5):{[f'{c:8.2f}' for c in closes[-5:]]}")
        
        # Calculate ADX using TA-Lib
        adx_values = talib.ADX(highs, lows, closes, timeperiod=14)
        valid_adx_values = adx_values[~np.isnan(adx_values)]
        
        if len(valid_adx_values) > 0:
            print(f"  Valid ADX values (last 5):")
            for i in range(max(0, len(valid_adx_values)-5), len(valid_adx_values)):
                print(f"    [{i+1:2d}] {valid_adx_values[i]:8.2f}")
            
            print(f"  Current ADX(14): {valid_adx_values[-1]:.2f}")
        else:
            print(f"  No valid ADX values calculated")

if __name__ == "__main__":
    print("Generating comprehensive sample data for EMA trap analysis...")
    sample_candles = generate_sample_data()
    
    print(f"Generated {len(sample_candles)} sample candles")
    print()
    
    detailed_ema_analysis(sample_candles)
    show_indicator_details(sample_candles)
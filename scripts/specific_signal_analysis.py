#!/usr/bin/env python3
"""
Specific Signal Analysis Script for the EMA Trap Strategy
Analyzes a specific case from our backtest in detail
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

# Sample data from one of our successful trades in the backtest
# This is based on the signal: 01-24 10:05 | DOWNWARD | Entry: 18139.7 | SL: 18173.4 | Target: 18072.4 | ADX: 25.0
sample_candles = [
    # Times around 10:05 AM on Jan 24, 2023
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 9, 50), open=18100.0, high=18120.0, low=18080.0, close=18110.0, volume=1000),
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 9, 55), open=18110.0, high=18135.0, low=18105.0, close=18130.0, volume=1100),
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 10, 0), open=18130.0, high=18150.0, low=18125.0, close=18145.0, volume=1200),
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 10, 5), open=18145.0, high=18160.0, low=18120.0, close=18139.7, volume=1300),  # Entry candle
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 10, 10), open=18139.7, high=18150.0, low=18130.0, close=18140.0, volume=1100),
    CandleDataSchema(symbol="NIFTY 50", timestamp=datetime(2023, 1, 24, 10, 15), open=18140.0, high=18145.0, low=18125.0, close=18130.0, volume=1000),
]

def detailed_ema_analysis(candles: List[CandleDataSchema]):
    """Perform detailed analysis of EMA calculations and trap detection"""
    print("DETAILED EMA TRAP STRATEGY ANALYSIS")
    print("=" * 60)
    
    strategy = EMATrapStrategy()
    
    # Check if we're in entry window
    current_time = candles[-1].timestamp.time()
    in_entry_window = strategy._is_in_entry_window(current_time)
    print(f"Current time: {current_time}")
    print(f"In entry window: {in_entry_window}")
    print()
    
    # Show candle data
    print("CANDLE DATA:")
    for i, candle in enumerate(candles):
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

def manual_ema_calculation(candles: List[CandleDataSchema], period: int = 21):
    """Manually calculate EMA to verify our implementation"""
    print("MANUAL EMA CALCULATION (Verification):")
    if len(candles) < period:
        print(f"  Not enough candles for {period}-period EMA")
        return
    
    # Extract closing prices
    closes = np.array([float(candle.close) for candle in candles[-period:]])
    print(f"  Using last {len(closes)} closing prices:")
    for i, close in enumerate(closes):
        print(f"    [{i}] {close:.2f}")
    
    # Calculate EMA using TA-Lib
    ema_values = talib.EMA(closes, timeperiod=period)
    print(f"  TA-Lib EMA values:")
    for i, ema in enumerate(ema_values):
        print(f"    [{i}] {ema:.2f}")
    
    # Manual EMA calculation (simplified)
    # EMA = (Close - EMA_prev) * multiplier + EMA_prev
    # Where multiplier = 2 / (N + 1) for N periods
    multiplier = 2 / (period + 1)
    print(f"  Manual calculation (multiplier = {multiplier:.4f}):")
    
    # Simple moving average for first EMA value
    sma = np.mean(closes[:period])
    print(f"    Initial SMA (first {period} values): {sma:.2f}")
    
    # Calculate EMA values step by step
    ema_manual = [sma]  # First EMA value is SMA
    for i in range(1, len(closes)):
        ema_val = (closes[i] - ema_manual[-1]) * multiplier + ema_manual[-1]
        ema_manual.append(ema_val)
    
    print(f"  Manual EMA values:")
    for i, ema in enumerate(ema_manual):
        print(f"    [{i}] {ema:.2f}")
    
    print(f"  Comparison with TA-Lib (last value):")
    print(f"    TA-Lib: {ema_values[-1]:.2f}")
    print(f"    Manual: {ema_manual[-1]:.2f}")
    print(f"    Difference: {abs(ema_values[-1] - ema_manual[-1]):.4f}")

if __name__ == "__main__":
    print("Analyzing specific EMA trap signal case...")
    print()
    
    detailed_ema_analysis(sample_candles)
    print()
    manual_ema_calculation(sample_candles)
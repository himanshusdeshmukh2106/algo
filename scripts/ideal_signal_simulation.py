#!/usr/bin/env python3
"""
Ideal Signal Simulation for the EMA Trap Strategy
Creates a scenario where all conditions are met for a successful signal
"""

import sys
from datetime import datetime, time, timedelta
from typing import List
import numpy as np
import talib

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema

def create_ideal_bullish_trap_scenario():
    """Create an ideal scenario for a bullish trap signal"""
    candles = []
    
    # Base timestamp - set to be within entry window 10:00-11:00
    base_time = datetime(2023, 1, 24, 9, 45)  # Start before entry window
    
    # Create 30 candles with a pattern that leads to a bullish trap
    for i in range(30):
        timestamp = base_time + timedelta(minutes=i*5)
        
        if i < 20:
            # Initial consolidation below EMA
            base_price = 18000.0 + (i * 5)  # Gradual upward movement
            open_price = base_price + np.random.normal(0, 10)
            close_price = open_price + np.random.normal(0, 15)
            high_price = max(open_price, close_price) + abs(np.random.normal(0, 10))
            low_price = min(open_price, close_price) - abs(np.random.normal(0, 10))
        elif i == 20:
            # Strong downward breakout below EMA (fake move)
            open_price = 18100.0
            close_price = 18050.0
            high_price = 18110.0
            low_price = 18040.0
        elif i == 21:
            # Trap confirmation - price pulls back up
            open_price = 18050.0
            close_price = 18080.0
            high_price = 18090.0
            low_price = 18045.0
        elif i == 22:
            # Confirmation candle
            open_price = 18080.0
            close_price = 18100.0
            high_price = 18110.0
            low_price = 18070.0
        elif i == 23:
            # Strong definitive candle for entry - within entry window
            open_price = 18100.0
            close_price = 18130.0  # Strong bullish close
            high_price = 18140.0
            low_price = 18095.0
        else:
            # Additional candles
            open_price = 18130.0 + (i - 24) * 5
            close_price = open_price + np.random.normal(0, 15)
            high_price = max(open_price, close_price) + abs(np.random.normal(0, 10))
            low_price = min(open_price, close_price) - abs(np.random.normal(0, 10))
        
        candle = CandleDataSchema(
            symbol="NIFTY 50",
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=1000 + i * 50
        )
        candles.append(candle)
    
    return candles

def create_ideal_bearish_trap_scenario():
    """Create an ideal scenario for a bearish trap signal"""
    candles = []
    
    # Base timestamp - set to be within entry window 10:00-11:00
    base_time = datetime(2023, 1, 24, 10, 15)  # Within entry window
    
    # Create 30 candles with a pattern that leads to a bearish trap
    for i in range(30):
        timestamp = base_time + timedelta(minutes=i*5)
        
        if i < 20:
            # Initial consolidation above EMA
            base_price = 18200.0 - (i * 5)  # Gradual downward movement
            open_price = base_price + np.random.normal(0, 10)
            close_price = open_price + np.random.normal(0, 15)
            high_price = max(open_price, close_price) + abs(np.random.normal(0, 10))
            low_price = min(open_price, close_price) - abs(np.random.normal(0, 10))
        elif i == 20:
            # Strong upward breakout above EMA (fake move)
            open_price = 18100.0
            close_price = 18150.0
            high_price = 18160.0
            low_price = 18090.0
        elif i == 21:
            # Trap confirmation - price pulls back down
            open_price = 18150.0
            close_price = 18120.0
            high_price = 18155.0
            low_price = 18110.0
        elif i == 22:
            # Confirmation candle
            open_price = 18120.0
            close_price = 18100.0
            high_price = 18125.0
            low_price = 18090.0
        elif i == 23:
            # Strong definitive candle for entry - within entry window
            open_price = 18100.0
            close_price = 18070.0  # Strong bearish close
            high_price = 18105.0
            low_price = 18060.0
        else:
            # Additional candles
            open_price = 18070.0 - (i - 24) * 5
            close_price = open_price + np.random.normal(0, 15)
            high_price = max(open_price, close_price) + abs(np.random.normal(0, 10))
            low_price = min(open_price, close_price) - abs(np.random.normal(0, 10))
        
        candle = CandleDataSchema(
            symbol="NIFTY 50",
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=1000 + i * 50
        )
        candles.append(candle)
    
    return candles

def analyze_scenario(candles: List[CandleDataSchema], scenario_name: str):
    """Analyze a specific scenario"""
    print(f"ANALYZING {scenario_name.upper()} SCENARIO")
    print("=" * 60)
    
    strategy = EMATrapStrategy()
    
    # Check if we're in entry window
    current_time = candles[-1].timestamp.time()
    in_entry_window = strategy._is_in_entry_window(current_time)
    print(f"Current time: {current_time}")
    print(f"In entry window (10:00-11:00): {in_entry_window}")
    print()
    
    # Show last few candles
    print("LAST 5 CANDLES:")
    for i in range(max(0, len(candles)-5), len(candles)):
        candle = candles[i]
        body_size = abs(candle.close - candle.open)
        candle_range = candle.high - candle.low
        body_pct = (body_size / candle_range * 100) if candle_range > 0 else 0
        body_pct_of_price = (body_size / candle.close * 100) if candle.close > 0 else 0
        marker = " ← ENTRY CANDLE" if i == len(candles) - 1 else ""
        print(f"  {candle.timestamp.strftime('%H:%M')} - O:{candle.open:8.1f} H:{candle.high:8.1f} L:{candle.low:8.1f} C:{candle.close:8.1f} "
              f"(Body:{body_pct:5.1f}% of range, {body_pct_of_price:6.3f}% of price){marker}")
    print()
    
    # Calculate indicators
    ema_value = strategy._calculate_ema(candles)
    adx_value = strategy._calculate_adx(candles)
    
    print("INDICATORS:")
    print(f"  EMA(21): {ema_value:.2f}" if ema_value else "  EMA(21): Unable to calculate")
    print(f"  ADX(14): {adx_value:.2f}" if adx_value else "  ADX(14): Unable to calculate")
    if adx_value:
        is_adx_valid = strategy._is_adx_valid(adx_value)
        print(f"  ADX in valid range [20-36]: {is_adx_valid}")
    print()
    
    # EMA crossover and trap analysis
    if ema_value and len(candles) >= 2:
        latest_candle = candles[-1]
        previous_candle = candles[-2]
        
        print("EMA ANALYSIS:")
        print(f"  Previous close: {previous_candle.close:.2f}")
        print(f"  Latest close: {latest_candle.close:.2f}")
        print(f"  EMA value: {ema_value:.2f}")
        print(f"  Previous close vs EMA: {previous_candle.close > ema_value}")
        print(f"  Latest close vs EMA: {latest_candle.close > ema_value}")
        
        # Check for trap confirmation
        trap_direction = strategy._detect_ema_trap(candles, ema_value)
        print(f"  Trap direction: {trap_direction.value}")
        print()
    
    # Definitive candle check
    print("DEFINITIVE CANDLE CHECK:")
    latest_candle = candles[-1]
    is_definitive = strategy._is_definitive_candle(latest_candle)
    
    candle_range = latest_candle.high - latest_candle.low
    body_size = abs(latest_candle.close - latest_candle.open)
    body_percentage = (body_size / candle_range * 100) if candle_range > 0 else 0
    body_percent_of_price = (body_size / latest_candle.close * 100) if latest_candle.close > 0 else 0
    
    print(f"  Body size: {body_size:.2f} ({body_percent_of_price:.3f}% of price)")
    print(f"  Body as % of range: {body_percentage:.1f}%")
    print(f"  Is definitive: {is_definitive}")
    print(f"    - Body ≥ 50% of range: {body_percentage >= 50}")
    print(f"    - Body ≥ 0.05% of price: {body_percent_of_price >= 0.05}")
    print(f"    - Body ≤ 0.20% of price: {body_percent_of_price <= 0.20}")
    print()
    
    # Full strategy analysis
    print("STRATEGY ANALYSIS:")
    signal = None
    try:
        import asyncio
        async def analyze():
            return await strategy.analyze_symbol("NIFTY 50", candles, bypass_monday_check=True)
        
        signal = asyncio.run(analyze())
    except Exception as e:
        print(f"  Error in strategy analysis: {e}")
    
    if signal:
        print(f"  → SIGNAL GENERATED!")
        print(f"    Direction: {signal.direction.value}")
        print(f"    Entry price: {signal.entry_price:.2f}")
        print(f"    Stop loss: {signal.stop_loss:.2f}")
        print(f"    Target: {signal.target:.2f}")
        print(f"    ADX: {signal.adx_value:.2f}")
        print(f"    EMA: {signal.ema_value:.2f}")
        print(f"    Confidence: {signal.confidence.value}")
        
        # Calculate trade parameters
        candle_size = latest_candle.high - latest_candle.low
        risk = abs(signal.entry_price - signal.stop_loss)
        reward = abs(signal.target - signal.entry_price)
        rr_ratio = reward / risk if risk > 0 else 0
        
        print(f"    Candle size: {candle_size:.2f}")
        print(f"    Risk: {risk:.2f}")
        print(f"    Reward: {reward:.2f}")
        print(f"    Risk/Reward: 1:{rr_ratio:.2f}")
    else:
        print(f"  → No signal generated")
        
        # Check why
        if not in_entry_window:
            print(f"    - Not in entry window")
        if not is_definitive:
            print(f"    - Not a definitive candle")
        if ema_value is None:
            print(f"    - EMA could not be calculated")

if __name__ == "__main__":
    print("Creating and analyzing ideal EMA trap scenarios...")
    print()
    
    # Analyze bullish trap scenario
    bullish_candles = create_ideal_bullish_trap_scenario()
    analyze_scenario(bullish_candles, "bullish trap")
    
    print("\n" + "="*80 + "\n")
    
    # Analyze bearish trap scenario
    bearish_candles = create_ideal_bearish_trap_scenario()
    analyze_scenario(bearish_candles, "bearish trap")
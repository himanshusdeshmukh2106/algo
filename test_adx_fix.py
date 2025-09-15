#!/usr/bin/env python3
"""
Test script to verify the ADX calculation fix
"""

import sys
import numpy as np
import talib
from datetime import datetime
from app.models.schemas import CandleDataSchema

# Add the app directory to the path
sys.path.append('.')

from app.strategies.consolidation_breakout import ConsolidationBreakoutStrategy

def create_test_candles(count=50):
    """Create test candle data"""
    candles = []
    base_price = 1000.0
    timestamp = datetime.now()
    
    for i in range(count):
        # Create some realistic price movements
        open_price = base_price + np.random.normal(0, 2)
        high_price = open_price + abs(np.random.normal(0, 5))
        low_price = open_price - abs(np.random.normal(0, 5))
        close_price = np.random.uniform(low_price, high_price)
        volume = np.random.randint(10000, 100000)
        
        candle = CandleDataSchema(
            symbol="TEST",
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=volume
        )
        candles.append(candle)
        base_price = close_price
    
    return candles

def test_adx_calculation():
    """Test the ADX calculation fix"""
    print("Testing ADX calculation fix...")
    
    # Create test candles
    test_candles = create_test_candles(50)
    
    # Initialize strategy
    strategy = ConsolidationBreakoutStrategy()
    
    # Test with different numbers of candles
    for candle_count in [25, 28, 30, 50]:
        print(f"\nTesting with {candle_count} candles:")
        candles_subset = test_candles[:candle_count]
        adx_value = strategy._calculate_adx(candles_subset)
        print(f"  ADX value: {adx_value}")
        
        # Also test the original method for comparison
        if candle_count >= 25:
            try:
                high_prices = np.array([float(candle.high) for candle in candles_subset[-25:]])
                low_prices = np.array([float(candle.low) for candle in candles_subset[-25:]])
                close_prices = np.array([float(candle.close) for candle in candles_subset[-25:]])
                
                adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=14)
                original_adx = adx_values[-1] if not np.isnan(adx_values[-1]) else 0.0
                print(f"  Original method ADX: {original_adx}")
            except Exception as e:
                print(f"  Original method error: {e}")

if __name__ == "__main__":
    test_adx_calculation()
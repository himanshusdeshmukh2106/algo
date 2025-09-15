#!/usr/bin/env python3
"""
Test script to verify the consolidation box analysis fix
"""

import sys
import numpy as np
from datetime import datetime, timedelta
from app.models.schemas import CandleDataSchema

# Add the app directory to the path
sys.path.append('.')

from app.strategies.consolidation_breakout import ConsolidationBreakoutStrategy

def create_test_candles(count=100):
    """Create test candle data with some consolidation patterns"""
    candles = []
    base_price = 1000.0
    start_time = datetime.now().replace(hour=9, minute=15, second=0, microsecond=0)
    
    for i in range(count):
        # Create timestamp
        timestamp = start_time + timedelta(minutes=i)
        
        # Create some realistic price movements
        open_price = base_price + np.random.normal(0, 1)
        
        # Create some consolidation periods (small body candles)
        if 20 <= i <= 22 or 50 <= i <= 52:  # Create consolidation patterns
            high_price = open_price + abs(np.random.normal(0, 0.5))  # Small range
            low_price = open_price - abs(np.random.normal(0, 0.5))   # Small range
        else:
            high_price = open_price + abs(np.random.normal(0, 3))
            low_price = open_price - abs(np.random.normal(0, 3))
            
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

def test_consolidation_analysis():
    """Test the consolidation box analysis with the ADX fix"""
    print("Testing consolidation box analysis with ADX fix...")
    
    # Create test candles
    test_candles = create_test_candles(100)
    
    # Initialize strategy
    strategy = ConsolidationBreakoutStrategy()
    
    # Test the analysis similar to what the script does
    print(f"\nTesting analysis with {len(test_candles)} candles:")
    
    # Process candles in the entry window (9:18 AM to 10:30 AM)
    processed_candles = 0
    signals_generated = 0
    
    # Start from index 50 (we need at least 50 candles for robust ADX calculation)
    for i in range(50, len(test_candles)):
        current_candle = test_candles[i]
        current_time = current_candle.timestamp.time()
        
        # Check if in entry window (9:18 AM to 10:30 AM)
        if strategy.trading_start_time <= current_time <= strategy.strategy_end_time:
            processed_candles += 1
            # Use last 50 candles for analysis
            analysis_candles = test_candles[i-49:i+1]
            
            # Try to generate signal
            # Note: This is an async method, so we'll just test the ADX calculation directly
            adx_value = strategy._calculate_adx(analysis_candles)
            
            print(f"  Candle {i} at {current_candle.timestamp.strftime('%H:%M:%S')}: ADX = {adx_value}")
            
            # Also test consolidation detection
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                consolidation_box = loop.run_until_complete(
                    strategy._detect_consolidation_pattern("TEST", analysis_candles)
                )
                
                if consolidation_box and consolidation_box.is_valid:
                    print(f"    Consolidation box found: {consolidation_box.support_level:.2f} - {consolidation_box.resistance_level:.2f}")
                else:
                    print(f"    No consolidation box found")
            except Exception as e:
                print(f"    Error detecting consolidation: {e}")
            
            # Break after a few tests to keep output manageable
            if processed_candles >= 5:
                break
    
    print(f"\nProcessed {processed_candles} candles in entry window")

if __name__ == "__main__":
    test_consolidation_analysis()
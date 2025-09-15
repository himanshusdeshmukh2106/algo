#!/usr/bin/env python3
"""
Test script for the updated EMA Trap Strategy candle size filter
"""

import asyncio
import sys
from datetime import datetime
from typing import List

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema

async def test_candle_size_filter():
    """Test the candle size filter for entry candles"""
    strategy = EMATrapStrategy()
    
    print("Testing candle size filter for entry candles...")
    
    # Test case 1: Candle with size < 0.05% of price (should be False)
    small_candle = CandleDataSchema(
        symbol="TEST",
        timestamp=datetime.now().replace(hour=9, minute=20),
        open=100.0,
        high=100.04,  # Size: 0.04 (0.04% of price)
        low=100.0,
        close=100.02,
        volume=1000
    )
    
    is_definitive = strategy._is_definitive_candle(small_candle)
    print(f"Small candle test (0.04% of price): {is_definitive} (should be False)")
    
    # Test case 2: Candle with size = 0.05% of price (should be True)
    min_size_candle = CandleDataSchema(
        symbol="TEST",
        timestamp=datetime.now().replace(hour=9, minute=25),
        open=100.0,
        high=100.05,  # Size: 0.05 (0.05% of price)
        low=100.0,
        close=100.02,
        volume=1000
    )
    
    is_definitive = strategy._is_definitive_candle(min_size_candle)
    print(f"Min size candle test (0.05% of price): {is_definitive} (should be True)")
    
    # Test case 3: Candle with size = 0.20% of price (should be True)
    max_size_candle = CandleDataSchema(
        symbol="TEST",
        timestamp=datetime.now().replace(hour=9, minute=30),
        open=100.0,
        high=100.20,  # Size: 0.20 (0.20% of price)
        low=100.0,
        close=100.10,
        volume=1000
    )
    
    is_definitive = strategy._is_definitive_candle(max_size_candle)
    print(f"Max size candle test (0.20% of price): {is_definitive} (should be True)")
    
    # Test case 4: Candle with size > 0.20% of price (should be False)
    large_candle = CandleDataSchema(
        symbol="TEST",
        timestamp=datetime.now().replace(hour=9, minute=35),
        open=100.0,
        high=100.25,  # Size: 0.25 (0.25% of price)
        low=100.0,
        close=100.10,
        volume=1000
    )
    
    is_definitive = strategy._is_definitive_candle(large_candle)
    print(f"Large candle test (0.25% of price): {is_definitive} (should be False)")
    
    # Test case 5: Realistic NIFTY 50 candle
    nifty_candle = CandleDataSchema(
        symbol="NIFTY 50",
        timestamp=datetime.now().replace(hour=9, minute=40),
        open=18000.0,
        high=18030.0,  # Size: 30 (0.167% of price)
        low=18000.0,
        close=18015.0,
        volume=50000
    )
    
    is_definitive = strategy._is_definitive_candle(nifty_candle)
    print(f"NIFTY 50 candle test (0.167% of price): {is_definitive} (should be True)")

async def main():
    """Run all tests"""
    print("Running tests for updated EMA Trap Strategy candle size filter...")
    
    await test_candle_size_filter()
    
    print("\nTests completed!")

if __name__ == "__main__":
    asyncio.run(main())
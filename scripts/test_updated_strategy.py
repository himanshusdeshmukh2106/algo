#!/usr/bin/env python3
"""
Test script for the updated EMA Trap Strategy with ADX >= 25 and trailing stop loss
"""

import asyncio
import sys
from datetime import datetime, time, timedelta
from typing import List

# Add the app directory to the path
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy
from app.models.schemas import CandleDataSchema

async def test_adx_threshold():
    """Test that strategy only trades when ADX >= 25"""
    strategy = EMATrapStrategy()
    
    print("Testing ADX threshold (>= 25)...")
    
    # Create mock candles for testing within entry window
    candles = []
    # Set time within first entry window (9:15-9:30)
    base_time = datetime(2023, 1, 15, 9, 15, 0)  # A specific date/time within entry window
    
    # Create 30 mock candles to satisfy the minimum requirement for indicator calculations
    for i in range(30):
        candle_time = base_time + timedelta(minutes=i*3)  # 3-minute intervals
        candle = CandleDataSchema(
            symbol="NIFTY 50",
            timestamp=candle_time,
            open=18000 + i*10,
            high=18015 + i*10,
            low=17995 + i*10,
            close=18005 + i*10,
            volume=100000 + i*1000
        )
        candles.append(candle)
    
    print(f"Latest candle time: {candles[-1].timestamp}")
    print(f"Current time in entry window: {strategy._is_in_entry_window(candles[-1].timestamp.time())}")
    print(f"Number of candles: {len(candles)}")
    
    # Test with ADX below 25 (should not generate signal)
    # Mock the ADX calculation to return a low value
    original_calculate_adx = strategy._calculate_adx
    
    def mock_low_adx(candles):
        return 20.0  # Below minimum of 25
    
    strategy._calculate_adx = mock_low_adx
    
    signal = await strategy.analyze_symbol("NIFTY 50", candles, bypass_monday_check=True)
    print(f"Signal with ADX < 25: {signal is not None} (should be False)")
    
    # Test with ADX at 25 (should generate signal)
    def mock_min_adx(candles):
        return 25.0  # Exactly at minimum
    
    strategy._calculate_adx = mock_min_adx
    
    # Mock EMA calculation
    original_calculate_ema = strategy._calculate_ema
    
    def mock_ema(candles):
        return 18000  # Fixed EMA value
    
    strategy._calculate_ema = mock_ema
    
    # Mock trap detection to return DOWNWARD
    original_detect_trap = strategy._detect_ema_trap
    
    def mock_trap(candles, ema_value):
        from app.strategies.ema_trap_strategy import TrapDirection
        # Make sure we have a valid trap pattern
        # Previous candle close above EMA, latest candle close below previous close
        candles[-2].close = ema_value + 10  # Above EMA
        candles[-1].close = candles[-2].close - 5  # Below previous close
        return TrapDirection.DOWNWARD
    
    strategy._detect_ema_trap = mock_trap
    
    # Mock definitive candle check
    original_is_definitive = strategy._is_definitive_candle
    
    def mock_definitive(candle):
        return True  # Always return True for this test
    
    strategy._is_definitive_candle = mock_definitive
    
    # Mock context safety check
    original_context_safe = strategy._is_context_safe
    
    def mock_context_safe(context_candles, signal_direction, atr_value):
        return True  # Always return True for this test
    
    strategy._is_context_safe = mock_context_safe
    
    signal = await strategy.analyze_symbol("NIFTY 50", candles, bypass_monday_check=True)
    print(f"Signal with ADX = 25: {signal is not None} (should be True)")
    
    if signal:
        print(f"  Entry price: {signal.entry_price}")
        print(f"  Stop loss: {signal.stop_loss}")
        print(f"  Target (1:2): {signal.target}")
        print(f"  Breakeven price: {signal.breakeven_price}")
        print(f"  Target (1:3): {signal.target_1_3}")
    
    # Restore original methods
    strategy._calculate_adx = original_calculate_adx
    strategy._calculate_ema = original_calculate_ema
    strategy._detect_ema_trap = original_detect_trap
    strategy._is_definitive_candle = original_is_definitive
    strategy._is_context_safe = original_context_safe

async def test_trailing_stop_levels():
    """Test that trailing stop levels are calculated correctly"""
    strategy = EMATrapStrategy()
    
    print("\nTesting trailing stop levels...")
    
    # Create a test candle
    test_candle = CandleDataSchema(
        symbol="TEST",
        timestamp=datetime.now().replace(hour=9, minute=20),
        open=100.0,
        high=102.0,
        low=98.0,
        close=101.0,
        volume=1000
    )
    
    # Mock EMA and ADX values
    ema_value = 100.5
    adx_value = 30.0
    
    # Mock trap direction to UPWARD (BUY)
    from app.strategies.ema_trap_strategy import TrapDirection
    trap_direction = TrapDirection.UPWARD
    
    # Generate signal
    signal = strategy._generate_trap_signal("TEST", test_candle, trap_direction, ema_value, adx_value)
    
    if signal:
        candle_size = test_candle.high - test_candle.low  # 4.0
        risk = signal.entry_price - signal.stop_loss  # Should be 1.5 * candle_size = 6.0
        expected_target_1_2 = signal.entry_price + (risk * 2.0)  # 101 + 12 = 113
        expected_target_1_3 = signal.entry_price + (risk * 3.0)  # 101 + 18 = 119
        expected_target_1_4 = signal.entry_price + (risk * 4.0)  # 101 + 24 = 125
        expected_breakeven = signal.entry_price  # 101
        
        print(f"Candle size: {candle_size}")
        print(f"Risk: {risk}")
        print(f"Entry price: {signal.entry_price}")
        print(f"Stop loss: {signal.stop_loss}")
        print(f"Target (1:2): {signal.target} (expected: {expected_target_1_2})")
        print(f"Target (1:3): {signal.target_1_3} (expected: {expected_target_1_3})")
        print(f"Target (1:4): {expected_target_1_4}")
        print(f"Breakeven price: {signal.breakeven_price} (expected: {expected_breakeven})")
        
        # Verify calculations
        assert abs(risk - (candle_size * 1.5)) < 0.001, "Risk calculation incorrect"
        assert abs(signal.target - expected_target_1_2) < 0.001, "1:2 target calculation incorrect"
        assert abs(signal.target_1_3 - expected_target_1_3) < 0.001, "1:3 target calculation incorrect"
        print("All trailing stop level calculations are correct!")

async def main():
    """Run all tests"""
    print("Running tests for updated EMA Trap Strategy...")
    
    await test_adx_threshold()
    await test_trailing_stop_levels()
    
    print("\nAll tests completed!")

if __name__ == "__main__":
    asyncio.run(main())
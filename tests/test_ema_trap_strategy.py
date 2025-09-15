"""
Test cases for the EMA Trap Strategy
"""

import unittest
import asyncio
from datetime import datetime, time
from app.strategies.ema_trap_strategy import EMATrapStrategy, TrapDirection
from app.models.schemas import CandleDataSchema, TradeType

class TestEMATrapStrategy(unittest.TestCase):
    """Test cases for EMA Trap Strategy"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.strategy = EMATrapStrategy()
        self.sample_candles = [
            CandleDataSchema(
                symbol="INFY",
                timestamp=datetime(2024, 1, 1, 9, 15),
                open=100.0,
                high=101.0,
                low=99.0,
                close=100.5,
                volume=1000
            ),
            CandleDataSchema(
                symbol="INFY",
                timestamp=datetime(2024, 1, 1, 9, 20),
                open=100.5,
                high=102.0,
                low=100.0,
                close=101.5,
                volume=1200
            ),
            CandleDataSchema(
                symbol="INFY",
                timestamp=datetime(2024, 1, 1, 9, 25),
                open=101.5,
                high=101.8,
                low=100.8,
                close=101.2,
                volume=800
            )
        ]
    
    def test_is_in_entry_window(self):
        """Test entry window detection"""
        # Test time within first slot
        time_in_slot_1 = time(9, 20)
        self.assertTrue(self.strategy._is_in_entry_window(time_in_slot_1))
        
        # Test time within second slot
        time_in_slot_2 = time(10, 30)
        self.assertTrue(self.strategy._is_in_entry_window(time_in_slot_2))
        
        # Test time outside slots
        time_outside_slots = time(9, 45)
        self.assertFalse(self.strategy._is_in_entry_window(time_outside_slots))
    
    def test_is_definitive_candle(self):
        """Test definitive candle validation"""
        # Create a candle that does NOT meet requirements (body < 50% of range)
        weak_candle = CandleDataSchema(
            symbol="INFY",
            timestamp=datetime(2024, 1, 1, 9, 15),
            open=100.0,
            high=101.0,
            low=99.0,
            close=100.8,  # Body = 0.8, Range = 2.0, Body % of range = 40%
            volume=1000
        )
        
        # This candle doesn't meet the 50% requirement
        self.assertFalse(self.strategy._is_definitive_candle(weak_candle))
        
        # Create a candle that meets all requirements:
        # Price around 2000, candle range 4.0 (high=2002.0, low=1998.0)
        # Body = 2.0 (close=2001.0, open=1999.0), which is 50% of range
        # Body as % of price = 2.0/2000.0 = 0.1% (≤ 0.20% max)
        strong_candle = CandleDataSchema(
            symbol="INFY",
            timestamp=datetime(2024, 1, 1, 9, 15),
            open=1999.0,
            high=2002.0,   # Range = 4.0
            low=1998.0,
            close=2001.0,  # Body = 2.0 (50% of range), Body % of price = 0.1% (≤ 0.20% max)
            volume=1000
        )
        
        # This candle should meet all requirements
        self.assertTrue(self.strategy._is_definitive_candle(strong_candle))
    
    def test_is_adx_valid(self):
        """Test ADX validation"""
        # Test valid ADX values
        self.assertTrue(self.strategy._is_adx_valid(25.0))
        self.assertTrue(self.strategy._is_adx_valid(20.0))  # Minimum
        self.assertTrue(self.strategy._is_adx_valid(36.0))  # Maximum
        
        # Test invalid ADX values
        self.assertFalse(self.strategy._is_adx_valid(19.0))  # Below minimum
        self.assertFalse(self.strategy._is_adx_valid(37.0))  # Above maximum
    
    def test_stop_loss_calculation(self):
        """Test stop loss calculation based on candle size"""
        # Create a test candle
        test_candle = CandleDataSchema(
            symbol="INFY",
            timestamp=datetime(2024, 1, 1, 9, 15),
            open=1999.0,
            high=2002.0,   # Range = 4.0
            low=1998.0,
            close=2001.0,
            volume=1000
        )
        
        # Candle size = high - low = 2002.0 - 1998.0 = 4.0
        # 1.5 times candle size = 6.0
        
        # For a BUY signal (trap up), stop loss should be entry_price - (candle_size * 1.5)
        # Stop loss = 2001.0 - (4.0 * 1.5) = 2001.0 - 6.0 = 1995.0
        
        # For a SELL signal (trap down), stop loss should be entry_price + (candle_size * 1.5)
        # Stop loss = 2001.0 + (4.0 * 1.5) = 2001.0 + 6.0 = 2007.0

if __name__ == '__main__':
    unittest.main()
"""
Unit tests for database operations

This module tests database models, operations, and data integrity
for the NIFTY 50 Trading System.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
import uuid

from app.database.operations import DatabaseService
from app.models.database import CandleData, ConsolidationBox, Trade, Indicator, TradingSignal
from app.database.connection import db_manager

@pytest.fixture
async def db_service():
    """Create database service for testing"""
    await db_manager.initialize()
    service = DatabaseService()
    yield service
    await db_manager.close()

@pytest.fixture
def sample_candle_data():
    """Sample candle data for testing"""
    return {
        "symbol": "RELIANCE",
        "timestamp": datetime.now(),
        "open": 2500.00,
        "high": 2510.00,
        "low": 2495.00,
        "close": 2505.00,
        "volume": 100000
    }

@pytest.fixture
def sample_trade_data():
    """Sample trade data for testing"""
    return {
        "symbol": "RELIANCE",
        "trade_type": "BREAKOUT_LONG",
        "entry_price": 2505.00,
        "entry_time": datetime.now(),
        "stop_loss": 2495.00,
        "target": 2525.00,
        "quantity": 10,
        "adx_value": 25.5
    }

class TestCandleDataModel:
    """Test CandleData model functionality"""
    
    def test_body_size_percent_calculation(self):
        """Test candle body size percentage calculation"""
        candle = CandleData(
            symbol="TEST",
            timestamp=datetime.now(),
            open=Decimal("100.00"),
            high=Decimal("105.00"),
            low=Decimal("95.00"),
            close=Decimal("102.00"),
            volume=1000
        )
        
        expected_body_size = 2.0  # (102-100)/100 * 100
        assert abs(candle.body_size_percent - expected_body_size) < 0.01
    
    def test_zero_open_price_handling(self):
        """Test handling of zero open price"""
        candle = CandleData(
            symbol="TEST",
            timestamp=datetime.now(),
            open=Decimal("0.00"),
            high=Decimal("105.00"),
            low=Decimal("95.00"),
            close=Decimal("102.00"),
            volume=1000
        )
        
        assert candle.body_size_percent == 0.0

class TestConsolidationBoxModel:
    """Test ConsolidationBox model functionality"""
    
    def test_box_height_calculation(self):
        """Test consolidation box height calculation"""
        box = ConsolidationBox(
            symbol="TEST",
            start_time=datetime.now(),
            end_time=datetime.now(),
            high=Decimal("2510.00"),
            low=Decimal("2495.00")
        )
        
        expected_height = 15.0  # 2510 - 2495
        assert abs(box.box_height - expected_height) < 0.01
    
    def test_box_midpoint_calculation(self):
        """Test consolidation box midpoint calculation"""
        box = ConsolidationBox(
            symbol="TEST",
            start_time=datetime.now(),
            end_time=datetime.now(),
            high=Decimal("2510.00"),
            low=Decimal("2490.00")
        )
        
        expected_midpoint = 2500.0  # (2510 + 2490) / 2
        assert abs(box.box_midpoint - expected_midpoint) < 0.01

class TestTradeModel:
    """Test Trade model functionality"""
    
    def test_trade_type_detection(self):
        """Test long/short trade type detection"""
        long_trade = Trade(
            symbol="TEST",
            trade_type="BREAKOUT_LONG",
            entry_price=Decimal("2500.00"),
            entry_time=datetime.now(),
            stop_loss=Decimal("2490.00"),
            target=Decimal("2520.00"),
            quantity=10
        )
        
        short_trade = Trade(
            symbol="TEST",
            trade_type="REVERSAL_SHORT",
            entry_price=Decimal("2500.00"),
            entry_time=datetime.now(),
            stop_loss=Decimal("2510.00"),
            target=Decimal("2480.00"),
            quantity=10
        )
        
        assert long_trade.is_long == True
        assert long_trade.is_short == False
        assert short_trade.is_long == False
        assert short_trade.is_short == True
    
    def test_risk_reward_calculation(self):
        """Test risk and reward amount calculations"""
        trade = Trade(
            symbol="TEST",
            trade_type="BREAKOUT_LONG",
            entry_price=Decimal("2500.00"),
            entry_time=datetime.now(),
            stop_loss=Decimal("2490.00"),
            target=Decimal("2520.00"),
            quantity=10
        )
        
        expected_risk = 10.0  # 2500 - 2490
        expected_reward = 20.0  # 2520 - 2500
        
        assert abs(trade.risk_amount - expected_risk) < 0.01
        assert abs(trade.reward_amount - expected_reward) < 0.01
    
    def test_unrealized_pnl_calculation(self):
        """Test unrealized PnL calculation"""
        long_trade = Trade(
            symbol="TEST",
            trade_type="BREAKOUT_LONG",
            entry_price=Decimal("2500.00"),
            entry_time=datetime.now(),
            stop_loss=Decimal("2490.00"),
            target=Decimal("2520.00"),
            quantity=10,
            status="OPEN"
        )
        
        # Current price above entry (profit)
        pnl_profit = long_trade.calculate_unrealized_pnl(2510.0)
        expected_profit = 100.0  # (2510 - 2500) * 10
        assert abs(pnl_profit - expected_profit) < 0.01
        
        # Current price below entry (loss)
        pnl_loss = long_trade.calculate_unrealized_pnl(2495.0)
        expected_loss = -50.0  # (2495 - 2500) * 10
        assert abs(pnl_loss - expected_loss) < 0.01

@pytest.mark.asyncio
class TestDatabaseOperations:
    """Test database operations"""
    
    async def test_store_and_retrieve_candle_data(self, db_service, sample_candle_data):
        """Test storing and retrieving candle data"""
        # Store candle data
        count = await db_service.store_candle_data([sample_candle_data])
        assert count == 1
        
        # Retrieve candle data
        candles = await db_service.get_recent_candles("RELIANCE", limit=1)
        assert len(candles) >= 1
        assert candles[-1].symbol == "RELIANCE"
        assert float(candles[-1].close) == 2505.00
    
    async def test_consolidation_box_operations(self, db_service):
        """Test consolidation box storage and retrieval"""
        box_data = {
            "symbol": "RELIANCE",
            "start_time": datetime.now() - timedelta(minutes=3),
            "end_time": datetime.now(),
            "high": 2510.00,
            "low": 2495.00,
            "candle_count": 3,
            "avg_body_size_percent": 0.04
        }
        
        # Store consolidation box
        box = await db_service.store_consolidation_box(box_data)
        assert box is not None
        assert box.symbol == "RELIANCE"
        
        # Retrieve active boxes
        active_boxes = await db_service.get_active_consolidation_boxes("RELIANCE")
        assert len(active_boxes) >= 1
        
        # Deactivate box
        success = await db_service.deactivate_consolidation_box(box.id)
        assert success == True
    
    async def test_trade_operations(self, db_service, sample_trade_data):
        """Test trade storage and updates"""
        # Save trade
        trade = await db_service.save_trade(sample_trade_data)
        assert trade is not None
        assert trade.symbol == "RELIANCE"
        assert trade.status == "OPEN"
        
        # Update trade
        updates = {
            "exit_price": 2520.00,
            "exit_time": datetime.now(),
            "pnl": 150.00,
            "status": "CLOSED",
            "exit_reason": "TARGET_HIT"
        }
        
        success = await db_service.update_trade(trade.id, updates)
        assert success == True
        
        # Retrieve trade history
        history = await db_service.get_trade_history("RELIANCE", limit=1)
        assert len(history) >= 1
    
    async def test_indicator_operations(self, db_service):
        """Test indicator value storage and retrieval"""
        timestamp = datetime.now()
        
        # Store indicator value
        success = await db_service.store_indicator_value(
            "RELIANCE", "ADX", 25.5, timestamp, 14
        )
        assert success == True
        
        # Retrieve latest indicator value
        value = await db_service.get_latest_indicator_value("RELIANCE", "ADX", 14)
        assert value is not None
        assert abs(value - 25.5) < 0.01
    
    async def test_trading_signal_operations(self, db_service):
        """Test trading signal storage"""
        signal_data = {
            "symbol": "RELIANCE",
            "signal_type": "BREAKOUT_LONG",
            "timestamp": datetime.now(),
            "entry_price": 2505.00,
            "stop_loss": 2495.00,
            "target": 2525.00,
            "adx_value": 25.5
        }
        
        # Save trading signal
        signal = await db_service.save_trading_signal(signal_data)
        assert signal is not None
        assert signal.symbol == "RELIANCE"
        assert signal.is_executed == False
    
    async def test_system_event_logging(self, db_service):
        """Test system event logging"""
        success = await db_service.log_system_event(
            "TEST_EVENT",
            "Test message",
            {"test_key": "test_value"},
            "INFO"
        )
        assert success == True
    
    async def test_trading_statistics(self, db_service):
        """Test trading statistics calculation"""
        stats = await db_service.get_trading_statistics("RELIANCE", days=30)
        assert "total_trades" in stats
        assert "win_rate" in stats
        assert "total_pnl" in stats

if __name__ == "__main__":
    pytest.main([__file__])
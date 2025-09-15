"""
Unit tests for the backtesting module
"""

import unittest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from app.backtesting.models import BacktestResult, TradeResult, Position, PositionStatus
from app.backtesting.metrics import PerformanceMetricsCalculator
from app.backtesting.trade_simulator import TradeSimulator
from app.models.schemas import TradeType

class TestBacktestingModels(unittest.TestCase):
    """Test backtesting data models"""
    
    def test_position_creation(self):
        """Test Position model creation"""
        entry_time = datetime.now()
        position = Position(
            symbol="RELIANCE",
            entry_time=entry_time,
            entry_price=2500.0,
            direction=TradeType.BUY,
            quantity=10,
            stop_loss=2490.0,
            target=2520.0
        )
        
        self.assertEqual(position.symbol, "RELIANCE")
        self.assertEqual(position.entry_price, 2500.0)
        self.assertEqual(position.direction, TradeType.BUY)
        self.assertEqual(position.quantity, 10)
        self.assertEqual(position.stop_loss, 2490.0)
        self.assertEqual(position.target, 2520.0)
        self.assertEqual(position.status, PositionStatus.OPEN)
    
    def test_trade_result_creation(self):
        """Test TradeResult model creation"""
        entry_time = datetime.now() - timedelta(hours=1)
        exit_time = datetime.now()
        
        trade = TradeResult(
            symbol="RELIANCE",
            entry_time=entry_time,
            exit_time=exit_time,
            entry_price=2500.0,
            exit_price=2510.0,
            direction=TradeType.BUY,
            quantity=10,
            pnl=100.0,
            pnl_percentage=0.4,
            status="WIN"
        )
        
        self.assertEqual(trade.symbol, "RELIANCE")
        self.assertEqual(trade.entry_price, 2500.0)
        self.assertEqual(trade.exit_price, 2510.0)
        self.assertEqual(trade.pnl, 100.0)
        self.assertEqual(trade.pnl_percentage, 0.4)
        self.assertEqual(trade.status, "WIN")

class TestPerformanceMetricsCalculator(unittest.TestCase):
    """Test performance metrics calculator"""
    
    def setUp(self):
        """Set up test data"""
        entry_time = datetime.now() - timedelta(hours=2)
        exit_time = datetime.now() - timedelta(hours=1)
        
        self.trades = [
            TradeResult("RELIANCE", entry_time, exit_time, 2500.0, 2510.0, TradeType.BUY, 10, 100.0, 0.4, "WIN"),
            TradeResult("RELIANCE", entry_time, exit_time, 2510.0, 2490.0, TradeType.BUY, 10, -200.0, -0.8, "LOSS"),
            TradeResult("RELIANCE", entry_time, exit_time, 2490.0, 2520.0, TradeType.BUY, 10, 300.0, 1.2, "WIN"),
        ]
    
    def test_calculate_win_rate(self):
        """Test win rate calculation"""
        win_rate = PerformanceMetricsCalculator.calculate_win_rate(self.trades)
        self.assertAlmostEqual(win_rate, 66.67, places=2)  # 2 out of 3 trades are winners
    
    def test_calculate_profit_factor(self):
        """Test profit factor calculation"""
        profit_factor = PerformanceMetricsCalculator.calculate_profit_factor(self.trades)
        # Gross profits: 100 + 300 = 400
        # Gross losses: 200
        # Profit factor: 400/200 = 2.0
        self.assertEqual(profit_factor, 2.0)
    
    def test_calculate_total_pnl(self):
        """Test total PnL calculation"""
        total_pnl = PerformanceMetricsCalculator.calculate_total_pnl(self.trades)
        self.assertEqual(total_pnl, 200.0)  # 100 - 200 + 300 = 200

class TestTradeSimulator(unittest.TestCase):
    """Test trade simulator"""
    
    def setUp(self):
        """Set up trade simulator"""
        self.simulator = TradeSimulator(initial_capital=100000.0)
    
    def test_execute_trade(self):
        """Test trade execution"""
        # Create a mock signal
        signal = Mock()
        signal.symbol = "RELIANCE"
        signal.entry_price = 2500.0
        signal.trade_type = TradeType.BUY
        signal.stop_loss = 2490.0
        signal.target = 2520.0
        signal.breakout_candle = Mock()
        signal.breakout_candle.timestamp = datetime.now()
        
        # Execute trade
        position = self.simulator.execute_trade(signal, quantity=10)
        
        # Verify position was created
        self.assertIsNotNone(position)
        self.assertEqual(len(self.simulator.open_positions), 1)
        self.assertEqual(self.simulator.current_capital, 100000.0 - (2500.0 * 10))
    
    def test_reset_simulator(self):
        """Test simulator reset"""
        # Add a position
        signal = Mock()
        signal.symbol = "RELIANCE"
        signal.entry_price = 2500.0
        signal.trade_type = TradeType.BUY
        signal.stop_loss = 2490.0
        signal.target = 2520.0
        signal.breakout_candle = Mock()
        signal.breakout_candle.timestamp = datetime.now()
        
        self.simulator.execute_trade(signal, quantity=10)
        self.assertEqual(len(self.simulator.open_positions), 1)
        
        # Reset simulator
        self.simulator.reset()
        self.assertEqual(len(self.simulator.open_positions), 0)
        self.assertEqual(len(self.simulator.closed_positions), 0)
        self.assertEqual(len(self.simulator.trade_history), 0)
        self.assertEqual(self.simulator.current_capital, 100000.0)

if __name__ == "__main__":
    unittest.main()
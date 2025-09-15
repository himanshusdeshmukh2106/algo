#!/usr/bin/env python3
"""
Test script to verify backtesting components work correctly with mock data
"""

import asyncio
import sys
from datetime import datetime
from unittest.mock import Mock, patch

# Add the app directory to the path
sys.path.append('.')

from app.backtesting.engine import BacktestingEngine
from app.backtesting.trade_simulator import TradeSimulator
from app.backtesting.metrics import PerformanceMetricsCalculator
from app.backtesting.models import BacktestResult, TradeResult
from app.backtesting.reporter import BacktestingReporter
from app.models.schemas import TradeType, CandleDataSchema

def test_backtesting_components():
    """Test backtesting components with mock data"""
    print("🧪 Testing Backtesting Components")
    print("=" * 50)
    
    # Test 1: Trade Simulator
    print("1. Testing Trade Simulator...")
    simulator = TradeSimulator(initial_capital=100000.0)
    
    # Create a mock signal
    signal = Mock()
    signal.symbol = "TEST"
    signal.entry_price = 100.0
    signal.trade_type = TradeType.BUY
    signal.stop_loss = 95.0
    signal.target = 110.0
    signal.breakout_candle = Mock()
    signal.breakout_candle.timestamp = datetime.now()
    
    # Execute trade
    position = simulator.execute_trade(signal, quantity=10)
    assert position is not None, "Trade execution failed"
    assert len(simulator.open_positions) == 1, "Position not added to open positions"
    assert simulator.current_capital == 99000.0, "Capital not updated correctly"
    print("   ✅ Trade Simulator works correctly")
    
    # Test 2: Performance Metrics Calculator
    print("2. Testing Performance Metrics Calculator...")
    
    # Create mock trades
    entry_time = datetime.now()
    exit_time = datetime.now()
    
    trades = [
        TradeResult("TEST", entry_time, exit_time, 100.0, 110.0, TradeType.BUY, 10, 1000.0, 10.0, "WIN"),
        TradeResult("TEST", entry_time, exit_time, 110.0, 105.0, TradeType.BUY, 10, -500.0, -4.55, "LOSS"),
    ]
    
    # Calculate metrics
    win_rate = PerformanceMetricsCalculator.calculate_win_rate(trades)
    profit_factor = PerformanceMetricsCalculator.calculate_profit_factor(trades)
    total_pnl = PerformanceMetricsCalculator.calculate_total_pnl(trades)
    
    assert win_rate == 50.0, f"Expected win rate 50.0, got {win_rate}"
    assert profit_factor == 2.0, f"Expected profit factor 2.0, got {profit_factor}"
    assert total_pnl == 500.0, f"Expected total PnL 500.0, got {total_pnl}"
    print("   ✅ Performance Metrics Calculator works correctly")
    
    # Test 3: Backtesting Reporter
    print("3. Testing Backtesting Reporter...")
    
    # Create a mock backtest result
    backtest_result = BacktestResult(
        symbol="TEST",
        start_date=datetime.now(),
        end_date=datetime.now(),
        trades=trades,
        initial_capital=100000.0
    )
    
    # Calculate metrics
    backtest_result = PerformanceMetricsCalculator.calculate_backtest_metrics(backtest_result)
    
    # Generate reports
    summary = BacktestingReporter.generate_summary_report(backtest_result)
    detailed = BacktestingReporter.generate_detailed_report(backtest_result)
    
    assert "win_rate" in summary, "Summary report missing win_rate"
    assert "trades" in detailed, "Detailed report missing trades"
    print("   ✅ Backtesting Reporter works correctly")
    
    print("\n🎉 All backtesting components work correctly!")
    return True

async def test_backtesting_engine_with_mock_data():
    """Test backtesting engine with mock data"""
    print("\n🧪 Testing Backtesting Engine with Mock Data")
    print("=" * 50)
    
    # Create backtesting engine
    engine = BacktestingEngine()
    
    # Mock the data fetcher to return mock data
    mock_candles = [
        CandleDataSchema(
            symbol="TEST",
            timestamp=datetime(2023, 1, 1, 9, 18),
            open=100.0,
            high=101.0,
            low=99.0,
            close=100.5,
            volume=1000
        ),
        CandleDataSchema(
            symbol="TEST",
            timestamp=datetime(2023, 1, 1, 9, 19),
            open=100.5,
            high=101.5,
            low=100.0,
            close=101.0,
            volume=1100
        ),
        CandleDataSchema(
            symbol="TEST",
            timestamp=datetime(2023, 1, 1, 9, 20),
            open=101.0,
            high=102.0,
            low=100.5,
            close=101.5,
            volume=1200
        )
    ]
    
    # Mock the strategy to return a signal for the first candle
    with patch.object(engine.data_fetcher, 'fetch_historical_data', return_value=mock_candles):
        with patch.object(engine.strategy, 'analyze_symbol') as mock_analyze:
            # Create a mock signal for the first trade
            mock_signal = Mock()
            mock_signal.symbol = "TEST"
            mock_signal.entry_price = 101.5
            mock_signal.trade_type = TradeType.BUY
            mock_signal.stop_loss = 100.0
            mock_signal.target = 104.5
            mock_signal.breakout_candle = mock_candles[2]
            mock_analyze.return_value = mock_signal
            
            # Run backtest
            result = await engine.run_backtest("TEST", datetime(2023, 1, 1), datetime(2023, 1, 1))
            
            # Verify results
            print(f"   Total trades: {result.total_trades}")
            print(f"   Win rate: {result.win_rate}%")
            print(f"   Total PnL: {result.total_pnl}")
            
            print("   ✅ Backtesting Engine works with mock data")
    
    print("\n🎉 Backtesting Engine test completed!")
    return True

def main():
    """Main test function"""
    print("🚀 Testing Backtesting Components")
    print("=" * 60)
    
    try:
        # Test components
        test_backtesting_components()
        
        # Test engine with mock data
        asyncio.run(test_backtesting_engine_with_mock_data())
        
        print("\n✅ All tests passed! The backtesting system is working correctly.")
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {str(e)}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
#!/usr/bin/env python3
"""
Demo script for the backtesting engine
"""

import asyncio
import sys
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.backtesting.engine import BacktestingEngine
from app.backtesting.reporter import BacktestingReporter

async def demo_single_symbol_backtest():
    """Demo single symbol backtest"""
    print("🎯 Demo: Single Symbol Backtest")
    print("=" * 50)
    
    # Create backtesting engine
    engine = BacktestingEngine()
    
    # For demo purposes, we'll use a short time period
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)  # Last 7 days
    
    # Run backtest for a single symbol (using a popular NIFTY 50 stock)
    symbol = "RELIANCE"
    print(f"Running backtest for {symbol}...")
    print(f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    
    try:
        result = await engine.run_backtest(symbol, start_date, end_date)
        
        # Generate report
        summary = BacktestingReporter.generate_summary_report(result)
        
        print(f"\n📊 Backtest Results for {symbol}:")
        print("-" * 40)
        print(f"Total Trades: {summary['total_trades']}")
        print(f"Win Rate: {summary['win_rate']}%")
        print(f"Total PnL: ₹{summary['total_pnl']:,.2f}")
        print(f"Profit Factor: {summary['profit_factor']}")
        print(f"Max Drawdown: {summary['max_drawdown']}%")
        print(f"Sharpe Ratio: {summary['sharpe_ratio']}")
        print(f"Return: {summary['return_percentage']}%")
        print(f"Final Capital: ₹{summary['final_capital']:,.2f}")
        
    except Exception as e:
        print(f"❌ Error running backtest: {str(e)}")

async def demo_multi_symbol_backtest():
    """Demo multi-symbol backtest"""
    print("\n\n🎯 Demo: Multi-Symbol Backtest")
    print("=" * 50)
    
    # Create backtesting engine
    engine = BacktestingEngine()
    
    # For demo purposes, we'll use a short time period
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)  # Last 7 days
    
    # Run backtest for multiple symbols
    symbols = ["RELIANCE", "TCS", "HDFCBANK"]
    print(f"Running backtest for {len(symbols)} symbols...")
    print(f"Symbols: {', '.join(symbols)}")
    print(f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    
    try:
        results = await engine.run_multi_symbol_backtest(symbols, start_date, end_date)
        
        print(f"\n📊 Multi-Symbol Backtest Results:")
        print("-" * 50)
        
        for symbol, result in results.items():
            summary = BacktestingReporter.generate_summary_report(result)
            print(f"\n{symbol}:")
            print(f"  Trades: {summary['total_trades']}")
            print(f"  Win Rate: {summary['win_rate']}%")
            print(f"  Total PnL: ₹{summary['total_pnl']:,.2f}")
            print(f"  Return: {summary['return_percentage']}%")
        
        # Generate comprehensive report
        BacktestingReporter.generate_multi_symbol_report(results, "demo_reports")
        print(f"\n📁 Detailed reports saved to 'demo_reports' directory")
        
    except Exception as e:
        print(f"❌ Error running multi-symbol backtest: {str(e)}")

async def main():
    """Main demo function"""
    print("🚀 NIFTY 50 Trading System - Backtesting Engine Demo")
    print("=" * 60)
    
    # Run single symbol demo
    await demo_single_symbol_backtest()
    
    # Run multi-symbol demo
    await demo_multi_symbol_backtest()
    
    print("\n\n✅ Demo completed successfully!")
    print("💡 To run your own backtests, use:")
    print("   python scripts/backtest_strategy.py --start-date 2023-01-01 --end-date 2023-12-31 --symbols RELIANCE,TCS,HDFCBANK")

if __name__ == "__main__":
    asyncio.run(main())
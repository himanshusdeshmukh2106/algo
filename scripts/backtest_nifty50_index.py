#!/usr/bin/env python3
"""
Backtesting Script for the NIFTY 50 Index
"""

import argparse
import asyncio
import sys
from datetime import datetime
from typing import List

# Add the app directory to the path
sys.path.append('.')

from app.backtesting.engine import BacktestingEngine
from app.backtesting.reporter import BacktestingReporter
from app.core.config import settings

async def run_nifty50_index_backtest(start_date: str, end_date: str, output_dir: str):
    """Run backtest for NIFTY 50 Index"""
    try:
        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Create backtesting engine
        engine = BacktestingEngine()
        
        # Run backtest for NIFTY 50 Index
        symbol = "NIFTY 50"
        print(f"Running backtest for {symbol}...")
        print(f"Period: {start_date} to {end_date}")
        
        result = await engine.run_backtest(symbol, start_dt, end_dt)
        
        # Generate and save report
        detailed_report = BacktestingReporter.generate_detailed_report(result)
        json_filename = f"{output_dir}/{symbol.replace(' ', '_')}_backtest_report.json"
        csv_filename = f"{output_dir}/{symbol.replace(' ', '_')}_trades.csv"
        
        BacktestingReporter.save_report_to_json(detailed_report, json_filename)
        BacktestingReporter.save_report_to_csv(result, csv_filename)
        
        # Print summary
        summary = BacktestingReporter.generate_summary_report(result)
        print(f"\nBacktest Results for {symbol}:")
        print("=" * 50)
        print(f"Total Trades: {summary['total_trades']}")
        print(f"Win Rate: {summary['win_rate']}%")
        print(f"Total PnL: {summary['total_pnl']}")
        print(f"Profit Factor: {summary['profit_factor']}")
        print(f"Max Drawdown: {summary['max_drawdown']}%")
        print(f"Sharpe Ratio: {summary['sharpe_ratio']}")
        print(f"Return: {summary['return_percentage']}%")
        print(f"Report saved to: {json_filename}")
        print(f"Trades saved to: {csv_filename}")
        
    except Exception as e:
        print(f"Error running backtest for NIFTY 50 Index: {str(e)}")
        return False
    
    return True

def main():
    parser = argparse.ArgumentParser(description="Backtest the Consolidation Breakout Strategy on NIFTY 50 Index")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--output", default="reports", help="Output directory for reports")
    
    args = parser.parse_args()
    
    print(f"Starting backtest for NIFTY 50 Index")
    print(f"Date range: {args.start_date} to {args.end_date}")
    
    # Run backtest
    success = asyncio.run(run_nifty50_index_backtest(args.start_date, args.end_date, args.output))
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
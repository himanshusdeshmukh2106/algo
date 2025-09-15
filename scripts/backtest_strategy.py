#!/usr/bin/env python3
"""
Backtesting Script for the Consolidation Breakout Strategy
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

async def run_single_symbol_backtest(symbol: str, start_date: str, end_date: str, output_dir: str):
    """Run backtest for a single symbol"""
    try:
        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Create backtesting engine
        engine = BacktestingEngine()
        
        # Run backtest
        result = await engine.run_backtest(symbol, start_dt, end_dt)
        
        # Generate and save report
        detailed_report = BacktestingReporter.generate_detailed_report(result)
        json_filename = f"{output_dir}/{symbol}_backtest_report.json"
        csv_filename = f"{output_dir}/{symbol}_trades.csv"
        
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
        print(f"Error running backtest for {symbol}: {str(e)}")
        return False
    
    return True

async def run_multi_symbol_backtest(symbols: List[str], start_date: str, end_date: str, output_dir: str):
    """Run backtest for multiple symbols"""
    try:
        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        # Create backtesting engine
        engine = BacktestingEngine()
        
        # Run multi-symbol backtest
        results = await engine.run_multi_symbol_backtest(symbols, start_dt, end_dt)
        
        # Generate comprehensive report
        success = BacktestingReporter.generate_multi_symbol_report(results, output_dir)
        
        if success:
            print(f"\nMulti-symbol backtest completed for {len(symbols)} symbols")
            print(f"Reports saved to: {output_dir}")
            
            # Print summary for each symbol
            for symbol, result in results.items():
                summary = BacktestingReporter.generate_summary_report(result)
                print(f"\n{symbol}:")
                print(f"  Trades: {summary['total_trades']}")
                print(f"  Win Rate: {summary['win_rate']}%")
                print(f"  Return: {summary['return_percentage']}%")
        else:
            print("Error generating multi-symbol report")
            return False
            
    except Exception as e:
        print(f"Error running multi-symbol backtest: {str(e)}")
        return False
    
    return True

def main():
    parser = argparse.ArgumentParser(description="Backtest the Consolidation Breakout Strategy")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--symbols", required=True, help="Comma-separated list of symbols or 'all' for all NIFTY 50 symbols")
    parser.add_argument("--output", default="reports", help="Output directory for reports")
    
    args = parser.parse_args()
    
    # Parse symbols
    if args.symbols.lower() == "all":
        symbols = settings.nifty50_symbols_list
    else:
        symbols = [s.strip().upper() for s in args.symbols.split(",")]
    
    print(f"Starting backtest for {len(symbols)} symbols")
    print(f"Date range: {args.start_date} to {args.end_date}")
    print(f"Symbols: {', '.join(symbols)}")
    
    # Run backtest
    if len(symbols) == 1:
        success = asyncio.run(run_single_symbol_backtest(symbols[0], args.start_date, args.end_date, args.output))
    else:
        success = asyncio.run(run_multi_symbol_backtest(symbols, args.start_date, args.end_date, args.output))
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Script to update backtest summary with NIFTY 50 index results
"""

import json
import csv
import os
from datetime import datetime

def update_summary_with_nifty50():
    """Update backtest summary with NIFTY 50 index results"""
    
    # Read the NIFTY 50 index report
    nifty50_report_path = "reports/NIFTY_50_backtest_report.json"
    
    if not os.path.exists(nifty50_report_path):
        print("NIFTY 50 report not found")
        return False
    
    with open(nifty50_report_path, 'r') as f:
        nifty50_report = json.load(f)
    
    # Extract summary data
    nifty50_summary = nifty50_report["summary"]
    
    # Read existing summary
    summary_path = "reports/backtest_summary.csv"
    
    # Read existing data
    existing_data = []
    if os.path.exists(summary_path):
        with open(summary_path, 'r') as f:
            reader = csv.DictReader(f)
            existing_data = list(reader)
    
    # Check if NIFTY 50 is already in the summary
    nifty50_exists = any(row["symbol"] == "NIFTY 50" for row in existing_data)
    
    if nifty50_exists:
        print("NIFTY 50 already exists in summary")
        return True
    
    # Add NIFTY 50 to the summary
    nifty50_row = {
        "symbol": nifty50_summary["symbol"],
        "start_date": nifty50_summary["start_date"],
        "end_date": nifty50_summary["end_date"],
        "total_trades": str(nifty50_summary["total_trades"]),
        "winning_trades": str(nifty50_summary["winning_trades"]),
        "losing_trades": str(nifty50_summary["losing_trades"]),
        "win_rate": str(nifty50_summary["win_rate"]),
        "total_pnl": str(nifty50_summary["total_pnl"]),
        "profit_factor": str(nifty50_summary["profit_factor"]),
        "max_drawdown": str(nifty50_summary["max_drawdown"]),
        "sharpe_ratio": str(nifty50_summary["sharpe_ratio"]),
        "initial_capital": str(nifty50_summary["initial_capital"]),
        "final_capital": str(nifty50_summary["final_capital"]),
        "return_percentage": str(nifty50_summary["return_percentage"])
    }
    
    # Add to existing data
    existing_data.append(nifty50_row)
    
    # Write updated summary
    fieldnames = [
        "symbol", "start_date", "end_date", "total_trades", "winning_trades",
        "losing_trades", "win_rate", "total_pnl", "profit_factor",
        "max_drawdown", "sharpe_ratio", "initial_capital", "final_capital",
        "return_percentage"
    ]
    
    with open(summary_path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(existing_data)
    
    print("Updated backtest summary with NIFTY 50 index results")
    return True

if __name__ == "__main__":
    update_summary_with_nifty50()
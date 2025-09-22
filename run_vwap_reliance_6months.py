#!/usr/bin/env python3
"""
Run VWAP Mean Reversion Strategy Analysis on RELIANCE for 6 Months
Quick script to execute comprehensive analysis on RELIANCE stock
"""

import asyncio
import subprocess
import sys
from datetime import datetime, timedelta

def run_vwap_analysis():
    """Run the VWAP mean reversion analysis for RELIANCE with 6 months of data"""
    
    # Calculate 6 months back from today
    end_date = datetime.now()
    start_date = end_date - timedelta(days=180)  # Approximately 6 months
    
    # Format dates for the script
    start_date_str = start_date.strftime("%Y-%m-%d")
    end_date_str = end_date.strftime("%Y-%m-%d")
    
    print("="*60)
    print("VWAP MEAN REVERSION STRATEGY - RELIANCE 6 MONTHS ANALYSIS")
    print("="*60)
    print(f"Analysis Period: {start_date_str} to {end_date_str}")
    print(f"Stock: RELIANCE")
    print(f"Strategy: VWAP Mean Reversion with Dynamic Stop Loss")
    print(f"Regime Detection: ENABLED (Only trades when MEAN_REVERSION module active)")
    print(f"Timeframe: 5-minute candles")
    print("="*60)
    
    # Command to run the detailed analysis
    cmd = [
        sys.executable,
        "scripts/test_vwap_mean_reversion_detailed.py",
        "--start-date", start_date_str,
        "--end-date", end_date_str,
        "--atr-multiplier", "2.0",
        "--stop-loss-multiplier", "3.0"
    ]
    
    print(f"Executing command: {' '.join(cmd)}")
    print("="*60)
    
    try:
        # Run the analysis
        result = subprocess.run(cmd, capture_output=False, text=True)
        
        if result.returncode == 0:
            print("\n" + "="*60)
            print("✅ ANALYSIS COMPLETED SUCCESSFULLY!")
            print("="*60)
            print("Generated files:")
            print("- vwap_mean_reversion_successful_trades_*.json")
            print("- vwap_mean_reversion_failed_trades_*.json") 
            print("- vwap_mean_reversion_no_signals_*.json")
            print("- vwap_mean_reversion_regime_filtered_*.json (NEW)")
            print("- vwap_mean_reversion_metrics_*.json")
            print("- vwap_mean_reversion_summary_*.csv")
            print("="*60)
        else:
            print(f"\n❌ Analysis failed with return code: {result.returncode}")
            
    except Exception as e:
        print(f"\n❌ Error running analysis: {str(e)}")

if __name__ == "__main__":
    run_vwap_analysis()
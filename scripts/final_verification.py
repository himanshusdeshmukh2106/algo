#!/usr/bin/env python3
"""
Final verification script to confirm all NIFTY 50 index backtesting components are working
"""

import sys
import os
import json
import csv
import asyncio
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.services.zerodha_client import get_zerodha_client
from app.services.zerodha_integration import zerodha_integration
from app.backtesting.data_fetcher import ZerodhaHistoricalDataFetcher

async def final_verification():
    """Final verification of all components"""
    print("=" * 60)
    print("FINAL VERIFICATION OF NIFTY 50 INDEX BACKTESTING")
    print("=" * 60)
    
    # Check 1: Zerodha Integration
    print("\n1. Testing Zerodha Integration...")
    success = await zerodha_integration.initialize()
    if not success:
        print("❌ Failed to initialize Zerodha integration")
        return False
    print("✅ Zerodha integration initialized successfully")
    
    # Check 2: Instrument Recognition
    print("\n2. Testing NIFTY 50 Instrument Recognition...")
    client = get_zerodha_client()
    if not client:
        print("❌ Zerodha client not available")
        return False
    
    instruments = await client.get_instruments()
    nifty50_instrument = instruments.get("NIFTY 50")
    
    if not nifty50_instrument:
        print("❌ NIFTY 50 instrument not found")
        return False
    
    print(f"✅ NIFTY 50 instrument recognized:")
    print(f"   - Instrument Token: {nifty50_instrument.instrument_token}")
    print(f"   - Trading Symbol: {nifty50_instrument.tradingsymbol}")
    print(f"   - Exchange: {nifty50_instrument.exchange}")
    
    # Check 3: Data Fetching
    print("\n3. Testing Historical Data Fetching...")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    candles = await client.get_historical_data("NIFTY 50", start_date, end_date, "minute")
    
    if not candles:
        print("❌ Failed to fetch historical data")
        return False
    
    print(f"✅ Successfully fetched {len(candles)} candles")
    print(f"   - First candle: {candles[0]['timestamp']}")
    print(f"   - Last candle: {candles[-1]['timestamp']}")
    
    # Check 4: Data Fetcher Integration
    print("\n4. Testing Data Fetcher Integration...")
    data_fetcher = ZerodhaHistoricalDataFetcher()
    fetched_candles = await data_fetcher.fetch_historical_data("NIFTY 50", start_date, end_date)
    
    if not fetched_candles:
        print("❌ Data fetcher failed to fetch candles")
        return False
    
    print(f"✅ Data fetcher successfully fetched {len(fetched_candles)} candles")
    
    # Check 5: Report Files
    print("\n5. Verifying Report Files...")
    
    required_files = [
        "reports/NIFTY_50_backtest_report.json",
        "reports/NIFTY_50_trades.csv",
        "reports/backtest_summary.csv"
    ]
    
    for file_path in required_files:
        if not os.path.exists(file_path):
            print(f"❌ Required file not found: {file_path}")
            return False
        print(f"✅ Found required file: {file_path}")
    
    # Check 6: JSON Report Content
    print("\n6. Verifying JSON Report Content...")
    with open("reports/NIFTY_50_backtest_report.json", 'r') as f:
        report = json.load(f)
    
    if not report.get("summary"):
        print("❌ JSON report missing summary")
        return False
    
    summary = report["summary"]
    if summary["symbol"] != "NIFTY 50":
        print("❌ JSON report has incorrect symbol")
        return False
    
    print("✅ JSON report content verified")
    print(f"   - Symbol: {summary['symbol']}")
    print(f"   - Period: {summary['start_date'][:10]} to {summary['end_date'][:10]}")
    print(f"   - Total Trades: {summary['total_trades']}")
    
    # Check 7: CSV Report Content
    print("\n7. Verifying CSV Report Content...")
    with open("reports/NIFTY_50_trades.csv", 'r') as f:
        reader = csv.reader(f)
        rows = list(reader)
    
    if len(rows) < 1:
        print("❌ CSV report is empty")
        return False
    
    print("✅ CSV report content verified")
    print(f"   - Header row: {rows[0]}")
    print(f"   - Data rows: {len(rows) - 1}")
    
    # Check 8: Summary CSV Content
    print("\n8. Verifying Summary CSV Content...")
    with open("reports/backtest_summary.csv", 'r') as f:
        reader = csv.reader(f)
        rows = list(reader)
    
    if len(rows) < 2:
        print("❌ Summary CSV is empty or missing header")
        return False
    
    # Check if NIFTY 50 is in the summary
    nifty50_found = False
    for row in rows[1:]:  # Skip header
        if row[0] == "NIFTY 50":
            nifty50_found = True
            break
    
    if not nifty50_found:
        print("❌ NIFTY 50 not found in summary CSV")
        return False
    
    print("✅ Summary CSV content verified")
    print(f"   - Total symbols in summary: {len(rows) - 1}")
    print(f"   - NIFTY 50 found in summary")
    
    print("\n" + "=" * 60)
    print("🎉 ALL VERIFICATIONS PASSED!")
    print("NIFTY 50 Index Backtesting Implementation is SUCCESSFUL")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    result = asyncio.run(final_verification())
    if not result:
        sys.exit(1)
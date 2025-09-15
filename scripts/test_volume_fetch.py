#!/usr/bin/env python3
"""
Test script to check if volume data is properly fetched from Zerodha
"""

import asyncio
import sys
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.services.zerodha_integration import zerodha_integration

async def test_volume_fetch():
    """Test if volume data is properly fetched from Zerodha"""
    print("Testing volume data fetch from Zerodha...")
    
    # Initialize Zerodha integration
    success = await zerodha_integration.initialize()
    if not success:
        print("Failed to initialize Zerodha integration")
        return
    
    print("Zerodha integration initialized successfully")
    
    # Fetch historical data for a recent date
    end_date = datetime.now()
    start_date = end_date - timedelta(days=1)
    
    print(f"Fetching data from {start_date} to {end_date}")
    
    # Fetch historical data
    candles = await zerodha_integration.client.get_historical_data(
        "NIFTY 50", start_date, end_date, "5minute"
    )
    
    print(f"Fetched {len(candles)} candles")
    
    if candles:
        # Check the first few candles for volume data
        for i, candle in enumerate(candles[:5]):
            print(f"Candle {i+1}:")
            print(f"  Timestamp: {candle.get('timestamp')}")
            print(f"  Open: {candle.get('open')}")
            print(f"  High: {candle.get('high')}")
            print(f"  Low: {candle.get('low')}")
            print(f"  Close: {candle.get('close')}")
            print(f"  Volume: {candle.get('volume')}")
            print()
    else:
        print("No candles fetched")

if __name__ == "__main__":
    asyncio.run(test_volume_fetch())
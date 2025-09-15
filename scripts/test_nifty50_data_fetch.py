#!/usr/bin/env python3
"""
Test script to verify NIFTY 50 index data fetching from Zerodha
"""

import sys
import asyncio
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.services.zerodha_client import get_zerodha_client
from app.services.zerodha_integration import zerodha_integration

async def test_nifty50_data_fetch():
    """Test NIFTY 50 index data fetching"""
    print("Testing NIFTY 50 index data fetching from Zerodha...")
    
    # Initialize Zerodha integration
    success = await zerodha_integration.initialize()
    if not success:
        print("❌ Failed to initialize Zerodha integration")
        return False
    
    print("✅ Zerodha integration initialized")
    
    # Get the client
    client = get_zerodha_client()
    if not client:
        print("❌ Zerodha client not available")
        return False
    
    # Test instrument fetching
    instruments = await client.get_instruments()
    nifty50_instrument = instruments.get("NIFTY 50")
    
    if nifty50_instrument:
        print(f"✅ Found NIFTY 50 instrument:")
        print(f"   - Instrument Token: {nifty50_instrument.instrument_token}")
        print(f"   - Trading Symbol: {nifty50_instrument.tradingsymbol}")
        print(f"   - Name: {nifty50_instrument.name}")
        print(f"   - Exchange: {nifty50_instrument.exchange}")
    else:
        print("❌ NIFTY 50 instrument not found")
        return False
    
    # Test historical data fetching
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    print(f"\nFetching historical data for NIFTY 50...")
    print(f"Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    
    candles = await client.get_historical_data("NIFTY 50", start_date, end_date, "minute")
    
    if candles:
        print(f"✅ Successfully fetched {len(candles)} candles")
        print(f"First candle: {candles[0]['timestamp']} - Open: {candles[0]['open']}, High: {candles[0]['high']}, Low: {candles[0]['low']}, Close: {candles[0]['close']}")
        print(f"Last candle: {candles[-1]['timestamp']} - Open: {candles[-1]['open']}, High: {candles[-1]['high']}, Low: {candles[-1]['low']}, Close: {candles[-1]['close']}")
    else:
        print("❌ Failed to fetch historical data")
        return False
    
    print("\n✅ All tests passed! NIFTY 50 index data fetching is working correctly.")
    return True

if __name__ == "__main__":
    result = asyncio.run(test_nifty50_data_fetch())
    if not result:
        sys.exit(1)
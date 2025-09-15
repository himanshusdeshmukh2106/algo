#!/usr/bin/env python3
"""
Test ADX calculation with more data to see when it starts producing values
"""

import sys
import numpy as np
import talib
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

async def test_adx_with_increasing_data():
    """Test ADX calculation with increasing amounts of data"""
    print("Initializing Zerodha integration...")
    
    # Check if Zerodha is enabled and credentials are configured
    if not settings.ZERODHA_ENABLED:
        print("❌ Zerodha is not enabled in settings")
        return
    
    if not settings.zerodha_credentials_configured:
        print("❌ Zerodha credentials are not properly configured")
        return
    
    # Initialize Zerodha integration
    success = await zerodha_integration.initialize()
    
    if not success:
        print("❌ Failed to initialize Zerodha integration")
        return
    
    print("✅ Zerodha integration initialized successfully")
    
    # Fetch some historical data for testing
    print("\nFetching historical data for NIFTY 50 Index...")
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=14)  # Get more data
    
    candles = await zerodha_integration.client.get_historical_data(
        "NIFTY 50", start_date, end_date, "5minute"
    )
    
    print(f"Fetched {len(candles)} candles")
    
    if len(candles) < 28:
        print("Not enough data for ADX calculation")
        return
    
    # Test ADX calculation with different amounts of data
    test_sizes = [25, 30, 35, 40, 50, 75, 100, 150, 200]
    
    for size in test_sizes:
        if len(candles) >= size:
            print(f"\n--- Testing with {size} candles ---")
            # Extract price data
            high_prices = np.array([float(candle["high"]) for candle in candles[-size:]])
            low_prices = np.array([float(candle["low"]) for candle in candles[-size:]])
            close_prices = np.array([float(candle["close"]) for candle in candles[-size:]])
            
            # Calculate ADX using TA-Lib
            adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=14)
            
            # Check for NaN values
            nan_count = np.count_nonzero(np.isnan(adx_values))
            valid_count = len(adx_values) - nan_count
            
            print(f"Total ADX values: {len(adx_values)}")
            print(f"NaN count: {nan_count}")
            print(f"Valid values count: {valid_count}")
            
            if valid_count > 0:
                # Show first and last valid values
                valid_values = adx_values[~np.isnan(adx_values)]
                print(f"First valid ADX value: {valid_values[0]:.2f}")
                print(f"Last valid ADX value: {valid_values[-1]:.2f}")
                
                # Show where the first valid value appears
                first_valid_index = np.where(~np.isnan(adx_values))[0]
                if len(first_valid_index) > 0:
                    print(f"First valid value at index: {first_valid_index[0]}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_adx_with_increasing_data())
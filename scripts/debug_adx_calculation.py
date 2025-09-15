#!/usr/bin/env python3
"""
Debug script for ADX calculation issues
"""

import sys
import numpy as np
import talib
from datetime import datetime

# Add the app directory to the path
sys.path.append('.')

from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

async def debug_adx_calculation():
    """Debug ADX calculation with real data"""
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
    from datetime import datetime, timedelta
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    candles = await zerodha_integration.client.get_historical_data(
        "NIFTY 50", start_date, end_date, "5minute"
    )
    
    print(f"Fetched {len(candles)} candles")
    
    if len(candles) < 14:
        print("Not enough data for ADX calculation")
        return
    
    # Extract price data
    high_prices = np.array([float(candle["high"]) for candle in candles[-50:]])
    low_prices = np.array([float(candle["low"]) for candle in candles[-50:]])
    close_prices = np.array([float(candle["close"]) for candle in candles[-50:]])
    
    print(f"\nPrice data sample:")
    print(f"High prices: {high_prices[-5:]}")
    print(f"Low prices: {low_prices[-5:]}")
    print(f"Close prices: {close_prices[-5:]}")
    
    # Manual ADX calculation step by step
    print(f"\nManual ADX calculation:")
    
    # Step 1: Calculate +DM and -DM
    print("Step 1: Calculating +DM and -DM")
    plus_dm = np.zeros_like(high_prices)
    minus_dm = np.zeros_like(low_prices)
    
    for i in range(1, len(high_prices)):
        up_move = high_prices[i] - high_prices[i-1]
        down_move = low_prices[i-1] - low_prices[i]
        
        if up_move > down_move and up_move > 0:
            plus_dm[i] = up_move
        else:
            plus_dm[i] = 0
            
        if down_move > up_move and down_move > 0:
            minus_dm[i] = down_move
        else:
            minus_dm[i] = 0
    
    print(f"+DM sample: {plus_dm[-5:]}")
    print(f"-DM sample: {minus_dm[-5:]}")
    
    # Step 2: Calculate True Range
    print("\nStep 2: Calculating True Range")
    tr = np.zeros_like(high_prices)
    
    for i in range(1, len(high_prices)):
        tr1 = high_prices[i] - low_prices[i]
        tr2 = abs(high_prices[i] - close_prices[i-1])
        tr3 = abs(low_prices[i] - close_prices[i-1])
        tr[i] = max(tr1, tr2, tr3)
    
    print(f"TR sample: {tr[-5:]}")
    
    # Step 3: Calculate smoothed values (Wilder's smoothing)
    print("\nStep 3: Calculating smoothed values")
    period = 14
    
    # Initialize smoothed arrays
    smooth_plus_dm = np.zeros_like(plus_dm)
    smooth_minus_dm = np.zeros_like(minus_dm)
    smooth_tr = np.zeros_like(tr)
    
    # First value is simple average for the first 14 periods
    smooth_plus_dm[period-1] = np.mean(plus_dm[1:period])
    smooth_minus_dm[period-1] = np.mean(minus_dm[1:period])
    smooth_tr[period-1] = np.mean(tr[1:period])
    
    # Apply Wilder's smoothing for subsequent values
    for i in range(period, len(plus_dm)):
        smooth_plus_dm[i] = (smooth_plus_dm[i-1] * (period - 1) + plus_dm[i]) / period
        smooth_minus_dm[i] = (smooth_minus_dm[i-1] * (period - 1) + minus_dm[i]) / period
        smooth_tr[i] = (smooth_tr[i-1] * (period - 1) + tr[i]) / period
    
    print(f"Smoothed +DM sample: {smooth_plus_dm[-5:]}")
    print(f"Smoothed -DM sample: {smooth_minus_dm[-5:]}")
    print(f"Smoothed TR sample: {smooth_tr[-5:]}")
    
    # Step 4: Calculate +DI and -DI
    print("\nStep 4: Calculating +DI and -DI")
    plus_di = np.zeros_like(smooth_plus_dm)
    minus_di = np.zeros_like(smooth_minus_dm)
    
    for i in range(period-1, len(smooth_plus_dm)):
        if smooth_tr[i] != 0:
            plus_di[i] = 100 * (smooth_plus_dm[i] / smooth_tr[i])
            minus_di[i] = 100 * (smooth_minus_dm[i] / smooth_tr[i])
        else:
            plus_di[i] = 0
            minus_di[i] = 0
    
    print(f"+DI sample: {plus_di[-5:]}")
    print(f"-DI sample: {minus_di[-5:]}")
    
    # Step 5: Calculate DX
    print("\nStep 5: Calculating DX")
    dx = np.zeros_like(plus_di)
    
    for i in range(period-1, len(plus_di)):
        di_sum = plus_di[i] + minus_di[i]
        di_diff = abs(plus_di[i] - minus_di[i])
        if di_sum != 0:
            dx[i] = 100 * (di_diff / di_sum)
        else:
            dx[i] = 0
    
    print(f"DX sample: {dx[-5:]}")
    
    # Step 6: Calculate ADX (14-period average of DX)
    print("\nStep 6: Calculating ADX")
    adx = np.zeros_like(dx)
    
    # For ADX, we need at least 2*period-1 data points to start calculating
    # The first ADX value is calculated at index 2*period-2
    start_index = 2 * period - 2
    if start_index < len(dx):
        # Calculate the first ADX value as average of DX values
        adx[start_index] = np.mean(dx[period-1:start_index+1])
        
        # For subsequent values, apply Wilder's smoothing
        for i in range(start_index+1, len(dx)):
            adx[i] = (adx[i-1] * (period - 1) + dx[i]) / period
    
    print(f"ADX sample: {adx[-5:]}")
    
    # Compare with TA-Lib calculation
    print(f"\nComparing with TA-Lib calculation:")
    talib_adx = talib.ADX(high_prices, low_prices, close_prices, timeperiod=14)
    print(f"TA-Lib ADX sample: {talib_adx[-5:]}")
    
    # Check for NaN values
    nan_count = np.count_nonzero(np.isnan(talib_adx))
    print(f"NaN count in TA-Lib ADX: {nan_count}")
    print(f"Valid values count: {len(talib_adx) - nan_count}")
    
    # Let's also try with more data
    print(f"\nTrying with more data (30 candles):")
    high_prices_30 = np.array([float(candle["high"]) for candle in candles[-30:]])
    low_prices_30 = np.array([float(candle["low"]) for candle in candles[-30:]])
    close_prices_30 = np.array([float(candle["close"]) for candle in candles[-30:]])
    
    talib_adx_30 = talib.ADX(high_prices_30, low_prices_30, close_prices_30, timeperiod=14)
    print(f"TA-Lib ADX with 30 candles sample: {talib_adx_30[-5:]}")
    
    nan_count_30 = np.count_nonzero(np.isnan(talib_adx_30))
    print(f"NaN count in TA-Lib ADX (30 candles): {nan_count_30}")
    print(f"Valid values count (30 candles): {len(talib_adx_30) - nan_count_30}")
    
    # Let's try with even more data
    print(f"\nTrying with even more data (50 candles):")
    high_prices_50 = np.array([float(candle["high"]) for candle in candles[-50:]])
    low_prices_50 = np.array([float(candle["low"]) for candle in candles[-50:]])
    close_prices_50 = np.array([float(candle["close"]) for candle in candles[-50:]])
    
    talib_adx_50 = talib.ADX(high_prices_50, low_prices_50, close_prices_50, timeperiod=14)
    print(f"TA-Lib ADX with 50 candles sample: {talib_adx_50[-5:]}")
    
    nan_count_50 = np.count_nonzero(np.isnan(talib_adx_50))
    print(f"NaN count in TA-Lib ADX (50 candles): {nan_count_50}")
    print(f"Valid values count (50 candles): {len(talib_adx_50) - nan_count_50}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(debug_adx_calculation())
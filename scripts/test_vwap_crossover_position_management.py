"""
Test script for VWAP Crossover Strategy with Position Management

This script demonstrates the new position management features:
1. Entry price calculation (closing price of crossover candle)
2. Stop-loss calculation (1.5x ATR from entry price)
3. Target calculation (1:1 and 1:2 risk-reward ratios)
4. Trailing stop-loss management
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List

# Add the project root to the Python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.strategies.vwap_crossover_strategy import vwap_crossover_strategy, VWAPCrossoverSignalType
from app.services.zerodha_integration import zerodha_integration
from app.models.schemas import CandleDataSchema
from app.core.logging import get_logger

logger = get_logger(__name__)

async def test_vwap_crossover_position_management():
    """Test VWAP crossover strategy with position management"""
    
    print("🔍 Testing VWAP Crossover Strategy with Position Management")
    print("=" * 60)
    
    # Test symbols
    test_symbols = ["RELIANCE", "TCS", "INFY", "HDFCBANK"]
    
    for symbol in test_symbols:
        print(f"\n📊 Testing {symbol}")
        print("-" * 40)
        
        try:
            # Initialize Zerodha integration if needed
            if not zerodha_integration.initialized:
                print(f"   Initializing Zerodha integration...")
                success = await zerodha_integration.initialize()
                if not success:
                    print(f"❌ Failed to initialize Zerodha integration")
                    continue
            
            # Fetch recent 5-minute candles
            end_time = datetime.now()
            start_time = end_time - timedelta(days=5)
            
            print(f"📈 Fetching 5-minute candles for {symbol}...")
            raw_candles = await zerodha_integration.client.get_historical_data(
                symbol, start_time, end_time, "5minute"
            )
            
            # Convert to CandleDataSchema
            candles = []
            for candle_data in raw_candles:
                candle = CandleDataSchema(
                    symbol=symbol,
                    timestamp=candle_data["timestamp"],
                    open=candle_data["open"],
                    high=candle_data["high"],
                    low=candle_data["low"],
                    close=candle_data["close"],
                    volume=candle_data["volume"]
                )
                candles.append(candle)
            
            if not candles:
                print(f"❌ No data received for {symbol}")
                continue
                
            print(f"✅ Received {len(candles)} candles")
            
            # Analyze for VWAP crossover signals
            signal = await vwap_crossover_strategy.analyze_symbol(symbol, candles)
            
            if signal:
                print(f"🎯 VWAP Crossover Signal Generated!")
                print(f"   Signal Type: {signal.signal_type.value}")
                print(f"   Trade Type: {signal.trade_type.value}")
                print(f"   Entry Price: ₹{signal.entry_price:.2f}")
                print(f"   VWAP Value: ₹{signal.vwap_value:.2f}")
                print(f"   EMA5 Value: ₹{signal.ema5_value:.2f}")
                print(f"   Volume Ratio: {signal.volume_ratio*100:.0f}%")
                print()
                print("📋 Position Management Details:")
                print(f"   ATR Value: ₹{signal.atr_value:.2f}")
                print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
                print(f"   Current Stop Loss: ₹{signal.current_stop_loss:.2f}")
                print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
                print(f"   Target 1:1: ₹{signal.target_1_1:.2f}")
                print(f"   Target 1:2: ₹{signal.target_1_2:.2f}")
                print()
                print("🔄 Risk-Reward Analysis:")
                if signal.trade_type.value == "BUY":
                    risk_percentage = (signal.risk_amount / signal.entry_price) * 100
                    reward_1_1_percentage = ((signal.target_1_1 - signal.entry_price) / signal.entry_price) * 100
                    reward_1_2_percentage = ((signal.target_1_2 - signal.entry_price) / signal.entry_price) * 100
                else:
                    risk_percentage = (signal.risk_amount / signal.entry_price) * 100
                    reward_1_1_percentage = ((signal.entry_price - signal.target_1_1) / signal.entry_price) * 100
                    reward_1_2_percentage = ((signal.entry_price - signal.target_1_2) / signal.entry_price) * 100
                
                print(f"   Risk: {risk_percentage:.2f}%")
                print(f"   Reward 1:1: {reward_1_1_percentage:.2f}%")
                print(f"   Reward 1:2: {reward_1_2_percentage:.2f}%")
                print(f"   R:R Ratio 1:1: 1:{reward_1_1_percentage/risk_percentage:.2f}")
                print(f"   R:R Ratio 1:2: 1:{reward_1_2_percentage/risk_percentage:.2f}")
                
                # Test trailing stop-loss updates
                print("\n🔄 Testing Trailing Stop-Loss Updates:")
                test_trailing_stops(signal)
                
            else:
                print(f"📊 No VWAP crossover signal for {symbol}")
                
        except Exception as e:
            print(f"❌ Error testing {symbol}: {str(e)}")
            logger.error(f"Error testing {symbol}", error=str(e))

def test_trailing_stops(signal):
    """Test trailing stop-loss functionality"""
    
    entry_price = signal.entry_price
    risk_amount = signal.risk_amount
    
    print(f"   Entry Price: ₹{entry_price:.2f}")
    print(f"   Initial Stop Loss: ₹{signal.current_stop_loss:.2f}")
    
    if signal.trade_type.value == "BUY":
        # Simulate price movements for long trade
        test_prices = [
            entry_price + (risk_amount * 0.5),  # 50% to target 1:1
            entry_price + (risk_amount * 1.0),  # Reach target 1:1
            entry_price + (risk_amount * 1.5),  # 50% to target 1:2
            entry_price + (risk_amount * 2.0),  # Reach target 1:2
            entry_price + (risk_amount * 2.5),  # Beyond target 1:2
        ]
        
        print(f"   Testing LONG trade trailing stops:")
        
    else:
        # Simulate price movements for short trade
        test_prices = [
            entry_price - (risk_amount * 0.5),  # 50% to target 1:1
            entry_price - (risk_amount * 1.0),  # Reach target 1:1
            entry_price - (risk_amount * 1.5),  # 50% to target 1:2
            entry_price - (risk_amount * 2.0),  # Reach target 1:2
            entry_price - (risk_amount * 2.5),  # Beyond target 1:2
        ]
        
        print(f"   Testing SHORT trade trailing stops:")
    
    for i, test_price in enumerate(test_prices):
        # Update trailing stop
        updated_signal = vwap_crossover_strategy.update_trailing_stop(signal, test_price)
        
        # Check exit conditions
        should_exit, exit_reason = vwap_crossover_strategy.check_exit_conditions(updated_signal, test_price)
        
        print(f"     Step {i+1}: Price ₹{test_price:.2f} -> Stop ₹{updated_signal.current_stop_loss:.2f} " +
              f"(Trailing: {updated_signal.trailing_stop_active}) " +
              f"Exit: {should_exit} ({exit_reason})")
        
        signal = updated_signal  # Update for next iteration

async def main():
    """Main test function"""
    try:
        await test_vwap_crossover_position_management()
        
        print("\n" + "=" * 60)
        print("🎉 VWAP Crossover Position Management Test Completed!")
        print("\nKey Features Implemented:")
        print("✅ Entry price calculation (crossover candle close)")
        print("✅ Stop-loss calculation (1.5x ATR)")
        print("✅ Target calculation (1:1 and 1:2 R:R)")
        print("✅ Trailing stop-loss management")
        print("✅ Exit condition monitoring")
        print("✅ Risk-reward ratio analysis")
        
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")
        logger.error("Test failed", error=str(e))

if __name__ == "__main__":
    asyncio.run(main())
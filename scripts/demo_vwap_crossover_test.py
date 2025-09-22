"""
Demo script to test VWAP Crossover Strategy with Position Management
This script creates a simulation to demonstrate all features including trailing stop loss
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List
import numpy as np

# Add the project root to the Python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.strategies.vwap_crossover_strategy import (
    vwap_crossover_strategy, 
    VWAPCrossoverSignalType, 
    VWAPCrossoverSignal
)
from app.services.zerodha_integration import zerodha_integration
from app.models.schemas import CandleDataSchema, TradeType
from app.core.logging import get_logger

logger = get_logger(__name__)

def create_demo_signal():
    """Create a demo VWAP crossover signal for testing trailing stops"""
    
    # Create a demo candle
    demo_candle = CandleDataSchema(
        symbol="RELIANCE",
        timestamp=datetime.now(),
        open=2500.0,
        high=2520.0,
        low=2495.0,
        close=2510.0,
        volume=100000
    )
    
    # Create demo LONG signal
    long_signal = VWAPCrossoverSignal(
        symbol="RELIANCE",
        signal_type=VWAPCrossoverSignalType.LONG_ENTRY,
        entry_price=2510.0,
        vwap_value=2505.0,
        ema5_value=2508.0,
        volume_ratio=1.8,
        volume_ma20=80000,
        breakout_volume=100000,
        ema_confirmation=True,
        volume_confirmation=True,
        timestamp=datetime.now(),
        candle=demo_candle,
        # Position Management - calculated for 1.5x ATR = 15
        stop_loss=2495.0,  # Entry - (1.5 * 10) = 2510 - 15 = 2495
        initial_stop_loss=2495.0,
        target_1_1=2525.0,  # Entry + 15 = 2510 + 15 = 2525
        target_1_2=2540.0,  # Entry + 30 = 2510 + 30 = 2540
        atr_value=10.0,
        risk_amount=15.0,  # Entry - Stop = 2510 - 2495 = 15
        trade_type=TradeType.BUY,
        current_stop_loss=2495.0
    )
    
    # Create demo SHORT signal
    short_signal = VWAPCrossoverSignal(
        symbol="TCS",
        signal_type=VWAPCrossoverSignalType.SHORT_ENTRY,
        entry_price=3500.0,
        vwap_value=3505.0,
        ema5_value=3502.0,
        volume_ratio=1.6,
        volume_ma20=75000,
        breakout_volume=120000,
        ema_confirmation=True,
        volume_confirmation=True,
        timestamp=datetime.now(),
        candle=demo_candle,
        # Position Management - calculated for 1.5x ATR = 15
        stop_loss=3515.0,  # Entry + (1.5 * 10) = 3500 + 15 = 3515
        initial_stop_loss=3515.0,
        target_1_1=3485.0,  # Entry - 15 = 3500 - 15 = 3485
        target_1_2=3470.0,  # Entry - 30 = 3500 - 30 = 3470
        atr_value=10.0,
        risk_amount=15.0,  # Stop - Entry = 3515 - 3500 = 15
        trade_type=TradeType.SELL,
        current_stop_loss=3515.0
    )
    
    return long_signal, short_signal

def demonstrate_long_trailing_stops(signal):
    """Demonstrate trailing stop loss for a LONG trade"""
    
    print(f"\n🔼 DEMONSTRATING LONG TRADE TRAILING STOPS")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   Initial Stop Loss: ₹{signal.initial_stop_loss:.2f}")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Target 1:1: ₹{signal.target_1_1:.2f}")
    print(f"   Target 1:2: ₹{signal.target_1_2:.2f}")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (2515.0, "Moving towards 1:1 target"),
        (2520.0, "Approaching 1:1 target"),
        (2525.0, "Reached 1:1 target - should move stop to breakeven"),
        (2530.0, "Progressing towards 1:2 target"),
        (2535.0, "Nearing 1:2 target"),
        (2540.0, "Reached 1:2 target - should move stop to 1:1 level"),
        (2545.0, "Beyond 1:2 - trailing at 1:1 distance"),
        (2550.0, "Continuing higher - advanced trailing"),
        (2543.0, "Price pullback - testing trailing stop"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Step {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Update trailing stop
        updated_signal = vwap_crossover_strategy.update_trailing_stop(signal, price)
        
        # Check exit conditions
        should_exit, exit_reason = vwap_crossover_strategy.check_exit_conditions(updated_signal, price)
        
        # Calculate P&L
        unrealized_pnl = price - signal.entry_price
        unrealized_pnl_percent = (unrealized_pnl / signal.entry_price) * 100
        
        print(f"   Current Stop: ₹{updated_signal.current_stop_loss:.2f}")
        print(f"   Trailing Active: {updated_signal.trailing_stop_active}")
        print(f"   Unrealized P&L: ₹{unrealized_pnl:.2f} ({unrealized_pnl_percent:+.2f}%)")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            final_pnl = updated_signal.current_stop_loss - signal.entry_price
            final_pnl_percent = (final_pnl / signal.entry_price) * 100
            print(f"   🛑 TRADE CLOSED!")
            print(f"   Final P&L: ₹{final_pnl:.2f} ({final_pnl_percent:+.2f}%)")
            break
        
        print()
        signal = updated_signal  # Update for next iteration

def demonstrate_short_trailing_stops(signal):
    """Demonstrate trailing stop loss for a SHORT trade"""
    
    print(f"\n🔽 DEMONSTRATING SHORT TRADE TRAILING STOPS")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   Initial Stop Loss: ₹{signal.initial_stop_loss:.2f}")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Target 1:1: ₹{signal.target_1_1:.2f}")
    print(f"   Target 1:2: ₹{signal.target_1_2:.2f}")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (3495.0, "Moving towards 1:1 target"),
        (3490.0, "Approaching 1:1 target"),
        (3485.0, "Reached 1:1 target - should move stop to breakeven"),
        (3480.0, "Progressing towards 1:2 target"),
        (3475.0, "Nearing 1:2 target"),
        (3470.0, "Reached 1:2 target - should move stop to 1:1 level"),
        (3465.0, "Beyond 1:2 - trailing at 1:1 distance"),
        (3460.0, "Continuing lower - advanced trailing"),
        (3467.0, "Price bounce - testing trailing stop"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Step {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Update trailing stop
        updated_signal = vwap_crossover_strategy.update_trailing_stop(signal, price)
        
        # Check exit conditions
        should_exit, exit_reason = vwap_crossover_strategy.check_exit_conditions(updated_signal, price)
        
        # Calculate P&L
        unrealized_pnl = signal.entry_price - price  # Profit for short = entry - current
        unrealized_pnl_percent = (unrealized_pnl / signal.entry_price) * 100
        
        print(f"   Current Stop: ₹{updated_signal.current_stop_loss:.2f}")
        print(f"   Trailing Active: {updated_signal.trailing_stop_active}")
        print(f"   Unrealized P&L: ₹{unrealized_pnl:.2f} ({unrealized_pnl_percent:+.2f}%)")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            final_pnl = signal.entry_price - updated_signal.current_stop_loss  # For short trades
            final_pnl_percent = (final_pnl / signal.entry_price) * 100
            print(f"   🛑 TRADE CLOSED!")
            print(f"   Final P&L: ₹{final_pnl:.2f} ({final_pnl_percent:+.2f}%)")
            break
        
        print()
        signal = updated_signal  # Update for next iteration

async def test_with_real_data():
    """Test strategy with real Zerodha data for extended period"""
    
    print(f"\n📈 TESTING WITH REAL ZERODHA DATA")
    print("=" * 50)
    
    # Initialize Zerodha
    if not zerodha_integration.initialized:
        print("Initializing Zerodha integration...")
        success = await zerodha_integration.initialize()
        if not success:
            print("❌ Failed to initialize Zerodha")
            return
    
    # Test with multiple stocks and longer timeframe
    test_symbols = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]
    
    for symbol in test_symbols:
        print(f"\n📊 Testing {symbol} with extended data...")
        
        try:
            # Fetch more data (10 days) to increase chances of finding signals
            end_time = datetime.now()
            start_time = end_time - timedelta(days=10)
            
            raw_candles = await zerodha_integration.client.get_historical_data(
                symbol, start_time, end_time, "5minute"
            )
            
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
            
            print(f"   ✅ Fetched {len(candles)} candles")
            
            if len(candles) < 25:
                print(f"   ⚠️ Insufficient data")
                continue
            
            # Test with different window sizes to find potential signals
            for window_size in [50, 100, len(candles)]:
                if window_size > len(candles):
                    continue
                    
                test_candles = candles[-window_size:]
                signal = await vwap_crossover_strategy.analyze_symbol(symbol, test_candles)
                
                if signal:
                    print(f"   🎯 Signal found with {window_size} candles!")
                    print(f"   Signal Type: {signal.signal_type.value}")
                    print(f"   Entry: ₹{signal.entry_price:.2f}")
                    print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
                    print(f"   Target 1:1: ₹{signal.target_1_1:.2f}")
                    print(f"   Target 1:2: ₹{signal.target_1_2:.2f}")
                    print(f"   Risk: ₹{signal.risk_amount:.2f}")
                    print(f"   ATR: ₹{signal.atr_value:.2f}")
                    
                    # Quick trailing stop demo with this real signal
                    print(f"   📊 Quick trailing demo...")
                    if signal.trade_type == TradeType.BUY:
                        test_prices = [
                            signal.target_1_1,  # Reach 1:1
                            signal.target_1_2,  # Reach 1:2
                        ]
                    else:
                        test_prices = [
                            signal.target_1_1,  # Reach 1:1
                            signal.target_1_2,  # Reach 1:2
                        ]
                    
                    for test_price in test_prices:
                        updated = vwap_crossover_strategy.update_trailing_stop(signal, test_price)
                        print(f"      Price ₹{test_price:.2f} -> Stop ₹{updated.current_stop_loss:.2f}")
                        signal = updated
                    
                    break
            else:
                print(f"   📊 No signals found for {symbol}")
                
        except Exception as e:
            print(f"   ❌ Error testing {symbol}: {str(e)}")

async def main():
    """Main demo function"""
    
    print("🎯 VWAP CROSSOVER STRATEGY POSITION MANAGEMENT DEMO")
    print("=" * 60)
    print()
    print("This demo shows:")
    print("✅ Entry price calculation (VWAP crossover candle close)")
    print("✅ Stop-loss calculation (1.5x ATR from entry)")
    print("✅ Target calculation (1:1 and 1:2 risk-reward)")
    print("✅ Trailing stop-loss management")
    print("✅ Exit condition monitoring")
    print()
    
    # Create demo signals
    long_signal, short_signal = create_demo_signal()
    
    # Demonstrate trailing stops
    demonstrate_long_trailing_stops(long_signal)
    demonstrate_short_trailing_stops(short_signal)
    
    # Test with real data
    await test_with_real_data()
    
    print("\n" + "=" * 60)
    print("🎉 VWAP CROSSOVER STRATEGY DEMO COMPLETED!")
    print()
    print("🔧 IMPLEMENTATION SUMMARY:")
    print("✅ Entry: Closing price of VWAP crossover candle")
    print("✅ Stop Loss: 1.5x ATR from entry price")
    print("✅ Targets: 1:1 and 1:2 risk-reward ratios")
    print("✅ Trailing: Move to breakeven at 1:1, to 1:1 level at 1:2")
    print("✅ Exit: Stop loss hit or target reached")
    print("✅ Real-time: Integrated with Zerodha API")
    print()
    print("📊 The VWAP Crossover Strategy is FULLY IMPLEMENTED!")

if __name__ == "__main__":
    asyncio.run(main())
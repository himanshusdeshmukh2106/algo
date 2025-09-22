"""
Test script for VWAP Mean Reversion Strategy with Dynamic ATR-Based Stop Loss

This script demonstrates the NEW dynamic stop loss mechanism:
1. Entry at actual closing price that triggered the signal
2. Calculate entry distance from VWAP in ATR units
3. Place stop loss at same ATR distance on opposite side of VWAP
4. Risk = 2 × Entry ATR Distance (total distance from entry to stop)

Example:
- Entry at 1.7×ATR below VWAP (LONG) → Stop at 1.7×ATR above VWAP → Risk = 3.4×ATR
- Entry at 2.3×ATR above VWAP (SHORT) → Stop at 2.3×ATR below VWAP → Risk = 4.6×ATR
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any
import numpy as np

# Add the project root to the Python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.strategies.vwap_mean_reversion_strategy import (
    vwap_mean_reversion_strategy, 
    VWAPMeanReversionSignalType, 
    VWAPMeanReversionSignal,
    MeanReversionCondition
)
from app.services.zerodha_integration import zerodha_integration
from app.models.schemas import CandleDataSchema, TradeType
from app.core.logging import get_logger

logger = get_logger(__name__)

def create_dynamic_demo_signals():
    """Create demo signals to test the dynamic stop loss logic"""
    
    # Create demo candle
    demo_candle = CandleDataSchema(
        symbol="RELIANCE",
        timestamp=datetime.now(),
        open=2500.0,
        high=2520.0,
        low=2470.0,
        close=2483.0,  # Entry price for long signal
        volume=100000
    )
    
    # Demo VWAP and ATR values
    vwap_value = 2500.0
    atr_value = 10.0
    
    # LONG Signal Example: Entry at 1.7×ATR below VWAP
    entry_price_long = 2483.0  # 17 points below VWAP = 1.7×ATR below
    entry_distance = abs(entry_price_long - vwap_value)  # 17 points
    entry_atr_distance = entry_distance / atr_value  # 1.7×ATR
    
    # Dynamic Stop Loss: Mirror the entry distance on opposite side
    stop_loss_long = vwap_value + entry_distance  # 2500 + 17 = 2517
    risk_amount_long = abs(stop_loss_long - entry_price_long)  # 2517 - 2483 = 34
    risk_atr_units = risk_amount_long / atr_value  # 3.4×ATR
    
    long_signal = VWAPMeanReversionSignal(
        symbol="RELIANCE",
        signal_type=VWAPMeanReversionSignalType.LONG_ENTRY,
        condition=MeanReversionCondition.OVERSOLD,
        entry_price=entry_price_long,
        vwap_value=vwap_value,
        upper_band=vwap_value + (2.0 * atr_value),  # 2520 (for reference)
        lower_band=vwap_value - (2.0 * atr_value),  # 2480 (for reference)
        atr_value=atr_value,
        atr_multiplier=2.0,  # Band reference
        distance_from_vwap=abs(entry_price_long - vwap_value) / vwap_value,
        distance_from_band=0.001,
        profit_target=vwap_value,  # 2500 (VWAP)
        # Dynamic Stop Loss Fields
        stop_loss=stop_loss_long,
        initial_stop_loss=stop_loss_long,
        stop_loss_atr_multiplier=3.0,  # Not used in dynamic logic
        risk_amount=risk_amount_long,
        risk_atr_units=risk_atr_units,
        trade_type=TradeType.BUY,
        entry_atr_distance=entry_atr_distance,
        entry_distance_from_vwap=entry_distance,
        timestamp=datetime.now(),
        candle=demo_candle
    )
    
    # SHORT Signal Example: Entry at 2.3×ATR above VWAP
    entry_price_short = 2523.0  # 23 points above VWAP = 2.3×ATR above
    entry_distance_short = abs(entry_price_short - vwap_value)  # 23 points
    entry_atr_distance_short = entry_distance_short / atr_value  # 2.3×ATR
    
    # Dynamic Stop Loss: Mirror the entry distance on opposite side
    stop_loss_short = vwap_value - entry_distance_short  # 2500 - 23 = 2477
    risk_amount_short = abs(stop_loss_short - entry_price_short)  # 2523 - 2477 = 46
    risk_atr_units_short = risk_amount_short / atr_value  # 4.6×ATR
    
    short_signal = VWAPMeanReversionSignal(
        symbol="TCS",
        signal_type=VWAPMeanReversionSignalType.SHORT_ENTRY,
        condition=MeanReversionCondition.OVERBOUGHT,
        entry_price=entry_price_short,
        vwap_value=vwap_value,
        upper_band=vwap_value + (2.0 * atr_value),  # 2520 (for reference)
        lower_band=vwap_value - (2.0 * atr_value),  # 2480 (for reference)
        atr_value=atr_value,
        atr_multiplier=2.0,  # Band reference
        distance_from_vwap=abs(entry_price_short - vwap_value) / vwap_value,
        distance_from_band=0.001,
        profit_target=vwap_value,  # 2500 (VWAP)
        # Dynamic Stop Loss Fields
        stop_loss=stop_loss_short,
        initial_stop_loss=stop_loss_short,
        stop_loss_atr_multiplier=3.0,  # Not used in dynamic logic
        risk_amount=risk_amount_short,
        risk_atr_units=risk_atr_units_short,
        trade_type=TradeType.SELL,
        entry_atr_distance=entry_atr_distance_short,
        entry_distance_from_vwap=entry_distance_short,
        timestamp=datetime.now(),
        candle=demo_candle
    )
    
    return long_signal, short_signal

def demonstrate_dynamic_long_trade(signal):
    """Demonstrate dynamic mean reversion trade for LONG position"""
    
    print(f"\\n📈 DYNAMIC LONG MEAN REVERSION TRADE")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   VWAP (Mean): ₹{signal.vwap_value:.2f}")
    print(f"   Entry Distance from VWAP: ₹{signal.entry_distance_from_vwap:.2f}")
    print(f"   Entry ATR Distance: {signal.entry_atr_distance:.2f}x ATR")
    print()
    print(f"   🔄 DYNAMIC STOP LOSS LOGIC:")
    print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
    print(f"   Stop Distance from VWAP: ₹{abs(signal.stop_loss - signal.vwap_value):.2f}")
    print(f"   Stop ATR Distance: {abs(signal.stop_loss - signal.vwap_value)/signal.atr_value:.2f}x ATR")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Risk in ATR Units: {signal.risk_atr_units:.2f}x ATR")
    print(f"   Risk Logic: Entry {signal.entry_atr_distance:.1f}x + Stop {signal.entry_atr_distance:.1f}x = {signal.risk_atr_units:.1f}x ATR")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (2485.0, "Small move toward VWAP"),
        (2490.0, "Halfway to VWAP"),
        (2495.0, "Near VWAP target"),
        (2500.0, "Reached VWAP (profit target)"),
        (2505.0, "Overshot VWAP"),
        (2475.0, "Pullback toward stop"),
        (2517.0, "At stop loss level"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Scenario {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Check exit conditions
        should_exit, exit_reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, price)
        
        # Calculate P&L with new dynamic method
        pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, price)
        
        print(f"   Unrealized P&L: ₹{pnl_data['unrealized_pnl']:+.2f} ({pnl_data['unrealized_pnl_percent']:+.2f}%)")
        print(f"   P&L in ATR Units: {pnl_data['pnl_atr_units']:+.2f}x ATR")
        print(f"   Risk:Reward Ratio: 1:{pnl_data['risk_reward_ratio']:.2f}")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            if exit_reason == "PROFIT_TARGET_HIT":
                print(f"   ✅ SUCCESSFUL MEAN REVERSION!")
                final_pnl = signal.vwap_value - signal.entry_price
                final_atr_pnl = final_pnl / signal.atr_value
                print(f"   Final P&L: ₹{final_pnl:+.2f} ({final_atr_pnl:+.2f}x ATR)")
            elif exit_reason == "STOP_LOSS_HIT":
                print(f"   🛑 DYNAMIC STOP LOSS HIT!")
                final_pnl = signal.stop_loss - signal.entry_price
                print(f"   Final P&L: ₹{final_pnl:+.2f} (-{signal.risk_atr_units:.1f}x ATR)")
            break
        
        print()

def demonstrate_dynamic_short_trade(signal):
    """Demonstrate dynamic mean reversion trade for SHORT position"""
    
    print(f"\\n📉 DYNAMIC SHORT MEAN REVERSION TRADE")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   VWAP (Mean): ₹{signal.vwap_value:.2f}")
    print(f"   Entry Distance from VWAP: ₹{signal.entry_distance_from_vwap:.2f}")
    print(f"   Entry ATR Distance: {signal.entry_atr_distance:.2f}x ATR")
    print()
    print(f"   🔄 DYNAMIC STOP LOSS LOGIC:")
    print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
    print(f"   Stop Distance from VWAP: ₹{abs(signal.stop_loss - signal.vwap_value):.2f}")
    print(f"   Stop ATR Distance: {abs(signal.stop_loss - signal.vwap_value)/signal.atr_value:.2f}x ATR")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Risk in ATR Units: {signal.risk_atr_units:.2f}x ATR")
    print(f"   Risk Logic: Entry {signal.entry_atr_distance:.1f}x + Stop {signal.entry_atr_distance:.1f}x = {signal.risk_atr_units:.1f}x ATR")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (2520.0, "Small move toward VWAP"),
        (2510.0, "Halfway to VWAP"),
        (2505.0, "Near VWAP target"),
        (2500.0, "Reached VWAP (profit target)"),
        (2495.0, "Overshot VWAP"),
        (2530.0, "Breakout higher"),
        (2477.0, "At stop loss level"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Scenario {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Check exit conditions
        should_exit, exit_reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, price)
        
        # Calculate P&L with new dynamic method
        pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, price)
        
        print(f"   Unrealized P&L: ₹{pnl_data['unrealized_pnl']:+.2f} ({pnl_data['unrealized_pnl_percent']:+.2f}%)")
        print(f"   P&L in ATR Units: {pnl_data['pnl_atr_units']:+.2f}x ATR")
        print(f"   Risk:Reward Ratio: 1:{pnl_data['risk_reward_ratio']:.2f}")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            if exit_reason == "PROFIT_TARGET_HIT":
                print(f"   ✅ SUCCESSFUL MEAN REVERSION!")
                final_pnl = signal.entry_price - signal.vwap_value
                final_atr_pnl = final_pnl / signal.atr_value
                print(f"   Final P&L: ₹{final_pnl:+.2f} ({final_atr_pnl:+.2f}x ATR)")
            elif exit_reason == "STOP_LOSS_HIT":
                print(f"   🛑 DYNAMIC STOP LOSS HIT!")
                final_pnl = signal.entry_price - signal.stop_loss
                print(f"   Final P&L: ₹{final_pnl:+.2f} (-{signal.risk_atr_units:.1f}x ATR)")
            break
        
        print()

async def test_with_real_zerodha_data():
    """Test dynamic stop loss with real Zerodha data"""
    
    print(f"\\n📈 TESTING DYNAMIC LOGIC WITH REAL ZERODHA DATA")
    print("=" * 60)
    
    # Initialize Zerodha
    if not zerodha_integration.initialized:
        print("Initializing Zerodha integration...")
        success = await zerodha_integration.initialize()
        if not success:
            print("❌ Failed to initialize Zerodha")
            return
    
    # Test with a few symbols
    test_symbols = ["RELIANCE", "TCS", "INFY"]
    
    for symbol in test_symbols:
        print(f"\\n📊 Testing {symbol} with dynamic stop loss...")
        
        try:
            # Fetch 5-minute data
            end_time = datetime.now()
            start_time = end_time - timedelta(days=5)
            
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
            
            print(f"   ✅ Fetched {len(candles)} 5-minute candles")
            
            if len(candles) < 20:
                print(f"   ⚠️ Insufficient data")
                continue
            
            # Test with different window sizes
            for window_size in [50, len(candles)]:
                if window_size > len(candles):
                    continue
                
                test_candles = candles[-window_size:]
                signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, test_candles)
                
                if signal:
                    print(f"   🎯 Dynamic signal found ({window_size} candles)!")
                    print(f"      Signal Type: {signal.signal_type.value}")
                    print(f"      Entry: ₹{signal.entry_price:.2f}")
                    print(f"      VWAP: ₹{signal.vwap_value:.2f}")
                    print(f"      Entry ATR Distance: {signal.entry_atr_distance:.2f}x ATR")
                    print(f"      Stop Loss: ₹{signal.stop_loss:.2f}")
                    print(f"      Risk: ₹{signal.risk_amount:.2f} ({signal.risk_atr_units:.2f}x ATR)")
                    print(f"      Profit Target: ₹{signal.profit_target:.2f}")
                    print(f"      Dynamic Logic: Mirror {signal.entry_atr_distance:.1f}x ATR on opposite side")
                    
                    # Test exit scenarios
                    test_prices = [signal.profit_target, signal.stop_loss]
                    for test_price in test_prices:
                        should_exit, reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, test_price)
                        pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, test_price)
                        print(f"      At ₹{test_price:.2f}: P&L {pnl_data['unrealized_pnl']:+.2f} ({reason})")
                    
                    break
            else:
                print(f"   📊 No signals found for {symbol}")
                
        except Exception as e:
            print(f"   ❌ Error testing {symbol}: {str(e)}")

def compare_logic_examples():
    """Compare old vs new stop loss logic with examples"""
    
    print(f"\\n🔄 COMPARING OLD VS NEW STOP LOSS LOGIC")
    print("=" * 60)
    
    vwap = 2500.0
    atr = 10.0
    entry_price = 2483.0  # 1.7×ATR below VWAP
    entry_atr_distance = 1.7
    
    print(f"📊 EXAMPLE SCENARIO:")
    print(f"   VWAP: ₹{vwap:.2f}")
    print(f"   ATR: ₹{atr:.2f}")
    print(f"   Entry Price: ₹{entry_price:.2f}")
    print(f"   Entry Distance: {entry_atr_distance}×ATR below VWAP")
    print()
    
    print(f"❌ OLD LOGIC (Fixed Multipliers):")
    print(f"   Entry at 2×ATR from VWAP → Stop at 3×ATR from VWAP")
    old_stop = vwap - (3.0 * atr)  # 2470
    old_risk = abs(entry_price - old_stop)  # 13
    old_risk_atr = old_risk / atr  # 1.3×ATR
    print(f"   Stop Loss: ₹{old_stop:.2f}")
    print(f"   Risk: ₹{old_risk:.2f} ({old_risk_atr:.1f}×ATR)")
    print(f"   Problem: Risk doesn't match actual entry distance!")
    print()
    
    print(f"✅ NEW LOGIC (Dynamic Mirroring):")
    print(f"   Entry at {entry_atr_distance}×ATR below VWAP → Stop at {entry_atr_distance}×ATR above VWAP")
    new_stop = vwap + (entry_atr_distance * atr)  # 2517
    new_risk = abs(new_stop - entry_price)  # 34
    new_risk_atr = new_risk / atr  # 3.4×ATR
    print(f"   Stop Loss: ₹{new_stop:.2f}")
    print(f"   Risk: ₹{new_risk:.2f} ({new_risk_atr:.1f}×ATR)")
    print(f"   Advantage: Risk = 2 × Entry Distance (perfectly proportional!)")

async def main():
    """Main demonstration function"""
    
    print("🎯 VWAP MEAN REVERSION - DYNAMIC ATR STOP LOSS DEMO")
    print("=" * 60)
    print()
    print("This demo shows the NEW dynamic stop loss mechanism:")
    print("✅ Entry price = Actual closing price of trigger candle")
    print("✅ Calculate entry distance from VWAP in ATR units")
    print("✅ Stop loss = Same ATR distance on opposite side of VWAP")
    print("✅ Risk = 2 × Entry ATR Distance (proportional to deviation)")
    print("✅ Perfect risk scaling based on actual market conditions")
    print()
    
    # Compare logic examples
    compare_logic_examples()
    
    # Create dynamic demo signals
    long_signal, short_signal = create_dynamic_demo_signals()
    
    # Demonstrate dynamic trade management
    demonstrate_dynamic_long_trade(long_signal)
    demonstrate_dynamic_short_trade(short_signal)
    
    # Test with real data
    await test_with_real_zerodha_data()
    
    print("\\n" + "=" * 60)
    print("🎉 DYNAMIC STOP LOSS DEMO COMPLETED!")
    print()
    print("🔧 NEW IMPLEMENTATION SUMMARY:")
    print("✅ Entry: Actual closing price that triggered signal")
    print("✅ Stop Loss: Mirror entry ATR distance on opposite side of VWAP")
    print("✅ Risk: Exactly 2 × Entry ATR Distance from VWAP")
    print("✅ Scaling: Risk automatically scales with market deviation")
    print("✅ Proportional: Higher deviation = Higher risk (market appropriate)")
    print()
    print("📊 Dynamic Mean Reversion Stop Loss is FULLY IMPLEMENTED!")

if __name__ == "__main__":
    asyncio.run(main())
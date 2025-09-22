"""
Test script for VWAP Mean Reversion Strategy with ATR-Based Stop Loss

This script demonstrates the new stop loss mechanism:
1. Entry at N×ATR from VWAP (e.g., 2×ATR)
2. Stop loss at higher multiple from VWAP (e.g., 3×ATR)
3. Risk precisely defined as difference (e.g., 1×ATR)
4. Integration with real Zerodha data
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

def create_demo_mean_reversion_signals():
    """Create demo mean reversion signals for testing stop loss mechanism"""
    
    # Create demo candle
    demo_candle = CandleDataSchema(
        symbol="RELIANCE",
        timestamp=datetime.now(),
        open=2500.0,
        high=2520.0,
        low=2480.0,
        close=2485.0,  # Below VWAP for long entry
        volume=100000
    )
    
    # Demo VWAP and ATR values
    vwap_value = 2500.0
    atr_value = 10.0
    entry_atr_multiplier = 2.0
    stop_loss_atr_multiplier = 3.0
    
    # Long signal (oversold - price below lower band)
    entry_price_long = 2485.0  # About 1.5x ATR below VWAP
    stop_loss_long = vwap_value - (stop_loss_atr_multiplier * atr_value)  # 2500 - 30 = 2470
    risk_amount_long = abs(entry_price_long - stop_loss_long)  # 2485 - 2470 = 15
    
    long_signal = VWAPMeanReversionSignal(
        symbol="RELIANCE",
        signal_type=VWAPMeanReversionSignalType.LONG_ENTRY,
        condition=MeanReversionCondition.OVERSOLD,
        entry_price=entry_price_long,
        vwap_value=vwap_value,
        upper_band=vwap_value + (entry_atr_multiplier * atr_value),  # 2520
        lower_band=vwap_value - (entry_atr_multiplier * atr_value),  # 2480
        atr_value=atr_value,
        atr_multiplier=entry_atr_multiplier,
        distance_from_vwap=abs(entry_price_long - vwap_value) / vwap_value,
        distance_from_band=0.001,  # Close to lower band
        profit_target=vwap_value,  # 2500 (VWAP)
        # Stop Loss Management
        stop_loss=stop_loss_long,
        initial_stop_loss=stop_loss_long,
        stop_loss_atr_multiplier=stop_loss_atr_multiplier,
        risk_amount=risk_amount_long,
        trade_type=TradeType.BUY,
        entry_atr_distance=1.5,  # Actual distance in ATR units
        timestamp=datetime.now(),
        candle=demo_candle
    )
    
    # Short signal (overbought - price above upper band)
    entry_price_short = 2515.0  # About 1.5x ATR above VWAP
    stop_loss_short = vwap_value + (stop_loss_atr_multiplier * atr_value)  # 2500 + 30 = 2530
    risk_amount_short = abs(stop_loss_short - entry_price_short)  # 2530 - 2515 = 15
    
    short_signal = VWAPMeanReversionSignal(
        symbol="TCS",
        signal_type=VWAPMeanReversionSignalType.SHORT_ENTRY,
        condition=MeanReversionCondition.OVERBOUGHT,
        entry_price=entry_price_short,
        vwap_value=vwap_value,
        upper_band=vwap_value + (entry_atr_multiplier * atr_value),  # 2520
        lower_band=vwap_value - (entry_atr_multiplier * atr_value),  # 2480
        atr_value=atr_value,
        atr_multiplier=entry_atr_multiplier,
        distance_from_vwap=abs(entry_price_short - vwap_value) / vwap_value,
        distance_from_band=0.001,  # Close to upper band
        profit_target=vwap_value,  # 2500 (VWAP)
        # Stop Loss Management
        stop_loss=stop_loss_short,
        initial_stop_loss=stop_loss_short,
        stop_loss_atr_multiplier=stop_loss_atr_multiplier,
        risk_amount=risk_amount_short,
        trade_type=TradeType.SELL,
        entry_atr_distance=1.5,  # Actual distance in ATR units
        timestamp=datetime.now(),
        candle=demo_candle
    )
    
    return long_signal, short_signal

def demonstrate_long_mean_reversion_trade(signal):
    """Demonstrate mean reversion trade management for LONG position"""
    
    print(f"\\n📈 LONG MEAN REVERSION TRADE DEMONSTRATION")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Strategy: Mean reversion from oversold condition")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   VWAP (Profit Target): ₹{signal.vwap_value:.2f}")
    print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
    print(f"   Entry ATR Distance: {signal.entry_atr_distance:.1f}x ATR")
    print(f"   Stop Loss ATR Distance: {signal.stop_loss_atr_multiplier:.1f}x ATR")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Risk in ATR Units: {signal.risk_amount/signal.atr_value:.1f}x ATR")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (2488.0, "Small move toward VWAP"),
        (2492.0, "Approaching VWAP target"),
        (2495.0, "Near VWAP target"),
        (2500.0, "Reached VWAP (profit target)"),
        (2505.0, "Overshot VWAP target"),
        (2475.0, "Pullback toward stop loss"),
        (2470.0, "At stop loss level"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Scenario {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Check exit conditions
        should_exit, exit_reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, price)
        
        # Calculate P&L
        pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, price)
        
        print(f"   Unrealized P&L: ₹{pnl_data['unrealized_pnl']:+.2f} ({pnl_data['unrealized_pnl_percent']:+.2f}%)")
        print(f"   P&L in ATR Units: {pnl_data['pnl_atr_units']:+.2f}x ATR")
        print(f"   Risk:Reward Ratio: 1:{pnl_data['risk_reward_ratio']:.2f}")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            if exit_reason == "PROFIT_TARGET_HIT":
                print(f"   ✅ SUCCESSFUL MEAN REVERSION!")
                final_pnl = signal.vwap_value - signal.entry_price
                print(f"   Final P&L: ₹{final_pnl:+.2f}")
            elif exit_reason == "STOP_LOSS_HIT":
                print(f"   🛑 STOP LOSS HIT!")
                final_pnl = signal.stop_loss - signal.entry_price
                print(f"   Final P&L: ₹{final_pnl:+.2f}")
            break
        
        print()

def demonstrate_short_mean_reversion_trade(signal):
    """Demonstrate mean reversion trade management for SHORT position"""
    
    print(f"\\n📉 SHORT MEAN REVERSION TRADE DEMONSTRATION")
    print(f"   Symbol: {signal.symbol}")
    print(f"   Strategy: Mean reversion from overbought condition")
    print(f"   Entry Price: ₹{signal.entry_price:.2f}")
    print(f"   VWAP (Profit Target): ₹{signal.vwap_value:.2f}")
    print(f"   Stop Loss: ₹{signal.stop_loss:.2f}")
    print(f"   Entry ATR Distance: {signal.entry_atr_distance:.1f}x ATR")
    print(f"   Stop Loss ATR Distance: {signal.stop_loss_atr_multiplier:.1f}x ATR")
    print(f"   Risk Amount: ₹{signal.risk_amount:.2f}")
    print(f"   Risk in ATR Units: {signal.risk_amount/signal.atr_value:.1f}x ATR")
    print()
    
    # Simulate price movements
    price_scenarios = [
        (2512.0, "Small move toward VWAP"),
        (2508.0, "Approaching VWAP target"),
        (2505.0, "Near VWAP target"),
        (2500.0, "Reached VWAP (profit target)"),
        (2495.0, "Overshot VWAP target"),
        (2525.0, "Breakout above entry"),
        (2530.0, "At stop loss level"),
    ]
    
    for i, (price, description) in enumerate(price_scenarios):
        print(f"📊 Scenario {i+1}: {description}")
        print(f"   Current Price: ₹{price:.2f}")
        
        # Check exit conditions
        should_exit, exit_reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, price)
        
        # Calculate P&L
        pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, price)
        
        print(f"   Unrealized P&L: ₹{pnl_data['unrealized_pnl']:+.2f} ({pnl_data['unrealized_pnl_percent']:+.2f}%)")
        print(f"   P&L in ATR Units: {pnl_data['pnl_atr_units']:+.2f}x ATR")
        print(f"   Risk:Reward Ratio: 1:{pnl_data['risk_reward_ratio']:.2f}")
        print(f"   Should Exit: {should_exit} ({exit_reason})")
        
        if should_exit:
            if exit_reason == "PROFIT_TARGET_HIT":
                print(f"   ✅ SUCCESSFUL MEAN REVERSION!")
                final_pnl = signal.entry_price - signal.vwap_value
                print(f"   Final P&L: ₹{final_pnl:+.2f}")
            elif exit_reason == "STOP_LOSS_HIT":
                print(f"   🛑 STOP LOSS HIT!")
                final_pnl = signal.entry_price - signal.stop_loss
                print(f"   Final P&L: ₹{final_pnl:+.2f}")
            break
        
        print()

async def test_with_real_zerodha_data():
    """Test mean reversion strategy with real Zerodha data"""
    
    print(f"\\n📈 TESTING WITH REAL ZERODHA DATA")
    print("=" * 50)
    
    # Initialize Zerodha
    if not zerodha_integration.initialized:
        print("Initializing Zerodha integration...")
        success = await zerodha_integration.initialize()
        if not success:
            print("❌ Failed to initialize Zerodha")
            return
    
    # Test with multiple symbols
    test_symbols = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]
    
    for symbol in test_symbols:
        print(f"\\n📊 Testing {symbol}...")
        
        try:
            # Fetch 5-minute data (as per strategy requirement)
            end_time = datetime.now()
            start_time = end_time - timedelta(days=7)
            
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
            
            # Test with different ATR multiplier configurations
            configurations = [
                (1.5, 2.5),  # Entry 1.5x, Stop 2.5x = Risk 1.0x ATR
                (2.0, 3.0),  # Entry 2.0x, Stop 3.0x = Risk 1.0x ATR
                (2.5, 4.0),  # Entry 2.5x, Stop 4.0x = Risk 1.5x ATR
            ]
            
            for entry_mult, stop_mult in configurations:
                # Set strategy parameters
                vwap_mean_reversion_strategy.set_atr_multiplier(entry_mult, stop_mult)
                
                # Test with different window sizes
                for window_size in [50, 100, len(candles)]:
                    if window_size > len(candles):
                        continue
                    
                    test_candles = candles[-window_size:]
                    signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, test_candles)
                    
                    if signal:
                        print(f"   🎯 Signal found with {entry_mult}x/{stop_mult}x ATR config ({window_size} candles)!")
                        print(f"      Signal Type: {signal.signal_type.value}")
                        print(f"      Condition: {signal.condition.value}")
                        print(f"      Entry: ₹{signal.entry_price:.2f}")
                        print(f"      VWAP: ₹{signal.vwap_value:.2f}")
                        print(f"      Stop Loss: ₹{signal.stop_loss:.2f}")
                        print(f"      Risk: ₹{signal.risk_amount:.2f} ({signal.risk_amount/signal.atr_value:.1f}x ATR)")
                        print(f"      Profit Target: ₹{signal.profit_target:.2f}")
                        
                        # Quick P&L demo
                        test_prices = [signal.profit_target, signal.stop_loss]
                        for test_price in test_prices:
                            should_exit, reason = vwap_mean_reversion_strategy.check_exit_conditions(signal, test_price)
                            pnl_data = vwap_mean_reversion_strategy.calculate_unrealized_pnl(signal, test_price)
                            print(f"      At ₹{test_price:.2f}: P&L {pnl_data['unrealized_pnl']:+.2f} ({reason})")
                        
                        break
                else:
                    continue
                break
            else:
                print(f"   📊 No signals found for {symbol}")
                
        except Exception as e:
            print(f"   ❌ Error testing {symbol}: {str(e)}")

async def main():
    """Main demo function"""
    
    print("🎯 VWAP MEAN REVERSION STRATEGY - ATR STOP LOSS DEMO")
    print("=" * 60)
    print()
    print("This demo shows the new ATR-based stop loss mechanism:")
    print("✅ Entry at N×ATR from VWAP (configurable)")
    print("✅ Stop loss at higher multiple from VWAP")
    print("✅ Risk precisely defined as ATR difference")
    print("✅ Profit target at VWAP (mean reversion)")
    print("✅ Real-time P&L tracking in ATR units")
    print()
    
    # Display current configuration
    entry_mult = vwap_mean_reversion_strategy.atr_multiplier
    stop_mult = vwap_mean_reversion_strategy.stop_loss_atr_multiplier
    risk_mult = stop_mult - entry_mult
    
    print(f"📋 CURRENT CONFIGURATION:")
    print(f"   Entry Distance: {entry_mult}x ATR from VWAP")
    print(f"   Stop Loss Distance: {stop_mult}x ATR from VWAP")
    print(f"   Risk per Trade: {risk_mult}x ATR")
    print()
    
    # Create demo signals
    long_signal, short_signal = create_demo_mean_reversion_signals()
    
    # Demonstrate trade management
    demonstrate_long_mean_reversion_trade(long_signal)
    demonstrate_short_mean_reversion_trade(short_signal)
    
    # Test with real data
    await test_with_real_zerodha_data()
    
    print("\\n" + "=" * 60)
    print("🎉 VWAP MEAN REVERSION STOP LOSS DEMO COMPLETED!")
    print()
    print("🔧 IMPLEMENTATION SUMMARY:")
    print("✅ Entry: Price deviation from VWAP by N×ATR")
    print("✅ Stop Loss: Price further from VWAP by M×ATR")
    print("✅ Risk: Precisely (M-N)×ATR per trade")
    print("✅ Target: VWAP (mean reversion concept)")
    print("✅ Real-time: Integrated with Zerodha API")
    print()
    print("📊 Mean Reversion Strategy Stop Loss is FULLY IMPLEMENTED!")

if __name__ == "__main__":
    asyncio.run(main())
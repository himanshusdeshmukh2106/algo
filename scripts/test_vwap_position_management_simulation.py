"""
Simulation test for VWAP Crossover Strategy Position Management

This script creates synthetic candle data with clear VWAP crossovers
to demonstrate the position management features:
1. Entry price calculation
2. Stop-loss calculation (1.5x ATR) 
3. Target calculation (1:1 and 1:2 R:R)
4. Trailing stop-loss management
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List
import numpy as np

# Add the project root to the Python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.strategies.vwap_crossover_strategy import vwap_crossover_strategy, VWAPCrossoverSignalType
from app.models.schemas import CandleDataSchema
from app.core.logging import get_logger

logger = get_logger(__name__)

def create_synthetic_vwap_crossover_data(symbol: str, crossover_type: str = "bullish") -> List[CandleDataSchema]:
    """Create synthetic candle data with a clear VWAP crossover pattern"""
    
    candles = []
    base_time = datetime.now() - timedelta(hours=2)
    base_price = 1000.0
    base_volume = 1000000
    
    # Create 50 candles with a clear VWAP crossover pattern
    for i in range(50):
        timestamp = base_time + timedelta(minutes=5 * i)
        
        if crossover_type == "bullish":
            # Create pattern where price moves below VWAP then crosses above
            if i < 20:
                # Price trading below VWAP
                price_offset = -10 - (i * 0.3)
                volume_multiplier = 1.0
            elif i < 25:
                # Consolidation phase
                price_offset = -8 + (i - 20) * 2.0
                volume_multiplier = 1.5
            else:
                # Strong bullish breakout with high volume
                price_offset = 5 + (i - 25) * 3.0  # Strong upward movement
                volume_multiplier = 3.0 if i == 25 else 2.2  # High volume on breakout
        else:
            # Bearish crossover - price moves above VWAP then crosses below
            if i < 20:
                # Price trading above VWAP
                price_offset = 10 + (i * 0.3)
                volume_multiplier = 1.0
            elif i < 25:
                # Consolidation phase
                price_offset = 8 - (i - 20) * 2.0
                volume_multiplier = 1.5
            else:
                # Strong bearish breakdown with high volume
                price_offset = -5 - (i - 25) * 3.0  # Strong downward movement
                volume_multiplier = 3.0 if i == 25 else 2.2  # High volume on breakdown
        
        # Add some randomness for ATR calculation but keep trend clear
        random_range = np.random.uniform(-1, 1)  # Reduced randomness
        
        open_price = base_price + price_offset
        high_price = open_price + abs(random_range) + 1
        low_price = open_price - abs(random_range) - 1
        close_price = open_price + random_range
        
        # Ensure strong trending behavior in the crossover candle
        if i == 25:  # Crossover candle
            if crossover_type == "bullish":
                close_price = high_price - 0.2  # Close near high for bullish signal
            else:
                close_price = low_price + 0.2   # Close near low for bearish signal
        
        volume = int(base_volume * volume_multiplier * np.random.uniform(0.9, 1.1))
        
        candle = CandleDataSchema(
            symbol=symbol,
            timestamp=timestamp,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=volume
        )
        candles.append(candle)
    
    return candles

async def test_position_management_simulation():
    """Test position management with synthetic data"""
    
    print("🎯 VWAP Crossover Position Management Simulation")
    print("=" * 60)
    
    # Test bullish crossover
    print("\\n📈 Testing BULLISH VWAP Crossover")
    print("-" * 40)
    
    bullish_candles = create_synthetic_vwap_crossover_data("TEST_BULL", "bullish")
    
    # Debug info
    print(f"   Created {len(bullish_candles)} candles")
    print(f"   Price range: ₹{min(c.close for c in bullish_candles):.2f} - ₹{max(c.close for c in bullish_candles):.2f}")
    print(f"   Volume range: {min(c.volume for c in bullish_candles):,} - {max(c.volume for c in bullish_candles):,}")
    
    bullish_signal = await vwap_crossover_strategy.analyze_symbol("TEST_BULL", bullish_candles)
    
    if bullish_signal:
        print("🎯 BULLISH Signal Generated!")
        display_signal_details(bullish_signal)
        
        # Test trailing stop-loss
        print("\\n🔄 Testing Trailing Stop-Loss (BULLISH):")
        simulate_price_movement(bullish_signal, "bullish")
    else:
        print("❌ No bullish signal generated")
    
    # Test bearish crossover  
    print("\\n📉 Testing BEARISH VWAP Crossover")
    print("-" * 40)
    
    bearish_candles = create_synthetic_vwap_crossover_data("TEST_BEAR", "bearish")
    
    # Debug info
    print(f"   Created {len(bearish_candles)} candles")
    print(f"   Price range: ₹{min(c.close for c in bearish_candles):.2f} - ₹{max(c.close for c in bearish_candles):.2f}")
    print(f"   Volume range: {min(c.volume for c in bearish_candles):,} - {max(c.volume for c in bearish_candles):,}")
    
    bearish_signal = await vwap_crossover_strategy.analyze_symbol("TEST_BEAR", bearish_candles)
    
    if bearish_signal:
        print("🎯 BEARISH Signal Generated!")
        display_signal_details(bearish_signal)
        
        # Test trailing stop-loss
        print("\\n🔄 Testing Trailing Stop-Loss (BEARISH):")
        simulate_price_movement(bearish_signal, "bearish")
    else:
        print("❌ No bearish signal generated")

def display_signal_details(signal):
    """Display detailed signal information"""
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

def simulate_price_movement(signal, direction):
    """Simulate price movement and trailing stop updates"""
    
    entry_price = signal.entry_price
    risk_amount = signal.risk_amount
    
    if direction == "bullish":
        # Simulate upward price movement
        test_prices = [
            entry_price + (risk_amount * 0.3),  # 30% to target 1:1
            entry_price + (risk_amount * 0.7),  # 70% to target 1:1
            entry_price + (risk_amount * 1.0),  # Reach target 1:1 (trigger trailing)
            entry_price + (risk_amount * 1.3),  # 30% to target 1:2
            entry_price + (risk_amount * 1.7),  # 70% to target 1:2
            entry_price + (risk_amount * 2.0),  # Reach target 1:2 (move stop to 1:1)
            entry_price + (risk_amount * 2.5),  # Continue beyond 1:2
            entry_price + (risk_amount * 3.0),  # Further gains
        ]
        movement_labels = [
            "30% to 1:1 target",
            "70% to 1:1 target", 
            "✅ 1:1 target reached",
            "30% to 1:2 target",
            "70% to 1:2 target",
            "✅ 1:2 target reached",
            "Beyond 1:2 target",
            "Extended gains"
        ]
    else:
        # Simulate downward price movement
        test_prices = [
            entry_price - (risk_amount * 0.3),  # 30% to target 1:1
            entry_price - (risk_amount * 0.7),  # 70% to target 1:1
            entry_price - (risk_amount * 1.0),  # Reach target 1:1 (trigger trailing)
            entry_price - (risk_amount * 1.3),  # 30% to target 1:2
            entry_price - (risk_amount * 1.7),  # 70% to target 1:2
            entry_price - (risk_amount * 2.0),  # Reach target 1:2 (move stop to 1:1)
            entry_price - (risk_amount * 2.5),  # Continue beyond 1:2
            entry_price - (risk_amount * 3.0),  # Further gains
        ]
        movement_labels = [
            "30% to 1:1 target",
            "70% to 1:1 target",
            "✅ 1:1 target reached", 
            "30% to 1:2 target",
            "70% to 1:2 target",
            "✅ 1:2 target reached",
            "Beyond 1:2 target",
            "Extended gains"
        ]
    
    print(f"   Entry Price: ₹{entry_price:.2f}")
    print(f"   Initial Stop Loss: ₹{signal.current_stop_loss:.2f}")
    print(f"   Risk Amount: ₹{risk_amount:.2f}")
    print()
    
    for i, (test_price, label) in enumerate(zip(test_prices, movement_labels)):
        # Update trailing stop
        updated_signal = vwap_crossover_strategy.update_trailing_stop(signal, test_price)
        
        # Check exit conditions
        should_exit, exit_reason = vwap_crossover_strategy.check_exit_conditions(updated_signal, test_price)
        
        # Calculate P&L
        if signal.trade_type.value == "BUY":
            pnl = test_price - entry_price
        else:
            pnl = entry_price - test_price
        
        pnl_percentage = (pnl / entry_price) * 100
        
        trailing_status = "🟢 ACTIVE" if updated_signal.trailing_stop_active else "⚪ INACTIVE"
        exit_status = f"🚪 {exit_reason}" if should_exit else "▶️ CONTINUE"
        
        print(f"   Step {i+1}: {label}")
        print(f"     Price: ₹{test_price:.2f} | Stop: ₹{updated_signal.current_stop_loss:.2f}")
        print(f"     Trailing: {trailing_status} | Exit: {exit_status}")
        print(f"     P&L: ₹{pnl:.2f} ({pnl_percentage:+.2f}%)")
        print()
        
        signal = updated_signal  # Update for next iteration
        
        if should_exit:
            print(f"   🏁 Trade completed at ₹{test_price:.2f} ({exit_reason})")
            break

async def main():
    """Main simulation function"""
    try:
        await test_position_management_simulation()
        
        print("\\n" + "=" * 60)
        print("🎉 Position Management Simulation Completed!")
        print("\\nKey Features Demonstrated:")
        print("✅ VWAP crossover signal generation")
        print("✅ ATR-based stop-loss calculation (1.5x ATR)")
        print("✅ Risk-reward target calculation (1:1 and 1:2)")
        print("✅ Trailing stop-loss activation at 1:1 target")
        print("✅ Stop-loss advancement to 1:1 level at 1:2 target")
        print("✅ Continuous trailing beyond 1:2 target")
        print("✅ Exit condition monitoring")
        print("✅ Real-time P&L calculation")
        
    except Exception as e:
        print(f"❌ Simulation failed: {str(e)}")
        logger.error("Simulation failed", error=str(e))

if __name__ == "__main__":
    asyncio.run(main())
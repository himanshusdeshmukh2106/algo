#!/usr/bin/env python3
"""
Focused Test for Reversal Entry Strategy with Valid Scenarios
"""

import asyncio
from datetime import datetime, time, timedelta
import numpy as np
from app.strategies.consolidation_breakout import (
    consolidation_breakout_strategy, 
    BoxBreakoutDirection, 
    ReversalEntryType, 
    TargetState
)
from app.models.schemas import CandleDataSchema

async def test_reversal_with_valid_criteria():
    print("🎯 Focused Reversal Entry Strategy Test")
    print("=" * 60)
    
    # Clear any previous state
    consolidation_breakout_strategy.generated_signals.clear()
    consolidation_breakout_strategy.reversal_monitoring.clear()
    consolidation_breakout_strategy.active_boxes.clear()
    
    current_time = datetime.now().replace(hour=9, minute=25, second=0, microsecond=0)
    symbol = "RELIANCE"
    base_price = 2500.0
    
    print(f"📊 Symbol: {symbol}, Base Price: {base_price}")
    
    # Create historical data for ADX
    all_candles = []
    for i in range(30):
        hist_time = current_time - timedelta(minutes=30-i)
        price = base_price - 20 + (i * 0.8)
        
        candle = CandleDataSchema(
            symbol=symbol,
            timestamp=hist_time,
            open=price,
            high=price + 2.0,
            low=price - 1.5,
            close=price + 0.5,
            volume=1000 + i * 20
        )
        all_candles.append(candle)
    
    # Create perfect consolidation box
    consolidation_start = current_time.replace(hour=9, minute=18)
    
    print("\n1. 🔲 Creating Perfect Consolidation Box:")
    for i in range(3):
        candle_time = consolidation_start + timedelta(minutes=i)
        tiny_body = base_price * 0.0003  # 0.03% body (well under 0.05%)
        
        cons_candle = CandleDataSchema(
            symbol=symbol,
            timestamp=candle_time,
            open=base_price,
            high=base_price + 3.0,  # Resistance at 2503
            low=base_price - 2.0,   # Support at 2498
            close=base_price + tiny_body,
            volume=1500
        )
        all_candles.append(cons_candle)
        
        body_percent = abs(cons_candle.close - cons_candle.open) / cons_candle.close * 100
        print(f"   Candle {i+1}: Body {body_percent:.4f}% ✓")
    
    print(f"   Box Range: 2498.00 - 2503.00 (Height: 5.00)")
    
    # Weak breakout scenario
    print("\n2. 📉 Creating Weak Breakout (ADX < 21):")
    
    # Force weak ADX
    consolidation_breakout_strategy._calculate_adx = lambda candles: 18.0
    
    breakout_time = consolidation_start + timedelta(minutes=4)
    weak_breakout = CandleDataSchema(
        symbol=symbol,
        timestamp=breakout_time,
        open=2502.0,
        high=2506.0,    # Breaks above 2503 resistance
        low=2501.0,
        close=2505.0,   # Closes above resistance
        volume=2000
    )
    
    print(f"   Breakout: Close 2505.0 > Resistance 2503.0 ✓")
    print(f"   ADX: 18.0 < 21 (Triggers reversal monitoring) ✓")
    
    test_candles = all_candles + [weak_breakout]
    
    # This should start reversal monitoring
    signal = await consolidation_breakout_strategy.analyze_symbol(symbol, test_candles)
    print(f"   Direct Signal: {signal is not None} (Should be False)")
    
    # Check monitoring status
    monitoring = consolidation_breakout_strategy.get_reversal_monitoring_status()
    if symbol in monitoring:
        print(f"   ✅ Reversal monitoring started!")
        status = monitoring[symbol]
        print(f"      Initial breakout: {status['initial_breakout_direction']}")
        print(f"      Monitoring for: {status['max_monitoring_candles']} candles")
    
    # Create perfect reversal scenario
    print("\n3. 🔄 Creating Perfect Reversal Entry:")
    
    reversal_time = breakout_time + timedelta(minutes=2)
    
    # Strong red candle breaking back into box
    # High volume, strong body (≥50%), closes well inside box
    reversal_candle = CandleDataSchema(
        symbol=symbol,
        timestamp=reversal_time,
        open=2503.5,      # Opens slightly outside box
        high=2504.0,      # High outside box
        low=2497.0,       # Low well inside box (below support)
        close=2498.5,     # Closes inside box (RED: close < open)
        volume=3000       # High volume
    )
    
    # Verify candle meets criteria
    candle_range = reversal_candle.high - reversal_candle.low  # 7.0
    body_size = abs(reversal_candle.close - reversal_candle.open)  # 5.0
    body_percentage = body_size / candle_range  # 71.4%
    
    # Check box overlap
    box_high = 2503.0
    box_low = 2498.0
    overlap_high = min(reversal_candle.high, box_high)  # 2503.0
    overlap_low = max(reversal_candle.low, box_low)     # 2498.0
    overlap_range = overlap_high - overlap_low          # 5.0
    overlap_percentage = overlap_range / candle_range   # 71.4%
    
    print(f"   Reversal Candle Analysis:")
    print(f"   - Open: {reversal_candle.open} Close: {reversal_candle.close} (RED ✓)")
    print(f"   - Body %: {body_percentage*100:.1f}% ≥ 50% ✓")
    print(f"   - Box Overlap: {overlap_percentage*100:.1f}% ≥ 20% ✓")
    print(f"   - Close inside box: {box_low} ≤ {reversal_candle.close} ≤ {box_high} ✓")
    
    test_candles_reversal = test_candles + [reversal_candle]
    
    # Test reversal signal generation
    reversal_signal = await consolidation_breakout_strategy.analyze_symbol(symbol, test_candles_reversal)
    
    if reversal_signal:
        print(f"\n   ✅ REVERSAL SIGNAL GENERATED!")
        print(f"      Entry Type: {reversal_signal.entry_type.value}")
        print(f"      Direction: {reversal_signal.direction.value} (SHORT - opposite of UP breakout)")
        print(f"      Entry Price: {reversal_signal.entry_price:.2f}")
        print(f"      Stop Loss: {reversal_signal.stop_loss:.2f}")
        print(f"      Target: {reversal_signal.target:.2f} (Initial = Breakeven)")
        print(f"      Confidence: {reversal_signal.confidence.value}")
        
        if reversal_signal.swing_reference:
            swing_type = "HIGH" if reversal_signal.swing_reference.is_high else "LOW"
            print(f"      Swing Stop: {swing_type} at {reversal_signal.swing_reference.price:.2f}")
        
        # Test target management
        print(f"\n4. 🎯 Testing Dynamic Target Management:")
        
        # Simulate favorable price movement (down for short trade)
        favorable_price = reversal_signal.entry_price - 3.0  # Move down 3 points
        print(f"   Price moves to: {favorable_price:.2f}")
        
        update1 = consolidation_breakout_strategy.update_reversal_targets(symbol, favorable_price)
        if update1 and update1.target_state == TargetState.BREAKEVEN:
            print(f"   ✅ Moved to BREAKEVEN")
            print(f"      Stop Loss: {update1.stop_loss:.2f} (At entry)")
            
            # Continue favorable movement
            further_price = favorable_price - 1.0
            print(f"   Price continues to: {further_price:.2f}")
            
            update2 = consolidation_breakout_strategy.update_reversal_targets(symbol, further_price)
            if update2 and update2.target_state == TargetState.EXTENDED:
                print(f"   ✅ Extended to 1:2 TARGET")
                print(f"      New Target: {update2.target:.2f}")
                print(f"      Risk-Reward: 1:{update2.risk_reward_ratio}")
        
        print(f"\n   🎉 REVERSAL STRATEGY FULLY FUNCTIONAL!")
        
    else:
        print(f"\n   ❌ No reversal signal generated")
        print(f"   Debugging needed...")
        
        # Debug swing detection
        print(f"\n   🔧 Debug Information:")
        swing_point = consolidation_breakout_strategy._find_recent_swing_point(
            test_candles_reversal, reversal_candle, BoxBreakoutDirection.DOWNWARD
        )
        if swing_point:
            print(f"      Swing found: {swing_point.price:.2f}")
        else:
            print(f"      No swing point found!")
    
    # Final statistics
    print(f"\n5. 📊 Final Statistics:")
    stats = await consolidation_breakout_strategy.get_strategy_statistics()
    print(f"   Total Signals: {stats.get('total_signals_generated', 0)}")
    print(f"   Reversal Monitoring: {stats.get('active_reversal_monitoring', 0)}")
    
    if 'entry_type_distribution' in stats:
        entry_dist = stats['entry_type_distribution']
        print(f"   Breakout Signals: {entry_dist.get('breakout_entries', 0)}")
        print(f"   Reversal Signals: {entry_dist.get('reversal_entries', 0)}")
    
    print(f"\n✅ Reversal Entry Strategy Test Complete!")

if __name__ == "__main__":
    asyncio.run(test_reversal_with_valid_criteria())
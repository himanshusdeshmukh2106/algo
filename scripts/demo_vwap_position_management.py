"""
Direct Position Management Demo for VWAP Crossover Strategy
"""

import asyncio
import sys
import os
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.strategies.vwap_crossover_strategy import (
    VWAPCrossoverSignal, VWAPCrossoverSignalType, vwap_crossover_strategy
)
from app.models.schemas import CandleDataSchema, TradeType

def create_sample_signals():
    """Create sample signals for demonstration"""
    
    sample_candle = CandleDataSchema(
        symbol="DEMO", timestamp=datetime.now(), open=1000.0,
        high=1005.0, low=995.0, close=1002.0, volume=1500000
    )
    
    # Bullish signal
    bullish_signal = VWAPCrossoverSignal(
        symbol="DEMO_BULL", signal_type=VWAPCrossoverSignalType.LONG_ENTRY,
        entry_price=1000.0, vwap_value=998.0, ema5_value=999.0,
        volume_ratio=2.1, volume_ma20=1000000, breakout_volume=2100000,
        ema_confirmation=True, volume_confirmation=True,
        timestamp=datetime.now(), candle=sample_candle,
        stop_loss=970.0, initial_stop_loss=970.0,
        target_1_1=1030.0, target_1_2=1060.0,
        atr_value=20.0, risk_amount=30.0,
        trade_type=TradeType.BUY, current_stop_loss=970.0
    )
    
    return bullish_signal

def simulate_trailing_stops(signal):
    """Simulate trailing stop management"""
    print(f"🔄 Trailing Stop Simulation")
    print(f"Entry: ₹{signal.entry_price:.2f} | Stop: ₹{signal.current_stop_loss:.2f}")
    print(f"Target 1:1: ₹{signal.target_1_1:.2f} | Target 1:2: ₹{signal.target_1_2:.2f}")
    print()
    
    test_prices = [1015.0, 1030.0, 1045.0, 1060.0, 1075.0]
    descriptions = [
        "Price +15", "✅ 1:1 Target", "Price +45", "✅ 1:2 Target", "Beyond 1:2"
    ]
    
    for price, desc in zip(test_prices, descriptions):
        updated_signal = vwap_crossover_strategy.update_trailing_stop(signal, price)
        should_exit, exit_reason = vwap_crossover_strategy.check_exit_conditions(updated_signal, price)
        
        pnl = price - signal.entry_price
        pnl_pct = (pnl / signal.entry_price) * 100
        
        trailing = "🟢" if updated_signal.trailing_stop_active else "⚪"
        
        print(f"{desc}: ₹{price:.2f}")
        print(f"  Stop: ₹{updated_signal.current_stop_loss:.2f} | Trail: {trailing}")
        print(f"  P&L: ₹{pnl:.2f} ({pnl_pct:+.2f}%) | Exit: {exit_reason}")
        print()
        
        signal = updated_signal

async def main():
    print("🎯 VWAP Crossover Position Management Demo")
    print("=" * 50)
    
    signal = create_sample_signals()
    
    print("📈 BULLISH Signal Details:")
    print(f"Entry: ₹{signal.entry_price:.2f} | VWAP: ₹{signal.vwap_value:.2f}")
    print(f"Stop Loss: ₹{signal.stop_loss:.2f} (1.5×ATR)")
    print(f"Risk: ₹{signal.risk_amount:.2f}")
    print(f"Targets: 1:1=₹{signal.target_1_1:.2f}, 1:2=₹{signal.target_1_2:.2f}")
    print()
    
    simulate_trailing_stops(signal)
    
    print("🎉 Demo Complete!")
    print("Key Features:")
    print("✅ ATR-based stop-loss (1.5×ATR)")
    print("✅ 1:1 and 1:2 risk-reward targets")
    print("✅ Trailing stop at 1:1 → breakeven")
    print("✅ Stop moves to 1:1 level at 1:2 target")

if __name__ == "__main__":
    asyncio.run(main())
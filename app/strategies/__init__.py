"""
Trading Strategies Module for NIFTY 50 Trading System

This module contains various trading strategies including:
- Consolidation Breakout Strategy
- EMA Trap Strategy
- Pattern-based trading strategies
- Signal generation and validation
"""

from .consolidation_breakout import (
    ConsolidationBreakoutStrategy,
    ConsolidationBox,
    BreakoutSignal,
    BoxBreakoutDirection,
    consolidation_breakout_strategy
)

from .ema_trap_strategy import (
    EMATrapStrategy,
    TrapSignal,
    TrapDirection,
    ema_trap_strategy
)

__all__ = [
    "ConsolidationBreakoutStrategy",
    "ConsolidationBox", 
    "BreakoutSignal",
    "BoxBreakoutDirection",
    "consolidation_breakout_strategy",
    "EMATrapStrategy",
    "TrapSignal",
    "TrapDirection",
    "ema_trap_strategy"
]
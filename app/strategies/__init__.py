"""
Trading Strategies Module for NIFTY 50 Trading System

This module contains various trading strategies including:
- Consolidation Breakout Strategy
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

__all__ = [
    "ConsolidationBreakoutStrategy",
    "ConsolidationBox", 
    "BreakoutSignal",
    "BoxBreakoutDirection",
    "consolidation_breakout_strategy"
]
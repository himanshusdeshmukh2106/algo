"""
Trading Strategies Module for NIFTY 50 Trading System

This module contains various trading strategies including:
- VWAP Crossover Strategy (Module 1)
- VWAP Mean Reversion Strategy (Module 2)
- Consolidation Breakout Strategy
- EMA Trap Strategy
- Regime Detection Strategy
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

from .regime_detection_strategy import (
    RegimeDetectionStrategy,
    RegimeSignal,
    MarketRegime,
    ActiveModule,
    regime_detection_strategy
)

from .vwap_crossover_strategy import (
    VWAPCrossoverStrategy,
    VWAPCrossoverSignal,
    VWAPCrossoverSignalType,
    vwap_crossover_strategy
)

from .vwap_mean_reversion_strategy import (
    VWAPMeanReversionStrategy,
    VWAPMeanReversionSignal,
    VWAPMeanReversionSignalType,
    vwap_mean_reversion_strategy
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
    "ema_trap_strategy",
    "RegimeDetectionStrategy",
    "RegimeSignal",
    "MarketRegime",
    "ActiveModule",
    "regime_detection_strategy",
    "VWAPCrossoverStrategy",
    "VWAPCrossoverSignal",
    "VWAPCrossoverSignalType",
    "vwap_crossover_strategy",
    "VWAPMeanReversionStrategy",
    "VWAPMeanReversionSignal",
    "VWAPMeanReversionSignalType",
    "vwap_mean_reversion_strategy"
]
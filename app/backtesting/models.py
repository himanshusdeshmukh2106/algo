"""
Data models for the backtesting environment
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from datetime import datetime
from enum import Enum

from app.models.schemas import TradeType

class PositionStatus(Enum):
    """Position status types"""
    OPEN = "OPEN"
    CLOSED = "CLOSED"

@dataclass
class Position:
    """Represents an open or closed trading position"""
    symbol: str
    entry_time: datetime
    entry_price: float
    direction: TradeType
    quantity: int
    stop_loss: float
    target: float
    status: PositionStatus = PositionStatus.OPEN
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    pnl: float = 0.0
    pnl_percentage: float = 0.0

@dataclass
class TradeResult:
    """Represents the result of a single trade"""
    symbol: str
    entry_time: datetime
    exit_time: datetime
    entry_price: float
    exit_price: float
    direction: TradeType
    quantity: int
    pnl: float
    pnl_percentage: float
    status: str  # WIN or LOSS

@dataclass
class BacktestResult:
    """Represents the results of a backtesting run"""
    symbol: str
    start_date: datetime
    end_date: datetime
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0
    total_pnl: float = 0.0
    profit_factor: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    equity_curve: List[float] = field(default_factory=list)
    trades: List[TradeResult] = field(default_factory=list)
    initial_capital: float = 100000.0
    final_capital: float = 100000.0
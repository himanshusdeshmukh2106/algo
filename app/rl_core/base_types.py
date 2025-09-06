"""
Base types and data structures for the RL system

This module defines the core data types, enums, and configurations used throughout
the reinforcement learning system. These types ensure type safety and clear
interfaces between components.
"""

from enum import Enum
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
from datetime import datetime
import numpy as np


class TradingAction(Enum):
    """
    Simple trading actions that the RL agent can take.
    Based on strategy intelligence and market context.
    """
    HOLD = 0    # Maintain current position, wait for better conditions
    BUY = 1     # Enter long position based on strategy signal + market confirmation  
    SELL = 2    # Enter short position, close long, or take profit


class MarketState(Enum):
    """Market condition states for context awareness"""
    TRENDING_UP = "trending_up"
    TRENDING_DOWN = "trending_down"
    SIDEWAYS = "sideways"
    VOLATILE = "volatile"
    UNKNOWN = "unknown"


class SignalType(Enum):
    """Strategy signal types from existing pattern detection"""
    HOLD = "HOLD"
    BREAKOUT_LONG = "BREAKOUT_LONG"
    BREAKOUT_SHORT = "BREAKOUT_SHORT"
    REVERSAL_LONG = "REVERSAL_LONG"
    REVERSAL_SHORT = "REVERSAL_SHORT"


@dataclass
class StrategyFeatures:
    """
    Core strategy intelligence features extracted from existing pattern detection.
    Simplified to essential signals only to avoid noise.
    """
    # Pattern Detection Results
    pattern_detected: bool
    pattern_confidence: float  # 0-1
    
    # Signal Outputs
    signal_type: SignalType
    signal_strength: float  # 0-1
    
    # Strategy Context
    adx_value: float  # For trend confirmation
    
    def to_dict(self) -> Dict[str, Union[bool, float, str]]:
        """Convert to dictionary for serialization"""
        return {
            'pattern_detected': self.pattern_detected,
            'pattern_confidence': self.pattern_confidence,
            'signal_type': self.signal_type.value,
            'signal_strength': self.signal_strength,
            'adx_value': self.adx_value
        }


@dataclass  
class MarketFeatures:
    """
    Essential market data features for minimal context.
    Only price to avoid feature noise.
    """
    # Current price for position sizing
    current_price: float
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary for serialization"""
        return {
            'current_price': self.current_price
        }


@dataclass
class PortfolioState:
    """Current portfolio state for risk management"""
    position_size: float  # Current position size and direction
    unrealized_pnl: float  # Current profit/loss
    available_capital: float  # Available capital for new positions
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary for serialization"""
        return {
            'position_size': self.position_size,
            'unrealized_pnl': self.unrealized_pnl,
            'available_capital': self.available_capital
        }


@dataclass
class ObservationSpace:
    """
    Complete observation space combining all feature types.
    Simplified design with only essential features.
    """
    strategy_features: StrategyFeatures
    market_features: MarketFeatures
    portfolio_state: PortfolioState
    timestamp: datetime
    symbol: str
    
    def to_array(self) -> np.ndarray:
        """
        Convert observation to numpy array for RL agent.
        Maintains consistent order for stable learning.
        """
        return np.array([
            # Strategy Intelligence (5 features)
            float(self.strategy_features.pattern_detected),
            self.strategy_features.pattern_confidence,
            self._encode_signal_type(self.strategy_features.signal_type),
            self.strategy_features.signal_strength,
            self.strategy_features.adx_value / 100.0,  # Normalize ADX
            
            # Market Context (1 feature - reduced from 3)
            self.market_features.current_price / 1000.0,  # Normalize price
            
            # Portfolio State (3 features)
            self.portfolio_state.position_size / 100.0,  # Normalize position
            self.portfolio_state.unrealized_pnl / 10000.0,  # Normalize PnL
            self.portfolio_state.available_capital / 100000.0  # Normalize capital
        ], dtype=np.float32)
    
    def _encode_signal_type(self, signal_type: SignalType) -> float:
        """Encode signal type as float for neural network"""
        encoding_map = {
            SignalType.HOLD: 0.0,
            SignalType.BREAKOUT_LONG: 0.25,
            SignalType.BREAKOUT_SHORT: 0.5,
            SignalType.REVERSAL_LONG: 0.75,
            SignalType.REVERSAL_SHORT: 1.0
        }
        return encoding_map.get(signal_type, 0.0)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging and serialization"""
        return {
            'strategy_features': self.strategy_features.to_dict(),
            'market_features': self.market_features.to_dict(),
            'portfolio_state': self.portfolio_state.to_dict(),
            'timestamp': self.timestamp.isoformat(),
            'symbol': self.symbol
        }


@dataclass
class ActionResult:
    """Result of executing a trading action"""
    action: TradingAction
    executed: bool
    execution_price: Optional[float] = None
    quantity: Optional[float] = None
    trade_id: Optional[str] = None
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging"""
        return {
            'action': self.action.name,
            'executed': self.executed,
            'execution_price': self.execution_price,
            'quantity': self.quantity,
            'trade_id': self.trade_id,
            'error_message': self.error_message
        }


@dataclass
class RewardComponents:
    """Components of the reward signal for transparent reward calculation"""
    trade_pnl: float = 0.0  # Primary reward from trade profitability
    strategy_alignment: float = 0.0  # Bonus for aligning with high-confidence signals
    risk_adjusted_return: float = 0.0  # Sharpe ratio improvement
    transaction_efficiency: float = 0.0  # Reward for reducing unnecessary trades
    market_timing_bonus: float = 0.0  # Bonus for optimal entry timing
    
    @property
    def total_reward(self) -> float:
        """Calculate total reward from components"""
        return (
            self.trade_pnl + 
            self.strategy_alignment + 
            self.risk_adjusted_return + 
            self.transaction_efficiency + 
            self.market_timing_bonus
        )
    
    def to_dict(self) -> Dict[str, float]:
        """Convert to dictionary for logging"""
        return {
            'trade_pnl': self.trade_pnl,
            'strategy_alignment': self.strategy_alignment,
            'risk_adjusted_return': self.risk_adjusted_return,
            'transaction_efficiency': self.transaction_efficiency,
            'market_timing_bonus': self.market_timing_bonus,
            'total_reward': self.total_reward
        }


@dataclass
class EnvironmentConfig:
    """Configuration for the trading environment"""
    # Environment Settings
    max_steps_per_episode: int = 1000
    initial_balance: float = 100000.0
    max_position_size: float = 0.1  # 10% of portfolio
    transaction_cost: float = 0.001  # 0.1% transaction cost
    
    # Reward Configuration
    reward_scale: float = 1.0
    strategy_alignment_weight: float = 0.2
    risk_adjustment_weight: float = 0.1
    transaction_efficiency_weight: float = 0.1
    
    # Feature Configuration  
    rsi_period: int = 14
    volume_lookback_days: int = 20
    price_normalization_factor: float = 1000.0


@dataclass
class TrainingConfig:
    """Configuration for PPO training"""
    # PPO Hyperparameters
    learning_rate: float = 3e-4
    batch_size: int = 64
    n_steps: int = 2048
    gamma: float = 0.99
    gae_lambda: float = 0.95
    clip_range: float = 0.2
    vf_coef: float = 0.5
    ent_coef: float = 0.01
    
    # Training Settings
    total_timesteps: int = 100000
    eval_freq: int = 5000
    save_freq: int = 10000
    
    # Network Architecture
    net_arch: List[int] = field(default_factory=lambda: [256, 128, 64])
    
    # Training Mode
    training_mode: str = "historical"  # historical, paper, live


@dataclass
class ModelMetadata:
    """Metadata for trained RL models"""
    version: str
    model_type: str = "PPO"
    created_at: datetime = field(default_factory=datetime.now)
    training_config: TrainingConfig = field(default_factory=TrainingConfig)
    performance_metrics: Dict[str, float] = field(default_factory=dict)
    is_active: bool = False
    description: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database storage"""
        return {
            'version': self.version,
            'model_type': self.model_type,
            'created_at': self.created_at.isoformat(),
            'training_config': {
                'learning_rate': self.training_config.learning_rate,
                'batch_size': self.training_config.batch_size,
                'n_steps': self.training_config.n_steps,
                'gamma': self.training_config.gamma,
                'total_timesteps': self.training_config.total_timesteps
            },
            'performance_metrics': self.performance_metrics,
            'is_active': self.is_active,
            'description': self.description
        }
"""
RL Trading Environment

This module implements the gymnasium-compatible trading environment for the
NIFTY 50 algorithmic trading system. The environment receives strategy outputs
and makes trading decisions using PPO RL agent.
"""

import asyncio
import numpy as np
import gymnasium as gym
from gymnasium import spaces
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from app.core.logging import get_logger
from app.services.data_manager import data_manager
from app.services.trade_manager import trade_manager
from app.services.risk_manager import risk_manager
from app.models.schemas import CandleDataSchema

from .interfaces import ITradingEnvironment, IFeaturePipeline
from .base_types import (
    TradingAction, 
    ObservationSpace, 
    ActionResult, 
    RewardComponents,
    EnvironmentConfig,
    StrategyFeatures,
    MarketFeatures,
    PortfolioState
)
from .strategy_intelligence import strategy_intelligence
from .market_processors import rsi_processor, volume_processor

logger = get_logger(__name__)


@dataclass
class EnvironmentState:
    """Current state of the trading environment"""
    current_step: int
    episode_start_time: datetime
    current_time: datetime
    symbol: str
    portfolio_value: float
    position_size: float
    unrealized_pnl: float
    available_capital: float
    last_action: TradingAction
    total_trades: int
    winning_trades: int
    episode_reward: float


class TradingEnvironment(gym.Env, ITradingEnvironment):
    """
    Gymnasium-compatible trading environment for RL training.
    
    The environment uses existing strategy intelligence as features and learns
    optimal trading decisions through PPO reinforcement learning.
    """
    
    def __init__(self, 
                 symbol: str,
                 config: EnvironmentConfig = None,
                 training_mode: str = "historical"):
        """
        Initialize trading environment.
        
        Args:
            symbol: Stock symbol to trade
            config: Environment configuration
            training_mode: "historical", "paper", or "live"
        """
        super().__init__()
        
        self.symbol = symbol
        self.config = config or EnvironmentConfig()
        self.training_mode = training_mode
        
        # Define action space (0=HOLD, 1=BUY, 2=SELL)
        self.action_space = spaces.Discrete(3)
        
        # Define observation space (simplified feature set)
        # 9 features total: 5 strategy + 1 market + 3 portfolio (reduced from 11)
        self.observation_space = spaces.Box(
            low=np.array([0.0] * 9, dtype=np.float32),
            high=np.array([1.0] * 9, dtype=np.float32),
            dtype=np.float32
        )
        
        # Environment state
        self.state = EnvironmentState(
            current_step=0,
            episode_start_time=datetime.now(),
            current_time=datetime.now(),
            symbol=symbol,
            portfolio_value=self.config.initial_balance,
            position_size=0.0,
            unrealized_pnl=0.0,
            available_capital=self.config.initial_balance,
            last_action=TradingAction.HOLD,
            total_trades=0,
            winning_trades=0,
            episode_reward=0.0
        )
        
        # Historical data for backtesting
        self.historical_candles: List[CandleDataSchema] = []
        self.data_pointer = 0
        
        # Episode tracking
        self.episode_actions = []
        self.episode_rewards = []
        self.episode_observations = []
    
    async def initialize_environment(self):
        """Initialize environment with historical data if in training mode"""
        if self.training_mode == "historical":
            await self._load_historical_data()
    
    def reset(self, seed=None, options=None) -> Tuple[np.ndarray, Dict[str, Any]]:
        """
        Reset environment to initial state.
        
        Returns:
            Tuple of (initial_observation, info_dict)
        """
        try:
            # Reset environment state
            self.state = EnvironmentState(
                current_step=0,
                episode_start_time=datetime.now(),
                current_time=datetime.now(),
                symbol=self.symbol,
                portfolio_value=self.config.initial_balance,
                position_size=0.0,
                unrealized_pnl=0.0,
                available_capital=self.config.initial_balance,
                last_action=TradingAction.HOLD,
                total_trades=0,
                winning_trades=0,
                episode_reward=0.0
            )
            
            # Reset episode tracking
            self.episode_actions = []
            self.episode_rewards = []
            self.episode_observations = []
            
            # Reset data pointer for historical training
            if self.training_mode == "historical" and self.historical_candles:
                self.data_pointer = max(20, len(self.historical_candles) // 10)  # Start with some history
            
            # Get initial observation
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, we need to handle this differently
                    # For now, we'll return a default observation
                    observation_array = np.zeros(9, dtype=np.float32)  # Updated from 11 to 9
                else:
                    # If no running loop, we can use asyncio.run
                    observation_array = asyncio.run(self._get_observation_async())
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                observation_array = asyncio.run(self._get_observation_async())
            
            info = {
                'symbol': self.symbol,
                'training_mode': self.training_mode,
                'initial_balance': self.config.initial_balance,
                'episode_start_time': self.state.episode_start_time.isoformat()
            }
            
            return observation_array, info
        
        except Exception as e:
            logger.error(f"Environment reset failed for {self.symbol}", error=str(e))
            # Return default observation on error
            return np.zeros(9, dtype=np.float32), {'error': str(e)}  # Updated from 11 to 9
    
    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, Dict[str, Any]]:
        """
        Execute one environment step.
        
        Args:
            action: Action to execute (0=HOLD, 1=BUY, 2=SELL)
            
        Returns:
            Tuple of (observation, reward, terminated, truncated, info)
        """
        try:
            # Convert action to enum
            trading_action = TradingAction(action)
            
            # Execute action and get result
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, we need to handle this differently
                    # For now, we'll return a default action result
                    action_result = ActionResult(
                        action=trading_action,
                        executed=False,
                        error_message="Cannot execute async operation in running event loop"
                    )
                else:
                    # If no running loop, we can use asyncio.run
                    action_result = asyncio.run(self._execute_action_async(trading_action))
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                action_result = asyncio.run(self._execute_action_async(trading_action))
            
            # Calculate reward
            reward_components = self.calculate_reward(trading_action, action_result)
            reward = reward_components.total_reward
            
            # Update state
            self.state.current_step += 1
            self.state.last_action = trading_action
            self.state.episode_reward += reward
            
            # Track episode data
            self.episode_actions.append(trading_action)
            self.episode_rewards.append(reward)
            
            # Get new observation
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, we need to handle this differently
                    # For now, we'll return a default observation
                    observation_array = np.zeros(9, dtype=np.float32)  # Updated from 11 to 9
                else:
                    # If no running loop, we can use asyncio.run
                    observation_array = asyncio.run(self._get_observation_async())
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                observation_array = asyncio.run(self._get_observation_async())
                
            self.episode_observations.append(observation_array.copy())
            
            # Check termination conditions
            terminated = self._is_terminated()
            truncated = self._is_truncated()
            
            # Prepare info dictionary
            info = {
                'action': trading_action.name,
                'action_result': action_result.to_dict(),
                'reward_components': reward_components.to_dict(),
                'portfolio_value': self.state.portfolio_value,
                'position_size': self.state.position_size,
                'unrealized_pnl': self.state.unrealized_pnl,
                'total_trades': self.state.total_trades,
                'winning_trades': self.state.winning_trades,
                'win_rate': self.state.winning_trades / max(1, self.state.total_trades) if self.state.total_trades > 0 else 0,
                'episode_step': self.state.current_step,
                'terminated_reason': self._get_termination_reason() if terminated else None
            }
            
            return observation_array, reward, terminated, truncated, info
        
        except Exception as e:
            logger.error(f"Environment step failed for {self.symbol}", error=str(e))
            # Return safe default values on error
            return (
                np.zeros(9, dtype=np.float32),  # observation (updated from 11 to 9)
                -1.0,  # negative reward for error
                True,  # terminated
                False,  # truncated
                {'error': str(e)}  # info
            )
    
    def get_observation(self) -> ObservationSpace:
        """Get current environment observation as ObservationSpace object"""
        try:
            # Try to get the current event loop
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If we're in a running loop, we can't use asyncio.run
                # In this case, we need to handle this differently
                # For now, we'll return a default observation
                from .base_types import SignalType, StrategyFeatures, MarketFeatures, PortfolioState
                return ObservationSpace(
                    strategy_features=StrategyFeatures(
                        pattern_detected=False,
                        pattern_confidence=0.0,
                        signal_type=SignalType.HOLD,
                        signal_strength=0.0,
                        adx_value=0.0
                    ),
                    market_features=MarketFeatures(
                        rsi_value=50.0,
                        volume_ratio=1.0,
                        current_price=100.0
                    ),
                    portfolio_state=PortfolioState(
                        position_size=self.state.position_size,
                        unrealized_pnl=self.state.unrealized_pnl,
                        available_capital=self.state.available_capital
                    ),
                    timestamp=datetime.now(),
                    symbol=self.symbol
                )
            else:
                # If no running loop, we can use asyncio.run
                return asyncio.run(self._get_observation_space_async())
        except RuntimeError:
            # If no event loop is set, we can use asyncio.run
            return asyncio.run(self._get_observation_space_async())
    
    def calculate_reward(self, action: TradingAction, result: ActionResult) -> RewardComponents:
        """
        Calculate reward components for the given action and result.
        
        Reward structure focuses on profitable decision-making using strategy intelligence:
        - Trade PnL: Primary reward from actual trade profitability
        - Strategy Alignment: Bonus for aligning with high-confidence strategy signals
        - Risk-Adjusted Returns: Sharpe ratio improvements and drawdown minimization
        - Transaction Efficiency: Rewards for reducing unnecessary trades
        - Market Timing: Bonus for entering trades during optimal conditions
        """
        try:
            components = RewardComponents()
            
            # 1. Trade PnL Reward (Primary component)
            if result.executed and result.execution_price:
                # Calculate immediate PnL impact
                if action == TradingAction.BUY and self.state.position_size <= 0:
                    # Opening long position - reward based on immediate price movement
                    components.trade_pnl = 0.0  # Will be calculated on exit
                elif action == TradingAction.SELL and self.state.position_size >= 0:
                    # Closing position or going short - calculate realized PnL
                    components.trade_pnl = self.state.unrealized_pnl * 0.1  # Scale down for per-step reward
            
            # 2. Strategy Alignment Reward
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, we'll use a default value
                    strategy_alignment = 0.0
                else:
                    # If no running loop, we can use asyncio.run
                    strategy_alignment = asyncio.run(self._calculate_strategy_alignment_reward(action))
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                strategy_alignment = asyncio.run(self._calculate_strategy_alignment_reward(action))
            
            components.strategy_alignment = strategy_alignment
            
            # 3. Risk-Adjusted Return (based on position management)
            components.risk_adjusted_return = self._calculate_risk_adjusted_reward(action)
            
            # 4. Transaction Efficiency (penalize overtrading)
            components.transaction_efficiency = self._calculate_transaction_efficiency_reward(action)
            
            # 5. Market Timing Bonus
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, we'll use a default value
                    market_timing_bonus = 0.0
                else:
                    # If no running loop, we can use asyncio.run
                    market_timing_bonus = asyncio.run(self._calculate_market_timing_reward(action))
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                market_timing_bonus = asyncio.run(self._calculate_market_timing_reward(action))
            
            components.market_timing_bonus = market_timing_bonus
            
            # Apply scaling factors from config
            components.strategy_alignment *= self.config.strategy_alignment_weight
            components.risk_adjusted_return *= self.config.risk_adjustment_weight
            components.transaction_efficiency *= self.config.transaction_efficiency_weight
            
            return components
        
        except Exception as e:
            logger.error(f"Reward calculation failed for {self.symbol}", error=str(e))
            # Return zero reward on error
            return RewardComponents()
    
    async def _get_observation_async(self) -> np.ndarray:
        """Get observation as numpy array for RL agent"""
        observation_space = await self._get_observation_space_async()
        return observation_space.to_array()
    
    async def _get_observation_space_async(self) -> ObservationSpace:
        """Get complete observation space with all features"""
        try:
            # Get current time for historical mode
            if self.training_mode == "historical" and self.historical_candles:
                current_time = self.historical_candles[min(self.data_pointer, len(self.historical_candles) - 1)].timestamp
            else:
                current_time = datetime.now()
            
            # Extract strategy intelligence features
            strategy_features = await strategy_intelligence.extract_core_strategy_features(self.symbol)
            
            # Extract market context features (without RSI and volume)
            # Get current price
            current_price = await self._get_current_price()
            
            market_features = MarketFeatures(
                current_price=current_price
            )
            
            # Create portfolio state
            portfolio_state = PortfolioState(
                position_size=self.state.position_size,
                unrealized_pnl=self.state.unrealized_pnl,
                available_capital=self.state.available_capital
            )
            
            return ObservationSpace(
                strategy_features=strategy_features,
                market_features=market_features,
                portfolio_state=portfolio_state,
                timestamp=current_time,
                symbol=self.symbol
            )
        
        except Exception as e:
            logger.error(f"Failed to get observation for {self.symbol}", error=str(e))
            # Return default observation on error
            from .base_types import SignalType
            return ObservationSpace(
                strategy_features=StrategyFeatures(
                    pattern_detected=False,
                    pattern_confidence=0.0,
                    signal_type=SignalType.HOLD,
                    signal_strength=0.0,
                    adx_value=0.0
                ),
                market_features=MarketFeatures(
                    current_price=100.0
                ),
                portfolio_state=PortfolioState(
                    position_size=self.state.position_size,
                    unrealized_pnl=self.state.unrealized_pnl,
                    available_capital=self.state.available_capital
                ),
                timestamp=datetime.now(),
                symbol=self.symbol
            )
    
    async def _execute_action_async(self, action: TradingAction) -> ActionResult:
        """Execute trading action and return result"""
        try:
            if action == TradingAction.HOLD:
                return ActionResult(
                    action=action,
                    executed=True  # HOLD is always "executed"
                )
            
            # Get current price for execution
            current_price = await self._get_current_price()
            
            if self.training_mode == "historical":
                # Simulate trade execution for backtesting
                return await self._simulate_trade_execution(action, current_price)
            else:
                # Execute real trade through trade manager
                return await self._execute_real_trade(action, current_price)
        
        except Exception as e:
            logger.error(f"Action execution failed for {self.symbol}", error=str(e))
            return ActionResult(
                action=action,
                executed=False,
                error_message=str(e)
            )
    
    async def _simulate_trade_execution(self, action: TradingAction, current_price: float) -> ActionResult:
        """Simulate trade execution for historical backtesting"""
        try:
            position_size = self.config.max_position_size * self.state.available_capital
            
            if action == TradingAction.BUY:
                if self.state.position_size <= 0:  # Can open long position
                    quantity = position_size / current_price
                    
                    # Update state
                    self.state.position_size = quantity
                    self.state.available_capital -= position_size
                    self.state.total_trades += 1
                    
                    return ActionResult(
                        action=action,
                        executed=True,
                        execution_price=current_price,
                        quantity=quantity,
                        trade_id=f"sim_{self.state.total_trades}"
                    )
            
            elif action == TradingAction.SELL:
                if self.state.position_size > 0:  # Can close long position
                    quantity = self.state.position_size
                    trade_value = quantity * current_price
                    
                    # Calculate PnL
                    # Note: This is simplified - in real implementation would track entry prices
                    pnl = self.state.unrealized_pnl
                    
                    # Update state
                    self.state.position_size = 0.0
                    self.state.available_capital += trade_value
                    self.state.portfolio_value += pnl
                    self.state.unrealized_pnl = 0.0
                    
                    if pnl > 0:
                        self.state.winning_trades += 1
                    
                    return ActionResult(
                        action=action,
                        executed=True,
                        execution_price=current_price,
                        quantity=quantity,
                        trade_id=f"sim_close_{self.state.total_trades}"
                    )
            
            # Action not applicable in current state
            return ActionResult(
                action=action,
                executed=False,
                error_message=f"Action {action.name} not applicable with position {self.state.position_size}"
            )
        
        except Exception as e:
            logger.error(f"Trade simulation failed for {self.symbol}", error=str(e))
            return ActionResult(
                action=action,
                executed=False,
                error_message=str(e)
            )
    
    async def _execute_real_trade(self, action: TradingAction, current_price: float) -> ActionResult:
        """Execute real trade through existing trade manager"""
        try:
            # This would integrate with the existing trade_manager
            # For now, return a placeholder
            logger.info(f"Real trade execution not implemented yet: {action.name} at {current_price}")
            
            return ActionResult(
                action=action,
                executed=False,
                error_message="Real trade execution not implemented in this version"
            )
        
        except Exception as e:
            logger.error(f"Real trade execution failed for {self.symbol}", error=str(e))
            return ActionResult(
                action=action,
                executed=False,
                error_message=str(e)
            )
    
    async def _get_current_price(self) -> float:
        """Get current market price"""
        try:
            if self.training_mode == "historical" and self.historical_candles:
                if self.data_pointer < len(self.historical_candles):
                    return self.historical_candles[self.data_pointer].close
                else:
                    return self.historical_candles[-1].close
            else:
                # Get live price from data manager
                recent_candles = await data_manager.get_recent_candles(self.symbol, 1)
                if recent_candles:
                    return recent_candles[0].close
                return 100.0  # Default price
        
        except Exception as e:
            logger.error(f"Failed to get current price for {self.symbol}", error=str(e))
            return 100.0
    
    async def _load_historical_data(self):
        """Load historical data for backtesting"""
        try:
            # Get historical candles for training
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)  # 30 days of data
            
            # Use Zerodha market data service to fetch historical data
            from app.services.zerodha_market_data import zerodha_market_data_service
            
            # Fetch historical data using Zerodha (30 days * 24 hours * 60 minutes)
            historical_data = await zerodha_market_data_service.fetch_historical_data(
                self.symbol, 30 * 24 * 60
            )
            
            # Convert to CandleDataSchema objects
            from app.models.schemas import CandleDataSchema
            self.historical_candles = []
            
            for candle_data in historical_data:
                try:
                    candle = CandleDataSchema(
                        symbol=candle_data.get("symbol", self.symbol),
                        timestamp=candle_data.get("timestamp"),
                        open=candle_data.get("open", 0.0),
                        high=candle_data.get("high", 0.0),
                        low=candle_data.get("low", 0.0),
                        close=candle_data.get("close", 0.0),
                        volume=candle_data.get("volume", 0),
                        body_size_percent=candle_data.get("body_size_percent", 0.0)
                    )
                    self.historical_candles.append(candle)
                except Exception as e:
                    logger.warning(f"Failed to convert candle data for {self.symbol}", error=str(e))
                    continue
            
            logger.info(f"Loaded {len(self.historical_candles)} historical candles for {self.symbol}")
        
        except Exception as e:
            logger.error(f"Failed to load historical data for {self.symbol}", error=str(e))
            self.historical_candles = []
    
    def _is_terminated(self) -> bool:
        """Check if episode should be terminated"""
        # Terminate on significant losses
        if self.state.portfolio_value < self.config.initial_balance * 0.5:
            return True
        
        # Terminate on maximum steps
        if self.state.current_step >= self.config.max_steps_per_episode:
            return True
        
        # Terminate if out of historical data
        if self.training_mode == "historical" and self.data_pointer >= len(self.historical_candles):
            return True
        
        return False
    
    def _is_truncated(self) -> bool:
        """Check if episode should be truncated"""
        # Truncate on market close for live trading
        if self.training_mode == "live":
            current_time = datetime.now().time()
            market_close = datetime.strptime("15:30", "%H:%M").time()
            if current_time > market_close:
                return True
        
        return False
    
    def _get_termination_reason(self) -> Optional[str]:
        """Get reason for episode termination"""
        if self.state.portfolio_value < self.config.initial_balance * 0.5:
            return "significant_loss"
        elif self.state.current_step >= self.config.max_steps_per_episode:
            return "max_steps"
        elif self.training_mode == "historical" and self.data_pointer >= len(self.historical_candles):
            return "end_of_data"
        return None
    
    async def _calculate_strategy_alignment_reward(self, action: TradingAction) -> float:
        """Calculate reward for aligning with strategy signals"""
        try:
            strategy_features = await strategy_intelligence.extract_core_strategy_features(self.symbol)
            
            # High confidence strategy signals should influence reward
            if strategy_features.pattern_confidence > 0.7:
                # Reward alignment with high-confidence signals
                if (strategy_features.signal_type.value.endswith('LONG') and action == TradingAction.BUY) or \
                   (strategy_features.signal_type.value.endswith('SHORT') and action == TradingAction.SELL):
                    return strategy_features.pattern_confidence * strategy_features.signal_strength
                elif action == TradingAction.HOLD and strategy_features.signal_strength < 0.5:
                    # Reward for holding when signals are weak
                    return 0.1
            
            return 0.0
        
        except Exception as e:
            logger.error(f"Strategy alignment reward calculation failed", error=str(e))
            return 0.0
    
    def _calculate_risk_adjusted_reward(self, action: TradingAction) -> float:
        """Calculate risk-adjusted return reward"""
        # Reward appropriate position sizing
        if abs(self.state.position_size) <= self.config.max_position_size:
            return 0.05  # Small reward for staying within risk limits
        else:
            return -0.1  # Penalty for excessive risk
    
    def _calculate_transaction_efficiency_reward(self, action: TradingAction) -> float:
        """Calculate reward for transaction efficiency"""
        # Penalize excessive trading
        if action != TradingAction.HOLD:
            if self.state.current_step > 0:
                trade_frequency = self.state.total_trades / max(1, self.state.current_step)
                if trade_frequency > 0.1:  # More than 10% of steps are trades
                    return -0.05  # Small penalty for overtrading
        
        return 0.0
    
    async def _calculate_market_timing_reward(self, action: TradingAction) -> float:
        """Calculate reward for optimal market timing"""
        try:
            if action == TradingAction.HOLD:
                return 0.0
            
            # Get market context (without RSI and volume)
            # For now, we'll use price action and ADX for timing
            strategy_features = await strategy_intelligence.extract_core_strategy_features(self.symbol)
            
            # Reward good timing based on strategy features
            if action == TradingAction.BUY and strategy_features.adx_value > 25:
                return 0.1  # Good buy timing with trend confirmation
            elif action == TradingAction.SELL and strategy_features.adx_value > 25:
                return 0.1  # Good sell timing with trend confirmation
            
            return 0.0
        
        except Exception as e:
            logger.error(f"Market timing reward calculation failed", error=str(e))
            return 0.0
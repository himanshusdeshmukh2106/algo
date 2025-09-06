#!/usr/bin/env python3
"""
RL Training with Mock Data and Decision Tracking

This script runs RL training using mock data to demonstrate how the agent makes
trading decisions and tracks the reasoning behind each decision.

Usage:
    python scripts/run_rl_training_mock.py --symbol MOCK --episodes 3
"""

import asyncio
import argparse
import json
import numpy as np
from datetime import datetime
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger
from app.rl_core.ppo_agent import PPOTradingAgent
from app.rl_core.trading_environment import TradingEnvironment
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig, ObservationSpace, StrategyFeatures, MarketFeatures, PortfolioState, SignalType, TradingAction

logger = get_logger(__name__)


class MockTradingEnvironment(TradingEnvironment):
    """Mock trading environment for demonstration purposes"""
    
    def __init__(self, symbol: str, config: EnvironmentConfig = None):
        # Call parent constructor
        super().__init__(symbol, config, training_mode="historical")
        
        # Mock data
        self.mock_step = 0
        self.mock_prices = [100 + i * 0.5 + np.random.normal(0, 2) for i in range(1000)]
        
    async def initialize_environment(self):
        """Initialize with mock data"""
        logger.info("Initializing mock environment")
        self.historical_candles = [{"close": price} for price in self.mock_prices[:100]]
        logger.info(f"Loaded {len(self.historical_candles)} mock candles")
    
    def reset(self, seed=None, options=None):
        """Reset environment with mock observation"""
        # Reset parent state
        super().reset(seed, options)
        
        # Create mock observation
        observation = np.array([
            0.7,  # pattern_confidence
            0.8,  # signal_strength
            0.6,  # adx_value (normalized)
            0.4,  # rsi_value (normalized)
            0.9,  # volume_ratio
            0.0,  # position_size (normalized)
            0.0,  # unrealized_pnl (normalized)
            1.0,  # available_capital (normalized)
            0.5,  # current_price (normalized)
            0.3,  # market_sentiment
            0.7   # volatility
        ], dtype=np.float32)
        
        info = {
            'symbol': self.symbol,
            'training_mode': self.training_mode,
            'initial_balance': self.config.initial_balance,
            'episode_start_time': datetime.now().isoformat()
        }
        
        return observation, info
    
    def step(self, action: int):
        """Execute step with mock results"""
        # Convert action
        trading_action = TradingAction(action)
        
        # Mock reward calculation
        reward = self._calculate_mock_reward(trading_action)
        
        # Update state
        self.state.current_step += 1
        self.state.last_action = trading_action
        self.state.episode_reward += reward
        
        # Mock observation for next step
        observation = np.array([
            np.random.uniform(0.0, 1.0),  # pattern_confidence
            np.random.uniform(0.0, 1.0),  # signal_strength
            np.random.uniform(0.0, 1.0),  # adx_value (normalized)
            np.random.uniform(0.0, 1.0),  # rsi_value (normalized)
            np.random.uniform(0.5, 2.0),  # volume_ratio
            np.random.uniform(-1.0, 1.0), # position_size (normalized)
            np.random.uniform(-0.1, 0.1), # unrealized_pnl (normalized)
            np.random.uniform(0.5, 1.0),  # available_capital (normalized)
            np.random.uniform(0.8, 1.2),  # current_price (normalized)
            np.random.uniform(0.0, 1.0),  # market_sentiment
            np.random.uniform(0.0, 1.0)   # volatility
        ], dtype=np.float32)
        
        # Check termination
        terminated = self.state.current_step >= self.config.max_steps_per_episode
        truncated = False
        
        # Mock info
        info = {
            'action': trading_action.name,
            'reward_components': {
                'trade_pnl': reward * 0.7,
                'strategy_alignment': reward * 0.2,
                'risk_adjusted_return': reward * 0.1
            },
            'portfolio_value': self.config.initial_balance + self.state.episode_reward * 1000,
            'position_size': np.random.uniform(-100, 100),
            'unrealized_pnl': np.random.uniform(-500, 500),
            'total_trades': self.state.total_trades + (1 if trading_action != TradingAction.HOLD else 0),
            'win_rate': np.random.uniform(0.4, 0.8),
            'episode_step': self.state.current_step,
            'terminated_reason': 'max_steps_reached' if terminated else None
        }
        
        return observation, reward, terminated, truncated, info
    
    def get_observation(self):
        """Get mock observation space"""
        return ObservationSpace(
            strategy_features=StrategyFeatures(
                pattern_detected=True,
                pattern_confidence=np.random.uniform(0.0, 1.0),
                signal_type=SignalType.BREAKOUT_LONG if np.random.random() > 0.5 else SignalType.REVERSAL_SHORT,
                signal_strength=np.random.uniform(0.0, 1.0),
                adx_value=np.random.uniform(0.0, 100.0)
            ),
            market_features=MarketFeatures(
                rsi_value=np.random.uniform(30.0, 70.0),
                volume_ratio=np.random.uniform(0.5, 2.0),
                current_price=np.random.uniform(90.0, 110.0)
            ),
            portfolio_state=PortfolioState(
                position_size=np.random.uniform(-100.0, 100.0),
                unrealized_pnl=np.random.uniform(-500.0, 500.0),
                available_capital=np.random.uniform(50000.0, 150000.0)
            ),
            timestamp=datetime.now(),
            symbol=self.symbol
        )
    
    def _calculate_mock_reward(self, action: TradingAction) -> float:
        """Calculate mock reward based on action and market conditions"""
        # Simple reward logic for demonstration
        base_reward = np.random.normal(0, 0.1)  # Random noise
        
        # Bonus for strategy alignment (simplified)
        if action == TradingAction.BUY and np.random.random() > 0.6:
            base_reward += 0.2
        elif action == TradingAction.SELL and np.random.random() > 0.6:
            base_reward += 0.2
        elif action == TradingAction.HOLD and np.random.random() > 0.7:
            base_reward += 0.1
            
        return base_reward


async def run_mock_rl_training(symbol: str, episodes: int = 3):
    """Run RL training with mock data and decision tracking"""
    
    logger.info(f"Starting mock RL training with decision tracking for {symbol}")
    logger.info(f"Episodes to run: {episodes}")
    
    try:
        # Create training configuration
        training_config = TrainingConfig(
            total_timesteps=episodes * 30,  # Adjust based on episode length
            learning_rate=settings.rl.PPO_LEARNING_RATE,
            batch_size=settings.rl.PPO_BATCH_SIZE,
            n_steps=32
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig(
            initial_balance=settings.rl.ENV_INITIAL_BALANCE,
            max_steps_per_episode=30  # Short episodes for demonstration
        )
        
        # Create mock trading environment
        environment = MockTradingEnvironment(
            symbol=symbol,
            config=env_config
        )
        
        # Initialize environment
        logger.info("Initializing mock environment...")
        await environment.initialize_environment()
        
        # Create PPO agent
        agent = PPOTradingAgent(
            symbol=symbol,
            training_config=training_config,
            environment_config=env_config
        )
        
        # Create model
        logger.info("Creating PPO model...")
        model = agent.create_model(environment=environment)
        logger.info("Model created successfully")
        
        # Demonstrate decision making process
        print(f"\n{'='*80}")
        print(f"MOCK RL TRAINING WITH DECISION TRACKING FOR {symbol}")
        print(f"{'='*80}")
        
        total_decisions = 0
        action_counts = {'HOLD': 0, 'BUY': 0, 'SELL': 0}
        
        for episode in range(episodes):
            print(f"\n--- EPISODE {episode + 1}/{episodes} ---")
            
            # Reset environment
            observation, info = environment.reset()
            print(f"Environment reset. Initial portfolio value: {info.get('initial_balance', 100000.0):.2f}")
            
            episode_reward = 0
            step = 0
            
            # Run episode
            while step < env_config.max_steps_per_episode:
                try:
                    # Get detailed observation for logging
                    obs_space = environment.get_observation()
                    
                    # Make prediction with confidence
                    action, confidence = agent.predict(observation)
                    action_name = ['HOLD', 'BUY', 'SELL'][action]
                    
                    # Track actions
                    action_counts[action_name] += 1
                    total_decisions += 1
                    
                    # Execute action
                    next_observation, reward, terminated, truncated, step_info = environment.step(action)
                    
                    # Display decision details
                    print(f"\nStep {step + 1}:")
                    print(f"  Action: {action_name}" + (f" (Confidence: {confidence:.3f})" if confidence else ""))
                    print(f"  Reward: {reward:.4f}")
                    print(f"  Portfolio Value: {step_info.get('portfolio_value', 0):.2f}")
                    print(f"  Position Size: {step_info.get('position_size', 0):.2f}")
                    
                    # Strategy Intelligence Features
                    strategy_features = obs_space.strategy_features
                    print(f"  Strategy Signal: {strategy_features.signal_type.value}")
                    print(f"  Signal Strength: {strategy_features.signal_strength:.3f}")
                    print(f"  Pattern Confidence: {strategy_features.pattern_confidence:.3f}")
                    print(f"  ADX Value: {strategy_features.adx_value:.1f}")
                    
                    # Market Features
                    market_features = obs_space.market_features
                    print(f"  RSI: {market_features.rsi_value:.1f}")
                    print(f"  Volume Ratio: {market_features.volume_ratio:.2f}")
                    
                    # Reward components if available
                    if 'reward_components' in step_info:
                        reward_comp = step_info['reward_components']
                        print(f"  Reward Breakdown:")
                        print(f"    Trade PnL: {reward_comp.get('trade_pnl', 0):.4f}")
                        print(f"    Strategy Alignment: {reward_comp.get('strategy_alignment', 0):.4f}")
                        print(f"    Risk Adjustment: {reward_comp.get('risk_adjusted_return', 0):.4f}")
                    
                    # Update tracking
                    episode_reward += reward
                    step += 1
                    
                    # Check termination
                    if terminated or truncated:
                        print(f"  Episode terminated: {step_info.get('terminated_reason', 'Unknown')}")
                        break
                    
                    observation = next_observation
                    
                except Exception as e:
                    logger.error(f"Error in step {step}: {e}")
                    break
            
            print(f"\nEpisode {episode + 1} Summary:")
            print(f"  Total Reward: {episode_reward:.4f}")
            print(f"  Steps Completed: {step}")
            print(f"  Final Portfolio Value: {step_info.get('portfolio_value', 0):.2f}")
            print(f"  Total Trades: {step_info.get('total_trades', 0)}")
            if step_info.get('total_trades', 0) > 0:
                print(f"  Win Rate: {step_info.get('win_rate', 0)*100:.1f}%")
        
        print(f"\n{'='*80}")
        print("MOCK TRAINING COMPLETED - DECISION ANALYSIS")
        print(f"{'='*80}")
        
        # Show decision statistics
        print(f"\nDECISION STATISTICS:")
        print(f"  Total Decisions: {total_decisions}")
        for action, count in action_counts.items():
            percentage = (count / total_decisions) * 100 if total_decisions > 0 else 0
            print(f"  {action} Decisions: {count} ({percentage:.1f}%)")
        
        print(f"\nTraining with mock data completed successfully!")
        
    except Exception as e:
        logger.error(f"Mock training failed for {symbol}: {e}")
        raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run RL training with mock data and decision tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='MOCK',
        help='Symbol for mock training (default: MOCK)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=3,
        help='Number of episodes to run (default: 3)'
    )
    
    args = parser.parse_args()
    
    try:
        await run_mock_rl_training(
            symbol=args.symbol,
            episodes=args.episodes
        )
        
        return 0
        
    except KeyboardInterrupt:
        print("\nTraining cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
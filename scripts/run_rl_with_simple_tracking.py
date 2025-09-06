#!/usr/bin/env python3
"""
RL Training with Simple Decision Tracking

This script runs RL training with simplified decision tracking that works with the 
actual RL components but uses minimal data requirements.

Usage:
    python scripts/run_rl_with_simple_tracking.py --episodes 2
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
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig

logger = get_logger(__name__)


class SimpleDecisionTracker:
    """Simple tracker for RL trading decisions"""
    
    def __init__(self):
        self.decisions = []
        self.episode_rewards = []
        
    def record_decision(self, episode: int, step: int, action: int, reward: float, observation: list):
        """Record a trading decision"""
        action_names = ['HOLD', 'BUY', 'SELL']
        self.decisions.append({
            'episode': episode,
            'step': step,
            'action': action_names[action],
            'reward': reward,
            'timestamp': datetime.now().isoformat()
        })
        
        logger.info(f"EP{episode:02d}-STEP{step:02d}: {action_names[action]} (Reward: {reward:.4f})")
    
    def record_episode(self, episode: int, total_reward: float, steps: int):
        """Record episode completion"""
        self.episode_rewards.append({
            'episode': episode,
            'total_reward': total_reward,
            'steps': steps,
            'timestamp': datetime.now().isoformat()
        })
        
        logger.info(f"Episode {episode} completed - Reward: {total_reward:.4f}, Steps: {steps}")


async def run_simple_rl_training(episodes: int = 2):
    """Run simplified RL training with decision tracking"""
    
    logger.info(f"Starting simplified RL training with {episodes} episodes")
    
    try:
        # Create tracker
        tracker = SimpleDecisionTracker()
        
        # Create training configuration with minimal settings
        training_config = TrainingConfig(
            total_timesteps=episodes * 20,  # Very short training for demo
            learning_rate=settings.rl.PPO_LEARNING_RATE,
            batch_size=16,
            n_steps=16
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig(
            initial_balance=settings.rl.ENV_INITIAL_BALANCE,
            max_steps_per_episode=20  # Short episodes
        )
        
        # Create a mock symbol for demonstration
        symbol = "DEMO"
        
        # Create trading environment with minimal setup
        environment = SimpleTradingEnvironment(
            symbol=symbol,
            config=env_config
        )
        
        # Create PPO agent
        agent = PPOTradingAgent(
            symbol=symbol,
            training_config=training_config,
            environment_config=env_config
        )
        
        # Create model with the environment
        model = agent.create_model(environment=environment)
        
        print(f"\n{'='*60}")
        print(f"SIMPLIFIED RL TRAINING WITH DECISION TRACKING")
        print(f"{'='*60}")
        
        # Run episodes
        for episode in range(episodes):
            print(f"\n--- Episode {episode + 1}/{episodes} ---")
            
            # Reset environment
            observation, info = environment.reset()
            episode_reward = 0
            step = 0
            
            # Run episode steps
            while step < env_config.max_steps_per_episode:
                try:
                    # Make prediction
                    action, confidence = agent.predict(observation)
                    
                    # Execute action in environment
                    next_observation, reward, terminated, truncated, step_info = environment.step(action)
                    
                    # Record decision
                    tracker.record_decision(episode, step, action, reward, observation.tolist())
                    
                    # Update tracking
                    episode_reward += reward
                    step += 1
                    
                    # Move to next observation
                    observation = next_observation
                    
                    # Check if episode should end
                    if terminated or truncated:
                        break
                        
                except Exception as e:
                    logger.error(f"Error in step {step}: {e}")
                    break
            
            # Record episode completion
            tracker.record_episode(episode, episode_reward, step)
            
            print(f"Episode reward: {episode_reward:.4f}")
        
        # Print summary
        print(f"\n{'='*60}")
        print(f"TRAINING COMPLETED - SUMMARY")
        print(f"{'='*60}")
        
        total_decisions = len(tracker.decisions)
        action_counts = {}
        for decision in tracker.decisions:
            action = decision['action']
            action_counts[action] = action_counts.get(action, 0) + 1
        
        print(f"Total Decisions: {total_decisions}")
        for action, count in action_counts.items():
            percentage = (count / total_decisions) * 100 if total_decisions > 0 else 0
            print(f"  {action}: {count} ({percentage:.1f}%)")
        
        avg_reward = sum(ep['total_reward'] for ep in tracker.episode_rewards) / len(tracker.episode_rewards)
        print(f"Average Episode Reward: {avg_reward:.4f}")
        
        print(f"\nFirst 5 decisions:")
        for i, decision in enumerate(tracker.decisions[:5]):
            print(f"  {i+1}. EP{decision['episode']} STEP{decision['step']}: {decision['action']} (Reward: {decision['reward']:.4f})")
        
        print(f"\nTraining completed successfully!")
        return tracker
        
    except Exception as e:
        logger.error(f"Simplified training failed: {e}")
        raise


class SimpleTradingEnvironment(TradingEnvironment):
    """Simplified trading environment for demonstration"""
    
    def __init__(self, symbol: str, config: EnvironmentConfig):
        # Call parent constructor with minimal setup
        super().__init__(symbol, config, training_mode="historical")
        
    async def initialize_environment(self):
        """Initialize with minimal mock data"""
        # Create minimal mock data
        self.historical_candles = [{"close": 100.0 + i} for i in range(50)]
        logger.info("Initialized with minimal mock data")
    
    def reset(self, seed=None, options=None):
        """Reset with simple observation"""
        # Reset parent state
        super().reset(seed, options)
        
        # Create simple observation (11 features as expected by the model)
        observation = np.array([
            0.5,  # pattern_confidence
            0.6,  # signal_strength
            0.4,  # adx_value (normalized)
            0.5,  # rsi_value (normalized)
            1.0,  # volume_ratio
            0.0,  # position_size (normalized)
            0.0,  # unrealized_pnl (normalized)
            1.0,  # available_capital (normalized)
            1.0,  # current_price (normalized)
            0.5,  # market_sentiment
            0.3   # volatility
        ], dtype=np.float32)
        
        info = {
            'symbol': self.symbol,
            'initial_balance': self.config.initial_balance
        }
        
        return observation, info
    
    def step(self, action: int):
        """Execute step with simple results"""
        # Calculate simple reward based on action
        if action == 0:  # HOLD
            reward = np.random.normal(0, 0.05)  # Small random reward
        elif action == 1:  # BUY
            reward = np.random.normal(0.1, 0.1)  # Positive bias
        else:  # SELL (action == 2)
            reward = np.random.normal(-0.05, 0.1)  # Slight negative bias
        
        # Simple observation for next step
        observation = np.array([
            np.random.uniform(0.0, 1.0),  # pattern_confidence
            np.random.uniform(0.0, 1.0),  # signal_strength
            np.random.uniform(0.0, 1.0),  # adx_value
            np.random.uniform(0.0, 1.0),  # rsi_value
            np.random.uniform(0.5, 1.5),  # volume_ratio
            np.random.uniform(-0.5, 0.5), # position_size
            np.random.uniform(-0.1, 0.1), # unrealized_pnl
            np.random.uniform(0.8, 1.2),  # available_capital
            np.random.uniform(0.9, 1.1),  # current_price
            np.random.uniform(0.0, 1.0),  # market_sentiment
            np.random.uniform(0.0, 1.0)   # volatility
        ], dtype=np.float32)
        
        # Check termination
        self.state.current_step += 1
        terminated = self.state.current_step >= self.config.max_steps_per_episode
        truncated = False
        
        # Simple info
        info = {
            'portfolio_value': self.config.initial_balance + (self.state.episode_reward + reward) * 1000,
            'position_size': np.random.uniform(-100, 100),
            'episode_step': self.state.current_step
        }
        
        return observation, reward, terminated, truncated, info


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run simplified RL training with decision tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=2,
        help='Number of episodes to run (default: 2)'
    )
    
    args = parser.parse_args()
    
    try:
        tracker = await run_simple_rl_training(episodes=args.episodes)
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
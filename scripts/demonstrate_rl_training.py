#!/usr/bin/env python3
"""
RL Training Demonstration with Decision Tracking

This script demonstrates how the RL agent makes trading decisions and tracks the reasoning
behind each decision during training.

Usage:
    python scripts/demonstrate_rl_training.py --symbol RELIANCE --episodes 3
"""

import asyncio
import argparse
import json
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


async def demonstrate_training_decisions(symbol: str, episodes: int = 3):
    """Demonstrate RL training with detailed decision tracking"""
    
    logger.info(f"Demonstrating RL training decisions for {symbol}")
    logger.info(f"Episodes to run: {episodes}")
    
    try:
        # Create training configuration with small timesteps for demonstration
        training_config = TrainingConfig(
            total_timesteps=1000,  # Small for demonstration
            learning_rate=settings.rl.PPO_LEARNING_RATE,
            batch_size=settings.rl.PPO_BATCH_SIZE,
            n_steps=128
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig(
            initial_balance=settings.rl.ENV_INITIAL_BALANCE,
            max_steps_per_episode=50  # Short episodes for demonstration
        )
        
        # Create trading environment
        environment = TradingEnvironment(
            symbol=symbol,
            config=env_config,
            training_mode="historical"
        )
        
        # Initialize environment with historical data
        logger.info("Initializing environment with historical data...")
        await environment.initialize_environment()
        
        if not environment.historical_candles:
            logger.warning(f"No historical data available for {symbol}")
            return
        
        logger.info(f"Loaded {len(environment.historical_candles)} historical candles")
        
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
        print("\n" + "="*80)
        print(f"RL TRAINING DECISION DEMONSTRATION FOR {symbol}")
        print("="*80)
        
        for episode in range(episodes):
            print(f"\n--- EPISODE {episode + 1} ---")
            
            # Reset environment
            observation, info = environment.reset()
            print(f"Environment reset. Initial portfolio value: {info.get('initial_balance', 100000.0):.2f}")
            
            episode_reward = 0
            step = 0
            
            # Run episode
            while step < env_config.max_steps_per_episode:
                try:
                    # Get current observation details
                    obs_space = environment.get_observation()
                    
                    # Make prediction with confidence
                    action, confidence = agent.predict(observation)
                    action_names = ['HOLD', 'BUY', 'SELL']
                    action_name = action_names[action]
                    
                    # Execute action
                    next_observation, reward, terminated, truncated, step_info = environment.step(action)
                    
                    # Extract decision details
                    strategy_features = obs_space.strategy_features
                    market_features = obs_space.market_features
                    portfolio_state = obs_space.portfolio_state
                    
                    # Display decision details
                    print(f"\nStep {step + 1}:")
                    print(f"  Action: {action_name}" + (f" (Confidence: {confidence:.3f})" if confidence else ""))
                    print(f"  Reward: {reward:.4f}")
                    print(f"  Portfolio Value: {step_info.get('portfolio_value', 0):.2f}")
                    print(f"  Position Size: {step_info.get('position_size', 0):.2f}")
                    
                    # Strategy Intelligence Features
                    print(f"  Strategy Signal: {strategy_features.signal_type.value}")
                    print(f"  Signal Strength: {strategy_features.signal_strength:.3f}")
                    print(f"  Pattern Confidence: {strategy_features.pattern_confidence:.3f}")
                    print(f"  ADX Value: {strategy_features.adx_value:.1f}")
                    
                    # Market Features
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
        
        print("\n" + "="*80)
        print("TRAINING DEMONSTRATION COMPLETED")
        print("="*80)
        
        # Show model evaluation
        print("\nEvaluating model performance...")
        try:
            eval_metrics = agent.evaluate(environment, n_eval_episodes=2)
            print(f"Evaluation Results:")
            print(f"  Mean Reward: {eval_metrics.get('mean_reward', 0):.4f}")
            print(f"  Mean Episode Length: {eval_metrics.get('mean_episode_length', 0):.1f}")
            if 'mean_trades_per_episode' in eval_metrics:
                print(f"  Avg Trades per Episode: {eval_metrics['mean_trades_per_episode']:.1f}")
            if 'mean_win_rate' in eval_metrics:
                print(f"  Avg Win Rate: {eval_metrics['mean_win_rate']*100:.1f}%")
        except Exception as e:
            logger.error(f"Evaluation failed: {e}")
        
        print("\nDemonstration completed successfully!")
        
    except Exception as e:
        logger.error(f"Demonstration failed for {symbol}: {e}")
        raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Demonstrate RL training with decision tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='RELIANCE',
        help='Stock symbol to demonstrate (default: RELIANCE)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=3,
        help='Number of episodes to demonstrate (default: 3)'
    )
    
    args = parser.parse_args()
    
    try:
        await demonstrate_training_decisions(
            symbol=args.symbol,
            episodes=args.episodes
        )
        
        return 0
        
    except KeyboardInterrupt:
        print("\nDemonstration cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Demonstration failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
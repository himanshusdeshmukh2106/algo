#!/usr/bin/env python3
"""
RL Training with Detailed Decision Tracking

This script runs RL training with comprehensive tracking of AI trading decisions,
including why the agent makes specific decisions and how those decisions perform.

Usage:
    python scripts/run_rl_training_with_tracking.py --symbol RELIANCE --timesteps 5000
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
from app.rl_core.performance_monitor import performance_monitor

logger = get_logger(__name__)


class RLTrainingTracker:
    """Tracks and logs detailed RL training information"""
    
    def __init__(self, symbol: str, output_dir: str = "training_logs"):
        self.symbol = symbol
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Training tracking
        self.decision_log = []
        self.episode_log = []
        self.training_start_time = None
        self.session_id = f"training_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
    def log_decision(self, step: int, observation, action: int, reward: float, info: dict):
        """Log detailed information about each trading decision"""
        decision_info = {
            'timestamp': datetime.now().isoformat(),
            'step': step,
            'action': ['HOLD', 'BUY', 'SELL'][action],
            'reward': reward,
            'observation': {
                'strategy_features': {
                    'pattern_detected': info.get('observation', {}).get('strategy_features', {}).get('pattern_detected', False),
                    'pattern_confidence': info.get('observation', {}).get('strategy_features', {}).get('pattern_confidence', 0.0),
                    'signal_type': info.get('observation', {}).get('strategy_features', {}).get('signal_type', 'HOLD'),
                    'signal_strength': info.get('observation', {}).get('strategy_features', {}).get('signal_strength', 0.0),
                    'adx_value': info.get('observation', {}).get('strategy_features', {}).get('adx_value', 0.0)
                },
                'market_features': {
                    'rsi_value': info.get('observation', {}).get('market_features', {}).get('rsi_value', 50.0),
                    'volume_ratio': info.get('observation', {}).get('market_features', {}).get('volume_ratio', 1.0)
                },
                'portfolio_state': {
                    'position_size': info.get('observation', {}).get('portfolio_state', {}).get('position_size', 0.0),
                    'available_capital': info.get('observation', {}).get('observation', {}).get('portfolio_state', {}).get('available_capital', 100000.0)
                }
            },
            'reward_components': info.get('reward_components', {}),
            'portfolio_value': info.get('portfolio_value', 100000.0),
            'position_size': info.get('position_size', 0.0),
            'unrealized_pnl': info.get('unrealized_pnl', 0.0)
        }
        
        self.decision_log.append(decision_info)
        
        # Log decision with detailed reasoning
        logger.info(f"Step {step} - Action: {decision_info['action']} | Reward: {reward:.4f}")
        logger.info(f"  Strategy: {decision_info['observation']['strategy_features']['signal_type']} "
                   f"(confidence: {decision_info['observation']['strategy_features']['signal_strength']:.2f})")
        logger.info(f"  Market: RSI={decision_info['observation']['market_features']['rsi_value']:.1f}, "
                   f"Volume Ratio={decision_info['observation']['market_features']['volume_ratio']:.2f}")
        logger.info(f"  Portfolio: Position={decision_info['position_size']:.2f}, "
                   f"Value={decision_info['portfolio_value']:.2f}")
        
        # Log reward breakdown
        reward_components = decision_info['reward_components']
        if reward_components:
            logger.info(f"  Reward Breakdown: "
                       f"Trade PnL={reward_components.get('trade_pnl', 0.0):.4f}, "
                       f"Strategy Alignment={reward_components.get('strategy_alignment', 0.0):.4f}, "
                       f"Risk Adjusted={reward_components.get('risk_adjusted_return', 0.0):.4f}")
    
    def log_episode(self, episode: int, total_reward: float, episode_length: int, info: dict):
        """Log episode completion information"""
        episode_info = {
            'episode': episode,
            'total_reward': total_reward,
            'episode_length': episode_length,
            'final_info': {
                'portfolio_value': info.get('portfolio_value', 100000.0),
                'position_size': info.get('position_size', 0.0),
                'total_trades': info.get('total_trades', 0),
                'win_rate': info.get('win_rate', 0.0),
                'terminated_reason': info.get('terminated_reason', None)
            }
        }
        
        self.episode_log.append(episode_info)
        
        logger.info(f"Episode {episode} completed - "
                   f"Total Reward: {total_reward:.4f}, "
                   f"Length: {episode_length}, "
                   f"Portfolio Value: {info.get('portfolio_value', 100000.0):.2f}")
    
    def save_logs(self):
        """Save detailed training logs to files"""
        session_dir = self.output_dir / self.session_id
        session_dir.mkdir(exist_ok=True)
        
        # Save decision log
        decision_log_file = session_dir / f"decisions_{self.symbol}.json"
        with open(decision_log_file, 'w') as f:
            json.dump(self.decision_log, f, indent=2)
        
        # Save episode log
        episode_log_file = session_dir / f"episodes_{self.symbol}.json"
        with open(episode_log_file, 'w') as f:
            json.dump(self.episode_log, f, indent=2)
        
        # Save summary report
        summary_file = session_dir / f"summary_{self.symbol}.json"
        summary = {
            'session_id': self.session_id,
            'symbol': self.symbol,
            'training_start_time': self.training_start_time.isoformat(),
            'training_end_time': datetime.now().isoformat(),
            'total_decisions': len(self.decision_log),
            'total_episodes': len(self.episode_log),
            'final_portfolio_value': self.episode_log[-1]['final_info']['portfolio_value'] if self.episode_log else 100000.0,
            'total_trades': sum(ep['final_info']['total_trades'] for ep in self.episode_log),
            'average_episode_reward': sum(ep['total_reward'] for ep in self.episode_log) / len(self.episode_log) if self.episode_log else 0.0
        }
        
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"Training logs saved to {session_dir}")


async def run_training_with_tracking(symbol: str, total_timesteps: int = 5000):
    """Run RL training with detailed decision tracking"""
    
    logger.info(f"Starting RL training with decision tracking for {symbol}")
    logger.info(f"Total timesteps: {total_timesteps}")
    
    # Create tracker
    tracker = RLTrainingTracker(symbol)
    tracker.training_start_time = datetime.now()
    
    try:
        # Create training configuration
        training_config = TrainingConfig(
            total_timesteps=total_timesteps,
            learning_rate=settings.rl.PPO_LEARNING_RATE,
            batch_size=settings.rl.PPO_BATCH_SIZE,
            n_steps=settings.rl.PPO_N_STEPS
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig(
            initial_balance=settings.rl.ENV_INITIAL_BALANCE,
            max_steps_per_episode=100  # Short episodes for better tracking
        )
        
        # Create trading environment
        environment = TradingEnvironment(
            symbol=symbol,
            config=env_config,
            training_mode="historical"
        )
        
        # Initialize environment with historical data
        await environment.initialize_environment()
        
        if not environment.historical_candles:
            logger.warning(f"No historical data available for {symbol}, skipping training")
            return
        
        # Create PPO agent
        agent = PPOTradingAgent(
            symbol=symbol,
            training_config=training_config,
            environment_config=env_config
        )
        
        # Create model
        model = agent.create_model(environment=environment)
        
        # Training loop with detailed tracking
        logger.info("Starting training loop with decision tracking...")
        
        step = 0
        episode = 0
        episode_reward = 0
        episode_length = 0
        
        # Reset environment
        observation, info = environment.reset()
        logger.info(f"Environment reset. Initial observation shape: {observation.shape}")
        
        # Track initial state
        initial_info = {
            'observation': {
                'strategy_features': {
                    'pattern_detected': False,
                    'pattern_confidence': 0.0,
                    'signal_type': 'HOLD',
                    'signal_strength': 0.0,
                    'adx_value': 0.0
                },
                'market_features': {
                    'rsi_value': 50.0,
                    'volume_ratio': 1.0
                },
                'portfolio_state': {
                    'position_size': 0.0,
                    'available_capital': env_config.initial_balance
                }
            },
            'portfolio_value': env_config.initial_balance,
            'position_size': 0.0,
            'unrealized_pnl': 0.0
        }
        tracker.log_decision(step, observation, 0, 0.0, initial_info)
        
        # Training loop
        while step < total_timesteps:
            try:
                # Make prediction
                action, confidence = agent.predict(observation)
                
                # Execute action in environment
                next_observation, reward, terminated, truncated, info = environment.step(action)
                
                # Track decision
                tracker.log_decision(step, observation, action, reward, info)
                
                # Update episode statistics
                episode_reward += reward
                episode_length += 1
                step += 1
                
                # Check if episode ended
                if terminated or truncated or step >= total_timesteps:
                    # Log episode completion
                    tracker.log_episode(episode, episode_reward, episode_length, info)
                    
                    # Reset for next episode
                    episode += 1
                    episode_reward = 0
                    episode_length = 0
                    
                    if step < total_timesteps:
                        observation, info = environment.reset()
                        logger.info(f"Starting episode {episode}")
                    else:
                        break
                else:
                    observation = next_observation
                
                # Periodic logging
                if step % 100 == 0:
                    logger.info(f"Progress: {step}/{total_timesteps} steps completed")
                
            except Exception as e:
                logger.error(f"Error during training step {step}: {e}")
                break
        
        # Save logs
        tracker.save_logs()
        
        logger.info(f"Training completed for {symbol}")
        logger.info(f"Total steps: {step}, Total episodes: {episode}")
        
        # Get performance metrics
        try:
            performance_metrics = await performance_monitor.get_performance_metrics(
                model_version="tracked_training",
                symbol=symbol
            )
            logger.info(f"Performance Metrics: {performance_metrics}")
        except Exception as e:
            logger.error(f"Failed to get performance metrics: {e}")
        
        return tracker
    
    except Exception as e:
        logger.error(f"Training failed for {symbol}: {e}")
        raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run RL training with detailed decision tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='RELIANCE',
        help='Stock symbol to train (default: RELIANCE)'
    )
    
    parser.add_argument(
        '--timesteps',
        type=int,
        default=5000,
        help='Number of training timesteps (default: 5000)'
    )
    
    args = parser.parse_args()
    
    try:
        tracker = await run_training_with_tracking(
            symbol=args.symbol,
            total_timesteps=args.timesteps
        )
        
        logger.info("RL training with tracking completed successfully")
        return 0
        
    except KeyboardInterrupt:
        logger.info("Training cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
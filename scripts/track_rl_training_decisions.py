#!/usr/bin/env python3
"""
Comprehensive RL Training with Decision Tracking

This script runs RL training with detailed tracking of AI trading decisions,
including why the agent makes specific decisions and how those decisions perform.

Usage:
    python scripts/track_rl_training_decisions.py --symbol RELIANCE --episodes 5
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
from app.rl_core.strategy_intelligence import strategy_intelligence

logger = get_logger(__name__)


class RLDecisionTracker:
    """Tracks and analyzes RL trading decisions in detail"""
    
    def __init__(self, symbol: str, output_dir: str = "decision_logs"):
        self.symbol = symbol
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Decision tracking
        self.decision_history = []
        self.episode_summaries = []
        self.training_start_time = None
        self.session_id = f"decision_tracking_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
    def record_decision(self, step: int, episode: int, observation, action: int, 
                       reward: float, info: dict, confidence: float = None):
        """Record detailed information about each trading decision"""
        
        # Extract observation details
        try:
            obs_space = observation  # This should be an ObservationSpace object
            if hasattr(observation, 'strategy_features'):
                strategy_features = observation.strategy_features
                market_features = observation.market_features
                portfolio_state = observation.portfolio_state
            else:
                # If it's a numpy array, we need to reconstruct the observation
                strategy_features = {
                    'pattern_detected': False,
                    'pattern_confidence': 0.0,
                    'signal_type': 'HOLD',
                    'signal_strength': 0.0,
                    'adx_value': 0.0
                }
                market_features = {
                    'rsi_value': 50.0,
                    'volume_ratio': 1.0,
                    'current_price': 100.0
                }
                portfolio_state = {
                    'position_size': 0.0,
                    'unrealized_pnl': 0.0,
                    'available_capital': 100000.0
                }
        except Exception as e:
            logger.warning(f"Could not extract observation details: {e}")
            strategy_features = {}
            market_features = {}
            portfolio_state = {}
        
        # Create decision record
        decision_record = {
            'timestamp': datetime.now().isoformat(),
            'episode': episode,
            'step': step,
            'action': ['HOLD', 'BUY', 'SELL'][action],
            'confidence': confidence,
            'reward': reward,
            'observation': {
                'strategy_features': {
                    'pattern_detected': getattr(strategy_features, 'pattern_detected', False),
                    'pattern_confidence': getattr(strategy_features, 'pattern_confidence', 0.0),
                    'signal_type': getattr(strategy_features, 'signal_type', 'HOLD').name if hasattr(getattr(strategy_features, 'signal_type', 'HOLD'), 'name') else str(getattr(strategy_features, 'signal_type', 'HOLD')),
                    'signal_strength': getattr(strategy_features, 'signal_strength', 0.0),
                    'adx_value': getattr(strategy_features, 'adx_value', 0.0)
                },
                'market_features': {
                    'rsi_value': getattr(market_features, 'rsi_value', 50.0),
                    'volume_ratio': getattr(market_features, 'volume_ratio', 1.0),
                    'current_price': getattr(market_features, 'current_price', 100.0)
                },
                'portfolio_state': {
                    'position_size': getattr(portfolio_state, 'position_size', 0.0),
                    'unrealized_pnl': getattr(portfolio_state, 'unrealized_pnl', 0.0),
                    'available_capital': getattr(portfolio_state, 'available_capital', 100000.0)
                }
            },
            'reward_components': info.get('reward_components', {}),
            'portfolio_value': info.get('portfolio_value', 100000.0),
            'position_size': info.get('position_size', 0.0),
            'unrealized_pnl': info.get('unrealized_pnl', 0.0)
        }
        
        self.decision_history.append(decision_record)
        
        # Log decision with detailed reasoning
        action_name = ['HOLD', 'BUY', 'SELL'][action]
        logger.info(f"EP{episode:02d}-STEP{step:03d}: {action_name} | Reward: {reward:.4f}")
        
        # Log strategy context
        strategy_signal = decision_record['observation']['strategy_features']['signal_type']
        signal_strength = decision_record['observation']['strategy_features']['signal_strength']
        logger.info(f"  Strategy: {strategy_signal} (strength: {signal_strength:.2f})")
        
        # Log market context
        rsi = decision_record['observation']['market_features']['rsi_value']
        volume_ratio = decision_record['observation']['market_features']['volume_ratio']
        logger.info(f"  Market: RSI={rsi:.1f}, Volume={volume_ratio:.2f}")
        
        # Log portfolio state
        position = decision_record['position_size']
        portfolio_value = decision_record['portfolio_value']
        logger.info(f"  Portfolio: Position={position:.2f}, Value={portfolio_value:.2f}")
        
        # Log reward breakdown if available
        reward_components = decision_record['reward_components']
        if reward_components:
            trade_pnl = reward_components.get('trade_pnl', 0.0)
            strategy_alignment = reward_components.get('strategy_alignment', 0.0)
            risk_adj = reward_components.get('risk_adjusted_return', 0.0)
            logger.info(f"  Rewards: Trade PnL={trade_pnl:.4f}, Strategy={strategy_alignment:.4f}, Risk={risk_adj:.4f}")
    
    def record_episode_summary(self, episode: int, total_reward: float, 
                              episode_length: int, info: dict):
        """Record episode completion information"""
        episode_summary = {
            'episode': episode,
            'total_reward': total_reward,
            'episode_length': episode_length,
            'final_info': {
                'portfolio_value': info.get('portfolio_value', 100000.0),
                'position_size': info.get('position_size', 0.0),
                'total_trades': info.get('total_trades', 0),
                'win_rate': info.get('win_rate', 0.0),
                'terminated_reason': info.get('terminated_reason', None)
            },
            'timestamp': datetime.now().isoformat()
        }
        
        self.episode_summaries.append(episode_summary)
        
        logger.info(f"=== EPISODE {episode} SUMMARY ===")
        logger.info(f"  Total Reward: {total_reward:.4f}")
        logger.info(f"  Length: {episode_length} steps")
        logger.info(f"  Portfolio Value: {info.get('portfolio_value', 100000.0):.2f}")
        logger.info(f"  Total Trades: {info.get('total_trades', 0)}")
        if info.get('total_trades', 0) > 0:
            logger.info(f"  Win Rate: {info.get('win_rate', 0.0)*100:.1f}%")
        logger.info("=" * 35)
    
    def save_tracking_data(self):
        """Save detailed tracking data to files"""
        session_dir = self.output_dir / self.session_id
        session_dir.mkdir(exist_ok=True)
        
        # Save decision history
        decision_file = session_dir / f"decisions_{self.symbol}.json"
        with open(decision_file, 'w') as f:
            json.dump(self.decision_history, f, indent=2)
        
        # Save episode summaries
        episode_file = session_dir / f"episodes_{self.symbol}.json"
        with open(episode_file, 'w') as f:
            json.dump(self.episode_summaries, f, indent=2)
        
        # Save summary report
        summary_file = session_dir / f"summary_{self.symbol}.json"
        summary = {
            'session_id': self.session_id,
            'symbol': self.symbol,
            'training_start_time': self.training_start_time.isoformat() if self.training_start_time else None,
            'training_end_time': datetime.now().isoformat(),
            'total_decisions': len(self.decision_history),
            'total_episodes': len(self.episode_summaries),
            'final_portfolio_value': self.episode_summaries[-1]['final_info']['portfolio_value'] if self.episode_summaries else 100000.0,
            'total_trades': sum(ep['final_info']['total_trades'] for ep in self.episode_summaries),
            'average_episode_reward': sum(ep['total_reward'] for ep in self.episode_summaries) / len(self.episode_summaries) if self.episode_summaries else 0.0
        }
        
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"Decision tracking data saved to {session_dir}")
        return session_dir


async def run_detailed_rl_training(symbol: str, episodes: int = 5):
    """Run RL training with comprehensive decision tracking"""
    
    logger.info(f"Starting detailed RL training with decision tracking for {symbol}")
    logger.info(f"Episodes to run: {episodes}")
    
    # Create decision tracker
    tracker = RLDecisionTracker(symbol)
    tracker.training_start_time = datetime.now()
    
    try:
        # Create training configuration
        training_config = TrainingConfig(
            total_timesteps=episodes * 50,  # Adjust based on episode length
            learning_rate=settings.rl.PPO_LEARNING_RATE,
            batch_size=settings.rl.PPO_BATCH_SIZE,
            n_steps=64
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig(
            initial_balance=settings.rl.ENV_INITIAL_BALANCE,
            max_steps_per_episode=50  # Short episodes for better tracking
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
            return tracker
        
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
        
        # Run episodes with detailed tracking
        print(f"\n{'='*80}")
        print(f"RL TRAINING WITH DETAILED DECISION TRACKING FOR {symbol}")
        print(f"{'='*80}")
        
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
                    # Make prediction with confidence
                    action, confidence = agent.predict(observation)
                    
                    # Get detailed observation for logging
                    obs_space = environment.get_observation()
                    
                    # Execute action
                    next_observation, reward, terminated, truncated, step_info = environment.step(action)
                    
                    # Record decision
                    tracker.record_decision(
                        step=step,
                        episode=episode,
                        observation=obs_space,
                        action=action,
                        reward=reward,
                        info=step_info,
                        confidence=confidence
                    )
                    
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
            
            # Record episode summary
            tracker.record_episode_summary(
                episode=episode,
                total_reward=episode_reward,
                episode_length=step,
                info=step_info
            )
            
            print(f"Episode {episode + 1} completed with reward: {episode_reward:.4f}")
        
        print(f"\n{'='*80}")
        print("TRAINING COMPLETED - DECISION TRACKING ANALYSIS")
        print(f"{'='*80}")
        
        # Save tracking data
        session_dir = tracker.save_tracking_data()
        
        # Show final statistics
        total_decisions = len(tracker.decision_history)
        buy_decisions = len([d for d in tracker.decision_history if d['action'] == 'BUY'])
        sell_decisions = len([d for d in tracker.decision_history if d['action'] == 'SELL'])
        hold_decisions = len([d for d in tracker.decision_history if d['action'] == 'HOLD'])
        
        print(f"\nDECISION STATISTICS:")
        print(f"  Total Decisions: {total_decisions}")
        print(f"  BUY Decisions: {buy_decisions} ({buy_decisions/total_decisions*100:.1f}%)")
        print(f"  SELL Decisions: {sell_decisions} ({sell_decisions/total_decisions*100:.1f}%)")
        print(f"  HOLD Decisions: {hold_decisions} ({hold_decisions/total_decisions*100:.1f}%)")
        
        if tracker.episode_summaries:
            avg_reward = sum(ep['total_reward'] for ep in tracker.episode_summaries) / len(tracker.episode_summaries)
            final_portfolio = tracker.episode_summaries[-1]['final_info']['portfolio_value']
            initial_portfolio = settings.rl.ENV_INITIAL_BALANCE
            portfolio_change = ((final_portfolio - initial_portfolio) / initial_portfolio) * 100
            
            print(f"\nPERFORMANCE METRICS:")
            print(f"  Average Episode Reward: {avg_reward:.4f}")
            print(f"  Initial Portfolio: {initial_portfolio:.2f}")
            print(f"  Final Portfolio: {final_portfolio:.2f}")
            print(f"  Portfolio Change: {portfolio_change:+.2f}%")
        
        print(f"\nDetailed tracking data saved to: {session_dir}")
        print("Training with decision tracking completed successfully!")
        
        return tracker
        
    except Exception as e:
        logger.error(f"Training failed for {symbol}: {e}")
        raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run RL training with comprehensive decision tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='RELIANCE',
        help='Stock symbol to train (default: RELIANCE)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=5,
        help='Number of episodes to run (default: 5)'
    )
    
    args = parser.parse_args()
    
    try:
        tracker = await run_detailed_rl_training(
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
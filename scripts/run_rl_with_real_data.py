#!/usr/bin/env python3
"""
RL Training with Real Zerodha Data and Trade Tracking

This script runs RL training using real Zerodha market data and tracks actual trading
results to evaluate performance and retrain the model based on real outcomes.

Usage:
    python scripts/run_rl_with_real_data.py --symbol RELIANCE --days 5 --episodes 10
"""

import asyncio
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger
from app.services.zerodha_client import ZerodhaKiteClient, ZerodhaCredentials
from app.services.zerodha_market_data import ZerodhaMarketDataProvider
from app.rl_core.ppo_agent import PPOTradingAgent
from app.rl_core.trading_environment import TradingEnvironment
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig
from app.rl_core.performance_monitor import performance_monitor
from app.rl_core.strategy_learner import strategy_learner

logger = get_logger(__name__)


class RealDataRLTrainer:
    """RL trainer using real Zerodha data with comprehensive trade tracking"""
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.zerodha_client = None
        self.market_provider = None
        self.training_results = []
        self.trade_history = []
        self.episode_results_by_symbol = {}  # Added to track results by symbol
        
    async def initialize_zerodha(self):
        """Initialize Zerodha connection with credentials from settings"""
        try:
            # Check if Zerodha credentials are configured
            if not settings.zerodha_credentials_configured:
                logger.error("Zerodha credentials not configured in settings")
                logger.info("Please set the following environment variables:")
                logger.info("  ZERODHA_API_KEY")
                logger.info("  ZERODHA_API_SECRET") 
                logger.info("  ZERODHA_ACCESS_TOKEN")
                logger.info("  ZERODHA_USER_ID")
                return False
            
            # Create credentials object
            credentials = ZerodhaCredentials(
                api_key=settings.ZERODHA_API_KEY,
                api_secret=settings.ZERODHA_API_SECRET,
                access_token=settings.ZERODHA_ACCESS_TOKEN,
                user_id=settings.ZERODHA_USER_ID
            )
            
            # Initialize Zerodha client
            self.zerodha_client = ZerodhaKiteClient(credentials)
            
            # Validate session
            is_valid = await self.zerodha_client.validate_session()
            if not is_valid:
                logger.error("Failed to validate Zerodha session")
                return False
            
            # Initialize market provider
            self.market_provider = ZerodhaMarketDataProvider(self.zerodha_client)
            
            logger.info("Zerodha connection initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize Zerodha connection: {e}")
            return False
    
    async def fetch_historical_data(self, days: int = 5) -> list:
        """Fetch historical data for training"""
        try:
            if not self.zerodha_client:
                logger.error("Zerodha client not initialized")
                return []
            
            logger.info(f"Fetching {days} days of historical data for {self.symbol}")
            
            # Calculate date range - use a longer period to ensure we get data
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            logger.info(f"Date range: {from_date} to {to_date}")
            
            # Fetch historical data
            candles = await self.zerodha_client.get_historical_data(
                self.symbol, from_date, to_date, "5minute"
            )
            
            logger.info(f"Fetched {len(candles)} candles for training")
            
            # Log some sample data for debugging
            if candles:
                logger.info(f"First candle: {candles[0]}")
                logger.info(f"Last candle: {candles[-1]}")
            
            return candles
            
        except Exception as e:
            logger.error(f"Failed to fetch historical data: {e}")
            return []
    
    async def run_training_episode(self, episode: int, historical_data: list) -> dict:
        """Run a single training episode with real data"""
        try:
            logger.info(f"Starting training episode {episode + 1}")
            
            # Create training configuration
            training_config = TrainingConfig(
                total_timesteps=min(len(historical_data), 1000),
                learning_rate=settings.rl.PPO_LEARNING_RATE,
                batch_size=settings.rl.PPO_BATCH_SIZE,
                n_steps=min(128, len(historical_data) // 2)
            )
            
            # Create environment configuration
            env_config = EnvironmentConfig(
                initial_balance=settings.rl.ENV_INITIAL_BALANCE,
                max_steps_per_episode=min(100, len(historical_data))
            )
            
            # Create trading environment with real data
            environment = RealDataTradingEnvironment(
                symbol=self.symbol,
                config=env_config,
                historical_data=historical_data
            )
            
            # Initialize environment
            await environment.initialize_environment()
            
            # Create PPO agent
            agent = PPOTradingAgent(
                symbol=self.symbol,
                training_config=training_config,
                environment_config=env_config
            )
            
            # Train the model instead of just creating it
            training_results = agent.train(
                total_timesteps=min(1000, len(historical_data) * 10),  # Adjust timesteps based on data
                session_id=f"episode_{episode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
            
            # After training, run an evaluation episode to collect trade data
            observation, info = environment.reset()
            episode_reward = 0
            step = 0
            trades = []
            
            while step < env_config.max_steps_per_episode:
                try:
                    # Make prediction using the trained model
                    action, confidence = agent.predict(observation)
                    
                    # Execute action
                    next_observation, reward, terminated, truncated, step_info = environment.step(action)
                    
                    # Track trade if executed
                    if step_info.get('trade_executed', False):
                        trade_record = {
                            'step': step,
                            'action': ['HOLD', 'BUY', 'SELL'][action],
                            'confidence': confidence,
                            'reward': reward,
                            'portfolio_value': step_info.get('portfolio_value', 0),
                            'position_size': step_info.get('position_size', 0),
                            'unrealized_pnl': step_info.get('unrealized_pnl', 0),
                            'price': step_info.get('execution_price', 0),
                            'timestamp': datetime.now().isoformat()
                        }
                        trades.append(trade_record)
                        self.trade_history.append(trade_record)
                        
                        # Log trade details
                        logger.info(f"EP{episode+1}-STEP{step+1}: {trade_record['action']} "
                                  f"@ {trade_record['price']:.2f} | "
                                  f"Reward: {reward:.4f} | "
                                  f"Portfolio: {trade_record['portfolio_value']:.2f}")
                    
                    # Update tracking
                    episode_reward += reward
                    step += 1
                    
                    # Move to next observation
                    observation = next_observation
                    
                    # Check termination
                    if terminated or truncated:
                        break
                        
                except Exception as e:
                    logger.error(f"Error in step {step}: {e}")
                    break
            
            # Episode results
            episode_results = {
                'episode': episode,
                'total_reward': episode_reward,
                'steps': step,
                'trades': trades,
                'final_portfolio_value': step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE),
                'profit_loss': step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE) - settings.rl.ENV_INITIAL_BALANCE,
                'profit_loss_percent': ((step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE) - settings.rl.ENV_INITIAL_BALANCE) / settings.rl.ENV_INITIAL_BALANCE) * 100,
                'total_trades': len(trades),
                'winning_trades': len([t for t in trades if t['reward'] > 0]),
                'training_metrics': training_results,  # Include training metrics
                'timestamp': datetime.now().isoformat()
            }
            
            self.training_results.append(episode_results)
            
            # Store results by symbol for learning
            if self.symbol not in self.episode_results_by_symbol:
                self.episode_results_by_symbol[self.symbol] = []
            self.episode_results_by_symbol[self.symbol].append(episode_results)
            
            logger.info(f"Episode {episode + 1} completed - "
                       f"Reward: {episode_reward:.4f}, "
                       f"PnL: {episode_results['profit_loss']:.2f} "
                       f"({episode_results['profit_loss_percent']:+.2f}%)")
            
            return episode_results
            
        except Exception as e:
            logger.error(f"Failed to run training episode {episode}: {e}")
            return {}
    
    async def train_with_real_data(self, days: int = 5, episodes: int = 10):
        """Train RL agent with real Zerodha data"""
        try:
            logger.info(f"Starting RL training with real Zerodha data for {self.symbol}")
            logger.info(f"Training parameters: {days} days, {episodes} episodes")
            
            # Initialize strategy learner
            await strategy_learner.initialize_strategy_parameters([self.symbol])
            
            # Initialize Zerodha connection
            if not await self.initialize_zerodha():
                logger.error("Failed to initialize Zerodha connection")
                return False
            
            # Fetch historical data
            historical_data = await self.fetch_historical_data(days)
            if not historical_data:
                logger.error("No historical data available for training")
                return False
            
            logger.info(f"Using {len(historical_data)} candles for training")
            
            # Create training configuration for the entire training session
            training_config = TrainingConfig(
                total_timesteps=min(len(historical_data) * 10, 10000),  # More timesteps for proper training
                learning_rate=settings.rl.PPO_LEARNING_RATE,
                batch_size=settings.rl.PPO_BATCH_SIZE,
                n_steps=min(2048, len(historical_data) // 2)
            )
            
            # Create environment configuration
            env_config = EnvironmentConfig(
                initial_balance=settings.rl.ENV_INITIAL_BALANCE,
                max_steps_per_episode=min(1000, len(historical_data))
            )
            
            # Create a single trading environment with real data
            environment = RealDataTradingEnvironment(
                symbol=self.symbol,
                config=env_config,
                historical_data=historical_data
            )
            
            # Initialize environment
            await environment.initialize_environment()
            
            # Create PPO agent
            agent = PPOTradingAgent(
                symbol=self.symbol,
                training_config=training_config,
                environment_config=env_config
            )
            
            # Train the model on the entire dataset
            logger.info("Starting PPO model training...")
            training_results = agent.train(
                total_timesteps=min(len(historical_data) * 20, 20000),  # Even more timesteps
                session_id=f"full_training_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            )
            
            # Log training results
            if 'error' in training_results:
                logger.error(f"Training failed: {training_results['error']}")
                return False
            
            logger.info(f"Training completed successfully in {training_results.get('training_duration_seconds', 0):.1f} seconds")
            logger.info(f"Mean reward: {training_results.get('mean_reward', 0):.4f}")
            
            # Run evaluation episodes to collect trade data
            for episode in range(episodes):
                logger.info(f"Running evaluation episode {episode + 1}/{episodes}")
                
                # Reset environment for each episode
                observation, info = environment.reset()
                episode_reward = 0
                step = 0
                trades = []
                
                while step < env_config.max_steps_per_episode:
                    try:
                        # Make prediction using the trained model
                        action, confidence = agent.predict(observation)
                        
                        # Execute action
                        next_observation, reward, terminated, truncated, step_info = environment.step(action)
                        
                        # Track trade if executed
                        if step_info.get('trade_executed', False):
                            trade_record = {
                                'step': step,
                                'action': ['HOLD', 'BUY', 'SELL'][action],
                                'confidence': confidence,
                                'reward': reward,
                                'portfolio_value': step_info.get('portfolio_value', 0),
                                'position_size': step_info.get('position_size', 0),
                                'unrealized_pnl': step_info.get('unrealized_pnl', 0),
                                'price': step_info.get('execution_price', 0),
                                'timestamp': datetime.now().isoformat()
                            }
                            trades.append(trade_record)
                            self.trade_history.append(trade_record)
                            
                            # Log trade details
                            logger.info(f"EP{episode+1}-STEP{step+1}: {trade_record['action']} "
                                      f"@ {trade_record['price']:.2f} | "
                                      f"Reward: {reward:.4f} | "
                                      f"Portfolio: {trade_record['portfolio_value']:.2f}")
                        
                        # Update tracking
                        episode_reward += reward
                        step += 1
                        
                        # Move to next observation
                        observation = next_observation
                        
                        # Check termination
                        if terminated or truncated:
                            break
                            
                    except Exception as e:
                        logger.error(f"Error in step {step}: {e}")
                        break
                
                # Episode results
                episode_results = {
                    'episode': episode,
                    'total_reward': episode_reward,
                    'steps': step,
                    'trades': trades,
                    'final_portfolio_value': step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE),
                    'profit_loss': step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE) - settings.rl.ENV_INITIAL_BALANCE,
                    'profit_loss_percent': ((step_info.get('portfolio_value', settings.rl.ENV_INITIAL_BALANCE) - settings.rl.ENV_INITIAL_BALANCE) / settings.rl.ENV_INITIAL_BALANCE) * 100,
                    'total_trades': len(trades),
                    'winning_trades': len([t for t in trades if t['reward'] > 0]),
                    'timestamp': datetime.now().isoformat()
                }
                
                self.training_results.append(episode_results)
                
                # Store results by symbol for learning
                if self.symbol not in self.episode_results_by_symbol:
                    self.episode_results_by_symbol[self.symbol] = []
                self.episode_results_by_symbol[self.symbol].append(episode_results)
                
                logger.info(f"Episode {episode + 1} completed - "
                           f"Reward: {episode_reward:.4f}, "
                           f"PnL: {episode_results['profit_loss']:.2f} "
                           f"({episode_results['profit_loss_percent']:+.2f}%)")
            
            # Run learning cycle to adapt strategy
            logger.info("Running strategy learning cycle...")
            learning_results = await strategy_learner.run_learning_cycle(
                self.symbol, 
                self.episode_results_by_symbol.get(self.symbol, [])
            )
            
            # Log learning results
            if learning_results.get('status') == 'completed':
                logger.info(f"Strategy learning completed for {self.symbol}")
                logger.info(f"Performance: Success Rate={learning_results['performance']['pattern_success_rate']:.2f}, "
                           f"Accuracy={learning_results['performance']['signal_accuracy']:.2f}")
                logger.info(f"Adjustments: Consolidation={learning_results['adjustment']['consolidation_threshold_multiplier']:.2f}x, "
                           f"ADX={learning_results['adjustment']['adx_min_threshold']:.1f}")
            else:
                logger.error(f"Strategy learning failed for {self.symbol}: {learning_results.get('error')}")
            
            # Training summary
            await self.generate_training_summary()
            
            # Save results
            await self.save_training_results()
            
            return True
            
        except Exception as e:
            logger.error(f"Training failed: {e}")
            return False
    
    async def generate_training_summary(self):
        """Generate comprehensive training summary"""
        if not self.training_results:
            logger.warning("No training results to summarize")
            return
        
        total_episodes = len(self.training_results)
        total_reward = sum(r['total_reward'] for r in self.training_results)
        total_pnl = sum(r['profit_loss'] for r in self.training_results)
        total_trades = sum(r['total_trades'] for r in self.training_results)
        winning_trades = sum(r['winning_trades'] for r in self.training_results)
        
        avg_reward = total_reward / total_episodes if total_episodes > 0 else 0
        avg_pnl = total_pnl / total_episodes if total_episodes > 0 else 0
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        logger.info("=" * 60)
        logger.info("RL TRAINING SUMMARY WITH REAL ZERODHA DATA")
        logger.info("=" * 60)
        logger.info(f"Symbol: {self.symbol}")
        logger.info(f"Episodes: {total_episodes}")
        logger.info(f"Total Reward: {total_reward:.4f}")
        logger.info(f"Average Reward: {avg_reward:.4f}")
        logger.info(f"Total PnL: {total_pnl:+.2f}")
        logger.info(f"Average PnL: {avg_pnl:+.2f}")
        logger.info(f"Total Trades: {total_trades}")
        logger.info(f"Winning Trades: {winning_trades}")
        logger.info(f"Win Rate: {win_rate:.1f}%")
        
        # Best and worst episodes
        if self.training_results:
            best_episode = max(self.training_results, key=lambda x: x['profit_loss'])
            worst_episode = min(self.training_results, key=lambda x: x['profit_loss'])
            
            logger.info(f"Best Episode: EP{best_episode['episode']+1} "
                       f"(PnL: {best_episode['profit_loss']:+.2f})")
            logger.info(f"Worst Episode: EP{worst_episode['episode']+1} "
                       f"(PnL: {worst_episode['profit_loss']:+.2f})")
        
        logger.info("=" * 60)
    
    async def save_training_results(self):
        """Save training results and trade history"""
        try:
            # Create results directory
            results_dir = Path("training_results") / datetime.now().strftime("%Y%m%d_%H%M%S")
            results_dir.mkdir(parents=True, exist_ok=True)
            
            # Save training results
            results_file = results_dir / f"training_results_{self.symbol}.json"
            with open(results_file, 'w') as f:
                json.dump(self.training_results, f, indent=2)
            
            # Save trade history
            trades_file = results_dir / f"trade_history_{self.symbol}.json"
            with open(trades_file, 'w') as f:
                json.dump(self.trade_history, f, indent=2)
            
            # Save summary
            summary_file = results_dir / f"training_summary_{self.symbol}.json"
            summary = {
                'symbol': self.symbol,
                'total_episodes': len(self.training_results),
                'total_reward': sum(r['total_reward'] for r in self.training_results),
                'total_pnl': sum(r['profit_loss'] for r in self.training_results),
                'total_trades': sum(r['total_trades'] for r in self.training_results),
                'winning_trades': sum(r['winning_trades'] for r in self.training_results),
                'timestamp': datetime.now().isoformat()
            }
            with open(summary_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info(f"Training results saved to {results_dir}")
            
        except Exception as e:
            logger.error(f"Failed to save training results: {e}")
    
    async def retrain_based_on_results(self):
        """Retrain model based on previous results"""
        try:
            logger.info("Retraining model based on previous results")
            
            # This would implement adaptive training based on performance
            # For now, we'll just log the concept
            if self.training_results:
                total_pnl = sum(r['profit_loss'] for r in self.training_results)
                if total_pnl > 0:
                    logger.info("Positive performance detected - continuing with current approach")
                else:
                    logger.info("Negative performance detected - consider adjusting parameters")
            
            # In a real implementation, this would:
            # 1. Analyze trade patterns
            # 2. Adjust reward function based on actual PnL
            # 3. Modify training parameters
            # 4. Retrain with updated configuration
            
        except Exception as e:
            logger.error(f"Failed to retrain based on results: {e}")


class RealDataTradingEnvironment(TradingEnvironment):
    """Trading environment using real Zerodha data"""
    
    def __init__(self, symbol: str, config: EnvironmentConfig, historical_data: list):
        super().__init__(symbol, config, training_mode="historical")
        self.historical_data = historical_data
        self.data_index = 0
        self.entry_price = 0.0  # Track entry price for position
        self.position_type = None  # None, 'LONG', or 'SHORT'
        self.initial_price = historical_data[0]['close'] if historical_data else 100.0
        self.cash_balance = config.initial_balance  # Track actual cash balance
        self.position_size = 0.0  # Actual position size in shares
        self.total_commission = 0.0  # Track commissions
        self.total_pnl = 0.0  # Track total profit/loss
        
        # Update observation space to match the new 9-feature format
        import gymnasium as gym
        import numpy as np
        self.observation_space = gym.spaces.Box(
            low=np.array([0.0] * 9, dtype=np.float32),
            high=np.array([1.0] * 9, dtype=np.float32),
            dtype=np.float32
        )
    
    async def initialize_environment(self):
        """Initialize with real historical data"""
        logger.info(f"Initializing environment with {len(self.historical_data)} real candles")
        self.historical_candles = self.historical_data
    
    def _get_current_candle(self):
        """Get current candle from historical data"""
        if 0 <= self.data_index < len(self.historical_data):
            return self.historical_data[self.data_index]
        return None
    
    def _get_next_candle(self):
        """Get next candle from historical data"""
        if 0 <= self.data_index + 1 < len(self.historical_data):
            return self.historical_data[self.data_index + 1]
        return None
    
    def step(self, action: int):
        """Execute step with real data"""
        # Convert action
        from app.rl_core.base_types import TradingAction
        trading_action = TradingAction(action)
        
        # Get current and next data
        current_candle = self._get_current_candle()
        next_candle = self._get_next_candle()
        
        if not current_candle or not next_candle:
            # End of data
            observation = self._create_real_observation()
            return observation, 0.0, True, False, {
                'portfolio_value': self.cash_balance,
                'position_size': self.position_size,
                'unrealized_pnl': 0.0,
                'execution_price': 0.0,
                'trade_executed': False,
                'episode_step': self.state.current_step
            }
        
        current_price = current_candle['close']
        next_price = next_candle['close']
        
        # Calculate reward based on actual trade execution and PnL
        reward = 0.0
        trade_executed = False
        execution_price = current_price
        
        # Handle position management
        if trading_action == TradingAction.BUY and self.position_type != 'LONG':
            # Close existing short position if any
            if self.position_type == 'SHORT':
                # Calculate profit/loss from short position
                pnl = (self.entry_price - current_price) * abs(self.position_size)
                self.cash_balance += pnl
                self.total_commission += abs(pnl) * 0.001  # 0.1% commission
                reward = pnl / self.config.initial_balance  # Normalize reward
                self.state.winning_trades += 1 if pnl > 0 else 0
                self.cash_balance -= self.total_commission  # Deduct commission
            
            # Open long position (10% of portfolio)
            position_value = self.cash_balance * 0.1
            self.position_type = 'LONG'
            self.entry_price = current_price
            self.position_size = position_value / current_price
            trade_executed = True
            
        elif trading_action == TradingAction.SELL and self.position_type != 'SHORT':
            # Close existing long position if any
            if self.position_type == 'LONG':
                # Calculate profit/loss from long position
                pnl = (current_price - self.entry_price) * self.position_size
                self.cash_balance += pnl
                self.total_commission += abs(pnl) * 0.001  # 0.1% commission
                reward = pnl / self.config.initial_balance  # Normalize reward
                self.state.winning_trades += 1 if pnl > 0 else 0
                self.cash_balance -= self.total_commission  # Deduct commission
            
            # Open short position (10% of portfolio)
            position_value = self.cash_balance * 0.1
            self.position_type = 'SHORT'
            self.entry_price = current_price
            self.position_size = -position_value / current_price  # Negative for short
            trade_executed = True
            
        elif trading_action == TradingAction.HOLD:
            # No trade executed, just hold position
            pass
        
        # Calculate unrealized PnL for current position
        unrealized_pnl = 0.0
        if self.position_type == 'LONG':
            unrealized_pnl = (current_price - self.entry_price) * self.position_size
        elif self.position_type == 'SHORT':
            unrealized_pnl = (self.entry_price - current_price) * abs(self.position_size)
        
        # Calculate total portfolio value
        portfolio_value = self.cash_balance + unrealized_pnl
        
        # Update trade statistics
        if trade_executed:
            self.state.total_trades += 1
        
        # Move to next data point
        self.data_index += 1
        
        # Create observation for next step using real data
        observation = self._create_real_observation()
        
        # Check termination
        self.state.current_step += 1
        terminated = self.data_index >= len(self.historical_data) - 2  # Need at least 2 candles
        truncated = self.state.current_step >= self.config.max_steps_per_episode - 1
        
        # Info
        info = {
            'portfolio_value': portfolio_value,
            'position_size': self.position_size,
            'unrealized_pnl': unrealized_pnl,
            'execution_price': execution_price,
            'trade_executed': trade_executed,
            'episode_step': self.state.current_step
        }
        
        # Log trade details if executed
        if trade_executed:
            logger.info(f"EP{self.state.current_step}-STEP{self.state.current_step}: {trading_action.name} "
                       f"@ {execution_price:.2f} | Reward: {reward:.4f} | Portfolio: {portfolio_value:.2f}")
        
        return observation, reward, terminated, truncated, info
    
    def reset(self, *, seed=None, options=None):
        """Reset environment to initial state"""
        super().reset(seed=seed, options=options)
        self.data_index = 0
        self.entry_price = 0.0
        self.position_type = None
        self.cash_balance = self.config.initial_balance
        self.position_size = 0.0
        self.total_commission = 0.0
        self.total_pnl = 0.0
        return self._create_real_observation(), {}
    
    def _create_real_observation(self):
        """Create real observation from market data without RSI and volume"""
        import numpy as np
        
        # Get current candle
        current_candle = self._get_current_candle()
        if not current_candle:
            # Return default observation if no data
            return np.array([0.5] * 9, dtype=np.float32)  # Reduced from 11 to 9 features
        
        # Extract real features
        current_price = current_candle['close']
        open_price = current_candle['open']
        high_price = current_candle['high']
        low_price = current_candle['low']
        
        # Calculate price-based features
        price_change = (current_price - open_price) / open_price if open_price != 0 else 0
        body_size = abs(current_price - open_price) / (high_price - low_price) if (high_price - low_price) != 0 else 0
        
        # Position-based features
        position_size_normalized = max(-1.0, min(1.0, self.position_size / (self.config.initial_balance / current_price))) if current_price != 0 else 0.0
        unrealized_pnl = 0.0
        if self.position_type == 'LONG':
            unrealized_pnl = (current_price - self.entry_price) * self.position_size
        elif self.position_type == 'SHORT':
            unrealized_pnl = (self.entry_price - current_price) * abs(self.position_size)
        unrealized_pnl_normalized = max(-1.0, min(1.0, unrealized_pnl / self.config.initial_balance))
        
        # Available capital (0-1 range)
        available_capital = max(0.0, min(1.0, self.cash_balance / self.config.initial_balance))
        
        # Current price normalized (using initial price for scaling)
        current_price_normalized = current_price / self.initial_price if self.initial_price != 0 else 1.0
        
        # Market sentiment (simplified as price trend)
        if self.data_index > 5:
            start_idx = max(0, self.data_index - 5)
            past_price = self.historical_data[start_idx]['close']
            market_sentiment = (current_price - past_price) / past_price if past_price != 0 else 0
            market_sentiment = max(-1.0, min(1.0, market_sentiment))  # Clamp to -1 to 1
            # Normalize to 0-1 range
            market_sentiment = (market_sentiment + 1.0) / 2.0
        else:
            market_sentiment = 0.5
        
        # Volatility (simplified as price range)
        price_range = (high_price - low_price) / current_price if current_price != 0 else 0
        volatility = min(price_range * 10, 1.0)  # Scale and cap volatility
        
        # Create observation array WITHOUT RSI and volume
        # Reduced from 11 to 9 features by removing RSI and volume
        observation = np.array([
            abs(price_change) * 2,  # pattern_confidence (0-1)
            abs(price_change) * 2,  # signal_strength (0-1)
            0.5,  # adx_value (normalized) - using fixed value as we don't calculate ADX
            current_price_normalized,  # current_price (normalized)
            (position_size_normalized + 1.0) / 2.0,  # position_size (normalized to 0-1)
            (unrealized_pnl_normalized + 1.0) / 2.0,  # unrealized_pnl (normalized to 0-1)
            available_capital,  # available_capital (normalized)
            market_sentiment,  # market_sentiment (0-1)
            volatility   # volatility (0-1)
        ], dtype=np.float32)
        
        # Ensure all values are in valid range [0, 1]
        observation = np.clip(observation, 0.0, 1.0)
        
        return observation


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run RL training with real Zerodha data and trade tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--symbol',
        default='RELIANCE',
        help='Stock symbol to train (default: RELIANCE)'
    )
    
    parser.add_argument(
        '--days',
        type=int,
        default=30,  # Increased default to 30 days to ensure we get data
        help='Number of days of historical data to use (default: 30)'
    )
    
    parser.add_argument(
        '--episodes',
        type=int,
        default=5,  # Reduced default episodes for faster testing
        help='Number of training episodes (default: 5)'
    )
    
    args = parser.parse_args()
    
    try:
        # Create trainer
        trainer = RealDataRLTrainer(args.symbol)
        
        # Run training
        success = await trainer.train_with_real_data(
            days=args.days,
            episodes=args.episodes
        )
        
        if success:
            # Retrain based on results
            await trainer.retrain_based_on_results()
            logger.info("RL training with real data completed successfully!")
            return 0
        else:
            logger.error("RL training with real data failed!")
            return 1
        
    except KeyboardInterrupt:
        print("\nTraining cancelled by user")
        return 130
    except Exception as e:
        logger.error(f"Training failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
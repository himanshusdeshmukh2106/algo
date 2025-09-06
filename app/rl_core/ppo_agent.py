"""
PPO Agent Configuration and Management

This module implements the PPO agent using stable-baselines3 with the specified
hyperparameters for the NIFTY 50 trading system. The agent learns optimal
trading decisions based on strategy intelligence and market context.
"""

import os
import asyncio
import torch
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv
from stable_baselines3.common.callbacks import BaseCallback, EvalCallback, CheckpointCallback
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.logger import configure

from app.core.logging import get_logger
from app.core.config import settings

from .base_types import TrainingConfig, ModelMetadata, EnvironmentConfig
from .trading_environment import TradingEnvironment

logger = get_logger(__name__)


class TradingCallback(BaseCallback):
    """
    Custom callback for monitoring trading performance during training.
    Tracks AI decisions, strategy alignment, and trading metrics.
    """
    
    def __init__(self, log_freq: int = 1000, verbose: int = 0):
        super().__init__(verbose)
        self.log_freq = log_freq
        self.episode_rewards = []
        self.episode_lengths = []
        self.trading_metrics = []
    
    def _on_step(self) -> bool:
        """Called at each step of training"""
        # Log training progress
        if self.n_calls % self.log_freq == 0:
            self._log_training_progress()
        
        return True
    
    def _on_rollout_end(self) -> None:
        """Called at the end of each rollout"""
        # Collect episode statistics
        if len(self.locals.get('episode_rewards', [])) > 0:
            self.episode_rewards.extend(self.locals['episode_rewards'])
            self.episode_lengths.extend(self.locals['episode_lengths'])
    
    def _log_training_progress(self):
        """Log current training progress"""
        if len(self.episode_rewards) > 0:
            mean_reward = sum(self.episode_rewards[-10:]) / min(10, len(self.episode_rewards)) if self.episode_rewards else 0
            mean_length = sum(self.episode_lengths[-10:]) / min(10, len(self.episode_lengths)) if self.episode_lengths else 0
            
            logger.info(f"Training progress - Steps: {self.n_calls}, "
                       f"Mean reward (last 10): {mean_reward:.3f}, "
                       f"Mean length (last 10): {mean_length:.1f}")


class PPOTradingAgent:
    """
    PPO agent configured specifically for trading decision making.
    Uses strategy intelligence as features to make optimal BUY/SELL/HOLD decisions.
    """
    
    def __init__(self, 
                 symbol: str,
                 training_config: TrainingConfig = None,
                 environment_config: EnvironmentConfig = None):
        """
        Initialize PPO trading agent.
        
        Args:
            symbol: Stock symbol to trade
            training_config: PPO training configuration
            environment_config: Trading environment configuration
        """
        self.symbol = symbol
        self.training_config = training_config or TrainingConfig()
        self.environment_config = environment_config or EnvironmentConfig()
        
        # PPO model (will be initialized when created)
        self.model: Optional[PPO] = None
        
        # Training environment
        self.env: Optional[TradingEnvironment] = None
        
        # Model directory for saving/loading
        self.model_dir = os.path.join(settings.rl.model_storage_path_full, "rl_models")
        os.makedirs(self.model_dir, exist_ok=True)
        
        # Training session tracking
        self.current_session_id: Optional[str] = None
        self.training_callbacks: List[BaseCallback] = []
    
    async def create_environment_async(self, training_mode: str = "historical") -> TradingEnvironment:
        """
        Create trading environment for the agent (async version).
        
        Args:
            training_mode: "historical", "paper", or "live"
            
        Returns:
            Configured trading environment
        """
        env = TradingEnvironment(
            symbol=self.symbol,
            config=self.environment_config,
            training_mode=training_mode
        )
        
        # Initialize environment with historical data if needed
        if training_mode == "historical":
            await env.initialize_environment()
        
        return env
    
    def create_environment(self, training_mode: str = "historical") -> TradingEnvironment:
        """
        Create trading environment for the agent.
        
        Args:
            training_mode: "historical", "paper", or "live"
            
        Returns:
            Configured trading environment
        """
        env = TradingEnvironment(
            symbol=self.symbol,
            config=self.environment_config,
            training_mode=training_mode
        )
        
        # Initialize environment with historical data if needed
        if training_mode == "historical":
            # Use asyncio.run only when not in an async context
            try:
                # Try to get the current event loop
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If we're in a running loop, we can't use asyncio.run
                    # In this case, the environment should be initialized elsewhere
                    pass
                else:
                    # If no running loop, we can use asyncio.run
                    asyncio.run(env.initialize_environment())
            except RuntimeError:
                # If no event loop is set, we can use asyncio.run
                asyncio.run(env.initialize_environment())
        
        return env
    
    def create_model(self, 
                    environment: TradingEnvironment = None,
                    load_path: Optional[str] = None) -> PPO:
        """
        Create PPO model with specified hyperparameters.
        
        Args:
            environment: Trading environment for the model
            load_path: Path to load existing model from
            
        Returns:
            Configured PPO model
        """
        if environment is None:
            environment = self.create_environment()
        
        if load_path and os.path.exists(load_path):
            # Load existing model
            logger.info(f"Loading PPO model from {load_path}")
            model = PPO.load(load_path, env=environment)
        else:
            # Create new model with specified hyperparameters
            logger.info("Creating new PPO model with trading-optimized hyperparameters")
            
            # Network architecture for trading decisions
            policy_kwargs = {
                "net_arch": self.training_config.net_arch,  # [256, 128, 64]
                "activation_fn": torch.nn.ReLU,
                "ortho_init": False  # Better for financial data
            }
            
            model = PPO(
                policy="MlpPolicy",
                env=environment,
                learning_rate=self.training_config.learning_rate,  # 3e-4
                n_steps=self.training_config.n_steps,  # 2048
                batch_size=self.training_config.batch_size,  # 64
                n_epochs=10,  # Default for PPO
                gamma=self.training_config.gamma,  # 0.99
                gae_lambda=self.training_config.gae_lambda,  # 0.95
                clip_range=self.training_config.clip_range,  # 0.2
                vf_coef=self.training_config.vf_coef,  # 0.5
                ent_coef=self.training_config.ent_coef,  # 0.01
                policy_kwargs=policy_kwargs,
                verbose=1,
                tensorboard_log=os.path.join(self.model_dir, "tensorboard")
            )
        
        self.model = model
        self.env = environment
        return model
    
    async def create_model_async(self, 
                                environment: TradingEnvironment = None,
                                load_path: Optional[str] = None) -> PPO:
        """
        Create PPO model with specified hyperparameters (async version).
        
        Args:
            environment: Trading environment for the model
            load_path: Path to load existing model from
            
        Returns:
            Configured PPO model
        """
        if environment is None:
            environment = await self.create_environment_async()
        
        if load_path and os.path.exists(load_path):
            # Load existing model
            logger.info(f"Loading PPO model from {load_path}")
            model = PPO.load(load_path, env=environment)
        else:
            # Create new model with specified hyperparameters
            logger.info("Creating new PPO model with trading-optimized hyperparameters")
            
            # Network architecture for trading decisions
            policy_kwargs = {
                "net_arch": self.training_config.net_arch,  # [256, 128, 64]
                "activation_fn": torch.nn.ReLU,
                "ortho_init": False  # Better for financial data
            }
            
            model = PPO(
                policy="MlpPolicy",
                env=environment,
                learning_rate=self.training_config.learning_rate,  # 3e-4
                n_steps=self.training_config.n_steps,  # 2048
                batch_size=self.training_config.batch_size,  # 64
                n_epochs=10,  # Default for PPO
                gamma=self.training_config.gamma,  # 0.99
                gae_lambda=self.training_config.gae_lambda,  # 0.95
                clip_range=self.training_config.clip_range,  # 0.2
                vf_coef=self.training_config.vf_coef,  # 0.5
                ent_coef=self.training_config.ent_coef,  # 0.01
                policy_kwargs=policy_kwargs,
                verbose=1,
                tensorboard_log=os.path.join(self.model_dir, "tensorboard")
            )
        
        self.model = model
        self.env = environment
        return model
    
    def setup_training_callbacks(self, 
                                eval_env: TradingEnvironment = None,
                                save_path: str = None) -> List[BaseCallback]:
        """
        Setup callbacks for training monitoring and model saving.
        
        Args:
            eval_env: Environment for evaluation during training
            save_path: Path to save model checkpoints
            
        Returns:
            List of configured callbacks
        """
        callbacks = []
        
        # Custom trading callback
        trading_callback = TradingCallback(log_freq=1000)
        callbacks.append(trading_callback)
        
        # Evaluation callback
        if eval_env is not None:
            eval_callback = EvalCallback(
                eval_env=eval_env,
                best_model_save_path=save_path or os.path.join(self.model_dir, f"best_{self.symbol}"),
                log_path=os.path.join(self.model_dir, "eval_logs"),
                eval_freq=self.training_config.eval_freq,  # 5000
                deterministic=True,
                render=False,
                verbose=1
            )
            callbacks.append(eval_callback)
        
        # Checkpoint callback
        checkpoint_callback = CheckpointCallback(
            save_freq=self.training_config.save_freq,  # 10000
            save_path=save_path or os.path.join(self.model_dir, "checkpoints"),
            name_prefix=f"ppo_{self.symbol}"
        )
        callbacks.append(checkpoint_callback)
        
        self.training_callbacks = callbacks
        return callbacks
    
    async def train_async(self, 
                         total_timesteps: int = None,
                         eval_environment: TradingEnvironment = None,
                         session_id: str = None) -> Dict[str, Any]:
        """
        Train the PPO agent on trading decisions (async version).
        
        Args:
            total_timesteps: Total training timesteps
            eval_environment: Environment for evaluation
            session_id: Training session identifier
            
        Returns:
            Training results and metrics
        """
        try:
            total_timesteps = total_timesteps or self.training_config.total_timesteps
            self.current_session_id = session_id or f"training_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            logger.info(f"Starting PPO training for {self.symbol} - Session: {self.current_session_id}")
            logger.info(f"Training parameters: {total_timesteps} timesteps, "
                       f"LR: {self.training_config.learning_rate}, "
                       f"Batch size: {self.training_config.batch_size}")
            
            # Create model if not exists
            if self.model is None:
                await self.create_model_async()
            
            # Setup callbacks
            save_path = os.path.join(self.model_dir, self.current_session_id)
            callbacks = self.setup_training_callbacks(eval_environment, save_path)
            
            # Configure tensorboard logging
            tensorboard_log = os.path.join(self.model_dir, "tensorboard", self.current_session_id)
            self.model.set_logger(configure(tensorboard_log, ["stdout", "tensorboard"]))
            
            # Start training
            start_time = datetime.now()
            self.model.learn(
                total_timesteps=total_timesteps,
                callback=callbacks,
                progress_bar=True,
                reset_num_timesteps=False  # Continue from previous training
            )
            end_time = datetime.now()
            
            # Save final model
            final_model_path = os.path.join(save_path, "final_model")
            self.model.save(final_model_path)
            
            # Collect training results
            training_duration = (end_time - start_time).total_seconds()
            training_results = {
                'session_id': self.current_session_id,
                'symbol': self.symbol,
                'total_timesteps': total_timesteps,
                'training_duration_seconds': training_duration,
                'final_model_path': final_model_path,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'training_config': {
                    'learning_rate': self.training_config.learning_rate,
                    'batch_size': self.training_config.batch_size,
                    'n_steps': self.training_config.n_steps,
                    'gamma': self.training_config.gamma
                }
            }
            
            # Add callback metrics if available
            if self.training_callbacks:
                trading_callback = next((cb for cb in self.training_callbacks if isinstance(cb, TradingCallback)), None)
                if trading_callback and len(trading_callback.episode_rewards) > 0:
                    training_results.update({
                        'episode_rewards': trading_callback.episode_rewards[-10:],  # Last 10 episodes
                        'mean_reward': sum(trading_callback.episode_rewards[-10:]) / min(10, len(trading_callback.episode_rewards)),
                        'total_episodes': len(trading_callback.episode_rewards)
                    })
            
            logger.info(f"Training completed for {self.symbol} - Duration: {training_duration:.1f}s")
            return training_results
        
        except Exception as e:
            logger.error(f"PPO training failed for {self.symbol}", error=str(e))
            return {
                'session_id': self.current_session_id,
                'symbol': self.symbol,
                'error': str(e),
                'status': 'failed'
            }
    
    def train(self, 
             total_timesteps: int = None,
             eval_environment: TradingEnvironment = None,
             session_id: str = None) -> Dict[str, Any]:
        """
        Train the PPO agent on trading decisions.
        
        Args:
            total_timesteps: Total training timesteps
            eval_environment: Environment for evaluation
            session_id: Training session identifier
            
        Returns:
            Training results and metrics
        """
        try:
            total_timesteps = total_timesteps or self.training_config.total_timesteps
            self.current_session_id = session_id or f"training_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            logger.info(f"Starting PPO training for {self.symbol} - Session: {self.current_session_id}")
            logger.info(f"Training parameters: {total_timesteps} timesteps, "
                       f"LR: {self.training_config.learning_rate}, "
                       f"Batch size: {self.training_config.batch_size}")
            
            # Create model if not exists
            if self.model is None:
                self.create_model()
            
            # Setup callbacks
            save_path = os.path.join(self.model_dir, self.current_session_id)
            callbacks = self.setup_training_callbacks(eval_environment, save_path)
            
            # Configure tensorboard logging
            tensorboard_log = os.path.join(self.model_dir, "tensorboard", self.current_session_id)
            self.model.set_logger(configure(tensorboard_log, ["stdout", "tensorboard"]))
            
            # Start training
            start_time = datetime.now()
            self.model.learn(
                total_timesteps=total_timesteps,
                callback=callbacks,
                progress_bar=True,
                reset_num_timesteps=False  # Continue from previous training
            )
            end_time = datetime.now()
            
            # Save final model
            final_model_path = os.path.join(save_path, "final_model")
            self.model.save(final_model_path)
            
            # Collect training results
            training_duration = (end_time - start_time).total_seconds()
            training_results = {
                'session_id': self.current_session_id,
                'symbol': self.symbol,
                'total_timesteps': total_timesteps,
                'training_duration_seconds': training_duration,
                'final_model_path': final_model_path,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'training_config': {
                    'learning_rate': self.training_config.learning_rate,
                    'batch_size': self.training_config.batch_size,
                    'n_steps': self.training_config.n_steps,
                    'gamma': self.training_config.gamma
                }
            }
            
            # Add callback metrics if available
            if self.training_callbacks:
                trading_callback = next((cb for cb in self.training_callbacks if isinstance(cb, TradingCallback)), None)
                if trading_callback and len(trading_callback.episode_rewards) > 0:
                    training_results.update({
                        'episode_rewards': trading_callback.episode_rewards[-10:],  # Last 10 episodes
                        'mean_reward': sum(trading_callback.episode_rewards[-10:]) / min(10, len(trading_callback.episode_rewards)),
                        'total_episodes': len(trading_callback.episode_rewards)
                    })
            
            logger.info(f"Training completed for {self.symbol} - Duration: {training_duration:.1f}s")
            return training_results
        
        except Exception as e:
            logger.error(f"PPO training failed for {self.symbol}", error=str(e))
            return {
                'session_id': self.current_session_id,
                'symbol': self.symbol,
                'error': str(e),
                'status': 'failed'
            }
    
    def predict(self, observation, deterministic: bool = True) -> Tuple[int, Optional[float]]:
        """
        Make trading decision prediction.
        
        Args:
            observation: Current market observation
            deterministic: Whether to use deterministic prediction
            
        Returns:
            Tuple of (action, confidence) where action is 0=HOLD, 1=BUY, 2=SELL
        """
        try:
            if self.model is None:
                raise ValueError("Model not initialized. Call create_model() first.")
            
            action, _ = self.model.predict(observation, deterministic=deterministic)
            
            # Get action probabilities for confidence estimation
            if hasattr(self.model.policy, 'predict_values'):
                try:
                    action_probs = self.model.policy.get_distribution(observation).distribution.probs
                    confidence = float(torch.max(action_probs))
                except:
                    confidence = None
            else:
                confidence = None
            
            return int(action), confidence
        
        except Exception as e:
            logger.error(f"PPO prediction failed for {self.symbol}", error=str(e))
            return 0, 0.0  # Default to HOLD with zero confidence
    
    def evaluate(self, 
                eval_env: TradingEnvironment,
                n_eval_episodes: int = 10,
                deterministic: bool = True) -> Dict[str, float]:
        """
        Evaluate model performance on evaluation environment.
        
        Args:
            eval_env: Environment for evaluation
            n_eval_episodes: Number of episodes to evaluate
            deterministic: Whether to use deterministic actions
            
        Returns:
            Evaluation metrics
        """
        try:
            if self.model is None:
                raise ValueError("Model not initialized")
            
            logger.info(f"Evaluating PPO model for {self.symbol} - {n_eval_episodes} episodes")
            
            episode_rewards = []
            episode_lengths = []
            total_trades = []
            win_rates = []
            
            for episode in range(n_eval_episodes):
                obs, info = eval_env.reset()
                episode_reward = 0
                episode_length = 0
                done = False
                
                while not done:
                    action, _ = self.predict(obs, deterministic=deterministic)
                    obs, reward, terminated, truncated, info = eval_env.step(action)
                    
                    episode_reward += reward
                    episode_length += 1
                    done = terminated or truncated
                
                episode_rewards.append(episode_reward)
                episode_lengths.append(episode_length)
                
                # Extract trading metrics from final info
                if 'total_trades' in info:
                    total_trades.append(info['total_trades'])
                if 'win_rate' in info:
                    win_rates.append(info['win_rate'])
            
            # Calculate evaluation metrics
            metrics = {
                'mean_reward': sum(episode_rewards) / len(episode_rewards) if episode_rewards else 0,
                'std_reward': (sum((r - sum(episode_rewards) / len(episode_rewards))**2 for r in episode_rewards) / len(episode_rewards))**0.5 if episode_rewards else 0,
                'mean_episode_length': sum(episode_lengths) / len(episode_lengths) if episode_lengths else 0,
                'total_episodes': n_eval_episodes
            }
            
            if total_trades:
                metrics['mean_trades_per_episode'] = sum(total_trades) / len(total_trades)
            if win_rates:
                metrics['mean_win_rate'] = sum(win_rates) / len(win_rates)
            
            logger.info(f"Evaluation completed for {self.symbol} - Mean reward: {metrics['mean_reward']:.3f}")
            return metrics
        
        except Exception as e:
            logger.error(f"PPO evaluation failed for {self.symbol}", error=str(e))
            return {'error': str(e)}
    
    def save_model(self, save_path: str, metadata: ModelMetadata = None) -> str:
        """
        Save model with metadata.
        
        Args:
            save_path: Path to save the model
            metadata: Model metadata to save
            
        Returns:
            Path where model was saved
        """
        try:
            if self.model is None:
                raise ValueError("No model to save")
            
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            
            # Save the model
            self.model.save(save_path)
            
            # Save metadata if provided
            if metadata:
                metadata_path = save_path + "_metadata.json"
                import json
                with open(metadata_path, 'w') as f:
                    json.dump(metadata.to_dict(), f, indent=2)
            
            logger.info(f"Model saved to {save_path}")
            return save_path
        
        except Exception as e:
            logger.error(f"Failed to save model for {self.symbol}", error=str(e))
            raise e
    
    def load_model(self, load_path: str) -> PPO:
        """
        Load model from path.
        
        Args:
            load_path: Path to load model from
            
        Returns:
            Loaded PPO model
        """
        try:
            if not os.path.exists(load_path + ".zip"):  # stable-baselines3 adds .zip extension
                raise FileNotFoundError(f"Model not found at {load_path}")
            
            # Create environment for model loading
            if self.env is None:
                self.env = self.create_environment()
            
            # Load model
            self.model = PPO.load(load_path, env=self.env)
            
            logger.info(f"Model loaded from {load_path}")
            return self.model
        
        except Exception as e:
            logger.error(f"Failed to load model for {self.symbol}", error=str(e))
            raise e
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the current model"""
        if self.model is None:
            return {'status': 'not_initialized'}
        
        return {
            'status': 'initialized',
            'symbol': self.symbol,
            'policy_class': str(self.model.policy.__class__.__name__),
            'learning_rate': self.model.learning_rate,
            'n_steps': self.model.n_steps,
            'batch_size': self.model.batch_size,
            'gamma': self.model.gamma,
            'current_session_id': self.current_session_id,
            'observation_space': str(self.model.observation_space),
            'action_space': str(self.model.action_space)
        }
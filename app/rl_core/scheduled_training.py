"""
Scheduled RL Training Module

This module implements automated daily training of RL models using Zerodha historical data.
The training runs daily from 9:15 AM to 11:00 AM for each NIFTY 50 stock.
"""

import asyncio
import logging
from datetime import datetime, time, timedelta
from typing import List, Dict, Any
import schedule
import pytz

from app.core.config import settings
from app.core.logging import get_logger

from .ppo_agent import PPOTradingAgent
from .base_types import TrainingConfig, EnvironmentConfig
from .trading_environment import TradingEnvironment

logger = get_logger(__name__)


class ScheduledRLTrainer:
    """Manages scheduled RL training using Zerodha historical data"""
    
    def __init__(self):
        self.is_training_active = False
        self.current_training_symbol = None
        self.training_results = {}
        self.is_initialized = False
        
    async def initialize(self):
        """Initialize the scheduled trainer"""
        if not self.is_initialized:
            logger.info("Initializing Scheduled RL Trainer")
            self.is_initialized = True
            logger.info("Scheduled RL Trainer initialized")
    
    async def fetch_historical_data_for_symbol(self, symbol: str, days: int = 30) -> List[Dict[str, Any]]:
        """
        Fetch historical data for a symbol using Zerodha API
        
        Args:
            symbol: Stock symbol to fetch data for
            days: Number of days of historical data to fetch
            
        Returns:
            List of historical candle data
        """
        try:
            logger.info(f"Fetching historical data for {symbol} ({days} days)")
            
            # Import zerodha market data service here to avoid circular imports
            from app.services.zerodha_market_data import zerodha_market_data_service
            
            # Calculate date range
            to_date = datetime.now()
            from_date = to_date - timedelta(days=days)
            
            # Fetch historical data using Zerodha market data service
            # Convert days to minutes for the API call
            historical_data = await zerodha_market_data_service.fetch_historical_data(
                symbol, days * 24 * 60
            )
            
            logger.info(f"Fetched {len(historical_data)} candles for {symbol}")
            return historical_data
            
        except Exception as e:
            logger.error(f"Failed to fetch historical data for {symbol}", error=str(e))
            return []
    
    async def train_model_for_symbol(self, symbol: str) -> Dict[str, Any]:
        """
        Train RL model for a specific symbol using historical data
        
        Args:
            symbol: Stock symbol to train model for
            
        Returns:
            Training results dictionary
        """
        try:
            logger.info(f"Starting RL training for {symbol}")
            
            # Set training active flag
            self.is_training_active = True
            self.current_training_symbol = symbol
            
            # Create training configuration
            training_config = TrainingConfig(
                total_timesteps=settings.rl.TRAINING_TOTAL_TIMESTEPS,
                learning_rate=settings.rl.PPO_LEARNING_RATE,
                batch_size=settings.rl.PPO_BATCH_SIZE,
                n_steps=settings.rl.PPO_N_STEPS,
                gamma=settings.rl.PPO_GAMMA,
                gae_lambda=settings.rl.PPO_GAE_LAMBDA,
                clip_range=settings.rl.PPO_CLIP_RANGE,
                vf_coef=settings.rl.PPO_VF_COEF,
                ent_coef=settings.rl.PPO_ENT_COEF,
                net_arch=settings.rl.ppo_net_arch_list
            )
            
            # Create environment configuration
            env_config = EnvironmentConfig(
                initial_balance=settings.rl.ENV_INITIAL_BALANCE,
                max_position_size=settings.rl.ENV_MAX_POSITION_SIZE,
                transaction_cost=settings.rl.ENV_TRANSACTION_COST,
                max_steps_per_episode=settings.rl.ENV_MAX_STEPS_PER_EPISODE,
                strategy_alignment_weight=settings.rl.STRATEGY_ALIGNMENT_WEIGHT,
                risk_adjustment_weight=settings.rl.RISK_ADJUSTMENT_WEIGHT,
                transaction_efficiency_weight=settings.rl.TRANSACTION_EFFICIENCY_WEIGHT
            )
            
            # Create trading environment in historical mode
            environment = TradingEnvironment(
                symbol=symbol,
                config=env_config,
                training_mode="historical"
            )
            
            # Initialize environment with historical data
            await environment.initialize_environment()
            
            # Check if we have historical data
            if not environment.historical_candles:
                logger.warning(f"No historical data available for {symbol}, skipping training")
                return {"error": "No historical data available"}
            
            # Create PPO agent
            agent = PPOTradingAgent(
                symbol=symbol,
                training_config=training_config,
                environment_config=env_config
            )
            
            # Set the environment for the agent
            agent.env = environment
            
            # Create model for the agent using the environment
            await agent.create_model_async(environment=environment)
            
            # Create evaluation environment
            eval_environment = TradingEnvironment(
                symbol=symbol,
                config=env_config,
                training_mode="historical"
            )
            await eval_environment.initialize_environment()
            
            # Train the agent using the async version
            training_results = await agent.train_async(
                total_timesteps=settings.rl.TRAINING_TOTAL_TIMESTEPS,
                eval_environment=eval_environment
            )
            
            # Save training results
            self.training_results[symbol] = training_results
            
            logger.info(f"Completed RL training for {symbol}")
            return training_results
            
        except Exception as e:
            logger.error(f"Failed to train model for {symbol}", error=str(e))
            return {"error": str(e)}
        finally:
            self.is_training_active = False
            self.current_training_symbol = None
    
    async def train_all_nifty50_stocks(self):
        """Train RL models for all NIFTY 50 stocks"""
        try:
            logger.info("Starting daily training for all NIFTY 50 stocks")
            
            # Get NIFTY 50 symbols
            symbols = settings.nifty50_symbols_list
            
            # Train models for each symbol
            for symbol in symbols:
                try:
                    logger.info(f"Processing {symbol} ({symbols.index(symbol) + 1}/{len(symbols)})")
                    
                    # Fetch historical data
                    historical_data = await self.fetch_historical_data_for_symbol(symbol, days=30)
                    
                    if not historical_data:
                        logger.warning(f"No historical data for {symbol}, skipping training")
                        continue
                    
                    # Train model
                    results = await self.train_model_for_symbol(symbol)
                    
                    if "error" in results:
                        logger.error(f"Training failed for {symbol}: {results['error']}")
                    else:
                        logger.info(f"Successfully trained model for {symbol}")
                    
                    # Small delay between symbols to avoid overwhelming the API
                    await asyncio.sleep(2)
                    
                except Exception as e:
                    logger.error(f"Error processing {symbol}", error=str(e))
                    continue
            
            logger.info("Completed daily training for all NIFTY 50 stocks")
            
        except Exception as e:
            logger.error("Failed to complete daily training for all stocks", error=str(e))
    
    def is_training_time(self) -> bool:
        """
        Check if current time is within training window (9:15 AM - 11:00 AM IST)
        
        Returns:
            True if current time is within training window, False otherwise
        """
        try:
            # Get current time in IST
            ist = pytz.timezone('Asia/Kolkata')
            current_time = datetime.now(ist).time()
            
            # Training window: 9:15 AM to 11:00 AM IST
            start_time = time(9, 15)
            end_time = time(11, 0)
            
            return start_time <= current_time <= end_time
            
        except Exception as e:
            logger.error("Failed to check training time", error=str(e))
            return False
    
    async def run_scheduled_training(self):
        """Run scheduled training if it's the right time"""
        try:
            # Initialize if not already done
            await self.initialize()
            
            if not self.is_training_time():
                logger.debug("Not training time, skipping scheduled training")
                return
            
            if self.is_training_active:
                logger.info(f"Training already active for {self.current_training_symbol}, skipping")
                return
            
            logger.info("Starting scheduled training")
            await self.train_all_nifty50_stocks()
            
        except Exception as e:
            logger.error("Scheduled training failed", error=str(e))
    
    def start_training_scheduler(self):
        """Start the training scheduler"""
        try:
            logger.info("Starting RL training scheduler")
            
            # Schedule training to run every minute during training hours
            schedule.every().minute.do(lambda: asyncio.create_task(self.run_scheduled_training()))
            
            # Start scheduler loop
            async def scheduler_loop():
                while True:
                    schedule.run_pending()
                    await asyncio.sleep(1)
            
            # Run scheduler in background
            asyncio.create_task(scheduler_loop())
            
            logger.info("RL training scheduler started")
            
        except Exception as e:
            logger.error("Failed to start training scheduler", error=str(e))


# Global scheduled trainer instance
scheduled_rl_trainer = ScheduledRLTrainer()
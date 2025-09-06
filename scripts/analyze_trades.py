#!/usr/bin/env python3
"""
Script to analyze trades taken during RL training
"""

import asyncio
import sys
from pathlib import Path
import json

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import setup_logging
from app.services.zerodha_integration import zerodha_integration
from app.rl_core.scheduled_training import scheduled_rl_trainer
from app.rl_core.trading_environment import TradingEnvironment
from app.rl_core.ppo_agent import PPOTradingAgent
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig

# Setup logging
setup_logging(settings.LOG_LEVEL)

async def analyze_trades():
    """Analyze trades taken during training"""
    print("🔍 Analyzing Trades Taken During RL Training")
    print("=" * 50)
    
    try:
        # Initialize Zerodha integration
        print("Initializing Zerodha integration...")
        if settings.zerodha_credentials_configured:
            success = await zerodha_integration.initialize()
            if success:
                print("✅ Zerodha integration initialized successfully")
            else:
                print("⚠️ Zerodha integration initialization failed")
                return False
        else:
            print("⚠️ Zerodha credentials not configured - running in demo mode")
        
        # Test with one symbol
        test_symbol = settings.nifty50_symbols_list[0]  # Use first symbol for testing
        print(f"\nAnalyzing trades for {test_symbol}...")
        
        # Create environment to see trade details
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
            symbol=test_symbol,
            config=env_config,
            training_mode="historical"
        )
        
        # Initialize environment with historical data
        await environment.initialize_environment()
        
        print(f"✅ Loaded {len(environment.historical_candles)} historical candles for {test_symbol}")
        
        # Run a short training session to capture trades
        print(f"\nRunning short training session to capture trades...")
        
        # Create training configuration
        training_config = TrainingConfig(
            total_timesteps=2000,  # Short training for analysis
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
        
        # Create PPO agent
        agent = PPOTradingAgent(
            symbol=test_symbol,
            training_config=training_config,
            environment_config=env_config
        )
        
        # Set the environment for the agent
        agent.env = environment
        
        # Create model for the agent using the environment
        await agent.create_model_async(environment=environment)
        
        # Create evaluation environment
        eval_environment = TradingEnvironment(
            symbol=test_symbol,
            config=env_config,
            training_mode="historical"
        )
        await eval_environment.initialize_environment()
        
        # Train the agent and capture detailed results
        training_results = await agent.train_async(
            total_timesteps=2000,
            eval_environment=eval_environment
        )
        
        if "error" in training_results:
            print(f"❌ Training failed: {training_results['error']}")
            return False
        
        print(f"✅ Training completed successfully")
        print(f"   Total timesteps: {training_results.get('total_timesteps', 'N/A')}")
        print(f"   Training duration: {training_results.get('training_duration_seconds', 'N/A'):.2f} seconds")
        
        # Fix the formatting issue for mean_reward
        mean_reward = training_results.get('mean_reward', 'N/A')
        if isinstance(mean_reward, (int, float)):
            print(f"   Mean reward: {mean_reward:.4f}")
        else:
            print(f"   Mean reward: {mean_reward}")
            
        print(f"   Total episodes: {training_results.get('total_episodes', 'N/A')}")
        
        # Show environment state after training
        print(f"\n📊 Environment State After Training:")
        print(f"   Portfolio value: {environment.state.portfolio_value:.2f}")
        print(f"   Position size: {environment.state.position_size:.4f}")
        print(f"   Available capital: {environment.state.available_capital:.2f}")
        print(f"   Total trades: {environment.state.total_trades}")
        print(f"   Winning trades: {environment.state.winning_trades}")
        print(f"   Win rate: {environment.state.winning_trades/max(1, environment.state.total_trades)*100:.2f}%")
        
        # Show episode actions
        if environment.episode_actions:
            print(f"\n📋 Episode Actions (last 20):")
            action_names = {0: "HOLD", 1: "BUY", 2: "SELL"}
            for i, action in enumerate(environment.episode_actions[-20:]):
                step = len(environment.episode_actions) - 20 + i
                print(f"   Step {step}: {action_names.get(action, 'UNKNOWN')} (action {action})")
        
        # Show episode rewards
        if environment.episode_rewards:
            print(f"\n💰 Episode Rewards (last 10):")
            for i, reward in enumerate(environment.episode_rewards[-10:]):
                episode = len(environment.episode_rewards) - 10 + i
                print(f"   Episode {episode}: {reward:.4f}")
        
        # Show some historical data points
        if environment.historical_candles:
            print(f"\n📈 Historical Data Sample:")
            print(f"   First candle: {environment.historical_candles[0].timestamp} - "
                  f"Open: {environment.historical_candles[0].open}, "
                  f"Close: {environment.historical_candles[0].close}")
            print(f"   Last candle: {environment.historical_candles[-1].timestamp} - "
                  f"Open: {environment.historical_candles[-1].open}, "
                  f"Close: {environment.historical_candles[-1].close}")
        
        return True
        
    except Exception as e:
        print(f"❌ Analysis failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Starting Trade Analysis...")
    success = asyncio.run(analyze_trades())
    sys.exit(0 if success else 1)
"""
Reinforcement Learning Core Module

This module contains the core RL components for the NIFTY 50 algorithmic trading system.
It integrates PPO (Proximal Policy Optimization) with the existing strategy logic to make
intelligent trading decisions based on pattern detection and market conditions.

Key Components:
- TradingEnvironment: Gymnasium-based environment for RL training
- PPOAgent: Stable-baselines3 PPO agent configuration
- StrategyIntelligence: Feature extraction from existing strategy logic
- FeaturePipeline: Data preprocessing and feature engineering
- ModelRegistry: Model lifecycle management
- PerformanceMonitor: Trading performance and strategy alignment tracking

Quick Start:
    # Basic usage for feature extraction
    from app.rl_core import strategy_intelligence, feature_pipeline
    
    # Extract strategy features
    strategy_features = await strategy_intelligence.extract_core_strategy_features('RELIANCE')
    
    # Get complete observation
    observation = await feature_pipeline.extract_features('RELIANCE')
    
    # Create and train RL agent
    from app.rl_core.ppo_agent import PPOTradingAgent
    from app.rl_core.base_types import TrainingConfig, EnvironmentConfig
    
    agent = PPOTradingAgent(
        symbol='RELIANCE',
        training_config=TrainingConfig(),
        environment_config=EnvironmentConfig()
    )
    
    # Train the agent
    training_results = agent.train(total_timesteps=10000)

Architecture:
    The RL system operates as an intelligent decision layer on top of the existing
    strategy logic. The existing pattern detection and signal generation services
    provide high-quality features to the RL agent, which learns optimal timing
    and execution decisions.
    
    Flow: Market Data → Strategy Intelligence → RL Agent → Trading Decisions
"""

from .base_types import (
    TradingAction,
    MarketState,
    StrategyFeatures,
    MarketFeatures,
    PortfolioState,
    ObservationSpace,
    ActionResult,
    RewardComponents,
    EnvironmentConfig,
    TrainingConfig,
    ModelMetadata
)

from .interfaces import (
    IStrategyIntelligence,
    IRSIProcessor,
    IVolumeProcessor,
    IFeaturePipeline,
    IModelRegistry,
    IPerformanceMonitor,
    ITradingEnvironment,
    ITrainingManager
)

# Import concrete implementations
from .strategy_intelligence import strategy_intelligence
from .market_processors import rsi_processor, volume_processor
from .feature_pipeline import feature_pipeline
from .trading_environment import TradingEnvironment
from .ppo_agent import PPOTradingAgent

__version__ = "1.0.0"
__author__ = "NIFTY Trading System"

# Core RL module exports
__all__ = [
    # Data Types
    "TradingAction",
    "MarketState",
    "StrategyFeatures", 
    "MarketFeatures",
    "PortfolioState",
    "ObservationSpace",
    "ActionResult",
    "RewardComponents",
    "EnvironmentConfig",
    "TrainingConfig",
    "ModelMetadata",
    
    # Interfaces
    "IStrategyIntelligence",
    "IRSIProcessor",
    "IVolumeProcessor",
    "IFeaturePipeline",
    "IModelRegistry",
    "IPerformanceMonitor",
    "ITradingEnvironment",
    "ITrainingManager",
    
    # Concrete Implementations
    "strategy_intelligence",
    "rsi_processor",
    "volume_processor",
    "feature_pipeline",
    "TradingEnvironment",
    "PPOTradingAgent"
]

# Module metadata
RL_SYSTEM_INFO = {
    "version": __version__,
    "description": "Reinforcement Learning integration for NIFTY 50 algorithmic trading",
    "components": {
        "strategy_intelligence": "Extracts features from existing pattern detection",
        "market_processors": "RSI and Volume analysis for market context",
        "feature_pipeline": "Combines strategy and market features for RL", 
        "trading_environment": "Gymnasium-compatible environment for training",
        "ppo_agent": "PPO agent configuration and management"
    },
    "integration_points": [
        "app.services.pattern_detection",
        "app.services.signal_generator", 
        "app.services.indicator_manager",
        "app.services.data_manager"
    ]
}

def get_system_info():
    """Get information about the RL system"""
    return RL_SYSTEM_INFO

def validate_dependencies():
    """
    Validate that all required dependencies are available.
    
    Returns:
        dict: Validation results with status and missing dependencies
    """
    missing_deps = []
    
    try:
        import stable_baselines3
    except ImportError:
        missing_deps.append("stable-baselines3")
    
    try:
        import gymnasium
    except ImportError:
        missing_deps.append("gymnasium")
    
    try:
        import torch
    except ImportError:
        missing_deps.append("torch")
    
    try:
        import sklearn
    except ImportError:
        missing_deps.append("scikit-learn")
    
    return {
        "status": "valid" if not missing_deps else "invalid",
        "missing_dependencies": missing_deps,
        "required_dependencies": [
            "stable-baselines3>=2.2.1",
            "gymnasium>=0.29.1", 
            "torch>=2.0.0",
            "scikit-learn>=1.3.0",
            "joblib>=1.3.0"
        ]
    }
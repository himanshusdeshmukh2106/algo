"""
Interface definitions for RL system components

This module defines the abstract base classes and protocols that establish
the contracts between different components of the RL system. This ensures
loose coupling and makes the system easily testable and extensible.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from .base_types import (
    StrategyFeatures, 
    MarketFeatures, 
    PortfolioState,
    ObservationSpace,
    ActionResult,
    TradingAction,
    RewardComponents,
    ModelMetadata
)


class IStrategyIntelligence(ABC):
    """
    Interface for extracting strategy intelligence from existing pattern detection
    and signal generation services. This component transforms the existing strategy
    logic into features for the RL agent.
    """
    
    @abstractmethod
    async def extract_core_strategy_features(self, symbol: str) -> StrategyFeatures:
        """
        Extract core strategy features from pattern detection and signal generation.
        
        Args:
            symbol: Stock symbol to analyze
            
        Returns:
            StrategyFeatures with pattern detection and signal information
        """
        pass
    
    @abstractmethod
    async def get_signal_state(self, symbol: str) -> Dict[str, Any]:
        """
        Get current signal state from the existing signal generator.
        
        Args:
            symbol: Stock symbol to check
            
        Returns:
            Dictionary with current signal state and metadata
        """
        pass
    
    @abstractmethod
    async def get_pattern_confidence(self, symbol: str) -> float:
        """
        Get confidence score for current pattern detection.
        
        Args:
            symbol: Stock symbol to analyze
            
        Returns:
            Confidence score between 0 and 1
        """
        pass


class IRSIProcessor(ABC):
    """
    Interface for RSI calculation and momentum analysis.
    Provides essential market context for RL decision making.
    """
    
    @abstractmethod
    async def get_current_rsi(self, symbol: str) -> float:
        """
        Get current RSI value for momentum confirmation.
        
        Args:
            symbol: Stock symbol to analyze
            
        Returns:
            RSI value between 0 and 100
        """
        pass
    
    @abstractmethod
    def get_rsi_signal(self, rsi_value: float) -> str:
        """
        Get RSI-based signal (OVERSOLD/OVERBOUGHT/NEUTRAL).
        
        Args:
            rsi_value: Current RSI value
            
        Returns:
            Signal string indicating momentum state
        """
        pass
    
    @abstractmethod
    def is_oversold(self, rsi_value: float, threshold: float = 30.0) -> bool:
        """Check if RSI indicates oversold condition"""
        pass
    
    @abstractmethod
    def is_overbought(self, rsi_value: float, threshold: float = 70.0) -> bool:
        """Check if RSI indicates overbought condition"""
        pass


class IVolumeProcessor(ABC):
    """
    Interface for volume analysis and confirmation signals.
    Provides volume context for validating trading opportunities.
    """
    
    @abstractmethod
    async def get_volume_ratio(self, symbol: str) -> float:
        """
        Get current volume ratio vs average volume.
        
        Args:
            symbol: Stock symbol to analyze
            
        Returns:
            Volume ratio (current volume / average volume)
        """
        pass
    
    @abstractmethod
    async def get_average_volume(self, symbol: str, days: int = 20) -> float:
        """
        Get average volume for specified period.
        
        Args:
            symbol: Stock symbol to analyze
            days: Number of days for average calculation
            
        Returns:
            Average volume over specified period
        """
        pass
    
    @abstractmethod
    def get_volume_confirmation(self, volume_ratio: float) -> bool:
        """
        Check if current volume confirms trading signal.
        
        Args:
            volume_ratio: Current volume vs average
            
        Returns:
            True if volume confirms signal, False otherwise
        """
        pass
    
    @abstractmethod
    def is_volume_surge(self, volume_ratio: float, threshold: float = 2.0) -> bool:
        """Check if current volume represents a surge"""
        pass


class IFeaturePipeline(ABC):
    """
    Interface for feature engineering and data preprocessing pipeline.
    Combines strategy intelligence with essential market data.
    """
    
    @abstractmethod
    async def extract_features(self, symbol: str, timestamp: datetime) -> ObservationSpace:
        """
        Extract complete feature set for RL agent observation.
        
        Args:
            symbol: Stock symbol to analyze
            timestamp: Current timestamp
            
        Returns:
            ObservationSpace with all required features
        """
        pass
    
    @abstractmethod
    async def validate_features(self, observation: ObservationSpace) -> bool:
        """
        Validate feature completeness and quality.
        
        Args:
            observation: Observation space to validate
            
        Returns:
            True if features are valid, False otherwise
        """
        pass
    
    @abstractmethod
    def normalize_features(self, observation: ObservationSpace) -> ObservationSpace:
        """
        Normalize features for neural network input.
        
        Args:
            observation: Raw observation space
            
        Returns:
            Normalized observation space
        """
        pass


class IModelRegistry(ABC):
    """
    Interface for RL model lifecycle management.
    Handles model storage, versioning, and deployment.
    """
    
    @abstractmethod
    async def register_model(self, model_path: str, metadata: ModelMetadata) -> str:
        """
        Register a new trained model.
        
        Args:
            model_path: Path to the trained model file
            metadata: Model metadata and performance metrics
            
        Returns:
            Model version string
        """
        pass
    
    @abstractmethod
    async def load_model(self, version: str) -> Any:
        """
        Load a specific model version.
        
        Args:
            version: Model version to load
            
        Returns:
            Loaded model object
        """
        pass
    
    @abstractmethod
    async def get_active_model(self) -> Tuple[str, Any]:
        """
        Get currently active model.
        
        Returns:
            Tuple of (version, model_object)
        """
        pass
    
    @abstractmethod
    async def set_active_model(self, version: str) -> bool:
        """
        Set model as active for trading.
        
        Args:
            version: Model version to activate
            
        Returns:
            True if successfully activated, False otherwise
        """
        pass
    
    @abstractmethod
    async def list_models(self) -> List[ModelMetadata]:
        """
        List all registered models.
        
        Returns:
            List of model metadata
        """
        pass


class IPerformanceMonitor(ABC):
    """
    Interface for tracking AI trading performance and strategy alignment.
    Monitors decision quality and strategy signal utilization.
    """
    
    @abstractmethod
    async def track_decision(self, 
                           symbol: str,
                           timestamp: datetime,
                           strategy_signal: str,
                           ai_decision: TradingAction,
                           decision_confidence: float) -> None:
        """
        Track an AI trading decision.
        
        Args:
            symbol: Stock symbol
            timestamp: Decision timestamp
            strategy_signal: Original strategy signal
            ai_decision: AI's decision
            decision_confidence: Confidence in AI decision
        """
        pass
    
    @abstractmethod
    async def track_outcome(self, decision_id: str, outcome_pnl: float) -> None:
        """
        Track the outcome of a trading decision.
        
        Args:
            decision_id: ID of the tracked decision
            outcome_pnl: Profit/loss outcome
        """
        pass
    
    @abstractmethod
    async def calculate_strategy_alignment(self, 
                                         model_version: str,
                                         period_days: int = 30) -> float:
        """
        Calculate how well AI decisions align with high-confidence strategy signals.
        
        Args:
            model_version: Model to evaluate
            period_days: Period for calculation
            
        Returns:
            Alignment score between 0 and 1
        """
        pass
    
    @abstractmethod
    async def calculate_signal_utilization(self, 
                                          model_version: str,
                                          period_days: int = 30) -> float:
        """
        Calculate percentage of strategy signals acted upon by AI.
        
        Args:
            model_version: Model to evaluate
            period_days: Period for calculation
            
        Returns:
            Utilization rate between 0 and 1
        """
        pass
    
    @abstractmethod
    async def get_performance_metrics(self, 
                                    model_version: str,
                                    symbol: Optional[str] = None) -> Dict[str, float]:
        """
        Get comprehensive performance metrics for a model.
        
        Args:
            model_version: Model to evaluate
            symbol: Optional symbol filter
            
        Returns:
            Dictionary of performance metrics
        """
        pass


class ITradingEnvironment(ABC):
    """
    Interface for the RL trading environment.
    Defines the gymnasium-compatible environment for agent training.
    """
    
    @abstractmethod
    def reset(self) -> Tuple[ObservationSpace, Dict[str, Any]]:
        """
        Reset environment to initial state.
        
        Returns:
            Tuple of (initial_observation, info_dict)
        """
        pass
    
    @abstractmethod
    def step(self, action: int) -> Tuple[ObservationSpace, float, bool, bool, Dict[str, Any]]:
        """
        Execute one environment step.
        
        Args:
            action: Action to execute (0=HOLD, 1=BUY, 2=SELL)
            
        Returns:
            Tuple of (observation, reward, terminated, truncated, info)
        """
        pass
    
    @abstractmethod
    def get_observation(self) -> ObservationSpace:
        """Get current environment observation"""
        pass
    
    @abstractmethod
    def calculate_reward(self, action: TradingAction, result: ActionResult) -> RewardComponents:
        """
        Calculate reward components for the given action and result.
        
        Args:
            action: Action that was taken
            result: Result of executing the action
            
        Returns:
            RewardComponents with breakdown of reward calculation
        """
        pass


class ITrainingManager(ABC):
    """
    Interface for managing RL training sessions.
    Handles training orchestration and progress monitoring.
    """
    
    @abstractmethod
    async def start_training(self, 
                           config: 'TrainingConfig',
                           environment: ITradingEnvironment) -> str:
        """
        Start a new training session.
        
        Args:
            config: Training configuration
            environment: Trading environment for training
            
        Returns:
            Training session ID
        """
        pass
    
    @abstractmethod
    async def stop_training(self, session_id: str) -> bool:
        """
        Stop an active training session.
        
        Args:
            session_id: Session to stop
            
        Returns:
            True if stopped successfully, False otherwise
        """
        pass
    
    @abstractmethod
    async def get_training_progress(self, session_id: str) -> Dict[str, Any]:
        """
        Get training progress for a session.
        
        Args:
            session_id: Session to check
            
        Returns:
            Progress information dictionary
        """
        pass
    
    @abstractmethod
    async def evaluate_model(self, 
                           model_version: str,
                           evaluation_steps: int = 1000) -> Dict[str, float]:
        """
        Evaluate a trained model.
        
        Args:
            model_version: Model to evaluate
            evaluation_steps: Number of evaluation steps
            
        Returns:
            Evaluation metrics dictionary
        """
        pass
"""
Comprehensive Test Suite for RL Core Components

This module provides unit tests for the core RL components including
base types, interfaces, strategy intelligence, market processors,
and feature pipeline functionality.
"""

import pytest
import asyncio
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from decimal import Decimal

# Import RL components to test
try:
    from app.rl_core.base_types import (
        TradingAction, SignalType, StrategyFeatures, MarketFeatures,
        PortfolioState, ObservationSpace, RewardComponents, 
        TrainingConfig, ModelMetadata
    )
    from app.rl_core.strategy_intelligence import StrategyIntelligence
    from app.rl_core.market_processors import RSIProcessor, VolumeProcessor
    from app.rl_core.feature_pipeline import FeaturePipeline
    from app.rl_core.trading_environment import TradingEnvironment
    from app.rl_core.ppo_agent import PPOTradingAgent
    from app.rl_core.model_management import ModelRegistry, TrainingManager
    from app.rl_core.performance_monitor import PerformanceMonitor
    from app.rl_core.rl_integration_service import RLIntegrationService
    
    RL_COMPONENTS_AVAILABLE = True
except ImportError as e:
    RL_COMPONENTS_AVAILABLE = False
    pytest.skip(f"RL components not available: {e}", allow_module_level=True)

# Test constants
TEST_SYMBOL = "NIFTY50"
TEST_TIMESTAMP = datetime.now()


class TestBaseTypes:
    """Test cases for RL base types and data structures"""
    
    def test_trading_action_enum(self):
        """Test TradingAction enum values"""
        assert TradingAction.HOLD.value == 0
        assert TradingAction.BUY.value == 1
        assert TradingAction.SELL.value == 2
    
    def test_signal_type_enum(self):
        """Test SignalType enum values"""
        assert SignalType.HOLD.value == "HOLD"
        assert SignalType.BREAKOUT_LONG.value == "BREAKOUT_LONG"
        assert SignalType.BREAKOUT_SHORT.value == "BREAKOUT_SHORT"
        assert SignalType.REVERSAL_LONG.value == "REVERSAL_LONG"
        assert SignalType.REVERSAL_SHORT.value == "REVERSAL_SHORT"
    
    def test_strategy_features_creation(self):
        """Test StrategyFeatures data structure"""
        features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        assert features.pattern_detected is True
        assert features.pattern_confidence == 0.8
        assert features.signal_type == SignalType.BREAKOUT_LONG
        assert features.signal_strength == 0.9
        assert features.adx_value == 25.5
    
    def test_strategy_features_to_dict(self):
        """Test StrategyFeatures serialization"""
        features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        data = features.to_dict()
        
        assert data['pattern_detected'] is True
        assert data['pattern_confidence'] == 0.8
        assert data['signal_type'] == "BREAKOUT_LONG"
        assert data['signal_strength'] == 0.9
        assert data['adx_value'] == 25.5
    
    def test_market_features_creation(self):
        """Test MarketFeatures data structure"""
        features = MarketFeatures(
            rsi_value=65.0,
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        assert features.rsi_value == 65.0
        assert features.volume_ratio == 1.5
        assert features.current_price == 18500.0
    
    def test_portfolio_state_creation(self):
        """Test PortfolioState data structure"""
        portfolio = PortfolioState(
            position_size=0.05,
            unrealized_pnl=1500.0,
            available_capital=50000.0
        )
        
        assert portfolio.position_size == 0.05
        assert portfolio.unrealized_pnl == 1500.0
        assert portfolio.available_capital == 50000.0
    
    def test_observation_space_creation(self):
        """Test ObservationSpace data structure"""
        strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        market_features = MarketFeatures(
            rsi_value=65.0,
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        portfolio_state = PortfolioState(
            position_size=0.05,
            unrealized_pnl=1500.0,
            available_capital=50000.0
        )
        
        observation = ObservationSpace(
            strategy_features=strategy_features,
            market_features=market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )
        
        assert observation.symbol == TEST_SYMBOL
        assert observation.timestamp == TEST_TIMESTAMP
        assert observation.strategy_features.pattern_detected is True
        assert observation.market_features.rsi_value == 65.0
        assert observation.portfolio_state.position_size == 0.05
    
    def test_observation_space_to_array(self):
        """Test ObservationSpace array conversion"""
        strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        market_features = MarketFeatures(
            rsi_value=65.0,
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        portfolio_state = PortfolioState(
            position_size=5.0,
            unrealized_pnl=1500.0,
            available_capital=50000.0
        )
        
        observation = ObservationSpace(
            strategy_features=strategy_features,
            market_features=market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )
        
        array = observation.to_array()
        
        # Check array shape and type
        assert isinstance(array, np.ndarray)
        assert array.dtype == np.float32
        assert len(array) == 11  # 5 strategy + 3 market + 3 portfolio features
        
        # Check specific values
        assert array[0] == 1.0  # pattern_detected (True -> 1.0)
        assert array[1] == 0.8  # pattern_confidence
        assert array[2] == 0.25  # signal_type (BREAKOUT_LONG -> 0.25)
        assert array[3] == 0.9  # signal_strength
        assert array[4] == 0.255  # adx_value normalized (25.5/100)
        assert array[5] == 0.65  # rsi_value normalized (65/100)
        assert array[6] == 0.3  # volume_ratio normalized (1.5/5.0)
        assert array[7] == 18.5  # current_price normalized (18500/1000)
        assert array[8] == 0.05  # position_size normalized (5.0/100)
        assert array[9] == 0.15  # unrealized_pnl normalized (1500/10000)
        assert array[10] == 0.5  # available_capital normalized (50000/100000)
    
    def test_reward_components(self):
        """Test RewardComponents calculation"""
        components = RewardComponents(
            trade_pnl=100.0,
            strategy_alignment=20.0,
            risk_adjusted_return=10.0,
            transaction_efficiency=5.0,
            market_timing_bonus=15.0
        )
        
        assert components.total_reward == 150.0
        
        reward_dict = components.to_dict()
        assert reward_dict['total_reward'] == 150.0
        assert reward_dict['trade_pnl'] == 100.0
    
    def test_training_config(self):
        """Test TrainingConfig data structure"""
        config = TrainingConfig(
            learning_rate=3e-4,
            batch_size=64,
            total_timesteps=100000
        )
        
        assert config.learning_rate == 3e-4
        assert config.batch_size == 64
        assert config.total_timesteps == 100000
        assert config.net_arch == [256, 128, 64]  # Default value
    
    def test_model_metadata(self):
        """Test ModelMetadata data structure"""
        config = TrainingConfig()
        metadata = ModelMetadata(
            version="v1.0.0",
            description="Test model",
            is_active=True,
            training_config=config
        )
        
        assert metadata.version == "v1.0.0"
        assert metadata.description == "Test model"
        assert metadata.is_active is True
        assert metadata.model_type == "PPO"
        
        # Test serialization
        metadata_dict = metadata.to_dict()
        assert metadata_dict['version'] == "v1.0.0"
        assert metadata_dict['is_active'] is True


class TestStrategyIntelligence:
    """Test cases for StrategyIntelligence component"""
    
    @pytest.fixture
    def strategy_intelligence(self):
        """Create StrategyIntelligence instance for testing"""
        return StrategyIntelligence()
    
    @pytest.mark.asyncio
    async def test_strategy_intelligence_initialization(self, strategy_intelligence):
        """Test StrategyIntelligence initialization"""
        assert strategy_intelligence is not None
        assert hasattr(strategy_intelligence, 'pattern_manager')
        assert hasattr(strategy_intelligence, 'signal_generator')
    
    @pytest.mark.asyncio
    async def test_extract_core_strategy_features_with_mocked_services(self, strategy_intelligence):
        """Test strategy feature extraction with mocked services"""
        # Mock the pattern manager and signal generator
        mock_pattern_manager = AsyncMock()
        mock_signal_generator = AsyncMock()
        
        # Setup mock returns
        mock_pattern_manager.get_latest_pattern.return_value = {
            'pattern_detected': True,
            'confidence': 0.8,
            'pattern_type': 'consolidation'
        }
        
        mock_signal_generator.get_latest_signal.return_value = {
            'signal_type': 'BREAKOUT_LONG',
            'signal_strength': 0.9,
            'adx_value': 25.5
        }
        
        # Patch the services
        with patch.object(strategy_intelligence, 'pattern_manager', mock_pattern_manager), \
             patch.object(strategy_intelligence, 'signal_generator', mock_signal_generator):
            
            features = await strategy_intelligence.extract_core_strategy_features(TEST_SYMBOL)
            
            assert isinstance(features, StrategyFeatures)
            assert features.pattern_detected is True
            assert features.pattern_confidence == 0.8
            assert features.signal_type == SignalType.BREAKOUT_LONG
            assert features.signal_strength == 0.9
            assert features.adx_value == 25.5
    
    @pytest.mark.asyncio
    async def test_extract_core_strategy_features_no_pattern(self, strategy_intelligence):
        """Test strategy feature extraction when no pattern is detected"""
        # Mock services with no pattern detected
        mock_pattern_manager = AsyncMock()
        mock_signal_generator = AsyncMock()
        
        mock_pattern_manager.get_latest_pattern.return_value = None
        mock_signal_generator.get_latest_signal.return_value = {
            'signal_type': 'HOLD',
            'signal_strength': 0.0,
            'adx_value': 15.0
        }
        
        with patch.object(strategy_intelligence, 'pattern_manager', mock_pattern_manager), \
             patch.object(strategy_intelligence, 'signal_generator', mock_signal_generator):
            
            features = await strategy_intelligence.extract_core_strategy_features(TEST_SYMBOL)
            
            assert isinstance(features, StrategyFeatures)
            assert features.pattern_detected is False
            assert features.pattern_confidence == 0.0
            assert features.signal_type == SignalType.HOLD
            assert features.signal_strength == 0.0
            assert features.adx_value == 15.0


class TestMarketProcessors:
    """Test cases for RSI and Volume processors"""
    
    @pytest.fixture
    def rsi_processor(self):
        """Create RSIProcessor instance for testing"""
        return RSIProcessor()
    
    @pytest.fixture
    def volume_processor(self):
        """Create VolumeProcessor instance for testing"""
        return VolumeProcessor()
    
    @pytest.mark.asyncio
    async def test_rsi_processor_initialization(self, rsi_processor):
        """Test RSIProcessor initialization"""
        assert rsi_processor is not None
        assert rsi_processor.period == 14  # Default RSI period
        assert rsi_processor.rsi_cache == {}
    
    @pytest.mark.asyncio
    async def test_volume_processor_initialization(self, volume_processor):
        """Test VolumeProcessor initialization"""
        assert volume_processor is not None
        assert volume_processor.lookback_days == 20  # Default lookback
        assert volume_processor.volume_cache == {}
    
    @pytest.mark.asyncio
    async def test_rsi_processor_with_mocked_data(self, rsi_processor):
        """Test RSI calculation with mocked candle data"""
        # Mock database service
        mock_db_service = AsyncMock()
        
        # Create mock candle data for RSI calculation
        mock_candles = []
        for i in range(20):  # 20 candles for reliable RSI
            mock_candles.append(Mock(
                close=Decimal(18500 + i * 10),  # Upward trend
                timestamp=TEST_TIMESTAMP - timedelta(minutes=20-i)
            ))
        
        mock_db_service.get_recent_candles.return_value = mock_candles
        
        with patch('app.rl_core.market_processors.db_service', mock_db_service):
            rsi_value = await rsi_processor.calculate_rsi(TEST_SYMBOL)
            
            assert isinstance(rsi_value, float)
            assert 0 <= rsi_value <= 100  # RSI should be between 0 and 100
            assert rsi_value > 50  # Should be above 50 for upward trend
    
    @pytest.mark.asyncio
    async def test_volume_processor_with_mocked_data(self, volume_processor):
        """Test volume ratio calculation with mocked data"""
        # Mock database service
        mock_db_service = AsyncMock()
        
        # Create mock candle data for volume calculation
        mock_candles = []
        base_volume = 1000000
        for i in range(25):  # 25 candles for 20-day average + current
            volume = base_volume + (i * 50000)  # Increasing volume
            mock_candles.append(Mock(
                volume=volume,
                timestamp=TEST_TIMESTAMP - timedelta(days=25-i)
            ))
        
        mock_db_service.get_recent_candles.return_value = mock_candles
        
        with patch('app.rl_core.market_processors.db_service', mock_db_service):
            volume_ratio = await volume_processor.calculate_volume_ratio(TEST_SYMBOL)
            
            assert isinstance(volume_ratio, float)
            assert volume_ratio > 0  # Volume ratio should be positive
            assert volume_ratio > 1.0  # Should be above 1 for increasing volume


class TestFeaturePipeline:
    """Test cases for FeaturePipeline component"""
    
    @pytest.fixture
    def feature_pipeline(self):
        """Create FeaturePipeline instance for testing"""
        return FeaturePipeline()
    
    @pytest.mark.asyncio
    async def test_feature_pipeline_initialization(self, feature_pipeline):
        """Test FeaturePipeline initialization"""
        assert feature_pipeline is not None
        assert hasattr(feature_pipeline, 'strategy_intelligence')
        assert hasattr(feature_pipeline, 'rsi_processor')
        assert hasattr(feature_pipeline, 'volume_processor')
    
    @pytest.mark.asyncio
    async def test_extract_features_with_mocked_components(self, feature_pipeline):
        """Test feature extraction with mocked components"""
        # Mock all components
        mock_strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        mock_market_features = MarketFeatures(
            rsi_value=65.0,
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        mock_portfolio_state = PortfolioState(
            position_size=0.05,
            unrealized_pnl=1500.0,
            available_capital=50000.0
        )
        
        # Patch the feature extraction methods
        with patch.object(feature_pipeline, '_extract_strategy_features', return_value=mock_strategy_features), \
             patch.object(feature_pipeline, '_extract_market_features', return_value=mock_market_features), \
             patch.object(feature_pipeline, '_extract_portfolio_state', return_value=mock_portfolio_state):
            
            observation = await feature_pipeline.extract_features(TEST_SYMBOL, TEST_TIMESTAMP)
            
            assert isinstance(observation, ObservationSpace)
            assert observation.symbol == TEST_SYMBOL
            assert observation.timestamp == TEST_TIMESTAMP
            assert observation.strategy_features.pattern_detected is True
            assert observation.market_features.rsi_value == 65.0
            assert observation.portfolio_state.position_size == 0.05
    
    @pytest.mark.asyncio
    async def test_validate_features(self, feature_pipeline):
        """Test feature validation"""
        # Create valid observation
        strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        market_features = MarketFeatures(
            rsi_value=65.0,
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        portfolio_state = PortfolioState(
            position_size=0.05,
            unrealized_pnl=1500.0,
            available_capital=50000.0
        )
        
        valid_observation = ObservationSpace(
            strategy_features=strategy_features,
            market_features=market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )
        
        # Test valid observation
        is_valid = await feature_pipeline.validate_features(valid_observation)
        assert is_valid is True
        
        # Test invalid observation (negative RSI)
        invalid_market_features = MarketFeatures(
            rsi_value=-10.0,  # Invalid RSI
            volume_ratio=1.5,
            current_price=18500.0
        )
        
        invalid_observation = ObservationSpace(
            strategy_features=strategy_features,
            market_features=invalid_market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )
        
        is_valid = await feature_pipeline.validate_features(invalid_observation)
        assert is_valid is False


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])
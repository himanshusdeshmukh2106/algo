"""
Test Suite for RL Integration and Management Components

This module provides unit tests for model management, performance monitoring,
and the main RL integration service that connects everything together.
"""

import pytest
import asyncio
import tempfile
import shutil
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from pathlib import Path

# Import RL components to test
try:
    from app.rl_core.base_types import (
        TradingAction, SignalType, StrategyFeatures, MarketFeatures,
        PortfolioState, ObservationSpace, ModelMetadata, TrainingConfig
    )
    from app.rl_core.model_management import ModelRegistry, TrainingManager
    from app.rl_core.performance_monitor import PerformanceMonitor
    from app.rl_core.rl_integration_service import RLIntegrationService, RLDecision
    from app.database.schemas import CandleDataSchema
    
    RL_COMPONENTS_AVAILABLE = True
except ImportError as e:
    RL_COMPONENTS_AVAILABLE = False
    pytest.skip(f"RL components not available: {e}", allow_module_level=True)

# Test constants
TEST_SYMBOL = "NIFTY50"
TEST_TIMESTAMP = datetime.now()


class TestModelRegistry:
    """Test cases for ModelRegistry component"""
    
    @pytest.fixture
    async def model_registry(self):
        """Create ModelRegistry instance for testing"""
        # Use temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = ModelRegistry(models_directory=temp_dir)
            yield registry
    
    @pytest.mark.asyncio
    async def test_model_registry_initialization(self, model_registry):
        """Test ModelRegistry initialization"""
        assert model_registry is not None
        assert hasattr(model_registry, 'models_directory')
        assert hasattr(model_registry, 'model_cache')
    
    @pytest.mark.asyncio
    async def test_register_model(self, model_registry):
        """Test model registration"""
        # Create test model metadata
        training_config = TrainingConfig()
        metadata = ModelMetadata(
            version="test_v1.0.0",
            description="Test model for unit testing",
            training_config=training_config,
            performance_metrics={"accuracy": 0.85, "return": 0.12}
        )
        
        # Mock database operations
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.register_rl_model.return_value = True
            
            # Register model
            success = await model_registry.register_model(metadata)
            
            assert success is True
            mock_db.register_rl_model.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_model_metadata(self, model_registry):
        """Test model metadata retrieval"""
        test_version = "test_v1.0.0"
        
        # Mock database response
        mock_model_data = {
            'version': test_version,
            'model_type': 'PPO',
            'description': 'Test model',
            'is_active': True,
            'performance_metrics': {"accuracy": 0.85},
            'created_at': datetime.now().isoformat()
        }
        
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.get_rl_model_metadata.return_value = mock_model_data
            
            metadata = await model_registry.get_model_metadata(test_version)
            
            assert metadata is not None
            assert metadata.version == test_version
            assert metadata.model_type == 'PPO'
            assert metadata.is_active is True
    
    @pytest.mark.asyncio
    async def test_get_active_model(self, model_registry):
        """Test active model retrieval"""
        # Mock database response
        mock_model_data = {
            'version': 'active_v1.0.0',
            'model_type': 'PPO',
            'description': 'Active test model',
            'is_active': True,
            'performance_metrics': {"accuracy": 0.90},
            'created_at': datetime.now().isoformat()
        }
        
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.get_active_rl_model.return_value = mock_model_data
            
            metadata = await model_registry.get_active_model()
            
            assert metadata is not None
            assert metadata.is_active is True
            assert metadata.version == 'active_v1.0.0'
    
    @pytest.mark.asyncio
    async def test_set_model_active(self, model_registry):
        """Test setting model as active"""
        test_version = "test_v1.0.0"
        
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.set_rl_model_active.return_value = True
            
            success = await model_registry.set_model_active(test_version)
            
            assert success is True
            mock_db.set_rl_model_active.assert_called_once_with(test_version)


class TestTrainingManager:
    """Test cases for TrainingManager component"""
    
    @pytest.fixture
    def training_manager(self):
        """Create TrainingManager instance for testing"""
        return TrainingManager()
    
    @pytest.mark.asyncio
    async def test_training_manager_initialization(self, training_manager):
        """Test TrainingManager initialization"""
        assert training_manager is not None
        assert hasattr(training_manager, 'training_sessions')
        assert hasattr(training_manager, 'is_training')
        assert training_manager.is_training is False
    
    @pytest.mark.asyncio
    async def test_start_training_session(self, training_manager):
        """Test starting a training session"""
        training_config = TrainingConfig(
            learning_rate=3e-4,
            total_timesteps=1000  # Small for testing
        )
        
        # Mock dependencies
        mock_env = Mock()
        mock_agent = Mock()
        mock_agent.train_async = AsyncMock(return_value=True)
        
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.create_training_session.return_value = "test_session_123"
            
            # Start training session
            session_id = await training_manager.start_training_session(
                agent=mock_agent,
                environment=mock_env,
                config=training_config,
                description="Test training session"
            )
            
            assert session_id == "test_session_123"
            assert training_manager.is_training is True
            assert session_id in training_manager.training_sessions
    
    @pytest.mark.asyncio
    async def test_get_training_progress(self, training_manager):
        """Test training progress retrieval"""
        session_id = "test_session_123"
        
        # Setup mock training session
        training_manager.training_sessions[session_id] = {
            'status': 'running',
            'progress': 0.5,
            'current_timestep': 500,
            'total_timesteps': 1000
        }
        
        progress = await training_manager.get_training_progress(session_id)
        
        assert progress is not None
        assert progress['status'] == 'running'
        assert progress['progress'] == 0.5
        assert progress['current_timestep'] == 500
    
    @pytest.mark.asyncio
    async def test_stop_training_session(self, training_manager):
        """Test stopping a training session"""
        session_id = "test_session_123"
        
        # Setup mock training session
        mock_task = AsyncMock()
        training_manager.training_sessions[session_id] = {
            'status': 'running',
            'task': mock_task
        }
        
        with patch('app.rl_core.model_management.db_service') as mock_db:
            mock_db.update_training_session.return_value = True
            
            success = await training_manager.stop_training_session(session_id)
            
            assert success is True
            mock_task.cancel.assert_called_once()


class TestPerformanceMonitor:
    """Test cases for PerformanceMonitor component"""
    
    @pytest.fixture
    def performance_monitor(self):
        """Create PerformanceMonitor instance for testing"""
        return PerformanceMonitor()
    
    @pytest.mark.asyncio
    async def test_performance_monitor_initialization(self, performance_monitor):
        """Test PerformanceMonitor initialization"""
        assert performance_monitor is not None
        assert hasattr(performance_monitor, 'decision_cache')
        assert hasattr(performance_monitor, 'performance_cache')
    
    @pytest.mark.asyncio
    async def test_track_decision(self, performance_monitor):
        """Test decision tracking"""
        with patch('app.rl_core.performance_monitor.db_service') as mock_db:
            mock_db.log_rl_decision.return_value = True
            
            success = await performance_monitor.track_decision(
                symbol=TEST_SYMBOL,
                timestamp=TEST_TIMESTAMP,
                strategy_signal="BREAKOUT_LONG",
                ai_decision=TradingAction.BUY,
                decision_confidence=0.85
            )
            
            assert success is True
            mock_db.log_rl_decision.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_track_performance_metrics(self, performance_monitor):
        """Test performance metrics tracking"""
        metrics = {
            'total_return': 0.12,
            'sharpe_ratio': 1.8,
            'max_drawdown': 0.05,
            'strategy_alignment_score': 0.85
        }
        
        with patch('app.rl_core.performance_monitor.db_service') as mock_db:
            mock_db.log_rl_performance_metrics.return_value = True
            
            success = await performance_monitor.track_performance_metrics(
                symbol=TEST_SYMBOL,
                timestamp=TEST_TIMESTAMP,
                metrics=metrics
            )
            
            assert success is True
            mock_db.log_rl_performance_metrics.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_performance_summary(self, performance_monitor):
        """Test performance summary generation"""
        # Mock database responses
        mock_decisions = [
            {'symbol': TEST_SYMBOL, 'ai_decision': 'BUY', 'decision_confidence': 0.8},
            {'symbol': TEST_SYMBOL, 'ai_decision': 'HOLD', 'decision_confidence': 0.6},
            {'symbol': TEST_SYMBOL, 'ai_decision': 'SELL', 'decision_confidence': 0.9}
        ]
        
        mock_metrics = [
            {'symbol': TEST_SYMBOL, 'total_return': 0.10, 'strategy_alignment_score': 0.85},
            {'symbol': TEST_SYMBOL, 'total_return': 0.12, 'strategy_alignment_score': 0.88}
        ]
        
        with patch('app.rl_core.performance_monitor.db_service') as mock_db:
            mock_db.get_recent_rl_decisions.return_value = mock_decisions
            mock_db.get_recent_rl_performance_metrics.return_value = mock_metrics
            
            summary = await performance_monitor.get_performance_summary(
                days=7,
                symbol=TEST_SYMBOL
            )
            
            assert summary is not None
            assert 'decision_stats' in summary
            assert 'performance_metrics' in summary
            assert 'strategy_alignment' in summary


class TestRLIntegrationService:
    """Test cases for RLIntegrationService"""
    
    @pytest.fixture
    def rl_integration_service(self):
        """Create RLIntegrationService instance for testing"""
        return RLIntegrationService()
    
    @pytest.mark.asyncio
    async def test_integration_service_initialization(self, rl_integration_service):
        """Test RLIntegrationService initialization"""
        assert rl_integration_service is not None
        assert hasattr(rl_integration_service, 'integration_active')
        assert hasattr(rl_integration_service, 'decision_count')
        assert hasattr(rl_integration_service, 'error_count')
        assert rl_integration_service.integration_active is False
    
    @pytest.mark.asyncio
    async def test_service_initialization_with_mocked_components(self, rl_integration_service):
        """Test service initialization with mocked RL components"""
        # Mock model registry and other components
        mock_model = Mock()
        mock_agent = Mock()
        
        with patch('app.rl_core.rl_integration_service.model_registry') as mock_registry, \
             patch('app.rl_core.rl_integration_service.PPOTradingAgent') as mock_agent_class, \
             patch('app.rl_core.rl_integration_service.settings') as mock_settings:
            
            mock_settings.rl.RL_ENABLED = True
            mock_registry.get_active_model.return_value = Mock(version="test_v1.0.0")
            mock_registry.load_model.return_value = mock_model
            mock_agent_class.return_value = mock_agent
            
            await rl_integration_service.initialize()
            
            assert rl_integration_service.integration_active is True
            assert rl_integration_service.model_version == "test_v1.0.0"
    
    @pytest.mark.asyncio
    async def test_process_candle_update_with_active_rl(self, rl_integration_service):
        """Test candle processing with active RL integration"""
        # Setup service as active
        rl_integration_service.integration_active = True
        rl_integration_service.model_version = "test_v1.0.0"
        rl_integration_service.active_model = Mock()
        rl_integration_service.active_agent = Mock()
        rl_integration_service.active_agent.predict.return_value = (TradingAction.BUY.value, 0.85)
        
        # Create test candle
        test_candle = CandleDataSchema(
            symbol=TEST_SYMBOL,
            timestamp=TEST_TIMESTAMP,
            open=18450.0,
            high=18520.0,
            low=18430.0,
            close=18500.0,
            volume=1500000
        )
        
        # Mock dependencies
        mock_strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        mock_observation = ObservationSpace(
            strategy_features=mock_strategy_features,
            market_features=MarketFeatures(65.0, 1.5, 18500.0),
            portfolio_state=PortfolioState(0.05, 1500.0, 50000.0),
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )
        
        with patch('app.rl_core.rl_integration_service.strategy_intelligence') as mock_si, \
             patch('app.rl_core.rl_integration_service.feature_pipeline') as mock_fp, \
             patch('app.rl_core.rl_integration_service.performance_monitor') as mock_pm:
            
            mock_si.extract_core_strategy_features.return_value = mock_strategy_features
            mock_fp.extract_features.return_value = mock_observation
            mock_fp.validate_features.return_value = True
            mock_pm.track_decision.return_value = True
            
            # Process candle update
            decision = await rl_integration_service.process_candle_update(TEST_SYMBOL, test_candle)
            
            assert decision is not None
            assert isinstance(decision, RLDecision)
            assert decision.symbol == TEST_SYMBOL
            assert decision.ai_decision == TradingAction.BUY
            assert decision.decision_confidence == 0.85
            assert decision.strategy_signal == "BREAKOUT_LONG"
    
    @pytest.mark.asyncio
    async def test_process_candle_update_fallback_to_traditional(self, rl_integration_service):
        """Test candle processing fallback to traditional strategy"""
        # Setup service as inactive
        rl_integration_service.integration_active = False
        
        # Create test candle
        test_candle = CandleDataSchema(
            symbol=TEST_SYMBOL,
            timestamp=TEST_TIMESTAMP,
            open=18450.0,
            high=18520.0,
            low=18430.0,
            close=18500.0,
            volume=1500000
        )
        
        # Mock strategy intelligence
        mock_strategy_features = StrategyFeatures(
            pattern_detected=True,
            pattern_confidence=0.8,
            signal_type=SignalType.BREAKOUT_LONG,
            signal_strength=0.9,
            adx_value=25.5
        )
        
        with patch('app.rl_core.rl_integration_service.strategy_intelligence') as mock_si:
            mock_si.extract_core_strategy_features.return_value = mock_strategy_features
            
            # Process candle update
            decision = await rl_integration_service.process_candle_update(TEST_SYMBOL, test_candle)
            
            assert decision is not None
            assert isinstance(decision, RLDecision)
            assert decision.symbol == TEST_SYMBOL
            assert decision.ai_decision == TradingAction.BUY  # Mapped from BREAKOUT_LONG
            assert decision.strategy_signal == "BREAKOUT_LONG"
            assert "Traditional strategy decision" in decision.reasoning
    
    @pytest.mark.asyncio
    async def test_get_integration_status(self, rl_integration_service):
        """Test integration status reporting"""
        # Setup some test state
        rl_integration_service.integration_active = True
        rl_integration_service.model_version = "test_v1.0.0"
        rl_integration_service.decision_count = 50
        rl_integration_service.error_count = 2
        rl_integration_service.last_decision_time = TEST_TIMESTAMP
        
        with patch('app.rl_core.rl_integration_service.settings') as mock_settings:
            mock_settings.rl.RL_ENABLED = True
            
            status = await rl_integration_service.get_integration_status()
            
            assert status is not None
            assert 'component_status' in status
            assert 'performance_metrics' in status
            assert 'workflow_status' in status
            
            # Check component status
            component_status = status['component_status']
            assert component_status['rl_enabled'] is True
            assert component_status['integration_active'] is True
            assert component_status['active_model'] == "test_v1.0.0"
            
            # Check performance metrics
            performance_metrics = status['performance_metrics']
            assert performance_metrics['total_decisions'] == 50
            assert performance_metrics['error_count'] == 2
            assert performance_metrics['error_rate'] == 0.04  # 2/50
    
    @pytest.mark.asyncio
    async def test_get_recent_decisions(self, rl_integration_service):
        """Test recent decisions retrieval"""
        # Add some mock decisions to cache
        decision1 = RLDecision(
            symbol=TEST_SYMBOL,
            timestamp=TEST_TIMESTAMP,
            strategy_signal="BREAKOUT_LONG",
            strategy_confidence=0.8,
            ai_decision=TradingAction.BUY,
            decision_confidence=0.85,
            reasoning="Test decision 1"
        )
        
        decision2 = RLDecision(
            symbol=TEST_SYMBOL,
            timestamp=TEST_TIMESTAMP - timedelta(minutes=1),
            strategy_signal="HOLD",
            strategy_confidence=0.6,
            ai_decision=TradingAction.HOLD,
            decision_confidence=0.3,
            reasoning="Test decision 2"
        )
        
        rl_integration_service.decisions_cache = {
            f"{TEST_SYMBOL}_{TEST_TIMESTAMP.isoformat()}": decision1,
            f"{TEST_SYMBOL}_{(TEST_TIMESTAMP - timedelta(minutes=1)).isoformat()}": decision2
        }
        
        # Get recent decisions
        decisions = await rl_integration_service.get_recent_decisions(symbol=TEST_SYMBOL, limit=10)
        
        assert len(decisions) == 2
        assert decisions[0].timestamp > decisions[1].timestamp  # Should be sorted by timestamp descending
        assert decisions[0].ai_decision == TradingAction.BUY
        assert decisions[1].ai_decision == TradingAction.HOLD


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])
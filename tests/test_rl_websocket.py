"""
Test Suite for RL WebSocket Broadcasting Extensions

This module provides unit tests for the RL WebSocket broadcasting
functionality including decision broadcasts, training updates,
and performance metric streaming.
"""

import pytest
import asyncio
import json
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch, MagicMock

# Import WebSocket components to test
try:
    from app.websocket.manager import websocket_manager, MessageType, SubscriptionType
    from app.websocket.rl_broadcaster import rl_websocket_extension, RLBroadcastPriority
    from app.rl_core.base_types import TradingAction
    
    WEBSOCKET_COMPONENTS_AVAILABLE = True
except ImportError as e:
    WEBSOCKET_COMPONENTS_AVAILABLE = False
    pytest.skip(f"WebSocket components not available: {e}", allow_module_level=True)

# Test constants
TEST_SYMBOL = "NIFTY50"
TEST_TIMESTAMP = datetime.now()


class TestRLWebSocketExtension:
    """Test cases for RL WebSocket extension"""
    
    @pytest.fixture
    def rl_broadcaster(self):
        """Create RL WebSocket extension instance for testing"""
        # Reset the extension state
        rl_websocket_extension.is_broadcasting_rl = False
        rl_websocket_extension.rl_broadcast_tasks.clear()
        rl_websocket_extension.decision_history.clear()
        rl_websocket_extension.rl_metrics_cache.clear()
        return rl_websocket_extension
    
    def test_rl_broadcaster_initialization(self, rl_broadcaster):
        """Test RL broadcaster initialization"""
        assert rl_broadcaster is not None
        assert hasattr(rl_broadcaster, 'is_broadcasting_rl')
        assert hasattr(rl_broadcaster, 'rl_broadcast_tasks')
        assert hasattr(rl_broadcaster, 'decision_history')
        assert hasattr(rl_broadcaster, 'rl_metrics_cache')
        assert rl_broadcaster.is_broadcasting_rl is False
    
    @pytest.mark.asyncio
    async def test_start_rl_broadcasting(self, rl_broadcaster):
        """Test starting RL broadcasting"""
        # Mock asyncio.create_task to avoid actual task creation
        with patch('asyncio.create_task') as mock_create_task:
            mock_task = AsyncMock()
            mock_create_task.return_value = mock_task
            
            await rl_broadcaster.start_rl_broadcasting()
            
            assert rl_broadcaster.is_broadcasting_rl is True
            assert len(rl_broadcaster.rl_broadcast_tasks) > 0
            assert mock_create_task.call_count >= 2  # Should create multiple tasks
    
    def test_stop_rl_broadcasting(self, rl_broadcaster):
        """Test stopping RL broadcasting"""
        # Setup some mock tasks
        mock_task1 = Mock()
        mock_task1.done.return_value = False
        mock_task2 = Mock()
        mock_task2.done.return_value = True
        
        rl_broadcaster.is_broadcasting_rl = True
        rl_broadcaster.rl_broadcast_tasks = {
            'task1': mock_task1,
            'task2': mock_task2
        }
        
        rl_broadcaster.stop_rl_broadcasting()
        
        assert rl_broadcaster.is_broadcasting_rl is False
        assert len(rl_broadcaster.rl_broadcast_tasks) == 0
        mock_task1.cancel.assert_called_once()  # Only non-done tasks should be cancelled
        mock_task2.cancel.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_broadcast_rl_decision(self, rl_broadcaster):
        """Test RL decision broadcasting"""
        decision_data = {
            'symbol': TEST_SYMBOL,
            'timestamp': TEST_TIMESTAMP.isoformat(),
            'strategy_signal': 'BREAKOUT_LONG',
            'strategy_confidence': 0.8,
            'ai_decision': 'BUY',
            'decision_confidence': 0.85,
            'reasoning': 'Strong bullish signal with high confidence',
            'model_version': 'v1.0.0'
        }
        
        # Mock websocket manager
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager:
            mock_manager.broadcast.return_value = 2  # Mock 2 clients reached
            
            await rl_broadcaster.broadcast_rl_decision(
                decision_data, 
                RLBroadcastPriority.HIGH
            )
            
            # Check that decision was added to history
            assert len(rl_broadcaster.decision_history) == 1
            history_entry = rl_broadcaster.decision_history[0]
            assert history_entry['symbol'] == TEST_SYMBOL
            assert history_entry['priority'] == 'high'
            
            # Check websocket broadcast was called
            mock_manager.broadcast.assert_called_once()
            call_args = mock_manager.broadcast.call_args
            message = call_args[0][0]
            
            assert message['type'] == MessageType.RL_DECISION.value
            assert message['decision']['symbol'] == TEST_SYMBOL
            assert message['priority'] == 'high'
    
    @pytest.mark.asyncio
    async def test_broadcast_rl_training_update(self, rl_broadcaster):
        """Test RL training update broadcasting"""
        training_data = {
            'status': 'running',
            'session_id': 'training_123',
            'current_epoch': 50,
            'total_epochs': 100,
            'current_loss': 0.02,
            'progress': 0.5
        }
        
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager:
            mock_manager.broadcast.return_value = 1
            
            await rl_broadcaster.broadcast_rl_training_update(training_data)
            
            mock_manager.broadcast.assert_called_once()
            call_args = mock_manager.broadcast.call_args
            message = call_args[0][0]
            
            assert message['type'] == MessageType.RL_TRAINING_UPDATE.value
            assert message['training']['status'] == 'running'
            assert message['training']['progress'] == 0.5
    
    @pytest.mark.asyncio
    async def test_broadcast_rl_model_update(self, rl_broadcaster):
        """Test RL model update broadcasting"""
        model_data = {
            'model_id': 'model_123',
            'version': 'v1.0.0',
            'status': 'active',
            'performance_metrics': {
                'accuracy': 0.85,
                'return': 0.12
            }
        }
        
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager:
            mock_manager.broadcast.return_value = 3
            
            await rl_broadcaster.broadcast_rl_model_update(model_data)
            
            mock_manager.broadcast.assert_called_once()
            call_args = mock_manager.broadcast.call_args
            message = call_args[0][0]
            
            assert message['type'] == MessageType.RL_MODEL_UPDATE.value
            assert message['model']['model_id'] == 'model_123'
            assert message['model']['version'] == 'v1.0.0'
    
    @pytest.mark.asyncio
    async def test_broadcast_rl_performance_update(self, rl_broadcaster):
        """Test RL performance update broadcasting"""
        performance_data = {
            'symbol': TEST_SYMBOL,
            'total_return': 0.15,
            'sharpe_ratio': 1.8,
            'strategy_alignment_score': 0.85,
            'decision_accuracy': 0.78
        }
        
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager:
            mock_manager.broadcast.return_value = 2
            
            await rl_broadcaster.broadcast_rl_performance_update(performance_data)
            
            # Check that performance data was cached
            assert TEST_SYMBOL in rl_broadcaster.rl_metrics_cache
            cached_data = rl_broadcaster.rl_metrics_cache[TEST_SYMBOL]
            assert cached_data['total_return'] == 0.15
            assert 'last_updated' in cached_data
            
            # Check websocket broadcast
            mock_manager.broadcast.assert_called_once()
            call_args = mock_manager.broadcast.call_args
            message = call_args[0][0]
            
            assert message['type'] == MessageType.RL_PERFORMANCE_UPDATE.value
            assert message['performance']['symbol'] == TEST_SYMBOL
    
    @pytest.mark.asyncio
    async def test_broadcast_training_started(self, rl_broadcaster):
        """Test training session start broadcasting"""
        training_config = {
            'session_id': 'training_456',
            'learning_rate': 3e-4,
            'total_timesteps': 10000
        }
        
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager, \
             patch('asyncio.create_task') as mock_create_task:
            
            mock_manager.broadcast.return_value = 1
            mock_task = AsyncMock()
            mock_create_task.return_value = mock_task
            
            await rl_broadcaster.broadcast_rl_training_started(training_config)
            
            # Check that training progress task was created
            assert 'training_progress' in rl_broadcaster.rl_broadcast_tasks
            mock_create_task.assert_called_once()
            
            # Check broadcast was called
            mock_manager.broadcast.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_broadcast_training_completed(self, rl_broadcaster):
        """Test training session completion broadcasting"""
        training_results = {
            'session_id': 'training_456',
            'final_loss': 0.01,
            'total_episodes': 1000,
            'training_time_minutes': 120
        }
        
        # Setup existing training progress task
        mock_task = Mock()
        mock_task.done.return_value = False
        rl_broadcaster.rl_broadcast_tasks['training_progress'] = mock_task
        
        with patch('app.websocket.rl_broadcaster.websocket_manager') as mock_manager:
            mock_manager.broadcast.return_value = 1
            
            await rl_broadcaster.broadcast_rl_training_completed(training_results)
            
            # Check that training progress task was cancelled and removed
            assert 'training_progress' not in rl_broadcaster.rl_broadcast_tasks
            mock_task.cancel.assert_called_once()
            
            # Check broadcast was called
            mock_manager.broadcast.assert_called_once()
    
    def test_get_rl_broadcast_status(self, rl_broadcaster):
        """Test RL broadcast status retrieval"""
        # Setup some test state
        rl_broadcaster.is_broadcasting_rl = True
        rl_broadcaster.rl_broadcast_tasks = {'task1': Mock(), 'task2': Mock()}
        rl_broadcaster.decision_history = [{'test': 'decision'}] * 5
        rl_broadcaster.rl_metrics_cache = {TEST_SYMBOL: {'test': 'metrics'}}
        
        status = rl_broadcaster.get_rl_broadcast_status()
        
        assert status['is_broadcasting_rl'] is True
        assert status['active_rl_tasks'] == ['task1', 'task2']
        assert status['decision_history_count'] == 5
        assert status['cached_metrics_symbols'] == [TEST_SYMBOL]
        assert 'rl_intervals' in status
    
    def test_get_recent_rl_decisions(self, rl_broadcaster):
        """Test recent RL decisions retrieval"""
        # Add some test decisions
        decisions = []
        for i in range(15):
            decision = {
                'symbol': TEST_SYMBOL,
                'timestamp': (TEST_TIMESTAMP.timestamp() + i),
                'action': 'BUY' if i % 2 == 0 else 'HOLD'
            }
            decisions.append(decision)
        
        rl_broadcaster.decision_history = decisions
        
        # Get recent decisions with limit
        recent = rl_broadcaster.get_recent_rl_decisions(count=10)
        
        assert len(recent) == 10
        assert recent == decisions[-10:]  # Should get last 10
    
    def test_get_cached_performance_metrics(self, rl_broadcaster):
        """Test cached performance metrics retrieval"""
        # Setup test cache
        test_metrics = {
            TEST_SYMBOL: {'return': 0.15, 'sharpe': 1.8},
            'SYMBOL2': {'return': 0.08, 'sharpe': 1.2}
        }
        rl_broadcaster.rl_metrics_cache = test_metrics
        
        # Test getting all metrics
        all_metrics = rl_broadcaster.get_cached_performance_metrics()
        assert all_metrics == test_metrics
        
        # Test getting specific symbol metrics
        symbol_metrics = rl_broadcaster.get_cached_performance_metrics(TEST_SYMBOL)
        assert symbol_metrics == test_metrics[TEST_SYMBOL]
        
        # Test getting non-existent symbol
        empty_metrics = rl_broadcaster.get_cached_performance_metrics('NONEXISTENT')
        assert empty_metrics == {}
    
    def test_decision_history_size_limit(self, rl_broadcaster):
        """Test that decision history respects size limit"""
        # Set a small limit for testing
        original_limit = rl_broadcaster.max_decision_history
        rl_broadcaster.max_decision_history = 5
        
        try:
            # Add more decisions than the limit
            for i in range(10):
                decision_data = {
                    'symbol': TEST_SYMBOL,
                    'action': 'BUY',
                    'confidence': 0.8
                }
                
                with patch('app.websocket.rl_broadcaster.websocket_manager'):
                    asyncio.run(rl_broadcaster.broadcast_rl_decision(
                        decision_data, 
                        RLBroadcastPriority.NORMAL
                    ))
            
            # Check that history is limited
            assert len(rl_broadcaster.decision_history) == 5
            
        finally:
            # Restore original limit
            rl_broadcaster.max_decision_history = original_limit


class TestMessageTypeExtensions:
    """Test that message types are properly extended for RL"""
    
    def test_rl_message_types_exist(self):
        """Test that RL message types are added to MessageType enum"""
        assert hasattr(MessageType, 'RL_DECISION')
        assert hasattr(MessageType, 'RL_TRAINING_UPDATE')
        assert hasattr(MessageType, 'RL_MODEL_UPDATE')
        assert hasattr(MessageType, 'RL_PERFORMANCE_UPDATE')
        
        assert MessageType.RL_DECISION.value == "rl_decision"
        assert MessageType.RL_TRAINING_UPDATE.value == "rl_training_update"
        assert MessageType.RL_MODEL_UPDATE.value == "rl_model_update"
        assert MessageType.RL_PERFORMANCE_UPDATE.value == "rl_performance_update"
    
    def test_rl_subscription_types_exist(self):
        """Test that RL subscription types are added to SubscriptionType enum"""
        assert hasattr(SubscriptionType, 'RL_DECISIONS')
        assert hasattr(SubscriptionType, 'RL_TRAINING')
        assert hasattr(SubscriptionType, 'RL_MODELS')
        assert hasattr(SubscriptionType, 'RL_PERFORMANCE')
        
        assert SubscriptionType.RL_DECISIONS.value == "rl_decisions"
        assert SubscriptionType.RL_TRAINING.value == "rl_training"
        assert SubscriptionType.RL_MODELS.value == "rl_models"
        assert SubscriptionType.RL_PERFORMANCE.value == "rl_performance"


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])
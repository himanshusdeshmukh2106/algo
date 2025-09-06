"""
Test Suite for RL Environment and Agent Components

This module provides unit tests for the trading environment,
PPO agent, and their integration in the RL trading system.
"""

import pytest
import asyncio
import numpy as np
import gymnasium as gym
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from decimal import Decimal

# Import RL components to test
try:
    from app.rl_core.base_types import (
        TradingAction, SignalType, StrategyFeatures, MarketFeatures,
        PortfolioState, ObservationSpace, RewardComponents, 
        EnvironmentConfig, TrainingConfig
    )
    from app.rl_core.trading_environment import TradingEnvironment
    from app.rl_core.ppo_agent import PPOTradingAgent
    from stable_baselines3 import PPO
    
    RL_COMPONENTS_AVAILABLE = True
except ImportError as e:
    RL_COMPONENTS_AVAILABLE = False
    pytest.skip(f"RL components not available: {e}", allow_module_level=True)

# Test constants
TEST_SYMBOL = "NIFTY50"
TEST_TIMESTAMP = datetime.now()


class TestTradingEnvironment:
    """Test cases for TradingEnvironment"""
    
    @pytest.fixture
    def env_config(self):
        """Create test environment configuration"""
        return EnvironmentConfig(
            max_steps_per_episode=100,
            initial_balance=100000.0,
            max_position_size=0.1,
            transaction_cost=0.001
        )
    
    @pytest.fixture
    def trading_environment(self, env_config):
        """Create TradingEnvironment instance for testing"""
        return TradingEnvironment(
            symbol=TEST_SYMBOL,
            config=env_config
        )
    
    def test_environment_initialization(self, trading_environment, env_config):
        """Test TradingEnvironment initialization"""
        assert trading_environment.symbol == TEST_SYMBOL
        assert trading_environment.config == env_config
        assert trading_environment.current_step == 0
        assert trading_environment.balance == env_config.initial_balance
        assert trading_environment.position == 0.0
        assert trading_environment.done is False
    
    def test_gymnasium_interface_compliance(self, trading_environment):
        """Test that environment complies with Gymnasium interface"""
        # Check that it inherits from gym.Env
        assert isinstance(trading_environment, gym.Env)
        
        # Check required attributes
        assert hasattr(trading_environment, 'action_space')
        assert hasattr(trading_environment, 'observation_space')
        assert hasattr(trading_environment, 'reset')
        assert hasattr(trading_environment, 'step')
        assert hasattr(trading_environment, 'close')
    
    def test_action_space(self, trading_environment):
        """Test action space definition"""
        action_space = trading_environment.action_space
        
        # Should be Discrete space with 3 actions (HOLD, BUY, SELL)
        assert isinstance(action_space, gym.spaces.Discrete)
        assert action_space.n == 3
    
    def test_observation_space_definition(self, trading_environment):
        """Test observation space definition"""
        obs_space = trading_environment.observation_space
        
        # Should be Box space with 11 features (normalized)
        assert isinstance(obs_space, gym.spaces.Box)
        assert obs_space.shape == (11,)
        assert obs_space.dtype == np.float32
        
        # Check bounds
        assert np.all(obs_space.low >= -1.0)
        assert np.all(obs_space.high <= 5.0)  # Some features can be > 1
    
    @pytest.mark.asyncio
    async def test_environment_reset(self, trading_environment):
        """Test environment reset functionality"""
        # Mock the feature pipeline
        mock_observation = self._create_mock_observation()
        
        with patch.object(trading_environment, 'feature_pipeline') as mock_pipeline:
            mock_pipeline.extract_features.return_value = mock_observation
            
            observation, info = await trading_environment.reset()
            
            # Check reset state
            assert trading_environment.current_step == 0
            assert trading_environment.balance == trading_environment.config.initial_balance
            assert trading_environment.position == 0.0
            assert trading_environment.done is False
            
            # Check observation format
            assert isinstance(observation, np.ndarray)
            assert observation.shape == (11,)
            assert observation.dtype == np.float32
            
            # Check info dict
            assert isinstance(info, dict)
            assert 'reset_info' in info
    
    @pytest.mark.asyncio
    async def test_environment_step_hold_action(self, trading_environment):
        """Test environment step with HOLD action"""
        # Setup environment
        await self._setup_environment_for_step_test(trading_environment)
        
        # Execute HOLD action
        action = TradingAction.HOLD.value
        observation, reward, terminated, truncated, info = await trading_environment.step(action)
        
        # Check results
        assert isinstance(observation, np.ndarray)
        assert isinstance(reward, float)
        assert isinstance(terminated, bool)
        assert isinstance(truncated, bool)
        assert isinstance(info, dict)
        
        # Position should remain unchanged for HOLD
        assert trading_environment.position == 0.0
        
        # Check info contains required fields
        assert 'action_taken' in info
        assert 'reward_components' in info
        assert info['action_taken'] == 'HOLD'
    
    @pytest.mark.asyncio
    async def test_environment_step_buy_action(self, trading_environment):
        """Test environment step with BUY action"""
        # Setup environment
        await self._setup_environment_for_step_test(trading_environment)
        initial_balance = trading_environment.balance
        
        # Execute BUY action
        action = TradingAction.BUY.value
        observation, reward, terminated, truncated, info = await trading_environment.step(action)
        
        # Check that position was opened
        assert trading_environment.position > 0.0
        assert trading_environment.balance < initial_balance  # Balance reduced due to purchase
        
        # Check info
        assert info['action_taken'] == 'BUY'
        assert 'position_size' in info
    
    @pytest.mark.asyncio
    async def test_environment_step_sell_action(self, trading_environment):
        """Test environment step with SELL action"""
        # Setup environment with existing long position
        await self._setup_environment_for_step_test(trading_environment)
        trading_environment.position = 10.0  # Set long position
        trading_environment.avg_entry_price = 18500.0
        
        # Execute SELL action
        action = TradingAction.SELL.value
        observation, reward, terminated, truncated, info = await trading_environment.step(action)
        
        # Check that position was closed/reduced
        assert trading_environment.position <= 10.0  # Position closed or reduced
        
        # Check info
        assert info['action_taken'] == 'SELL'
    
    @pytest.mark.asyncio
    async def test_reward_calculation(self, trading_environment):
        """Test reward calculation components"""
        # Setup environment
        await self._setup_environment_for_step_test(trading_environment)
        
        # Mock a profitable trade scenario
        trading_environment.position = 10.0
        trading_environment.avg_entry_price = 18000.0
        trading_environment.current_price = 18500.0  # Profit
        
        # Calculate reward
        reward_components = await trading_environment._calculate_reward(
            action=TradingAction.HOLD,
            current_observation=self._create_mock_observation()
        )
        
        assert isinstance(reward_components, RewardComponents)
        assert reward_components.trade_pnl > 0  # Should be positive for profit
        assert reward_components.total_reward != 0  # Should have some reward
    
    @pytest.mark.asyncio
    async def test_episode_termination(self, trading_environment):
        """Test episode termination conditions"""
        # Setup environment
        await self._setup_environment_for_step_test(trading_environment)
        
        # Test max steps termination
        trading_environment.current_step = trading_environment.config.max_steps_per_episode - 1
        
        action = TradingAction.HOLD.value
        observation, reward, terminated, truncated, info = await trading_environment.step(action)
        
        # Should be truncated due to max steps
        assert truncated is True
        assert trading_environment.done is True
    
    async def _setup_environment_for_step_test(self, trading_environment):
        """Helper method to setup environment for step testing"""
        # Mock feature pipeline
        mock_observation = self._create_mock_observation()
        
        with patch.object(trading_environment, 'feature_pipeline') as mock_pipeline:
            mock_pipeline.extract_features.return_value = mock_observation
            await trading_environment.reset()
        
        # Set current price for calculations
        trading_environment.current_price = 18500.0
    
    def _create_mock_observation(self):
        """Helper method to create mock observation"""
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
        
        return ObservationSpace(
            strategy_features=strategy_features,
            market_features=market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )


class TestPPOTradingAgent:
    """Test cases for PPOTradingAgent"""
    
    @pytest.fixture
    def training_config(self):
        """Create test training configuration"""
        return TrainingConfig(
            learning_rate=3e-4,
            batch_size=32,  # Smaller for testing
            n_steps=64,     # Smaller for testing
            total_timesteps=1000  # Much smaller for testing
        )
    
    @pytest.fixture
    def ppo_agent(self, training_config):
        """Create PPOTradingAgent instance for testing"""
        return PPOTradingAgent(
            observation_space_size=11,
            config=training_config
        )
    
    def test_agent_initialization(self, ppo_agent, training_config):
        """Test PPOTradingAgent initialization"""
        assert ppo_agent.observation_space_size == 11
        assert ppo_agent.config == training_config
        assert ppo_agent.model is None  # Model not created until needed
        assert ppo_agent.is_trained is False
    
    def test_create_model(self, ppo_agent):
        """Test PPO model creation"""
        # Create mock environment for model creation
        mock_env = Mock()
        mock_env.observation_space = gym.spaces.Box(
            low=-1.0, high=5.0, shape=(11,), dtype=np.float32
        )
        mock_env.action_space = gym.spaces.Discrete(3)
        
        model = ppo_agent._create_model(mock_env)
        
        assert isinstance(model, PPO)
        assert model.learning_rate == ppo_agent.config.learning_rate
        
        # Check model architecture
        policy = model.policy
        assert hasattr(policy, 'mlp_extractor')
    
    def test_predict_without_model(self, ppo_agent):
        """Test prediction without trained model"""
        observation = np.random.random(11).astype(np.float32)
        
        action, confidence = ppo_agent.predict(observation)
        
        # Should return HOLD action with low confidence when no model
        assert action == TradingAction.HOLD.value
        assert confidence == 0.0
    
    @pytest.mark.asyncio
    async def test_training_process(self, ppo_agent):
        """Test agent training process"""
        # Create mock training environment
        mock_env = Mock(spec=gym.Env)
        mock_env.observation_space = gym.spaces.Box(
            low=-1.0, high=5.0, shape=(11,), dtype=np.float32
        )
        mock_env.action_space = gym.spaces.Discrete(3)
        
        # Mock reset and step methods
        mock_obs = np.random.random(11).astype(np.float32)
        mock_env.reset.return_value = (mock_obs, {})
        mock_env.step.return_value = (
            mock_obs,  # observation
            0.0,       # reward
            False,     # terminated
            False,     # truncated
            {}         # info
        )
        
        # Start training (with very small timesteps for testing)
        training_task = asyncio.create_task(
            ppo_agent.train_async(mock_env, total_timesteps=100)
        )
        
        # Let it run briefly then cancel
        await asyncio.sleep(0.1)
        training_task.cancel()
        
        try:
            await training_task
        except asyncio.CancelledError:
            pass
        
        # Check that model was created
        assert ppo_agent.model is not None
    
    def test_save_and_load_model(self, ppo_agent, tmp_path):
        """Test model saving and loading"""
        # Create a simple model first
        mock_env = Mock()
        mock_env.observation_space = gym.spaces.Box(
            low=-1.0, high=5.0, shape=(11,), dtype=np.float32
        )
        mock_env.action_space = gym.spaces.Discrete(3)
        
        ppo_agent.model = ppo_agent._create_model(mock_env)
        ppo_agent.is_trained = True
        
        # Test saving
        save_path = tmp_path / "test_model.zip"
        success = ppo_agent.save_model(str(save_path))
        assert success is True
        assert save_path.exists()
        
        # Test loading
        new_agent = PPOTradingAgent(observation_space_size=11)
        success = new_agent.load_model(str(save_path))
        assert success is True
        assert new_agent.model is not None
        assert new_agent.is_trained is True
    
    def test_model_prediction_with_trained_model(self, ppo_agent):
        """Test prediction with a trained model"""
        # Create and set a mock model
        mock_env = Mock()
        mock_env.observation_space = gym.spaces.Box(
            low=-1.0, high=5.0, shape=(11,), dtype=np.float32
        )
        mock_env.action_space = gym.spaces.Discrete(3)
        
        ppo_agent.model = ppo_agent._create_model(mock_env)
        ppo_agent.is_trained = True
        
        # Test prediction
        observation = np.random.random(11).astype(np.float32)
        action, confidence = ppo_agent.predict(observation, deterministic=True)
        
        # Check that valid action is returned
        assert action in [0, 1, 2]  # Valid TradingAction values
        assert isinstance(confidence, (int, float))
        assert 0.0 <= confidence <= 1.0
    
    def test_get_training_statistics(self, ppo_agent):
        """Test training statistics retrieval"""
        stats = ppo_agent.get_training_statistics()
        
        assert isinstance(stats, dict)
        assert 'is_trained' in stats
        assert 'model_created' in stats
        assert 'training_config' in stats
        
        # Check training config serialization
        config_dict = stats['training_config']
        assert 'learning_rate' in config_dict
        assert 'batch_size' in config_dict


class TestEnvironmentAgentIntegration:
    """Test integration between environment and agent"""
    
    @pytest.fixture
    def integrated_setup(self):
        """Setup integrated environment and agent for testing"""
        env_config = EnvironmentConfig(
            max_steps_per_episode=50,  # Small for testing
            initial_balance=100000.0
        )
        
        training_config = TrainingConfig(
            learning_rate=3e-4,
            batch_size=32,
            n_steps=64,
            total_timesteps=500  # Small for testing
        )
        
        environment = TradingEnvironment(
            symbol=TEST_SYMBOL,
            config=env_config
        )
        
        agent = PPOTradingAgent(
            observation_space_size=11,
            config=training_config
        )
        
        return environment, agent
    
    @pytest.mark.asyncio
    async def test_agent_environment_interaction(self, integrated_setup):
        """Test agent-environment interaction loop"""
        environment, agent = integrated_setup
        
        # Mock the feature pipeline for environment
        mock_observation = self._create_mock_observation()
        
        with patch.object(environment, 'feature_pipeline') as mock_pipeline:
            mock_pipeline.extract_features.return_value = mock_observation
            
            # Reset environment
            observation, info = await environment.reset()
            
            # Agent predicts action (should be HOLD since not trained)
            action, confidence = agent.predict(observation)
            
            # Environment executes action
            next_observation, reward, terminated, truncated, step_info = await environment.step(action)
            
            # Check interaction results
            assert isinstance(next_observation, np.ndarray)
            assert isinstance(reward, float)
            assert isinstance(terminated, bool)
            assert isinstance(truncated, bool)
            assert action == TradingAction.HOLD.value  # Untrained agent should hold
    
    @pytest.mark.asyncio
    async def test_multi_step_interaction(self, integrated_setup):
        """Test multi-step agent-environment interaction"""
        environment, agent = integrated_setup
        
        # Mock the feature pipeline
        mock_observation = self._create_mock_observation()
        
        with patch.object(environment, 'feature_pipeline') as mock_pipeline:
            mock_pipeline.extract_features.return_value = mock_observation
            
            # Reset environment
            observation, info = await environment.reset()
            
            # Run multiple steps
            total_reward = 0.0
            steps = 0
            max_steps = 10
            
            while steps < max_steps and not environment.done:
                # Agent prediction
                action, confidence = agent.predict(observation)
                
                # Environment step
                observation, reward, terminated, truncated, step_info = await environment.step(action)
                
                total_reward += reward
                steps += 1
                
                if terminated or truncated:
                    break
            
            # Check results
            assert steps > 0
            assert isinstance(total_reward, float)
            assert steps <= max_steps
    
    def _create_mock_observation(self):
        """Helper method to create mock observation"""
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
        
        return ObservationSpace(
            strategy_features=strategy_features,
            market_features=market_features,
            portfolio_state=portfolio_state,
            timestamp=TEST_TIMESTAMP,
            symbol=TEST_SYMBOL
        )


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])
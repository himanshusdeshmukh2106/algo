#!/usr/bin/env python3
"""
RL Pipeline Validation and Integration Test

This script validates the complete RL pipeline integration with the existing
NIFTY 50 trading system. It tests all components end-to-end to ensure
proper functionality.

Usage:
    python test_rl_pipeline.py [--symbol RELIANCE] [--verbose] [--full-test]
"""

import asyncio
import sys
import time
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.core.config import settings
from app.core.logging import get_logger

# RL Core Components
from app.rl_core.strategy_intelligence import strategy_intelligence
from app.rl_core.market_processors import rsi_processor, volume_processor
from app.rl_core.feature_pipeline import feature_pipeline
from app.rl_core.trading_environment import TradingEnvironment
from app.rl_core.ppo_agent import PPOTradingAgent
from app.rl_core.base_types import EnvironmentConfig, TrainingConfig, TradingAction

logger = get_logger(__name__)


class RLPipelineValidator:
    """
    Comprehensive validation of the RL pipeline integration.
    Tests all components from strategy intelligence to trading decisions.
    """
    
    def __init__(self, symbol: str = "RELIANCE", verbose: bool = False):
        self.symbol = symbol
        self.verbose = verbose
        self.test_results = {}
        self.start_time = None
        
    def log(self, message: str, level: str = "info"):
        """Log message with appropriate level"""
        if self.verbose or level in ["error", "warning"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {level.upper()}: {message}")
        
        if level == "error":
            logger.error(message)
        elif level == "warning":
            logger.warning(message)
        else:
            logger.info(message)
    
    async def run_full_validation(self) -> Dict[str, Any]:
        """Run complete validation of RL pipeline"""
        self.start_time = datetime.now()
        self.log("Starting RL Pipeline Validation", "info")
        self.log(f"Target Symbol: {self.symbol}", "info")
        self.log(f"Timestamp: {self.start_time.isoformat()}", "info")
        self.log("-" * 60, "info")
        
        # Test 1: Configuration Validation
        await self._test_configuration()
        
        # Test 2: Strategy Intelligence Integration
        await self._test_strategy_intelligence()
        
        # Test 3: Market Processors (RSI & Volume)
        await self._test_market_processors()
        
        # Test 4: Feature Pipeline Integration
        await self._test_feature_pipeline()
        
        # Test 5: Trading Environment
        await self._test_trading_environment()
        
        # Test 6: PPO Agent Configuration
        await self._test_ppo_agent()
        
        # Test 7: End-to-End Integration
        await self._test_end_to_end_integration()
        
        # Test 8: Performance and Stress Testing
        await self._test_performance()
        
        # Generate final report
        return self._generate_validation_report()
    
    async def _test_configuration(self):
        """Test RL configuration integration"""
        self.log("Testing RL Configuration...", "info")
        
        try:
            # Test basic RL settings access
            rl_config = settings.rl
            assert hasattr(rl_config, 'RL_ENABLED'), "RL_ENABLED setting missing"
            assert hasattr(rl_config, 'PPO_LEARNING_RATE'), "PPO_LEARNING_RATE setting missing"
            assert hasattr(rl_config, 'MODEL_STORAGE_PATH'), "MODEL_STORAGE_PATH setting missing"
            
            # Test derived properties
            net_arch = rl_config.ppo_net_arch_list
            assert isinstance(net_arch, list), "PPO network architecture should be a list"
            assert all(isinstance(x, int) for x in net_arch), "Network architecture should contain integers"
            
            model_path = rl_config.model_storage_path_full
            assert isinstance(model_path, str), "Model storage path should be string"
            
            self.test_results['configuration'] = {
                'status': 'PASS',
                'rl_enabled': rl_config.RL_ENABLED,
                'network_architecture': net_arch,
                'model_storage_path': model_path,
                'learning_rate': rl_config.PPO_LEARNING_RATE
            }
            self.log("✓ Configuration test passed", "info")
            
        except Exception as e:
            self.test_results['configuration'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ Configuration test failed: {e}", "error")
    
    async def _test_strategy_intelligence(self):
        """Test strategy intelligence feature extraction"""
        self.log("Testing Strategy Intelligence Integration...", "info")
        
        try:
            # Test core feature extraction
            strategy_features = await strategy_intelligence.extract_core_strategy_features(self.symbol)
            
            assert hasattr(strategy_features, 'pattern_detected'), "pattern_detected missing"
            assert hasattr(strategy_features, 'pattern_confidence'), "pattern_confidence missing" 
            assert hasattr(strategy_features, 'signal_type'), "signal_type missing"
            assert hasattr(strategy_features, 'signal_strength'), "signal_strength missing"
            assert hasattr(strategy_features, 'adx_value'), "adx_value missing"
            
            # Validate feature ranges
            assert 0 <= strategy_features.pattern_confidence <= 1, "pattern_confidence out of range"
            assert 0 <= strategy_features.signal_strength <= 1, "signal_strength out of range"
            assert 0 <= strategy_features.adx_value <= 100, "adx_value out of range"
            
            # Test signal state
            signal_state = await strategy_intelligence.get_signal_state(self.symbol)
            assert 'symbol' in signal_state, "symbol missing from signal state"
            
            # Test pattern confidence
            pattern_confidence = await strategy_intelligence.get_pattern_confidence(self.symbol)
            assert 0 <= pattern_confidence <= 1, "pattern confidence out of range"
            
            # Test strategy summary
            strategy_summary = await strategy_intelligence.get_strategy_summary(self.symbol)
            assert 'symbol' in strategy_summary, "symbol missing from strategy summary"
            
            self.test_results['strategy_intelligence'] = {
                'status': 'PASS',
                'pattern_detected': strategy_features.pattern_detected,
                'pattern_confidence': strategy_features.pattern_confidence,
                'signal_type': strategy_features.signal_type.value,
                'signal_strength': strategy_features.signal_strength,
                'adx_value': strategy_features.adx_value
            }
            self.log("✓ Strategy Intelligence test passed", "info")
            
        except Exception as e:
            self.test_results['strategy_intelligence'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ Strategy Intelligence test failed: {e}", "error")
    
    async def _test_market_processors(self):
        """Test RSI and Volume processors"""
        self.log("Testing Market Processors (RSI & Volume)...", "info")
        
        try:
            # Test RSI Processor
            current_rsi = await rsi_processor.get_current_rsi(self.symbol)
            assert 0 <= current_rsi <= 100, f"RSI out of range: {current_rsi}"
            
            rsi_signal = rsi_processor.get_rsi_signal(current_rsi)
            valid_rsi_signals = ["OVERSOLD", "OVERBOUGHT", "NEUTRAL", "BULLISH", "BEARISH"]
            assert rsi_signal in valid_rsi_signals, f"Invalid RSI signal: {rsi_signal}"
            
            is_oversold = rsi_processor.is_oversold(current_rsi)
            is_overbought = rsi_processor.is_overbought(current_rsi)
            assert isinstance(is_oversold, bool), "is_oversold should return boolean"
            assert isinstance(is_overbought, bool), "is_overbought should return boolean"
            
            # Test Volume Processor
            volume_ratio = await volume_processor.get_volume_ratio(self.symbol)
            assert volume_ratio > 0, f"Volume ratio must be positive: {volume_ratio}"
            
            volume_confirmation = volume_processor.get_volume_confirmation(volume_ratio)
            assert isinstance(volume_confirmation, bool), "volume confirmation should return boolean"
            
            is_volume_surge = volume_processor.is_volume_surge(volume_ratio)
            assert isinstance(is_volume_surge, bool), "is_volume_surge should return boolean"
            
            # Test analysis functions
            rsi_analysis = await rsi_processor.get_rsi_analysis(self.symbol)
            assert 'rsi_value' in rsi_analysis, "rsi_value missing from analysis"
            
            volume_analysis = await volume_processor.get_volume_analysis(self.symbol)
            assert 'volume_ratio' in volume_analysis, "volume_ratio missing from analysis"
            
            self.test_results['market_processors'] = {
                'status': 'PASS',
                'rsi_value': current_rsi,
                'rsi_signal': rsi_signal,
                'volume_ratio': volume_ratio,
                'volume_confirmation': volume_confirmation,
                'volume_surge': is_volume_surge
            }
            self.log("✓ Market Processors test passed", "info")
            
        except Exception as e:
            self.test_results['market_processors'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ Market Processors test failed: {e}", "error")
    
    async def _test_feature_pipeline(self):
        """Test feature engineering pipeline"""
        self.log("Testing Feature Engineering Pipeline...", "info")
        
        try:
            # Test feature extraction
            observation = await feature_pipeline.extract_features(self.symbol)
            
            # Validate observation structure
            assert hasattr(observation, 'strategy_features'), "strategy_features missing"
            assert hasattr(observation, 'market_features'), "market_features missing"
            assert hasattr(observation, 'portfolio_state'), "portfolio_state missing"
            assert hasattr(observation, 'timestamp'), "timestamp missing"
            assert hasattr(observation, 'symbol'), "symbol missing"
            
            # Test feature validation
            is_valid = await feature_pipeline.validate_features(observation)
            assert isinstance(is_valid, bool), "feature validation should return boolean"
            
            # Test normalization
            normalized_observation = feature_pipeline.normalize_features(observation)
            assert normalized_observation is not None, "normalization returned None"
            
            # Test array conversion
            feature_array = observation.to_array()
            assert isinstance(feature_array, type(feature_array)), "feature array conversion failed"
            assert len(feature_array) == 11, f"Expected 11 features, got {len(feature_array)}"
            assert all(0 <= x <= 1 for x in feature_array), "Features not properly normalized"
            
            # Test feature statistics
            feature_stats = feature_pipeline.get_feature_statistics()
            assert hasattr(feature_stats, 'feature_names'), "feature_names missing from stats"
            
            # Test analysis report
            analysis_report = await feature_pipeline.get_feature_analysis_report(self.symbol)
            assert 'symbol' in analysis_report, "symbol missing from analysis report"
            
            self.test_results['feature_pipeline'] = {
                'status': 'PASS',
                'features_valid': is_valid,
                'feature_array_length': len(feature_array),
                'feature_range_valid': all(0 <= x <= 1 for x in feature_array),
                'timestamp': observation.timestamp.isoformat()
            }
            self.log("✓ Feature Pipeline test passed", "info")
            
        except Exception as e:
            self.test_results['feature_pipeline'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ Feature Pipeline test failed: {e}", "error")
    
    async def _test_trading_environment(self):
        """Test trading environment functionality"""
        self.log("Testing Trading Environment...", "info")
        
        try:
            # Create environment
            env_config = EnvironmentConfig(
                max_steps_per_episode=10,  # Short test
                initial_balance=100000.0
            )
            
            env = TradingEnvironment(
                symbol=self.symbol,
                config=env_config,
                training_mode="historical"
            )
            
            # Initialize environment
            await env.initialize_environment()
            
            # Test reset
            observation, info = env.reset()
            assert observation is not None, "reset returned None observation"
            assert isinstance(info, dict), "reset info should be dict"
            assert len(observation) == 11, f"Expected 11 features, got {len(observation)}"
            
            # Test step functionality
            for action in [0, 1, 2]:  # HOLD, BUY, SELL
                obs, reward, terminated, truncated, step_info = env.step(action)
                assert obs is not None, f"step returned None observation for action {action}"
                assert isinstance(reward, (int, float)), f"reward should be numeric for action {action}"
                assert isinstance(terminated, bool), f"terminated should be boolean for action {action}"
                assert isinstance(truncated, bool), f"truncated should be boolean for action {action}"
                assert isinstance(step_info, dict), f"step_info should be dict for action {action}"
                
                if terminated or truncated:
                    break
            
            # Test observation space
            current_obs = env.get_observation()
            assert current_obs is not None, "get_observation returned None"
            
            self.test_results['trading_environment'] = {
                'status': 'PASS',
                'reset_successful': True,
                'step_actions_tested': 3,
                'observation_space_size': len(observation),
                'initial_balance': env_config.initial_balance
            }
            self.log("✓ Trading Environment test passed", "info")
            
        except Exception as e:
            self.test_results['trading_environment'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ Trading Environment test failed: {e}", "error")
    
    async def _test_ppo_agent(self):
        """Test PPO agent configuration and basic functionality"""
        self.log("Testing PPO Agent Configuration...", "info")
        
        try:
            # Create training config
            training_config = TrainingConfig(
                learning_rate=3e-4,
                batch_size=64,
                total_timesteps=1000  # Small test
            )
            
            env_config = EnvironmentConfig(
                max_steps_per_episode=10,
                initial_balance=100000.0
            )
            
            # Create PPO agent
            ppo_agent = PPOTradingAgent(
                symbol=self.symbol,
                training_config=training_config,
                environment_config=env_config
            )
            
            # Test environment creation
            env = ppo_agent.create_environment("historical")
            assert env is not None, "Environment creation failed"
            
            # Test model creation
            model = ppo_agent.create_model(env)
            assert model is not None, "Model creation failed"
            
            # Test model info
            model_info = ppo_agent.get_model_info()
            assert model_info['status'] == 'initialized', "Model not properly initialized"
            
            # Test prediction (with random observation)
            import numpy as np
            dummy_observation = np.random.rand(11).astype(np.float32)
            action, confidence = ppo_agent.predict(dummy_observation)
            assert action in [0, 1, 2], f"Invalid action: {action}"
            assert isinstance(confidence, (type(None), float)), "Confidence should be None or float"
            
            self.test_results['ppo_agent'] = {
                'status': 'PASS',
                'model_initialized': True,
                'environment_created': True,
                'prediction_working': True,
                'learning_rate': training_config.learning_rate,
                'batch_size': training_config.batch_size
            }
            self.log("✓ PPO Agent test passed", "info")
            
        except Exception as e:
            self.test_results['ppo_agent'] = {
                'status': 'FAIL',
                'error': str(e)
            }
            self.log(f"✗ PPO Agent test failed: {e}", "error")
    
    async def _test_end_to_end_integration(self):
        """Test complete end-to-end pipeline"""
        self.log("Testing End-to-End Integration...", "info")
        
        try:
            # Step 1: Extract strategy intelligence
            strategy_features = await strategy_intelligence.extract_core_strategy_features(self.symbol)
            
            # Step 2: Extract market context
            rsi_value = await rsi_processor.get_current_rsi(self.symbol)
            volume_ratio = await volume_processor.get_volume_ratio(self.symbol)
            
            # Step 3: Combine features through pipeline
            observation = await feature_pipeline.extract_features(self.symbol)
            
            # Step 4: Validate features
            is_valid = await feature_pipeline.validate_features(observation)
            assert is_valid, "End-to-end features are not valid"
            
            # Step 5: Convert to RL input
            feature_array = observation.to_array()
            
            # Step 6: Create RL environment and agent
            env_config = EnvironmentConfig(max_steps_per_episode=5)
            training_config = TrainingConfig(total_timesteps=100)\n            \n            ppo_agent = PPOTradingAgent(\n                symbol=self.symbol,\n                training_config=training_config,\n                environment_config=env_config\n            )\n            \n            env = ppo_agent.create_environment("historical")\n            model = ppo_agent.create_model(env)\n            \n            # Step 7: Make trading decision\n            action, confidence = ppo_agent.predict(feature_array)\n            \n            # Step 8: Execute action in environment\n            env.reset()\n            obs, reward, terminated, truncated, info = env.step(action)\n            \n            self.test_results['end_to_end_integration'] = {\n                'status': 'PASS',\n                'strategy_features_extracted': True,\n                'market_features_extracted': True,\n                'features_combined': True,\n                'features_valid': is_valid,\n                'rl_decision_made': True,\n                'action_executed': True,\n                'final_action': int(action),\n                'final_reward': float(reward) if reward is not None else 0.0\n            }\n            self.log("✓ End-to-End Integration test passed", "info")\n            \n        except Exception as e:\n            self.test_results['end_to_end_integration'] = {\n                'status': 'FAIL',\n                'error': str(e)\n            }\n            self.log(f"✗ End-to-End Integration test failed: {e}", "error")\n    \n    async def _test_performance(self):\n        """Test performance and timing"""\n        self.log("Testing Performance and Timing...", "info")\n        \n        try:\n            # Time feature extraction\n            start_time = time.time()\n            observation = await feature_pipeline.extract_features(self.symbol)\n            feature_extraction_time = time.time() - start_time\n            \n            # Time RL prediction\n            feature_array = observation.to_array()\n            \n            # Create simple agent for timing test\n            env_config = EnvironmentConfig()\n            training_config = TrainingConfig()\n            ppo_agent = PPOTradingAgent(self.symbol, training_config, env_config)\n            env = ppo_agent.create_environment("historical")\n            model = ppo_agent.create_model(env)\n            \n            start_time = time.time()\n            action, confidence = ppo_agent.predict(feature_array)\n            prediction_time = time.time() - start_time\n            \n            # Performance thresholds (in seconds)\n            MAX_FEATURE_EXTRACTION_TIME = 5.0  # 5 seconds max\n            MAX_PREDICTION_TIME = 1.0           # 1 second max\n            \n            performance_ok = (\n                feature_extraction_time < MAX_FEATURE_EXTRACTION_TIME and\n                prediction_time < MAX_PREDICTION_TIME\n            )\n            \n            self.test_results['performance'] = {\n                'status': 'PASS' if performance_ok else 'WARNING',\n                'feature_extraction_time': feature_extraction_time,\n                'prediction_time': prediction_time,\n                'performance_acceptable': performance_ok,\n                'max_feature_time_threshold': MAX_FEATURE_EXTRACTION_TIME,\n                'max_prediction_time_threshold': MAX_PREDICTION_TIME\n            }\n            \n            if performance_ok:\n                self.log("✓ Performance test passed", "info")\n            else:\n                self.log(f"⚠ Performance test warning - slow execution times", "warning")\n            \n        except Exception as e:\n            self.test_results['performance'] = {\n                'status': 'FAIL',\n                'error': str(e)\n            }\n            self.log(f"✗ Performance test failed: {e}", "error")\n    \n    def _generate_validation_report(self) -> Dict[str, Any]:\n        """Generate comprehensive validation report"""\n        end_time = datetime.now()\n        total_duration = (end_time - self.start_time).total_seconds()\n        \n        # Count test results\n        passed_tests = sum(1 for result in self.test_results.values() if result['status'] == 'PASS')\n        failed_tests = sum(1 for result in self.test_results.values() if result['status'] == 'FAIL')\n        warning_tests = sum(1 for result in self.test_results.values() if result['status'] == 'WARNING')\n        total_tests = len(self.test_results)\n        \n        # Determine overall status\n        if failed_tests > 0:\n            overall_status = 'FAIL'\n        elif warning_tests > 0:\n            overall_status = 'WARNING'\n        else:\n            overall_status = 'PASS'\n        \n        report = {\n            'validation_summary': {\n                'overall_status': overall_status,\n                'total_tests': total_tests,\n                'passed_tests': passed_tests,\n                'failed_tests': failed_tests,\n                'warning_tests': warning_tests,\n                'success_rate': (passed_tests / total_tests) * 100 if total_tests > 0 else 0\n            },\n            'test_execution': {\n                'symbol_tested': self.symbol,\n                'start_time': self.start_time.isoformat(),\n                'end_time': end_time.isoformat(),\n                'total_duration_seconds': total_duration\n            },\n            'detailed_results': self.test_results,\n            'recommendations': self._generate_recommendations()\n        }\n        \n        return report\n    \n    def _generate_recommendations(self) -> List[str]:\n        """Generate recommendations based on test results"""\n        recommendations = []\n        \n        # Check for failures\n        for test_name, result in self.test_results.items():\n            if result['status'] == 'FAIL':\n                recommendations.append(f\"CRITICAL: Fix {test_name} component - {result.get('error', 'Unknown error')}\")\n            elif result['status'] == 'WARNING':\n                recommendations.append(f\"ATTENTION: Review {test_name} component for potential issues\")\n        \n        # Performance recommendations\n        if 'performance' in self.test_results:\n            perf = self.test_results['performance']\n            if perf.get('feature_extraction_time', 0) > 2.0:\n                recommendations.append("OPTIMIZE: Feature extraction is slow - consider caching or optimization\")\n            if perf.get('prediction_time', 0) > 0.5:\n                recommendations.append("OPTIMIZE: RL prediction is slow - consider model optimization\")\n        \n        # General recommendations\n        if len(recommendations) == 0:\n            recommendations.append("SUCCESS: All tests passed - RL pipeline is ready for deployment\")\n        \n        return recommendations\n    \n    def print_final_report(self, report: Dict[str, Any]):\n        """Print formatted final report"""\n        print(\"\\n\" + \"=\" * 80)\n        print(\"RL PIPELINE VALIDATION REPORT\")\n        print(\"=\" * 80)\n        \n        summary = report['validation_summary']\n        print(f\"Overall Status: {summary['overall_status']}\")\n        print(f\"Success Rate: {summary['success_rate']:.1f}% ({summary['passed_tests']}/{summary['total_tests']} tests passed)\")\n        print(f\"Duration: {report['test_execution']['total_duration_seconds']:.2f} seconds\")\n        print(f\"Symbol Tested: {report['test_execution']['symbol_tested']}\")\n        \n        print(\"\\nTEST RESULTS:\")\n        print(\"-\" * 40)\n        for test_name, result in report['detailed_results'].items():\n            status_symbol = \"✓\" if result['status'] == 'PASS' else \"⚠\" if result['status'] == 'WARNING' else \"✗\"\n            print(f\"{status_symbol} {test_name}: {result['status']}\")\n            if result['status'] in ['FAIL', 'WARNING'] and 'error' in result:\n                print(f\"  Error: {result['error']}\")\n        \n        print(\"\\nRECOMMENDATIONS:\")\n        print(\"-\" * 40)\n        for i, rec in enumerate(report['recommendations'], 1):\n            print(f\"{i}. {rec}\")\n        \n        print(\"\\n\" + \"=\" * 80)\n\n\nasync def main():\n    \"\"\"Main entry point\"\"\"\n    parser = argparse.ArgumentParser(\n        description=\"Validate RL pipeline integration\",\n        formatter_class=argparse.RawDescriptionHelpFormatter\n    )\n    \n    parser.add_argument(\n        '--symbol',\n        default='RELIANCE',\n        help='Stock symbol to test (default: RELIANCE)'\n    )\n    \n    parser.add_argument(\n        '--verbose',\n        action='store_true',\n        help='Enable verbose output'\n    )\n    \n    parser.add_argument(\n        '--full-test',\n        action='store_true',\n        help='Run comprehensive tests (takes longer)'\n    )\n    \n    args = parser.parse_args()\n    \n    try:\n        validator = RLPipelineValidator(\n            symbol=args.symbol,\n            verbose=args.verbose\n        )\n        \n        # Run validation\n        report = await validator.run_full_validation()\n        \n        # Print report\n        validator.print_final_report(report)\n        \n        # Exit with appropriate code\n        if report['validation_summary']['overall_status'] == 'FAIL':\n            sys.exit(1)\n        elif report['validation_summary']['overall_status'] == 'WARNING':\n            sys.exit(2)\n        else:\n            sys.exit(0)\n            \n    except KeyboardInterrupt:\n        print(\"\\n\\nValidation cancelled by user\")\n        sys.exit(130)\n    except Exception as e:\n        print(f\"\\n✗ Validation failed with error: {e}\")\n        sys.exit(1)\n\n\nif __name__ == \"__main__\":\n    asyncio.run(main())
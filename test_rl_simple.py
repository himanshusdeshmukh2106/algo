#!/usr/bin/env python3
"""
Simple RL Pipeline Validation Test

This script validates that the key RL components are working correctly.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

async def test_rl_components():
    """Test key RL components"""
    print("🧪 RL Pipeline Validation Test")
    print("=" * 50)
    
    test_results = {}
    
    # Test 1: Import RL Core Components
    print("\n1. Testing RL Core Imports...")
    try:
        from app.rl_core.base_types import TradingAction, StrategyFeatures, MarketFeatures
        from app.rl_core.strategy_intelligence import strategy_intelligence
        from app.rl_core.market_processors import rsi_processor, volume_processor
        from app.rl_core.feature_pipeline import feature_pipeline
        from app.rl_core.trading_environment import TradingEnvironment
        from app.rl_core.ppo_agent import PPOTradingAgent
        print("   ✓ All RL core components imported successfully")
        test_results['imports'] = 'PASS'
    except Exception as e:
        print(f"   ✗ Import failed: {e}")
        test_results['imports'] = f'FAIL: {e}'
    
    # Test 2: Database Tables
    print("\n2. Testing RL Database Tables...")
    try:
        from app.core.config import settings
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy import text
        
        engine = create_async_engine(settings.DATABASE_URL, echo=False)
        
        async with engine.begin() as conn:
            result = await conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name LIKE '%rl_%'
                ORDER BY table_name
            """))
            tables = [row[0] for row in result.fetchall()]
        
        await engine.dispose()
        
        expected_tables = ['rl_models', 'rl_training_sessions', 'simple_rl_observations', 
                          'simple_rl_decisions', 'rl_performance_metrics']
        
        missing_tables = [t for t in expected_tables if t not in tables]
        
        if missing_tables:
            print(f"   ⚠ Missing tables: {missing_tables}")
            test_results['database'] = f'WARNING: Missing {len(missing_tables)} tables'
        else:
            print(f"   ✓ All {len(expected_tables)} RL tables exist")
            test_results['database'] = 'PASS'
            
    except Exception as e:
        print(f"   ✗ Database test failed: {e}")
        test_results['database'] = f'FAIL: {e}'
    
    # Test 3: Configuration
    print("\n3. Testing RL Configuration...")
    try:
        from app.core.config import settings
        
        rl_config = settings.rl
        assert hasattr(rl_config, 'RL_ENABLED')
        assert hasattr(rl_config, 'PPO_LEARNING_RATE')
        assert hasattr(rl_config, 'MODEL_STORAGE_PATH')
        
        print(f"   ✓ RL Configuration accessible")
        print(f"     - RL Enabled: {rl_config.RL_ENABLED}")
        print(f"     - Learning Rate: {rl_config.PPO_LEARNING_RATE}")
        print(f"     - Model Path: {rl_config.MODEL_STORAGE_PATH}")
        test_results['configuration'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ Configuration test failed: {e}")
        test_results['configuration'] = f'FAIL: {e}'
    
    # Test 4: Strategy Intelligence
    print("\n4. Testing Strategy Intelligence...")
    try:
        from app.rl_core.strategy_intelligence import strategy_intelligence
        
        # Test basic feature extraction
        strategy_features = await strategy_intelligence.extract_core_strategy_features("RELIANCE")
        
        print(f"   ✓ Strategy features extracted")
        print(f"     - Pattern Detected: {strategy_features.pattern_detected}")
        print(f"     - Pattern Confidence: {strategy_features.pattern_confidence:.3f}")
        print(f"     - Signal Type: {strategy_features.signal_type.value}")
        print(f"     - ADX Value: {strategy_features.adx_value:.2f}")
        test_results['strategy_intelligence'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ Strategy Intelligence test failed: {e}")
        test_results['strategy_intelligence'] = f'FAIL: {e}'
    
    # Test 5: Market Processors
    print("\n5. Testing Market Processors...")
    try:
        from app.rl_core.market_processors import rsi_processor, volume_processor
        
        # Test RSI
        rsi_value = await rsi_processor.get_current_rsi("RELIANCE")
        rsi_signal = rsi_processor.get_rsi_signal(rsi_value)
        
        # Test Volume
        volume_ratio = await volume_processor.get_volume_ratio("RELIANCE")
        volume_confirmation = volume_processor.get_volume_confirmation(volume_ratio)
        
        print(f"   ✓ Market processors working")
        print(f"     - RSI: {rsi_value:.2f} ({rsi_signal})")
        print(f"     - Volume Ratio: {volume_ratio:.2f} (Confirmation: {volume_confirmation})")
        test_results['market_processors'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ Market Processors test failed: {e}")
        test_results['market_processors'] = f'FAIL: {e}'
    
    # Test 6: Feature Pipeline
    print("\n6. Testing Feature Pipeline...")
    try:
        from app.rl_core.feature_pipeline import feature_pipeline
        
        # Extract features
        observation = await feature_pipeline.extract_features("RELIANCE")
        feature_array = observation.to_array()
        
        print(f"   ✓ Feature pipeline working")
        print(f"     - Feature Vector Length: {len(feature_array)}")
        print(f"     - Features Valid: {await feature_pipeline.validate_features(observation)}")
        test_results['feature_pipeline'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ Feature Pipeline test failed: {e}")
        test_results['feature_pipeline'] = f'FAIL: {e}'
    
    # Test 7: Check PPO Dependencies
    print("\n7. Testing PPO Dependencies...")
    try:
        import stable_baselines3
        import gymnasium 
        import torch
        
        print(f"   ✓ PPO dependencies available")
        print(f"     - Stable-Baselines3: {stable_baselines3.__version__}")
        print(f"     - Gymnasium: {gymnasium.__version__}")
        print(f"     - PyTorch: {torch.__version__}")
        test_results['ppo_dependencies'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ PPO Dependencies test failed: {e}")
        test_results['ppo_dependencies'] = f'FAIL: {e}'
    
    # Test 8: Simple PPO Agent Creation
    print("\n8. Testing PPO Agent Creation...")
    try:
        from app.rl_core.ppo_agent import PPOTradingAgent
        from app.rl_core.base_types import TrainingConfig, EnvironmentConfig
        
        # Create agent with minimal config
        training_config = TrainingConfig(total_timesteps=100)
        env_config = EnvironmentConfig(max_steps_per_episode=5)
        
        agent = PPOTradingAgent("RELIANCE", training_config, env_config)
        
        print(f"   ✓ PPO Agent created successfully")
        print(f"     - Symbol: {agent.symbol}")
        print(f"     - Training Steps: {training_config.total_timesteps}")
        test_results['ppo_agent'] = 'PASS'
        
    except Exception as e:
        print(f"   ✗ PPO Agent test failed: {e}")
        test_results['ppo_agent'] = f'FAIL: {e}'
    
    # Summary
    print("\n" + "=" * 50)
    print("VALIDATION SUMMARY")
    print("=" * 50)
    
    passed = sum(1 for result in test_results.values() if result == 'PASS')
    warnings = sum(1 for result in test_results.values() if result.startswith('WARNING'))
    failed = sum(1 for result in test_results.values() if result.startswith('FAIL'))
    total = len(test_results)
    
    print(f"✓ Passed: {passed}/{total}")
    print(f"⚠ Warnings: {warnings}/{total}")
    print(f"✗ Failed: {failed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")
    
    print("\nDETAILED RESULTS:")
    for test_name, result in test_results.items():
        status_symbol = "✓" if result == 'PASS' else "⚠" if result.startswith('WARNING') else "✗"
        print(f"{status_symbol} {test_name}: {result}")
    
    # Overall status
    if failed > 0:
        print(f"\n❌ VALIDATION FAILED - {failed} critical issues found")
        return False
    elif warnings > 0:
        print(f"\n⚠️ VALIDATION PASSED WITH WARNINGS - {warnings} issues need attention")
        return True
    else:
        print(f"\n✅ VALIDATION PASSED - All tests successful!")
        return True

if __name__ == "__main__":
    print("Starting RL Pipeline Validation...")
    success = asyncio.run(test_rl_components())
    sys.exit(0 if success else 1)
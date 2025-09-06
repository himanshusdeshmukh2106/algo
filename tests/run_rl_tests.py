"""
RL Test Suite Configuration and Runner

This module provides configuration for running the comprehensive
RL test suite and utilities for test execution.
"""

import pytest
import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Test configuration
PYTEST_CONFIG = {
    "addopts": [
        "-v",  # Verbose output
        "--tb=short",  # Short traceback format
        "--strict-markers",  # Strict marker usage
        "--disable-warnings",  # Disable warnings for cleaner output
        "-ra",  # Show all test results summary
    ],
    "testpaths": ["tests"],
    "python_files": ["test_*.py"],
    "python_classes": ["Test*"],
    "python_functions": ["test_*"],
    "markers": [
        "asyncio: marks tests as async",
        "slow: marks tests as slow running",
        "integration: marks tests as integration tests",
        "unit: marks tests as unit tests",
        "rl_components: marks tests that require RL components",
    ],
    "asyncio_mode": "auto",
    "filterwarnings": [
        "ignore::DeprecationWarning",
        "ignore::PendingDeprecationWarning",
    ]
}

def run_rl_tests():
    """
    Run the complete RL test suite.
    
    Returns:
        int: Exit code (0 for success, non-zero for failure)
    """
    print("=" * 60)
    print("NIFTY 50 RL System - Comprehensive Test Suite")
    print("=" * 60)
    
    # Check if RL components are available
    try:
        import app.rl_core
        print("✓ RL components are available")
    except ImportError as e:
        print(f"✗ RL components not available: {e}")
        print("Please install RL dependencies: pip install -r requirements.txt")
        return 1
    
    # Define test files to run
    test_files = [
        "tests/test_rl_core_components.py",
        "tests/test_rl_environment_agent.py", 
        "tests/test_rl_integration.py",
    ]
    
    print("\\nRunning test files:")
    for test_file in test_files:
        print(f"  - {test_file}")
    
    print("\\n" + "=" * 60)
    
    # Run tests with pytest
    args = [
        "-v",  # Verbose
        "--tb=short",  # Short traceback
        "--strict-markers",
        "-ra",  # Show summary
        "--disable-warnings",
    ] + test_files
    
    exit_code = pytest.main(args)
    
    print("\\n" + "=" * 60)
    if exit_code == 0:
        print("✓ All RL tests passed successfully!")
    else:
        print(f"✗ Test suite failed with exit code: {exit_code}")
    print("=" * 60)
    
    return exit_code

def run_specific_test_category(category: str):
    """
    Run tests for a specific category.
    
    Args:
        category: Test category ('unit', 'integration', 'components', 'environment', 'slow')
    """
    category_map = {
        'unit': [
            'tests/test_rl_core_components.py::TestBaseTypes',
            'tests/test_rl_core_components.py::TestStrategyIntelligence',
            'tests/test_rl_core_components.py::TestMarketProcessors',
        ],
        'integration': [
            'tests/test_rl_integration.py',
            'tests/test_rl_environment_agent.py::TestEnvironmentAgentIntegration',
        ],
        'components': [
            'tests/test_rl_core_components.py',
        ],
        'environment': [
            'tests/test_rl_environment_agent.py::TestTradingEnvironment',
            'tests/test_rl_environment_agent.py::TestPPOTradingAgent',
        ],
        'slow': [
            'tests/test_rl_environment_agent.py::TestPPOTradingAgent::test_training_process',
        ]
    }
    
    if category not in category_map:
        print(f"Unknown test category: {category}")
        print(f"Available categories: {list(category_map.keys())}")
        return 1
    
    test_targets = category_map[category]
    
    print(f"Running {category} tests:")
    for target in test_targets:
        print(f"  - {target}")
    
    args = ["-v", "--tb=short"] + test_targets
    return pytest.main(args)

def check_test_environment():
    """
    Check if the test environment is properly set up.
    
    Returns:
        dict: Status of various test requirements
    """
    status = {}
    
    # Check Python version
    status['python_version'] = {
        'required': '3.8+',
        'current': f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        'ok': sys.version_info >= (3, 8)
    }
    
    # Check required packages
    required_packages = [
        'pytest',
        'pytest-asyncio', 
        'numpy',
        'pandas',
        'gymnasium',
        'stable_baselines3',
        'torch',
    ]
    
    package_status = {}
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
            package_status[package] = True
        except ImportError:
            package_status[package] = False
    
    status['packages'] = package_status
    
    # Check RL components
    try:
        from app.rl_core import base_types, strategy_intelligence, trading_environment
        status['rl_components'] = True
    except ImportError as e:
        status['rl_components'] = {'error': str(e), 'available': False}
    
    # Check database connection (mock check)
    try:
        from app.core.config import settings
        rl_enabled = False
        if hasattr(settings, 'rl') and hasattr(settings.rl, 'RL_ENABLED'):
            rl_enabled = settings.rl.RL_ENABLED
        status['config'] = {'available': True, 'rl_enabled': rl_enabled}
    except ImportError:
        status['config'] = {'available': False}
    
    return status

def print_test_environment_status():
    """Print detailed test environment status"""
    status = check_test_environment()
    
    print("Test Environment Status:")
    print("=" * 40)
    
    # Python version
    python_status = status['python_version']
    icon = "✓" if python_status['ok'] else "✗"
    print(f"{icon} Python: {python_status['current']} (required: {python_status['required']})")
    
    # Packages
    print("\\nRequired Packages:")
    for package, available in status['packages'].items():
        icon = "✓" if available else "✗"
        print(f"  {icon} {package}")
    
    # RL Components
    rl_status = status['rl_components']
    if rl_status is True:
        print("\\n✓ RL Components: Available")
    else:
        print(f"\\n✗ RL Components: {rl_status.get('error', 'Not available')}")
    
    # Configuration
    config_status = status['config']
    if config_status['available']:
        rl_enabled = config_status.get('rl_enabled', False)
        print(f"\\n✓ Configuration: Available (RL enabled: {rl_enabled})")
    else:
        print("\\n✗ Configuration: Not available")
    
    print("=" * 40)
    
    # Overall status
    all_packages_ok = all(status['packages'].values())
    overall_ok = (
        python_status['ok'] and 
        all_packages_ok and 
        status['rl_components'] is True
    )
    
    if overall_ok:
        print("\\n✓ Test environment is ready!")
        return True
    else:
        print("\\n✗ Test environment has issues that need to be resolved.")
        return False

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="RL Test Suite Runner")
    parser.add_argument(
        "--category", 
        choices=['unit', 'integration', 'components', 'environment', 'slow'],
        help="Run specific test category"
    )
    parser.add_argument(
        "--check-env", 
        action="store_true",
        help="Check test environment setup"
    )
    
    args = parser.parse_args()
    
    if args.check_env:
        env_ok = print_test_environment_status()
        sys.exit(0 if env_ok else 1)
    elif args.category:
        exit_code = run_specific_test_category(args.category)
        sys.exit(exit_code)
    else:
        exit_code = run_rl_tests()
        sys.exit(exit_code)
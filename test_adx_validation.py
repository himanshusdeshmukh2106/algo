#!/usr/bin/env python3
"""
Test script to verify ADX validation behavior in EMA Trap Strategy
"""

import sys
sys.path.append('.')

from app.strategies.ema_trap_strategy import EMATrapStrategy

def test_adx_validation():
    """Test ADX validation behavior"""
    strategy = EMATrapStrategy()
    
    # Test cases
    test_cases = [
        (20, False),  # Below minimum
        (25, True),   # At minimum
        (30, True),   # Above minimum
        (40, True),   # Well above minimum
    ]
    
    print("Testing _is_adx_valid method:")
    for adx_value, expected in test_cases:
        result = strategy._is_adx_valid(adx_value)
        status = "✓" if result == expected else "✗"
        print(f"  ADX {adx_value}: {result} (expected {expected}) {status}")
    
    print("\nTesting adx_min and adx_max values:")
    print(f"  adx_min: {strategy.adx_min}")
    print(f"  adx_max: {strategy.adx_max}")

if __name__ == "__main__":
    test_adx_validation()
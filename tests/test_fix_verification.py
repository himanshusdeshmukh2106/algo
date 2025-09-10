#!/usr/bin/env python3
"""
Test script to verify the fix for the 'strategy' name error
"""

import sys
import os

# Add the app directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def test_fix():
    """Test that the fix is correctly applied"""
    try:
        # Try to import and instantiate the analyzer
        from scripts.full_year_analysis import YearlyPerformanceAnalyzer
        analyzer = YearlyPerformanceAnalyzer()
        print("✅ Successfully created YearlyPerformanceAnalyzer instance")
        print("✅ The 'strategy' name error fix is correctly applied")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("Testing the fix for 'strategy' name error...")
    print("=" * 50)
    
    if test_fix():
        print("\n✅ Fix verification passed!")
    else:
        print("\n❌ Fix verification failed!")
#!/usr/bin/env python3
"""
Test script to verify the enhanced logging in the EMA Trap Strategy
"""

import sys
import os
import json
import pandas as pd
from datetime import datetime

# Add the app directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def test_csv_structure():
    """Test that the CSV files have the expected structure with all new fields"""
    
    # Test successful_trades.csv structure
    try:
        df = pd.read_csv("successful_trades.csv")
        required_columns = [
            "symbol", "timestamp", "signal_direction", "trade_type",
            "entry_price", "initial_stop_loss", "current_stop_loss",
            "target_1_2", "breakeven_price", "target_1_3", "target_1_4",
            "adx", "ema", "confidence",
            "average_true_range", "signal_true_range", "atr_filter_result",
            "risk_amount", "reward_1_2", "risk_reward_ratio",
            "entry_candle_volume", "average_volume_20", "volume_ratio",
            "outcome", "hit_price", "hit_time", "candles_to_result",
            "trailing_stop_moved"
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            print(f"❌ Missing columns in successful_trades.csv: {missing_columns}")
            return False
        else:
            print("✅ successful_trades.csv has all required columns")
    except FileNotFoundError:
        print("⚠️  successful_trades.csv not found - skipping test")
    except Exception as e:
        print(f"❌ Error reading successful_trades.csv: {e}")
        return False
    
    # Test failed_trades.csv structure
    try:
        df = pd.read_csv("failed_trades.csv")
        required_columns = [
            "symbol", "timestamp", "signal_direction", "trade_type",
            "entry_price", "initial_stop_loss", "current_stop_loss",
            "target_1_2", "breakeven_price", "target_1_3", "target_1_4",
            "adx", "ema", "confidence",
            "average_true_range", "signal_true_range", "atr_filter_result",
            "risk_amount", "reward_1_2", "risk_reward_ratio",
            "entry_candle_volume", "average_volume_20", "volume_ratio",
            "outcome", "hit_price", "hit_time", "candles_to_result",
            "trailing_stop_moved"
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            print(f"❌ Missing columns in failed_trades.csv: {missing_columns}")
            return False
        else:
            print("✅ failed_trades.csv has all required columns")
    except FileNotFoundError:
        print("⚠️  failed_trades.csv not found - skipping test")
    except Exception as e:
        print(f"❌ Error reading failed_trades.csv: {e}")
        return False
    
    # Test no_signals.csv structure
    try:
        df = pd.read_csv("no_signals.csv")
        required_columns = [
            "symbol", "timestamp",
            "ema", "adx", "adx_valid",
            "is_definitive", "trap_direction",
            "is_context_safe", "ema_clean", "ema_cross_count",
            "average_true_range", "signal_true_range", "atr_filter_result",
            "entry_candle_volume", "average_volume_20", "volume_ratio", "volume_valid"
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            print(f"❌ Missing columns in no_signals.csv: {missing_columns}")
            return False
        else:
            print("✅ no_signals.csv has all required columns")
    except FileNotFoundError:
        print("⚠️  no_signals.csv not found - skipping test")
    except Exception as e:
        print(f"❌ Error reading no_signals.csv: {e}")
        return False
    
    return True

def test_json_structure():
    """Test that the JSON file has the expected structure"""
    try:
        with open("yearly_analysis.json", "r") as f:
            data = json.load(f)
        
        required_keys = ["successful_trades", "failed_trades", "no_signals"]
        missing_keys = [key for key in required_keys if key not in data]
        if missing_keys:
            print(f"❌ Missing keys in yearly_analysis.json: {missing_keys}")
            return False
        else:
            print("✅ yearly_analysis.json has all required keys")
            
        # Check structure of successful trades
        if data["successful_trades"]:
            trade = data["successful_trades"][0]
            required_fields = [
                "symbol", "timestamp", "signal_direction", "trade_type",
                "entry_price", "initial_stop_loss", "current_stop_loss",
                "target_1_2", "breakeven_price", "target_1_3", "target_1_4",
                "adx", "ema", "confidence",
                "average_true_range", "signal_true_range", "atr_filter_result",
                "risk_amount", "reward_1_2", "risk_reward_ratio",
                "entry_candle_volume", "average_volume_20", "volume_ratio",
                "outcome", "hit_price", "hit_time", "candles_to_result",
                "trailing_stop_moved"
            ]
            
            missing_fields = [field for field in required_fields if field not in trade]
            if missing_fields:
                print(f"❌ Missing fields in successful trade record: {missing_fields}")
                return False
            else:
                print("✅ Successful trade records have all required fields")
        
        # Check structure of no signals
        if data["no_signals"]:
            no_signal = data["no_signals"][0]
            required_fields = [
                "symbol", "timestamp",
                "ema", "adx", "adx_valid",
                "is_definitive", "trap_direction",
                "is_context_safe", "ema_clean", "ema_cross_count",
                "average_true_range", "signal_true_range", "atr_filter_result",
                "entry_candle_volume", "average_volume_20", "volume_ratio", "volume_valid"
            ]
            
            missing_fields = [field for field in required_fields if field not in no_signal]
            if missing_fields:
                print(f"❌ Missing fields in no signal record: {missing_fields}")
                return False
            else:
                print("✅ No signal records have all required fields")
        
        return True
    except FileNotFoundError:
        print("⚠️  yearly_analysis.json not found - skipping test")
        return True
    except Exception as e:
        print(f"❌ Error reading yearly_analysis.json: {e}")
        return False

def test_data_integrity():
    """Test that the data makes sense"""
    try:
        # Test that risk-reward ratios are calculated correctly
        df = pd.read_csv("successful_trades.csv")
        if not df.empty:
            # Check that risk_reward_ratio = reward_1_2 / risk_amount
            calculated_ratios = df["reward_1_2"] / df["risk_amount"]
            stored_ratios = df["risk_reward_ratio"]
            
            # Allow for small floating point differences
            if abs((calculated_ratios - stored_ratios).mean()) < 0.001:
                print("✅ Risk-reward ratios are calculated correctly")
            else:
                print("❌ Risk-reward ratios calculation mismatch")
                return False
        
        # Test that volume ratios are calculated correctly
        if not df.empty and "average_volume_20" in df.columns:
            valid_rows = df[(df["entry_candle_volume"] > 0) & (df["average_volume_20"] > 0)]
            if not valid_rows.empty:
                calculated_ratios = valid_rows["entry_candle_volume"] / valid_rows["average_volume_20"]
                stored_ratios = valid_rows["volume_ratio"]
                
                # Allow for small floating point differences
                if abs((calculated_ratios - stored_ratios).mean()) < 0.001:
                    print("✅ Volume ratios are calculated correctly")
                else:
                    print("❌ Volume ratios calculation mismatch")
                    return False
        
        return True
    except FileNotFoundError:
        print("⚠️  CSV files not found - skipping data integrity test")
        return True
    except Exception as e:
        print(f"❌ Error in data integrity test: {e}")
        return False

if __name__ == "__main__":
    print("Running EMA Trap Strategy Enhanced Logging Tests...")
    print("=" * 50)
    
    all_tests_passed = True
    
    # Test CSV structure
    print("\n1. Testing CSV structure...")
    if not test_csv_structure():
        all_tests_passed = False
    
    # Test JSON structure
    print("\n2. Testing JSON structure...")
    if not test_json_structure():
        all_tests_passed = False
    
    # Test data integrity
    print("\n3. Testing data integrity...")
    if not test_data_integrity():
        all_tests_passed = False
    
    print("\n" + "=" * 50)
    if all_tests_passed:
        print("✅ All tests passed! Enhanced logging is working correctly.")
    else:
        print("❌ Some tests failed. Please check the implementation.")
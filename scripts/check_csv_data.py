#!/usr/bin/env python3
"""
Script to check the CSV data and verify volume information is included
"""

import pandas as pd

def check_csv_data():
    """Check the CSV files for volume data"""
    print("Checking successful_trades.csv...")
    try:
        df = pd.read_csv("successful_trades.csv")
        print(f"Total rows: {len(df)}")
        print("Columns:", list(df.columns))
        print("\nFirst few rows:")
        print(df.head())
        
        # Check if volume data is present
        if 'entry_candle_volume' in df.columns:
            print(f"\nVolume data check:")
            print(f"Non-zero volume entries: {len(df[df['entry_candle_volume'] > 0])}")
            print(f"Zero volume entries: {len(df[df['entry_candle_volume'] == 0])}")
            print(f"Average volume: {df['entry_candle_volume'].mean():.0f}")
        else:
            print("Volume column not found!")
            
    except Exception as e:
        print(f"Error reading successful_trades.csv: {e}")
    
    print("\n" + "="*50)
    
    print("Checking failed_trades.csv...")
    try:
        df = pd.read_csv("failed_trades.csv")
        print(f"Total rows: {len(df)}")
        print("Columns:", list(df.columns))
        print("\nFirst few rows:")
        print(df.head())
        
        # Check if volume data is present
        if 'entry_candle_volume' in df.columns:
            print(f"\nVolume data check:")
            print(f"Non-zero volume entries: {len(df[df['entry_candle_volume'] > 0])}")
            print(f"Zero volume entries: {len(df[df['entry_candle_volume'] == 0])}")
            print(f"Average volume: {df['entry_candle_volume'].mean():.0f}")
        else:
            print("Volume column not found!")
            
    except Exception as e:
        print(f"Error reading failed_trades.csv: {e}")

if __name__ == "__main__":
    check_csv_data()
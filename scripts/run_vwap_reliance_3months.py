#!/usr/bin/env python3
"""
VWAP Crossover Strategy Analysis - RELIANCE 3 Months
Quick runner script for 3-month analysis

Usage:
python scripts/run_vwap_reliance_3months.py
"""

import asyncio
import sys
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.append('.')

from app.core.logging import setup_logging, get_logger
setup_logging(log_level="INFO")

from scripts.comprehensive_vwap_crossover_analysis import run_vwap_crossover_analysis, initialize_zerodha

logger = get_logger(__name__)

async def main():
    """Run VWAP crossover analysis for RELIANCE - last 3 months"""
    try:
        logger.info("=== VWAP CROSSOVER STRATEGY ANALYSIS - RELIANCE (3 MONTHS) ===")
        
        # Calculate 3-month date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=90)  # 3 months
        
        start_date_str = start_date.strftime("%Y-%m-%d")
        end_date_str = end_date.strftime("%Y-%m-%d")
        
        logger.info(f"Analysis period: {start_date_str} to {end_date_str}")
        logger.info("Symbol: RELIANCE")
        logger.info("Timeframe: 5-minute candles")
        
        # Initialize Zerodha integration
        logger.info("Initializing Zerodha integration...")
        zerodha_initialized = await initialize_zerodha()
        if not zerodha_initialized:
            logger.error("Zerodha integration is required for this analysis")
            return
        
        # Run VWAP crossover analysis
        logger.info("Starting VWAP crossover analysis...")
        success = await run_vwap_crossover_analysis(start_date_str, end_date_str)
        
        if success:
            logger.info("=== ANALYSIS COMPLETED SUCCESSFULLY ===")
            logger.info("Check the generated CSV files:")
            logger.info("- vwap_crossover_successful_trades_[timestamp].csv")
            logger.info("- vwap_crossover_failed_trades_[timestamp].csv") 
            logger.info("- vwap_crossover_no_signals_[timestamp].csv")
            logger.info("- vwap_crossover_regime_filtered_[timestamp].csv")
            logger.info("- vwap_crossover_analysis_summary_[timestamp].csv")
        else:
            logger.error("Analysis failed")
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Error running analysis: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
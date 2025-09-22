#!/usr/bin/env python3
"""
Quick VWAP Crossover Strategy Test Script
A simplified version for quick testing and validation
"""

import argparse
import asyncio
import sys
from datetime import datetime, timedelta, time
from typing import List, Dict, Any
import pandas as pd
import json

sys.path.append('.')

from app.core.logging import setup_logging, get_logger
setup_logging(log_level="INFO")

from app.strategies.vwap_crossover_strategy import VWAPCrossoverStrategy
from app.strategies.regime_detection_strategy import RegimeDetectionStrategy, ActiveModule
from app.models.schemas import CandleDataSchema
from app.services.zerodha_integration import zerodha_integration
from app.core.config import settings

logger = get_logger(__name__)

class QuickVWAPTest:
    def __init__(self):
        self.vwap_strategy = VWAPCrossoverStrategy()
        self.regime_strategy = RegimeDetectionStrategy()
        self.results = {"signals": [], "summary": {}}
    
    async def fetch_data(self, symbol: str, days: int) -> List[CandleDataSchema]:
        try:
            if not zerodha_integration.initialized:
                success = await zerodha_integration.initialize()
                if not success:
                    return []
            
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            candles = await zerodha_integration.client.get_historical_data(
                symbol, start_date, end_date, "5minute"
            )
            
            candle_data = [
                CandleDataSchema(
                    symbol=symbol, timestamp=c["timestamp"], open=c["open"],
                    high=c["high"], low=c["low"], close=c["close"], volume=c["volume"]
                ) for c in candles
            ]
            
            return sorted(candle_data, key=lambda x: x.timestamp)
        except Exception as e:
            logger.error(f"Error fetching data: {e}")
            return []
    
    async def test_strategy(self, symbol: str, days: int):
        candles = await self.fetch_data(symbol, days)
        if len(candles) < 50:
            logger.error("Insufficient data")
            return
        
        signals_found = 0
        trending_periods = 0
        
        for i in range(50, len(candles)):
            current_candle = candles[i]
            if current_candle.timestamp.time() < time(9, 15):
                continue
                
            analysis_candles = candles[i-49:i+1]
            regime_signal = await self.regime_strategy.analyze_symbol(symbol, analysis_candles)
            
            if regime_signal and regime_signal.active_module == ActiveModule.CROSSOVER:
                trending_periods += 1
                vwap_signal = await self.vwap_strategy.analyze_symbol(symbol, analysis_candles)
                
                if vwap_signal:
                    signals_found += 1
                    signal_info = {
                        "timestamp": current_candle.timestamp.isoformat(),
                        "signal_type": vwap_signal.signal_type.value,
                        "entry_price": vwap_signal.entry_price,
                        "stop_loss": vwap_signal.stop_loss,
                        "target_1_2": vwap_signal.target_1_2,
                        "vwap": vwap_signal.vwap_value,
                        "ema5": vwap_signal.ema5_value,
                        "atr": vwap_signal.atr_value,
                        "volume_ratio": vwap_signal.volume_ratio,
                        "risk_amount": vwap_signal.risk_amount
                    }
                    self.results["signals"].append(signal_info)
                    
                    logger.info(f"Signal #{signals_found}: {vwap_signal.signal_type.value}")
                    logger.info(f"  Entry: {vwap_signal.entry_price}, Stop: {vwap_signal.stop_loss}")
                    logger.info(f"  VWAP: {vwap_signal.vwap_value:.2f}, Volume: {vwap_signal.volume_ratio*100:.0f}%")
        
        self.results["summary"] = {
            "symbol": symbol,
            "signals_generated": signals_found,
            "trending_periods": trending_periods
        }
        
        logger.info(f"=== RESULTS ===")
        logger.info(f"Signals: {signals_found}, Trending periods: {trending_periods}")
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(f"vwap_test_{timestamp}.json", "w") as f:
            json.dump(self.results, f, indent=2)

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="RELIANCE")
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args()
    
    tester = QuickVWAPTest()
    await tester.test_strategy(args.symbol, args.days)

if __name__ == "__main__":
    asyncio.run(main())
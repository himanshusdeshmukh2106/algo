#!/usr/bin/env python3
"""
Test VWAP Mean Reversion Strategy (Module 2) with Real Zerodha Data

Simple test script for the VWAP mean reversion strategy implementation.
"""

import asyncio
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Add the app directory to the path
sys.path.append('.')

from app.core.logging import setup_logging, get_logger
from app.core.config import settings
from app.models.schemas import CandleDataSchema
from app.strategies.vwap_mean_reversion_strategy import vwap_mean_reversion_strategy, VWAPMeanReversionSignalType
from app.strategies.regime_detection_strategy import regime_detection_strategy, ActiveModule
from app.services.zerodha_integration import zerodha_integration
from app.services.strategy_manager import strategy_manager

# Setup logging
setup_logging(log_level="INFO")
logger = get_logger(__name__)

class SimpleMeanReversionTest:
    """Simple test for VWAP mean reversion strategy"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS"]
        
    async def initialize_zerodha(self) -> bool:
        """Initialize Zerodha integration"""
        try:
            logger.info("Initializing Zerodha integration")
            
            if not settings.ZERODHA_API_KEY or not settings.ZERODHA_ACCESS_TOKEN:
                logger.error("Zerodha credentials not found")
                return False
            
            success = await zerodha_integration.initialize()
            if not success:
                logger.error("Failed to initialize Zerodha")
                return False
            
            logger.info("Zerodha integration successful")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Zerodha: {str(e)}")
            return False
    
    async def fetch_data(self, symbol: str) -> List[CandleDataSchema]:
        """Fetch real market data"""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=7)
            
            logger.info(f"Fetching data for {symbol}")
            
            raw_candles = await zerodha_integration.client.get_historical_data(
                symbol, start_date, end_date, "5minute"
            )
            
            candles = []
            for candle_data in raw_candles:
                candle = CandleDataSchema(
                    symbol=symbol,
                    timestamp=candle_data["timestamp"],
                    open=candle_data["open"],
                    high=candle_data["high"],
                    low=candle_data["low"],
                    close=candle_data["close"],
                    volume=candle_data["volume"]
                )
                candles.append(candle)
            
            logger.info(f"Fetched {len(candles)} candles for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching data: {str(e)}")
            return []
    
    async def test_mean_reversion(self, symbol: str) -> Dict[str, Any]:
        """Test mean reversion strategy"""
        try:
            logger.info(f"Testing mean reversion for {symbol}")
            
            candles = await self.fetch_data(symbol)
            
            if len(candles) < 20:
                return {"status": "insufficient_data", "candles": len(candles)}
            
            # Test with different ATR multipliers
            results = {}
            test_multipliers = [1.5, 2.0, 2.5, 3.0]
            
            for n in test_multipliers:
                logger.info(f"Testing with ATR multiplier N={n}")
                vwap_mean_reversion_strategy.set_atr_multiplier(n)
                
                signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candles)
                
                if signal:
                    results[f"N_{n}"] = {
                        "signal_detected": True,
                        "signal_type": signal.signal_type.value,
                        "condition": signal.condition.value,
                        "entry_price": signal.entry_price,
                        "vwap": signal.vwap_value,
                        "upper_band": signal.upper_band,
                        "lower_band": signal.lower_band,
                        "distance_from_vwap_percent": round(signal.distance_from_vwap * 100, 2),
                        "strength": signal.signal_strength.value
                    }
                    logger.info(f"Signal detected with N={n}: {signal.signal_type.value}")
                else:
                    results[f"N_{n}"] = {"signal_detected": False}
                    logger.info(f"No signal with N={n}")
            
            return {
                "status": "success", 
                "symbol": symbol,
                "results": results,
                "candles_analyzed": len(candles)
            }
                
        except Exception as e:
            logger.error(f"Error testing {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_regime_integration(self, symbol: str) -> Dict[str, Any]:
        """Test integration with regime detection"""
        try:
            logger.info(f"Testing regime integration for {symbol}")
            
            candles = await self.fetch_data(symbol)
            
            if len(candles) < 50:
                return {"status": "insufficient_data"}
            
            # Run regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
            
            if regime_signal:
                logger.info(f"Regime: {regime_signal.regime.value}")
                logger.info(f"Module: {regime_signal.active_module.value}")
                
                # Check if mean reversion should be active
                mean_reversion_active = (regime_signal.active_module == ActiveModule.MEAN_REVERSION)
                
                if mean_reversion_active:
                    # Test mean reversion strategy
                    vwap_mean_reversion_strategy.set_atr_multiplier(2.0)
                    signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candles)
                    
                    return {
                        "status": "success",
                        "regime": regime_signal.regime.value,
                        "module": regime_signal.active_module.value,
                        "mean_reversion_active": True,
                        "signal_generated": signal is not None,
                        "signal_type": signal.signal_type.value if signal else None
                    }
                else:
                    return {
                        "status": "success", 
                        "regime": regime_signal.regime.value,
                        "module": regime_signal.active_module.value,
                        "mean_reversion_active": False,
                        "reason": "crossover_module_active"
                    }
            else:
                return {"status": "no_regime_detected"}
                
        except Exception as e:
            logger.error(f"Error in regime integration: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def run_test(self) -> Dict[str, Any]:
        """Run comprehensive test"""
        try:
            logger.info("Starting VWAP Mean Reversion Strategy Test")
            
            # Initialize Zerodha
            if not await self.initialize_zerodha():
                return {"status": "initialization_failed"}
            
            results = {
                "test_timestamp": datetime.now().isoformat(),
                "strategy": "VWAP_MEAN_REVERSION_MODULE_2",
                "data_source": "REAL_ZERODHA_API",
                "test_results": {}
            }
            
            for symbol in self.test_symbols:
                logger.info(f"\n=== TESTING {symbol} ===")
                
                symbol_results = {}
                
                # Test 1: Mean reversion signals
                symbol_results["mean_reversion"] = await self.test_mean_reversion(symbol)
                
                # Test 2: Regime integration
                symbol_results["regime_integration"] = await self.test_regime_integration(symbol)
                
                results["test_results"][symbol] = symbol_results
            
            # Generate summary
            signals_detected = 0
            integrations_success = 0
            
            for symbol_data in results["test_results"].values():
                mr_results = symbol_data.get("mean_reversion", {}).get("results", {})
                for n_result in mr_results.values():
                    if n_result.get("signal_detected", False):
                        signals_detected += 1
                        break
                
                if symbol_data.get("regime_integration", {}).get("status") == "success":
                    integrations_success += 1
            
            results["summary"] = {
                "total_symbols": len(self.test_symbols),
                "signals_detected": signals_detected,
                "integration_successes": integrations_success,
                "success_rate": f"{(integrations_success/len(self.test_symbols))*100:.1f}%"
            }
            
            logger.info("\n" + "="*60)
            logger.info("VWAP MEAN REVERSION TEST SUMMARY")
            logger.info("="*60)
            logger.info(f"Strategy: VWAP Mean Reversion (Module 2)")
            logger.info(f"Data Source: REAL Zerodha API")
            logger.info(f"Symbols Tested: {len(self.test_symbols)}")
            logger.info(f"Signals Detected: {signals_detected}")
            logger.info(f"Integration Success Rate: {results['summary']['success_rate']}")
            
            if integrations_success > 0:
                logger.info("✓ VWAP MEAN REVERSION STRATEGY IMPLEMENTED!")
            else:
                logger.warning("⚠ Strategy needs review")
            
            return results
            
        except Exception as e:
            logger.error(f"Error in test: {str(e)}")
            return {"status": "error", "error": str(e)}

async def main():
    """Main test function"""
    try:
        tester = SimpleMeanReversionTest()
        results = await tester.run_test()
        
        logger.info(f"\nTest completed: {results.get('summary', {})}")
        return results
        
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    asyncio.run(main())
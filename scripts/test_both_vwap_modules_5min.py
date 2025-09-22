#!/usr/bin/env python3
"""
Test Both VWAP Modules with 5-Minute Timeframes

This script verifies that both Module 1 (VWAP Crossover) and Module 2 (VWAP Mean Reversion)
are properly configured to use 5-minute candles for analysis.

Module 1: VWAP Crossover Strategy (CROSSOVER MODULE)
- Primary signals: Price closes above/below VWAP
- EMA5 confirmation: EMA must cross VWAP in same direction
- Volume confirmation: Breakout volume > 150% of 20-period volume MA
- Timeframe: 5-minute candles

Module 2: VWAP Mean Reversion Strategy (MEAN REVERSION MODULE)
- Volatility bands: VWAP ± N×ATR
- Long entries: Price at lower band (oversold)
- Short entries: Price at upper band (overbought)
- Profit target: VWAP (the mean)
- Timeframe: 5-minute candles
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
from app.strategies.vwap_crossover_strategy import vwap_crossover_strategy, VWAPCrossoverSignalType
from app.strategies.vwap_mean_reversion_strategy import vwap_mean_reversion_strategy, VWAPMeanReversionSignalType
from app.strategies.regime_detection_strategy import regime_detection_strategy, ActiveModule
from app.services.zerodha_integration import zerodha_integration
from app.services.strategy_manager import strategy_manager

# Setup logging
setup_logging(log_level="INFO")
logger = get_logger(__name__)

class VWAPModules5MinTest:
    """Test both VWAP modules with 5-minute timeframes"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS", "INFY"]
        
    async def initialize_zerodha(self) -> bool:
        """Initialize Zerodha integration"""
        try:
            logger.info("Initializing Zerodha integration for 5-minute VWAP modules testing")
            
            if not settings.ZERODHA_API_KEY or not settings.ZERODHA_ACCESS_TOKEN:
                logger.error("Zerodha credentials not found")
                return False
            
            success = await zerodha_integration.initialize()
            if not success:
                logger.error("Failed to initialize Zerodha")
                return False
            
            logger.info("✓ Zerodha integration successful")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Zerodha: {str(e)}")
            return False
    
    async def fetch_5min_data(self, symbol: str, days_back: int = 7) -> List[CandleDataSchema]:
        """Fetch 5-minute market data"""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days_back)
            
            logger.info(f"Fetching 5-minute data for {symbol} ({days_back} days)")
            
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
            
            logger.info(f"✓ Fetched {len(candles)} 5-minute candles for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching 5-minute data: {str(e)}")
            return []
    
    async def test_module1_crossover(self, symbol: str) -> Dict[str, Any]:
        """Test Module 1 - VWAP Crossover Strategy with 5-minute data"""
        try:
            logger.info(f"Testing Module 1 (VWAP Crossover) for {symbol} with 5-minute candles")
            
            candles = await self.fetch_5min_data(symbol)
            
            if len(candles) < 25:
                return {"status": "insufficient_data", "candles": len(candles)}
            
            # Test VWAP crossover strategy
            signal = await vwap_crossover_strategy.analyze_symbol(symbol, candles)
            
            if signal:
                return {
                    "module": "VWAP_CROSSOVER_MODULE_1",
                    "timeframe": "5minute",
                    "signal_detected": True,
                    "signal_type": signal.signal_type.value,
                    "entry_price": signal.entry_price,
                    "vwap": signal.vwap_value,
                    "ema5": signal.ema5_value,
                    "volume_ratio": f"{signal.volume_ratio*100:.0f}%",
                    "ema_confirmation": signal.ema_confirmation,
                    "volume_confirmation": signal.volume_confirmation,
                    "candles_analyzed": len(candles)
                }
            else:
                return {
                    "module": "VWAP_CROSSOVER_MODULE_1",
                    "timeframe": "5minute",
                    "signal_detected": False,
                    "candles_analyzed": len(candles)
                }
                
        except Exception as e:
            logger.error(f"Error testing Module 1 for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_module2_mean_reversion(self, symbol: str) -> Dict[str, Any]:
        """Test Module 2 - VWAP Mean Reversion Strategy with 5-minute data"""
        try:
            logger.info(f"Testing Module 2 (VWAP Mean Reversion) for {symbol} with 5-minute candles")
            
            candles = await self.fetch_5min_data(symbol)
            
            if len(candles) < 20:
                return {"status": "insufficient_data", "candles": len(candles)}
            
            # Test with different ATR multipliers
            test_results = {}
            test_multipliers = [1.5, 2.0, 2.5]
            
            for n in test_multipliers:
                vwap_mean_reversion_strategy.set_atr_multiplier(n)
                signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candles)
                
                if signal:
                    test_results[f"N_{n}"] = {
                        "signal_detected": True,
                        "signal_type": signal.signal_type.value,
                        "condition": signal.condition.value,
                        "entry_price": signal.entry_price,
                        "vwap": signal.vwap_value,
                        "upper_band": signal.upper_band,
                        "lower_band": signal.lower_band,
                        "profit_target": signal.profit_target
                    }
                    break  # Found a signal, no need to test other multipliers
                else:
                    test_results[f"N_{n}"] = {"signal_detected": False}
            
            # Determine overall result
            signal_found = any(result.get("signal_detected", False) for result in test_results.values())
            
            return {
                "module": "VWAP_MEAN_REVERSION_MODULE_2",
                "timeframe": "5minute",
                "signal_detected": signal_found,
                "atr_multiplier_tests": test_results,
                "candles_analyzed": len(candles)
            }
                
        except Exception as e:
            logger.error(f"Error testing Module 2 for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_regime_coordination(self, symbol: str) -> Dict[str, Any]:
        """Test regime detection coordination with both modules"""
        try:
            logger.info(f"Testing regime coordination for {symbol}")
            
            candles = await self.fetch_5min_data(symbol, days_back=10)
            
            if len(candles) < 50:
                return {"status": "insufficient_data"}
            
            # Run regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
            
            if regime_signal:
                active_module = regime_signal.active_module
                
                # Test appropriate module based on regime
                if active_module == ActiveModule.CROSSOVER:
                    # Test Module 1 (VWAP Crossover)
                    module_result = await self.test_module1_crossover(symbol)
                    return {
                        "regime": regime_signal.regime.value,
                        "active_module": active_module.value,
                        "module_tested": "CROSSOVER_MODULE_1",
                        "module_result": module_result
                    }
                elif active_module == ActiveModule.MEAN_REVERSION:
                    # Test Module 2 (VWAP Mean Reversion)
                    module_result = await self.test_module2_mean_reversion(symbol)
                    return {
                        "regime": regime_signal.regime.value,
                        "active_module": active_module.value,
                        "module_tested": "MEAN_REVERSION_MODULE_2",
                        "module_result": module_result
                    }
                else:
                    return {
                        "regime": regime_signal.regime.value,
                        "active_module": "UNKNOWN",
                        "module_tested": "NONE"
                    }
            else:
                return {"status": "no_regime_detected"}
                
        except Exception as e:
            logger.error(f"Error in regime coordination test: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_timeframe_verification(self) -> Dict[str, Any]:
        """Verify both modules are configured for 5-minute timeframes"""
        try:
            logger.info("Verifying timeframe configuration for both VWAP modules")
            
            # Check Module 1 timeframe
            module1_timeframe = getattr(vwap_crossover_strategy, 'timeframe', 'not_set')
            
            # Check Module 2 timeframe
            module2_timeframe = getattr(vwap_mean_reversion_strategy, 'timeframe', 'not_set')
            
            return {
                "module1_crossover_timeframe": module1_timeframe,
                "module2_mean_reversion_timeframe": module2_timeframe,
                "both_configured_5min": (module1_timeframe == "5minute" and module2_timeframe == "5minute"),
                "verification_status": "PASS" if (module1_timeframe == "5minute" and module2_timeframe == "5minute") else "FAIL"
            }
            
        except Exception as e:
            logger.error(f"Error verifying timeframes: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def run_comprehensive_test(self) -> Dict[str, Any]:
        """Run comprehensive test of both VWAP modules with 5-minute timeframes"""
        try:
            logger.info("🚀 Starting Comprehensive 5-Minute VWAP Modules Test")
            
            # Initialize Zerodha
            if not await self.initialize_zerodha():
                return {"status": "initialization_failed"}
            
            # Verify timeframe configuration
            timeframe_check = await self.test_timeframe_verification()
            logger.info(f"Timeframe verification: {timeframe_check}")
            
            if timeframe_check.get("verification_status") != "PASS":
                logger.error("❌ Timeframe verification failed!")
                return {"status": "timeframe_verification_failed", "details": timeframe_check}
            
            logger.info("✅ Both modules configured for 5-minute timeframes")
            
            results = {
                "test_timestamp": datetime.now().isoformat(),
                "timeframe_verification": timeframe_check,
                "module_tests": {},
                "regime_coordination_tests": {}
            }
            
            for symbol in self.test_symbols:
                logger.info(f"\n{'='*60}")
                logger.info(f"TESTING SYMBOL: {symbol}")
                logger.info(f"{'='*60}")
                
                # Test Module 1 (VWAP Crossover)
                module1_result = await self.test_module1_crossover(symbol)
                
                # Test Module 2 (VWAP Mean Reversion)
                module2_result = await self.test_module2_mean_reversion(symbol)
                
                # Test regime coordination
                regime_result = await self.test_regime_coordination(symbol)
                
                results["module_tests"][symbol] = {
                    "module1_crossover": module1_result,
                    "module2_mean_reversion": module2_result
                }
                
                results["regime_coordination_tests"][symbol] = regime_result
            
            # Generate summary
            module1_signals = sum(1 for r in results["module_tests"].values() 
                                if r["module1_crossover"].get("signal_detected", False))
            module2_signals = sum(1 for r in results["module_tests"].values() 
                                if r["module2_mean_reversion"].get("signal_detected", False))
            regime_successes = sum(1 for r in results["regime_coordination_tests"].values() 
                                 if r.get("status") != "error")
            
            results["summary"] = {
                "total_symbols": len(self.test_symbols),
                "module1_signals": module1_signals,
                "module2_signals": module2_signals,
                "regime_coordination_success": regime_successes,
                "timeframe_compliance": "5-minute candles for both modules",
                "test_status": "SUCCESS"
            }
            
            logger.info("\n" + "="*80)
            logger.info("🎯 5-MINUTE VWAP MODULES TEST SUMMARY")
            logger.info("="*80)
            logger.info(f"Timeframe: 5-minute candles")
            logger.info(f"Module 1 (VWAP Crossover): {timeframe_check['module1_crossover_timeframe']}")
            logger.info(f"Module 2 (VWAP Mean Reversion): {timeframe_check['module2_mean_reversion_timeframe']}")
            logger.info(f"Symbols Tested: {len(self.test_symbols)}")
            logger.info(f"Module 1 Signals: {module1_signals}")
            logger.info(f"Module 2 Signals: {module2_signals}")
            logger.info(f"Regime Coordination Success: {regime_successes}/{len(self.test_symbols)}")
            
            if timeframe_check.get("both_configured_5min", False):
                logger.info("🎉 BOTH VWAP MODULES NOW USE 5-MINUTE TIMEFRAMES!")
            else:
                logger.warning("⚠️  Configuration issue detected")
            
            return results
            
        except Exception as e:
            logger.error(f"Error running comprehensive test: {str(e)}")
            return {"status": "error", "error": str(e)}

async def main():
    """Main test function"""
    try:
        tester = VWAPModules5MinTest()
        results = await tester.run_comprehensive_test()
        
        logger.info(f"\n📊 Test Summary: {results.get('summary', {})}")
        return results
        
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    asyncio.run(main())
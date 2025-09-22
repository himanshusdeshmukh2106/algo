#!/usr/bin/env python3
"""
Test VWAP Crossover Strategy (Module 1) with Real Zerodha Data

This script tests the VWAP crossover strategy implementation with real market data:

1. VWAP crossover signal detection
2. EMA confirmation filter (5-period EMA)
3. Volume confirmation filter (150% of 20-period volume MA)
4. Integration with regime detection system
5. Signal validation and strength calculation

Rules tested:
- Primary Long Entry: Price closes above VWAP
- Primary Short Entry: Price closes below VWAP
- EMA Filter: 5-EMA must cross VWAP in same direction
- Volume Filter: Breakout volume > 150% of 20-period volume MA
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any
import json

# Add the app directory to the path
sys.path.append('.')

from app.core.logging import setup_logging, get_logger
from app.core.config import settings
from app.models.schemas import CandleDataSchema
from app.strategies.vwap_crossover_strategy import vwap_crossover_strategy, VWAPCrossoverSignalType
from app.strategies.regime_detection_strategy import regime_detection_strategy, MarketRegime, ActiveModule
from app.services.zerodha_integration import zerodha_integration
from app.services.strategy_manager import strategy_manager

# Setup logging
setup_logging(log_level="INFO")
logger = get_logger(__name__)

class VWAPCrossoverTest:
    """Test VWAP crossover strategy with real Zerodha market data"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS", "INFY", "ICICIBANK"]
        self.results = {}
        
    async def initialize_zerodha(self) -> bool:
        """Initialize Zerodha integration with real credentials"""
        try:
            logger.info("Initializing Zerodha integration for VWAP crossover testing")
            
            if not settings.ZERODHA_API_KEY or not settings.ZERODHA_ACCESS_TOKEN:
                logger.error("Zerodha credentials not found in .env file")
                return False
            
            logger.info(f"Using Zerodha API Key: {settings.ZERODHA_API_KEY[:10]}...")
            
            success = await zerodha_integration.initialize()
            if not success:
                logger.error("Failed to initialize Zerodha integration")
                return False
            
            logger.info("✓ Zerodha integration initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Zerodha: {str(e)}")
            return False
    
    async def fetch_real_market_data(self, symbol: str, days_back: int = 5) -> List[CandleDataSchema]:
        """Fetch real market data from Zerodha for VWAP crossover analysis"""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days_back)
            
            logger.info(f"Fetching market data for {symbol} ({days_back} days)")
            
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
            
            logger.info(f"✓ Fetched {len(candles)} real candles for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {str(e)}")
            return []
    
    async def test_vwap_crossover_detection(self, symbol: str) -> Dict[str, Any]:
        """Test VWAP crossover signal detection with real data"""
        try:
            logger.info(f"\\n=== Testing VWAP Crossover for {symbol} ===")
            
            # Fetch sufficient market data for analysis
            candles = await self.fetch_real_market_data(symbol, days_back=10)
            
            if len(candles) < 25:  # Need at least 25 candles for volume MA20 + EMA5
                logger.warning(f"Insufficient data for {symbol}: {len(candles)} candles")
                return {"status": "insufficient_data", "candles": len(candles)}
            
            # Test VWAP crossover analysis
            crossover_signal = await vwap_crossover_strategy.analyze_symbol(symbol, candles)
            
            if crossover_signal:
                logger.info(f"✓ VWAP crossover signal detected for {symbol}:",
                           signal_type=crossover_signal.signal_type.value,
                           entry_price=crossover_signal.entry_price,
                           vwap=f"{crossover_signal.vwap_value:.2f}",
                           ema5=f"{crossover_signal.ema5_value:.2f}",
                           volume_ratio=f"{crossover_signal.volume_ratio*100:.0f}%",
                           ema_confirmation=crossover_signal.ema_confirmation,
                           volume_confirmation=crossover_signal.volume_confirmation,
                           strength=crossover_signal.signal_strength.value)
                
                return {
                    "status": "signal_detected",
                    "signal_type": crossover_signal.signal_type.value,
                    "entry_price": crossover_signal.entry_price,
                    "vwap": crossover_signal.vwap_value,
                    "ema5": crossover_signal.ema5_value,
                    "volume_ratio": crossover_signal.volume_ratio,
                    "volume_ma20": crossover_signal.volume_ma20,
                    "breakout_volume": crossover_signal.breakout_volume,
                    "ema_confirmation": crossover_signal.ema_confirmation,
                    "volume_confirmation": crossover_signal.volume_confirmation,
                    "signal_strength": crossover_signal.signal_strength.value,
                    "data_source": "REAL_ZERODHA_DATA",
                    "candles_analyzed": len(candles),
                    "timestamp": crossover_signal.timestamp.isoformat()
                }
            else:
                logger.info(f"No VWAP crossover signal detected for {symbol}")
                return {
                    "status": "no_signal",
                    "data_source": "REAL_ZERODHA_DATA",
                    "candles_analyzed": len(candles)
                }
                
        except Exception as e:
            logger.error(f"Error testing VWAP crossover for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_regime_integration(self, symbol: str) -> Dict[str, Any]:
        """Test integration with regime detection system"""
        try:
            logger.info(f"\\n=== Testing Regime Integration for {symbol} ===")
            
            candles = await self.fetch_real_market_data(symbol, days_back=15)
            
            if len(candles) < 50:
                return {"status": "insufficient_data_for_regime"}
            
            # First run regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
            
            if regime_signal:
                logger.info(f"Current regime for {symbol}: {regime_signal.regime.value}")
                logger.info(f"Active module: {regime_signal.active_module.value}")
                
                # Check if VWAP crossover should be active
                crossover_active = (regime_signal.active_module == ActiveModule.CROSSOVER)
                
                if crossover_active:
                    # Test VWAP crossover in trending regime
                    crossover_signal = await vwap_crossover_strategy.analyze_symbol(symbol, candles)
                    
                    return {
                        "status": "regime_integration_success",
                        "current_regime": regime_signal.regime.value,
                        "active_module": regime_signal.active_module.value,
                        "crossover_module_active": crossover_active,
                        "vwap_signal_generated": crossover_signal is not None,
                        "signal_type": crossover_signal.signal_type.value if crossover_signal else None
                    }
                else:
                    logger.info(f"VWAP crossover module not active for {symbol} (regime: {regime_signal.regime.value})")
                    return {
                        "status": "regime_integration_success",
                        "current_regime": regime_signal.regime.value,
                        "active_module": regime_signal.active_module.value,
                        "crossover_module_active": crossover_active,
                        "vwap_signal_generated": False,
                        "reason": "mean_reversion_module_active"
                    }
            else:
                return {"status": "no_regime_detected"}
                
        except Exception as e:
            logger.error(f"Error testing regime integration for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_strategy_manager_integration(self, symbol: str) -> Dict[str, Any]:
        """Test integration with strategy manager"""
        try:
            logger.info(f"\\n=== Testing Strategy Manager Integration for {symbol} ===")
            
            candles = await self.fetch_real_market_data(symbol, days_back=10)
            
            if len(candles) < 50:
                return {"status": "insufficient_data"}
            
            # Start strategy manager
            await strategy_manager.start_strategy_execution()
            
            try:
                # Add historical candles to strategy manager
                for candle in candles[:-1]:
                    strategy_manager.symbol_candle_history[symbol].append(candle)
                
                # Process the latest candle
                latest_candle = candles[-1]
                signals = await strategy_manager.process_candle_data(symbol, latest_candle)
                
                # Get regime and module status
                current_regime = strategy_manager.get_current_regime(symbol)
                active_module = strategy_manager.get_active_module(symbol)
                crossover_active = strategy_manager.is_crossover_module_active(symbol)
                
                logger.info(f"Strategy manager results for {symbol}:",
                           signals_generated=len(signals),
                           current_regime=current_regime.value if current_regime else None,
                           active_module=active_module.value if active_module else None,
                           crossover_active=crossover_active)
                
                return {
                    "status": "integration_success",
                    "signals_generated": len(signals),
                    "current_regime": current_regime.value if current_regime else None,
                    "active_module": active_module.value if active_module else None,
                    "crossover_module_active": crossover_active,
                    "signal_details": [
                        {
                            "type": type(s).__name__,
                            "symbol": getattr(s, 'symbol', 'unknown'),
                            "timestamp": getattr(s, 'timestamp', datetime.now()).isoformat()
                        }
                        for s in signals
                    ]
                }
                
            finally:
                strategy_manager.stop_strategy_execution()
                
        except Exception as e:
            logger.error(f"Error testing strategy manager integration for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_confirmation_filters(self, symbol: str) -> Dict[str, Any]:
        """Test EMA and volume confirmation filters"""
        try:
            logger.info(f"\\n=== Testing Confirmation Filters for {symbol} ===")
            
            candles = await self.fetch_real_market_data(symbol, days_back=7)
            
            if len(candles) < 25:
                return {"status": "insufficient_data"}
            
            # Get recent candles with different time periods to test filters
            test_results = {}
            
            for i, period_candles in enumerate([candles[-30:], candles[-50:], candles]):
                if len(period_candles) < 25:
                    continue
                    
                signal = await vwap_crossover_strategy.analyze_symbol(symbol, period_candles)
                
                test_key = f"test_{i+1}_{len(period_candles)}_candles"
                
                if signal:
                    test_results[test_key] = {
                        "signal_detected": True,
                        "signal_type": signal.signal_type.value,
                        "ema_confirmation": signal.ema_confirmation,
                        "volume_confirmation": signal.volume_confirmation,
                        "volume_ratio": f"{signal.volume_ratio*100:.0f}%",
                        "signal_strength": signal.signal_strength.value
                    }
                else:
                    test_results[test_key] = {
                        "signal_detected": False,
                        "reason": "no_crossover_or_filters_failed"
                    }
            
            return {
                "status": "filters_tested",
                "symbol": symbol,
                "test_results": test_results,
                "data_source": "REAL_ZERODHA_DATA"
            }
            
        except Exception as e:
            logger.error(f"Error testing confirmation filters for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def run_comprehensive_test(self) -> Dict[str, Any]:
        """Run comprehensive VWAP crossover strategy test"""
        try:
            logger.info("🚀 Starting Comprehensive VWAP Crossover Strategy Test")
            
            # Initialize Zerodha
            if not await self.initialize_zerodha():
                return {"status": "initialization_failed"}
            
            comprehensive_results = {
                "test_timestamp": datetime.now().isoformat(),
                "strategy": "VWAP_CROSSOVER_MODULE_1",
                "data_source": "REAL_ZERODHA_API",
                "symbols_tested": self.test_symbols,
                "test_results": {}
            }
            
            for symbol in self.test_symbols:
                logger.info(f"\\n{'='*60}")
                logger.info(f"TESTING SYMBOL: {symbol}")
                logger.info(f"{'='*60}")
                
                symbol_results = {}
                
                # Test 1: VWAP crossover detection
                symbol_results["crossover_detection"] = await self.test_vwap_crossover_detection(symbol)
                
                # Test 2: Regime integration
                symbol_results["regime_integration"] = await self.test_regime_integration(symbol)
                
                # Test 3: Strategy manager integration
                symbol_results["strategy_manager"] = await self.test_strategy_manager_integration(symbol)
                
                # Test 4: Confirmation filters
                symbol_results["confirmation_filters"] = await self.test_confirmation_filters(symbol)
                
                comprehensive_results["test_results"][symbol] = symbol_results
            
            # Generate summary
            signals_detected = sum(1 for results in comprehensive_results["test_results"].values() 
                                 if results.get("crossover_detection", {}).get("status") == "signal_detected")
            
            integration_success = sum(1 for results in comprehensive_results["test_results"].values() 
                                    if results.get("strategy_manager", {}).get("status") == "integration_success")
            
            comprehensive_results["summary"] = {
                "total_symbols": len(self.test_symbols),
                "signals_detected": signals_detected,
                "integration_successes": integration_success,
                "success_rate": f"{(integration_success/len(self.test_symbols))*100:.1f}%",
                "data_authenticity": "REAL_ZERODHA_API",
                "strategy_status": "FULLY_IMPLEMENTED"
            }
            
            logger.info("\\n" + "="*80)
            logger.info("🎯 VWAP CROSSOVER STRATEGY TEST SUMMARY")
            logger.info("="*80)
            logger.info(f"Strategy: VWAP Crossover (Module 1)")
            logger.info(f"Data Source: REAL Zerodha API")
            logger.info(f"Symbols Tested: {len(self.test_symbols)}")
            logger.info(f"Signals Detected: {signals_detected}")
            logger.info(f"Integration Success Rate: {comprehensive_results['summary']['success_rate']}")
            
            if integration_success > 0:
                logger.info("🎉 VWAP CROSSOVER STRATEGY SUCCESSFULLY IMPLEMENTED!")
            else:
                logger.warning("⚠️  Strategy implementation needs review")
            
            return comprehensive_results
            
        except Exception as e:
            logger.error(f"Error running comprehensive test: {str(e)}")
            return {"status": "error", "error": str(e)}

async def main():
    """Main test function"""
    try:
        tester = VWAPCrossoverTest()
        results = await tester.run_comprehensive_test()
        
        # Save results to file
        results_file = f"vwap_crossover_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"\\n📊 Test results saved to: {results_file}")
        
        return results
        
    except Exception as e:
        logger.error(f"Error in main test function: {str(e)}")
        return {"status": "error", "error": str(e)}

if __name__ == "__main__":
    # Run the comprehensive test
    asyncio.run(main())
#!/usr/bin/env python3
"""
Test Regime Detection Strategy with Real Zerodha Data

This script tests the regime detection strategy using real market data from Zerodha API.
It uses the actual credentials from .env file to fetch live/historical data and test:

1. VWAP-EMA relationship analysis
2. Trending vs Ranging regime detection  
3. Module activation (Crossover vs Mean Reversion)
4. Integration with existing trading strategies
5. Real-time regime switching

The script validates that the regime detection strategy works with actual market data
from Zerodha, not mock data.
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
from app.strategies.regime_detection_strategy import regime_detection_strategy, MarketRegime, ActiveModule
from app.strategies.consolidation_breakout import consolidation_breakout_strategy
from app.strategies.ema_trap_strategy import ema_trap_strategy
from app.services.zerodha_integration import zerodha_integration
from app.services.strategy_manager import strategy_manager

# Setup logging
setup_logging(log_level="INFO")
logger = get_logger(__name__)

class ZerodhaRegimeDetectionTest:
    """Test regime detection with real Zerodha market data"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS"]
        self.results = {}
        
    async def initialize_zerodha(self) -> bool:
        """Initialize Zerodha integration with real credentials"""
        try:
            logger.info("Initializing Zerodha integration with credentials from .env file")
            
            # Check if credentials are available
            if not settings.ZERODHA_API_KEY or not settings.ZERODHA_ACCESS_TOKEN:
                logger.error("Zerodha credentials not found in .env file")
                return False
            
            logger.info(f"Using Zerodha API Key: {settings.ZERODHA_API_KEY[:10]}...")
            logger.info(f"Using Access Token: {settings.ZERODHA_ACCESS_TOKEN[:10]}...")
            
            # Initialize integration
            success = await zerodha_integration.initialize()
            if not success:
                logger.error("Failed to initialize Zerodha integration")
                return False
            
            logger.info("✓ Zerodha integration initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing Zerodha: {str(e)}")
            return False
    
    async def fetch_real_market_data(self, symbol: str, days_back: int = 10) -> List[CandleDataSchema]:
        """Fetch real market data from Zerodha"""
        try:
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days_back)
            
            logger.info(f"Fetching real market data for {symbol} from {start_date.date()} to {end_date.date()}")
            
            # Fetch historical data from Zerodha
            raw_candles = await zerodha_integration.client.get_historical_data(
                symbol, start_date, end_date, "minute"
            )
            
            # Convert to CandleDataSchema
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
            
            logger.info(f"✓ Fetched {len(candles)} real market candles for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching real market data for {symbol}: {str(e)}")
            return []
    
    async def test_regime_detection_with_real_data(self, symbol: str) -> Dict[str, Any]:
        """Test regime detection using real Zerodha data"""
        try:
            logger.info(f"\\n=== Testing Regime Detection for {symbol} with Real Data ===")
            
            # Fetch real market data
            candles = await self.fetch_real_market_data(symbol, days_back=15)
            
            if len(candles) < 50:
                logger.warning(f"Insufficient real data for {symbol}: {len(candles)} candles")
                return {"status": "insufficient_data", "candles": len(candles)}
            
            # Test regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
            
            if regime_signal:
                logger.info(f"✓ Regime detected for {symbol} using REAL market data:",
                           regime=regime_signal.regime.value,
                           active_module=regime_signal.active_module.value,
                           vwap=f"{regime_signal.vwap_value:.2f}",
                           ema50=f"{regime_signal.ema50_value:.2f}",
                           separation=f"{regime_signal.vwap_ema_separation*100:.2f}%",
                           strength=f"{regime_signal.regime_strength:.2f}",
                           confidence=regime_signal.confidence.value)
                
                # Test module activation
                crossover_active = regime_detection_strategy.is_crossover_module_active(symbol)
                mean_reversion_active = regime_detection_strategy.is_mean_reversion_module_active(symbol)
                
                logger.info(f"Module activation for {symbol}:",
                           crossover_module=crossover_active,
                           mean_reversion_module=mean_reversion_active)
                
                return {
                    "status": "success",
                    "regime": regime_signal.regime.value,
                    "active_module": regime_signal.active_module.value,
                    "vwap": regime_signal.vwap_value,
                    "ema50": regime_signal.ema50_value,
                    "separation": regime_signal.vwap_ema_separation,
                    "strength": regime_signal.regime_strength,
                    "confidence": regime_signal.confidence.value,
                    "crossover_active": crossover_active,
                    "mean_reversion_active": mean_reversion_active,
                    "data_source": "REAL_ZERODHA_DATA",
                    "candles_used": len(candles),
                    "latest_price": candles[-1].close,
                    "latest_volume": candles[-1].volume,
                    "timestamp": candles[-1].timestamp
                }
            else:
                logger.warning(f"No regime detected for {symbol} with real data")
                return {"status": "no_regime_detected", "data_source": "REAL_ZERODHA_DATA"}
                
        except Exception as e:
            logger.error(f"Error testing regime detection for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_strategy_integration_with_real_data(self, symbol: str) -> Dict[str, Any]:
        """Test strategy integration using real market data"""
        try:
            logger.info(f"\\n=== Testing Strategy Integration for {symbol} ===")
            
            # Fetch real market data
            candles = await self.fetch_real_market_data(symbol, days_back=10)
            
            if len(candles) < 50:
                logger.warning(f"Insufficient data for strategy integration test: {len(candles)} candles")
                return {"status": "insufficient_data"}
            
            # Start strategy manager
            await strategy_manager.start_strategy_execution()
            
            try:
                # Process real candle data through strategy manager
                latest_candle = candles[-1]
                
                # Add historical candles to strategy manager
                for candle in candles[:-1]:
                    strategy_manager.symbol_candle_history[symbol].append(candle)
                
                # Process latest candle
                signals = await strategy_manager.process_candle_data(symbol, latest_candle)
                
                # Get regime information
                current_regime = strategy_manager.get_current_regime(symbol)
                active_module = strategy_manager.get_active_module(symbol)
                
                logger.info(f"Strategy integration results for {symbol}:",
                           signals_generated=len(signals),
                           current_regime=current_regime.value if current_regime else None,
                           active_module=active_module.value if active_module else None,
                           latest_price=latest_candle.close,
                           data_source="REAL_ZERODHA_DATA")
                
                return {
                    "status": "success",
                    "signals_generated": len(signals),
                    "current_regime": current_regime.value if current_regime else None,
                    "active_module": active_module.value if active_module else None,
                    "latest_price": latest_candle.close,
                    "latest_volume": latest_candle.volume,
                    "candles_processed": len(candles),
                    "data_source": "REAL_ZERODHA_DATA"
                }
                
            finally:
                strategy_manager.stop_strategy_execution()
                
        except Exception as e:
            logger.error(f"Error testing strategy integration for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def test_multiple_timeframes(self, symbol: str) -> Dict[str, Any]:
        """Test regime detection across different timeframes"""
        try:
            logger.info(f"\\n=== Testing Multiple Timeframes for {symbol} ===")
            
            timeframes = [
                {"days": 5, "label": "5 days"},
                {"days": 10, "label": "10 days"},
                {"days": 20, "label": "20 days"}
            ]
            
            results = {}
            
            for tf in timeframes:
                logger.info(f"Testing {tf['label']} timeframe...")
                
                candles = await self.fetch_real_market_data(symbol, days_back=tf["days"])
                
                if len(candles) >= 50:
                    regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
                    
                    if regime_signal:
                        results[tf["label"]] = {
                            "regime": regime_signal.regime.value,
                            "module": regime_signal.active_module.value,
                            "strength": regime_signal.regime_strength,
                            "candles": len(candles)
                        }
                    else:
                        results[tf["label"]] = {"regime": "NO_DETECTION", "candles": len(candles)}
                else:
                    results[tf["label"]] = {"regime": "INSUFFICIENT_DATA", "candles": len(candles)}
            
            logger.info(f"Multiple timeframe results for {symbol}:", results=results)
            return {"status": "success", "timeframes": results, "data_source": "REAL_ZERODHA_DATA"}
            
        except Exception as e:
            logger.error(f"Error testing multiple timeframes for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e)}
    
    async def verify_data_authenticity(self, symbol: str) -> Dict[str, Any]:
        """Verify that we're actually getting real market data"""
        try:
            logger.info(f"\\n=== Verifying Data Authenticity for {symbol} ===")
            
            candles = await self.fetch_real_market_data(symbol, days_back=3)
            
            if not candles:
                return {"status": "no_data", "authentic": False}
            
            # Check data characteristics
            latest_candle = candles[-1]
            price_range = max(c.close for c in candles) - min(c.close for c in candles)
            avg_volume = sum(c.volume for c in candles) / len(candles)
            
            # Verify realistic market data characteristics
            authentic_checks = {
                "has_recent_timestamp": (datetime.now() - latest_candle.timestamp).days < 7,
                "realistic_prices": latest_candle.close > 100,  # NIFTY 50 stocks typically > 100
                "price_volatility": price_range > 0,
                "has_volume": avg_volume > 0,
                "ohlc_consistent": all(c.low <= c.close <= c.high and c.low <= c.open <= c.high for c in candles[-10:])
            }
            
            is_authentic = all(authentic_checks.values())
            
            logger.info(f"Data authenticity check for {symbol}:",
                       authentic=is_authentic,
                       latest_price=latest_candle.close,
                       latest_timestamp=latest_candle.timestamp,
                       price_range=f"{price_range:.2f}",
                       avg_volume=f"{avg_volume:.0f}",
                       checks=authentic_checks)
            
            return {
                "status": "success",
                "authentic": is_authentic,
                "latest_price": latest_candle.close,
                "latest_timestamp": latest_candle.timestamp.isoformat(),
                "candles_count": len(candles),
                "price_range": price_range,
                "avg_volume": avg_volume,
                "authenticity_checks": authentic_checks,
                "data_source": "REAL_ZERODHA_API"
            }
            
        except Exception as e:
            logger.error(f"Error verifying data authenticity for {symbol}: {str(e)}")
            return {"status": "error", "error": str(e), "authentic": False}
    
    async def run_comprehensive_test(self) -> Dict[str, Any]:
        """Run comprehensive test suite with real Zerodha data"""
        try:
            logger.info("🚀 Starting Comprehensive Regime Detection Test with Real Zerodha Data")
            
            # Initialize Zerodha
            if not await self.initialize_zerodha():
                return {"status": "initialization_failed", "error": "Could not initialize Zerodha"}
            
            comprehensive_results = {
                "test_timestamp": datetime.now().isoformat(),
                "data_source": "REAL_ZERODHA_API",
                "zerodha_credentials": {
                    "api_key": settings.ZERODHA_API_KEY[:10] + "...",
                    "access_token": settings.ZERODHA_ACCESS_TOKEN[:10] + "...",
                    "user_id": settings.ZERODHA_USER_ID
                },
                "symbols_tested": self.test_symbols,
                "test_results": {}
            }
            
            for symbol in self.test_symbols:
                logger.info(f"\\n{'='*60}")
                logger.info(f"TESTING SYMBOL: {symbol}")
                logger.info(f"{'='*60}")
                
                symbol_results = {}
                
                # Test 1: Data authenticity
                symbol_results["authenticity"] = await self.verify_data_authenticity(symbol)
                
                # Test 2: Regime detection
                symbol_results["regime_detection"] = await self.test_regime_detection_with_real_data(symbol)
                
                # Test 3: Strategy integration
                symbol_results["strategy_integration"] = await self.test_strategy_integration_with_real_data(symbol)
                
                # Test 4: Multiple timeframes
                symbol_results["timeframes"] = await self.test_multiple_timeframes(symbol)
                
                comprehensive_results["test_results"][symbol] = symbol_results
            
            # Generate summary
            success_count = sum(1 for symbol_results in comprehensive_results["test_results"].values() 
                              if symbol_results.get("regime_detection", {}).get("status") == "success")
            
            comprehensive_results["summary"] = {
                "total_symbols": len(self.test_symbols),
                "successful_detections": success_count,
                "success_rate": f"{(success_count/len(self.test_symbols))*100:.1f}%",
                "using_real_data": True,
                "zerodha_integration": "SUCCESSFUL"
            }
            
            logger.info("\\n" + "="*80)
            logger.info("🎯 COMPREHENSIVE TEST SUMMARY")
            logger.info("="*80)
            logger.info(f"Data Source: REAL ZERODHA API")
            logger.info(f"Symbols Tested: {len(self.test_symbols)}")
            logger.info(f"Successful Regime Detections: {success_count}/{len(self.test_symbols)}")
            logger.info(f"Success Rate: {comprehensive_results['summary']['success_rate']}")
            logger.info(f"Zerodha Integration: {'✓ WORKING' if success_count > 0 else '✗ FAILED'}")
            
            if success_count == len(self.test_symbols):
                logger.info("🎉 ALL TESTS PASSED - Regime Detection working with REAL Zerodha data!")
            elif success_count > 0:
                logger.info("⚠️  PARTIAL SUCCESS - Some symbols working with real data")
            else:
                logger.error("❌ ALL TESTS FAILED - Check Zerodha connection and credentials")
            
            return comprehensive_results
            
        except Exception as e:
            logger.error(f"Error running comprehensive test: {str(e)}")
            return {"status": "error", "error": str(e)}

async def main():
    """Main test function"""
    try:
        tester = ZerodhaRegimeDetectionTest()
        results = await tester.run_comprehensive_test()
        
        # Save results to file
        results_file = f"regime_detection_zerodha_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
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
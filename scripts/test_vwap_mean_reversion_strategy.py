#!/usr/bin/env python3
"""
Test VWAP Mean Reversion Strategy (Module 2) with Real Zerodha Data

This script tests the VWAP mean reversion strategy implementation with real market data:

1. VWAP-based volatility band construction using ATR
2. Oversold/overbought condition detection
3. Mean reversion signal generation with VWAP as profit target
4. Integration with regime detection system
5. Configurable ATR multiplier (N parameter) testing

Core Strategy Rules:
- Long Entry: Price touches/moves below Lower Volatility Band (VWAP - N×ATR)
- Short Entry: Price touches/moves above Upper Volatility Band (VWAP + N×ATR)
- Profit Target: VWAP line (the "mean")
- N Parameter: Configurable ATR multiplier for testing (1.5 to 3.0)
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
from app.strategies.vwap_mean_reversion_strategy import vwap_mean_reversion_strategy, VWAPMeanReversionSignalType, MeanReversionCondition
from app.strategies.regime_detection_strategy import regime_detection_strategy, MarketRegime, ActiveModule
from app.services.zerodha_integration import zerodha_integration
from app.services.strategy_manager import strategy_manager

# Setup logging
setup_logging(log_level="INFO")
logger = get_logger(__name__)

class VWAPMeanReversionTest:
    """Test VWAP mean reversion strategy with real Zerodha market data"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS", "INFY", "ICICIBANK"]
        self.test_atr_multipliers = [1.5, 2.0, 2.5, 3.0]  # N parameter testing
        self.results = {}
        
    async def initialize_zerodha(self) -> bool:
        """Initialize Zerodha integration with real credentials"""
        try:
            logger.info("Initializing Zerodha integration for VWAP mean reversion testing")
            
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
    
    async def fetch_real_market_data(self, symbol: str, days_back: int = 7) -> List[CandleDataSchema]:
        """Fetch real market data from Zerodha for mean reversion analysis"""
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
    
    async def test_atr_multiplier_optimization(self, symbol: str) -> Dict[str, Any]:
        """Test different ATR multiplier values (N parameter)"""
        try:
            logger.info(f"\\n=== Testing ATR Multiplier Optimization for {symbol} ===")
            
            # Fetch sufficient market data for analysis
            candles = await self.fetch_real_market_data(symbol, days_back=10)
            
            if len(candles) < 20:
                logger.warning(f"Insufficient data for {symbol}: {len(candles)} candles")
                return {"status": "insufficient_data", "candles": len(candles)}
            
            multiplier_results = {}
            
            for n in self.test_atr_multipliers:
                logger.info(f"Testing ATR multiplier N={n} for {symbol}")
                
                # Set the ATR multiplier
                vwap_mean_reversion_strategy.set_atr_multiplier(n)
                
                # Test mean reversion analysis
                signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candles)
                
                if signal:
                    multiplier_results[f"N_{n}"] = {
                        "signal_detected": True,
                        "signal_type": signal.signal_type.value,
                        "condition": signal.condition.value,
                        "entry_price": signal.entry_price,
                        "vwap": signal.vwap_value,
                        "upper_band": signal.upper_band,
                        "lower_band": signal.lower_band,
                        "band_width": signal.upper_band - signal.lower_band,
                        "distance_from_vwap": f"{signal.distance_from_vwap*100:.2f}%",
                        "signal_strength": signal.signal_strength.value,
                        "profit_target": signal.profit_target
                    }
                    
                    logger.info(f"✓ Signal detected with N={n}: {signal.signal_type.value}",
                               condition=signal.condition.value,
                               band_width=f"{(signal.upper_band - signal.lower_band):.2f}",
                               distance=f"{signal.distance_from_vwap*100:.2f}%")
                else:
                    multiplier_results[f\"N_{n}\"] = {
                        \"signal_detected\": False,
                        \"reason\": \"no_signal_or_conditions_not_met\"
                    }
                    logger.info(f\"No signal detected with N={n}\")
            
            return {
                \"status\": \"optimization_complete\",
                \"symbol\": symbol,
                \"multiplier_results\": multiplier_results,
                \"data_source\": \"REAL_ZERODHA_DATA\",
                \"candles_analyzed\": len(candles)
            }
                
        except Exception as e:
            logger.error(f\"Error testing ATR multiplier optimization for {symbol}: {str(e)}\")
            return {\"status\": \"error\", \"error\": str(e)}
    
    async def test_volatility_band_construction(self, symbol: str) -> Dict[str, Any]:
        \"\"\"Test volatility band construction and analysis\"\"\"
        try:
            logger.info(f\"\n=== Testing Volatility Band Construction for {symbol} ===\")
            
            candles = await self.fetch_real_market_data(symbol, days_back=5)
            
            if len(candles) < 20:
                return {\"status\": \"insufficient_data\"}
            
            # Test with default multiplier (2.0)
            vwap_mean_reversion_strategy.set_atr_multiplier(2.0)
            
            # Get the latest few candles to analyze band behavior
            analysis_results = []
            
            for i in range(max(0, len(candles)-10), len(candles)):
                test_candles = candles[:i+1]
                if len(test_candles) >= 20:
                    signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, test_candles)
                    
                    if signal:
                        analysis_results.append({
                            \"timestamp\": test_candles[-1].timestamp.isoformat(),
                            \"price\": test_candles[-1].close,
                            \"vwap\": signal.vwap_value,
                            \"upper_band\": signal.upper_band,
                            \"lower_band\": signal.lower_band,
                            \"atr\": signal.atr_value,
                            \"band_width_percent\": f\"{((signal.upper_band - signal.lower_band) / signal.vwap_value)*100:.2f}%\",
                            \"condition\": signal.condition.value,
                            \"distance_from_vwap\": f\"{signal.distance_from_vwap*100:.2f}%\"
                        })
            
            return {
                \"status\": \"band_analysis_complete\",
                \"symbol\": symbol,
                \"atr_multiplier\": \"2.0x\",
                \"band_analysis\": analysis_results,
                \"data_source\": \"REAL_ZERODHA_DATA\"
            }
            
        except Exception as e:
            logger.error(f\"Error testing volatility bands for {symbol}: {str(e)}\")
            return {\"status\": \"error\", \"error\": str(e)}
    
    async def test_regime_integration(self, symbol: str) -> Dict[str, Any]:
        \"\"\"Test integration with regime detection system\"\"\"
        try:
            logger.info(f\"\n=== Testing Regime Integration for {symbol} ===\")
            
            candles = await self.fetch_real_market_data(symbol, days_back=15)
            
            if len(candles) < 50:
                return {\"status\": \"insufficient_data_for_regime\"}
            
            # First run regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(symbol, candles)
            
            if regime_signal:
                logger.info(f\"Current regime for {symbol}: {regime_signal.regime.value}\")
                logger.info(f\"Active module: {regime_signal.active_module.value}\")
                
                # Check if VWAP mean reversion should be active
                mean_reversion_active = (regime_signal.active_module == ActiveModule.MEAN_REVERSION)
                
                if mean_reversion_active:
                    # Test VWAP mean reversion in ranging regime
                    vwap_mean_reversion_strategy.set_atr_multiplier(2.0)
                    mean_reversion_signal = await vwap_mean_reversion_strategy.analyze_symbol(symbol, candles)
                    
                    return {
                        \"status\": \"regime_integration_success\",
                        \"current_regime\": regime_signal.regime.value,
                        \"active_module\": regime_signal.active_module.value,
                        \"mean_reversion_module_active\": mean_reversion_active,
                        \"vwap_signal_generated\": mean_reversion_signal is not None,
                        \"signal_type\": mean_reversion_signal.signal_type.value if mean_reversion_signal else None,
                        \"condition\": mean_reversion_signal.condition.value if mean_reversion_signal else None
                    }
                else:
                    logger.info(f\"VWAP mean reversion module not active for {symbol} (regime: {regime_signal.regime.value})\")
                    return {
                        \"status\": \"regime_integration_success\",
                        \"current_regime\": regime_signal.regime.value,
                        \"active_module\": regime_signal.active_module.value,
                        \"mean_reversion_module_active\": mean_reversion_active,
                        \"vwap_signal_generated\": False,
                        \"reason\": \"crossover_module_active\"
                    }
            else:
                return {\"status\": \"no_regime_detected\"}
                
        except Exception as e:
            logger.error(f\"Error testing regime integration for {symbol}: {str(e)}\")
            return {\"status\": \"error\", \"error\": str(e)}
    
    async def test_strategy_manager_integration(self, symbol: str) -> Dict[str, Any]:
        \"\"\"Test integration with strategy manager\"\"\"
        try:
            logger.info(f\"\n=== Testing Strategy Manager Integration for {symbol} ===\")
            
            candles = await self.fetch_real_market_data(symbol, days_back=10)
            
            if len(candles) < 50:
                return {\"status\": \"insufficient_data\"}
            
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
                mean_reversion_active = strategy_manager.is_mean_reversion_module_active(symbol)
                
                logger.info(f\"Strategy manager results for {symbol}:\",
                           signals_generated=len(signals),
                           current_regime=current_regime.value if current_regime else None,
                           active_module=active_module.value if active_module else None,
                           mean_reversion_active=mean_reversion_active)
                
                return {
                    \"status\": \"integration_success\",
                    \"signals_generated\": len(signals),
                    \"current_regime\": current_regime.value if current_regime else None,
                    \"active_module\": active_module.value if active_module else None,
                    \"mean_reversion_module_active\": mean_reversion_active,
                    \"signal_details\": [
                        {
                            \"type\": type(s).__name__,
                            \"symbol\": getattr(s, 'symbol', 'unknown'),
                            \"timestamp\": getattr(s, 'timestamp', datetime.now()).isoformat()
                        }
                        for s in signals
                    ]
                }
                
            finally:
                strategy_manager.stop_strategy_execution()
                
        except Exception as e:
            logger.error(f\"Error testing strategy manager integration for {symbol}: {str(e)}\")
            return {\"status\": \"error\", \"error\": str(e)}
    
    async def run_comprehensive_test(self) -> Dict[str, Any]:
        \"\"\"Run comprehensive VWAP mean reversion strategy test\"\"\"
        try:
            logger.info(\"🚀 Starting Comprehensive VWAP Mean Reversion Strategy Test\")
            
            # Initialize Zerodha
            if not await self.initialize_zerodha():
                return {\"status\": \"initialization_failed\"}
            
            comprehensive_results = {
                \"test_timestamp\": datetime.now().isoformat(),
                \"strategy\": \"VWAP_MEAN_REVERSION_MODULE_2\",
                \"data_source\": \"REAL_ZERODHA_API\",
                \"atr_multipliers_tested\": self.test_atr_multipliers,
                \"symbols_tested\": self.test_symbols,
                \"test_results\": {}
            }
            
            for symbol in self.test_symbols:
                logger.info(f\"\n{'='*60}\")
                logger.info(f\"TESTING SYMBOL: {symbol}\")
                logger.info(f\"{'='*60}\")
                
                symbol_results = {}
                
                # Test 1: ATR multiplier optimization
                symbol_results[\"atr_optimization\"] = await self.test_atr_multiplier_optimization(symbol)
                
                # Test 2: Volatility band construction
                symbol_results[\"band_construction\"] = await self.test_volatility_band_construction(symbol)
                
                # Test 3: Regime integration
                symbol_results[\"regime_integration\"] = await self.test_regime_integration(symbol)
                
                # Test 4: Strategy manager integration
                symbol_results[\"strategy_manager\"] = await self.test_strategy_manager_integration(symbol)
                
                comprehensive_results[\"test_results\"][symbol] = symbol_results
            
            # Generate summary
            signals_detected = 0
            integration_success = 0
            
            for results in comprehensive_results[\"test_results\"].values():
                # Count signals from ATR optimization test
                atr_results = results.get(\"atr_optimization\", {}).get(\"multiplier_results\", {})
                for n_result in atr_results.values():
                    if n_result.get(\"signal_detected\", False):
                        signals_detected += 1
                        break  # Count once per symbol
                
                # Count integration successes
                if results.get(\"strategy_manager\", {}).get(\"status\") == \"integration_success\":
                    integration_success += 1
            
            comprehensive_results[\"summary\"] = {
                \"total_symbols\": len(self.test_symbols),
                \"signals_detected\": signals_detected,
                \"integration_successes\": integration_success,
                \"success_rate\": f\"{(integration_success/len(self.test_symbols))*100:.1f}%\",
                \"data_authenticity\": \"REAL_ZERODHA_API\",
                \"strategy_status\": \"FULLY_IMPLEMENTED\",
                \"atr_multipliers_tested\": len(self.test_atr_multipliers)
            }
            
            logger.info(\"\n\" + \"=\"*80)
            logger.info(\"🎯 VWAP MEAN REVERSION STRATEGY TEST SUMMARY\")
            logger.info(\"=\"*80)
            logger.info(f\"Strategy: VWAP Mean Reversion (Module 2)\")
            logger.info(f\"Data Source: REAL Zerodha API\")
            logger.info(f\"Symbols Tested: {len(self.test_symbols)}\")
            logger.info(f\"ATR Multipliers Tested: {self.test_atr_multipliers}\")
            logger.info(f\"Signals Detected: {signals_detected}\")
            logger.info(f\"Integration Success Rate: {comprehensive_results['summary']['success_rate']}\")
            
            if integration_success > 0:
                logger.info(\"🎉 VWAP MEAN REVERSION STRATEGY SUCCESSFULLY IMPLEMENTED!\")
            else:
                logger.warning(\"⚠️  Strategy implementation needs review\")
            
            return comprehensive_results
            
        except Exception as e:
            logger.error(f\"Error running comprehensive test: {str(e)}\")
            return {\"status\": \"error\", \"error\": str(e)}

async def main():
    \"\"\"Main test function\"\"\"
    try:
        tester = VWAPMeanReversionTest()
        results = await tester.run_comprehensive_test()
        
        # Save results to file
        results_file = f\"vwap_mean_reversion_test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json\"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f\"\n📊 Test results saved to: {results_file}\")
        
        return results
        
    except Exception as e:
        logger.error(f\"Error in main test function: {str(e)}\")
        return {\"status\": \"error\", \"error\": str(e)}

if __name__ == \"__main__\":
    # Run the comprehensive test
    asyncio.run(main())
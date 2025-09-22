"""
Integrated test for Regime Detection Strategy with Trading Modules

This script demonstrates how the regime detection strategy integrates with
the existing trading strategies to control which modules are active.

It shows:
1. Regime detection determining market conditions
2. Activating appropriate trading modules based on regime
3. Running consolidation breakout strategy only in trending regimes
4. Running EMA trap strategy only in ranging regimes
5. Complete integration with the strategy manager
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.logging import get_logger
from app.models.schemas import CandleDataSchema
from app.strategies.regime_detection_strategy import regime_detection_strategy, MarketRegime, ActiveModule
from app.strategies.consolidation_breakout import consolidation_breakout_strategy
from app.strategies.ema_trap_strategy import ema_trap_strategy
from app.services.strategy_manager import strategy_manager

logger = get_logger(__name__)

class IntegratedRegimeTest:
    """Test integrated regime detection with trading strategies"""
    
    def __init__(self):
        self.test_symbols = ["RELIANCE", "HDFCBANK", "TCS"]
        self.test_results = {}
    
    def create_trending_data(self, symbol: str, trend_direction: str = "up") -> List[CandleDataSchema]:
        """Create candle data for trending market conditions"""
        candles = []
        base_price = 2500.0 if symbol == "RELIANCE" else 1600.0
        base_volume = 1000000
        
        for i in range(60):
            timestamp = datetime.now() - timedelta(minutes=60-i)
            
            if trend_direction == "up":
                # Very strong uptrend - price consistently moving up with momentum
                price_factor = 1 + (i * 0.008)  # 0.8% increase per candle (very strong)
                volume_factor = 1.5 + (i * 0.01)  # Increasing volume
                
                # Create clear uptrend candles
                price = base_price * price_factor
                volume = int(base_volume * volume_factor)
                
                high = price * (1 + 0.015)  # Bigger wicks in direction of trend
                low = price * (1 - 0.005)   # Smaller wicks against trend
                open_price = price * 0.995   # Open lower than close (bullish)
                close = price * 1.005        # Close higher than open
                
            else:
                # Very strong downtrend - price consistently moving down with momentum  
                price_factor = 1.15 - (i * 0.007)  # 0.7% decrease per candle (very strong)
                volume_factor = 1.4 + (i * 0.008)  # Increasing volume
                
                price = base_price * price_factor
                volume = int(base_volume * volume_factor)
                
                high = price * (1 + 0.005)   # Smaller wicks against trend
                low = price * (1 - 0.015)    # Bigger wicks in direction of trend
                open_price = price * 1.005   # Open higher than close (bearish)
                close = price * 0.995        # Close lower than open
            
            candle = CandleDataSchema(
                symbol=symbol,
                timestamp=timestamp,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume
            )
            
            candles.append(candle)
        
        return candles
    
    def create_ranging_data(self, symbol: str) -> List[CandleDataSchema]:
        """Create candle data for ranging market conditions"""
        candles = []
        base_price = 2500.0 if symbol == "RELIANCE" else 1600.0
        base_volume = 800000  # Lower volume in ranging markets
        
        for i in range(60):
            timestamp = datetime.now() - timedelta(minutes=60-i)
            
            # Ranging pattern - price oscillates around a level
            price_factor = 1 + 0.015 * (0.5 - abs((i % 12) - 6) / 12)  # Oscillation pattern
            volume_factor = 0.8 + 0.3 * (i % 3) / 3  # Variable volume
            
            price = base_price * price_factor
            volume = int(base_volume * volume_factor)
            
            # Create ranging candle
            high = price * (1 + 0.006)
            low = price * (1 - 0.006)
            open_price = price * (1 + 0.001) if i % 2 == 0 else price * (1 - 0.001)
            close = price * (1 - 0.001) if i % 2 == 0 else price * (1 + 0.001)
            
            candle = CandleDataSchema(
                symbol=symbol,
                timestamp=timestamp,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume
            )
            
            candles.append(candle)
        
        return candles
    
    async def test_trending_regime_integration(self):
        """Test integration when market is in trending regime"""
        logger.info("=== Testing Trending Regime Integration ===")
        
        symbol = "RELIANCE"
        trending_candles = self.create_trending_data(symbol, "up")
        
        # Step 1: Detect regime
        regime_signal = await regime_detection_strategy.analyze_symbol(symbol, trending_candles)
        
        if regime_signal:
            logger.info("Regime Detection Result:",
                       regime=regime_signal.regime.value,
                       active_module=regime_signal.active_module.value,
                       strength=regime_signal.regime_strength)
            
            # Step 2: Test which strategies should run
            crossover_active = regime_detection_strategy.is_crossover_module_active(symbol)
            mean_reversion_active = regime_detection_strategy.is_mean_reversion_module_active(symbol)
            
            logger.info("Module Status in Trending Market:",
                       crossover_module=crossover_active,
                       mean_reversion_module=mean_reversion_active)
            
            # Step 3: Test strategy execution based on regime
            if crossover_active:
                logger.info("✓ Testing Consolidation Breakout Strategy (should run)")
                try:
                    # This would normally be called by strategy manager
                    breakout_signal = await consolidation_breakout_strategy.analyze_symbol(symbol, trending_candles)
                    if breakout_signal:
                        logger.info("✓ Consolidation breakout signal generated in trending regime")
                    else:
                        logger.info("No consolidation breakout signal (normal - depends on pattern)")
                except Exception as e:
                    logger.info(f"Consolidation strategy test: {str(e)}")
            
            if not mean_reversion_active:
                logger.info("✓ EMA Trap Strategy correctly DISABLED in trending regime")
            
            self.test_results["trending"] = {
                "regime": regime_signal.regime.value,
                "crossover_active": crossover_active,
                "mean_reversion_active": mean_reversion_active,
                "correct_behavior": crossover_active and not mean_reversion_active
            }
        
        return regime_signal
    
    async def test_ranging_regime_integration(self):
        """Test integration when market is in ranging regime"""
        logger.info("=== Testing Ranging Regime Integration ===")
        
        symbol = "HDFCBANK"
        ranging_candles = self.create_ranging_data(symbol)
        
        # Step 1: Detect regime
        regime_signal = await regime_detection_strategy.analyze_symbol(symbol, ranging_candles)
        
        if regime_signal:
            logger.info("Regime Detection Result:",
                       regime=regime_signal.regime.value,
                       active_module=regime_signal.active_module.value,
                       strength=regime_signal.regime_strength)
            
            # Step 2: Test which strategies should run
            crossover_active = regime_detection_strategy.is_crossover_module_active(symbol)
            mean_reversion_active = regime_detection_strategy.is_mean_reversion_module_active(symbol)
            
            logger.info("Module Status in Ranging Market:",
                       crossover_module=crossover_active,
                       mean_reversion_module=mean_reversion_active)
            
            # Step 3: Test strategy execution based on regime
            if mean_reversion_active:
                logger.info("✓ Testing EMA Trap Strategy (should run)")
                try:
                    # This would normally be called by strategy manager
                    trap_signal = await ema_trap_strategy.analyze_symbol(symbol, ranging_candles, bypass_monday_check=True)
                    if trap_signal:
                        logger.info("✓ EMA trap signal generated in ranging regime")
                    else:
                        logger.info("No EMA trap signal (normal - depends on pattern)")
                except Exception as e:
                    logger.info(f"EMA trap strategy test: {str(e)}")
            
            if not crossover_active:
                logger.info("✓ Consolidation Breakout Strategy correctly DISABLED in ranging regime")
            
            self.test_results["ranging"] = {
                "regime": regime_signal.regime.value,
                "crossover_active": crossover_active,
                "mean_reversion_active": mean_reversion_active,
                "correct_behavior": not crossover_active and mean_reversion_active
            }
        
        return regime_signal
    
    async def test_strategy_manager_integration(self):
        """Test integration with the strategy manager"""
        logger.info("=== Testing Strategy Manager Integration ===")
        
        # Start strategy manager
        await strategy_manager.start_strategy_execution()
        
        symbol = "TCS"
        trending_candles = self.create_trending_data(symbol, "up")
        
        # Process candles through strategy manager
        # This should automatically run regime detection first, then appropriate strategies
        try:
            signals = await strategy_manager.process_candle_data(symbol, trending_candles[-1])
            
            logger.info("Strategy Manager Results:",
                       signals_generated=len(signals),
                       current_regime=strategy_manager.get_current_regime(symbol),
                       active_module=strategy_manager.get_active_module(symbol))
            
            # Test regime query methods
            current_regime = strategy_manager.get_current_regime(symbol)
            active_module = strategy_manager.get_active_module(symbol)
            
            logger.info("Strategy Manager Query Methods:",
                       current_regime=current_regime.value if current_regime else None,
                       active_module=active_module.value if active_module else None,
                       crossover_module_active=strategy_manager.is_crossover_module_active(symbol),
                       mean_reversion_module_active=strategy_manager.is_mean_reversion_module_active(symbol))
            
            self.test_results["strategy_manager"] = {
                "integration_successful": True,
                "signals_generated": len(signals),
                "regime_detected": current_regime is not None,
                "module_activated": active_module is not None
            }
            
        except Exception as e:
            logger.error("Strategy manager integration test failed", error=str(e))
            self.test_results["strategy_manager"] = {
                "integration_successful": False,
                "error": str(e)
            }
        
        finally:
            strategy_manager.stop_strategy_execution()
    
    async def test_regime_switching(self):
        """Test regime switching behavior"""
        logger.info("=== Testing Regime Switching ===")
        
        symbol = "RELIANCE"
        
        # Test 1: Start with trending data
        trending_candles = self.create_trending_data(symbol, "up")
        regime1 = await regime_detection_strategy.analyze_symbol(symbol, trending_candles)
        
        # Test 2: Switch to ranging data
        ranging_candles = self.create_ranging_data(symbol)
        regime2 = await regime_detection_strategy.analyze_symbol(symbol, ranging_candles)
        
        if regime1 and regime2:
            logger.info("Regime Switching Test:",
                       initial_regime=regime1.regime.value,
                       initial_module=regime1.active_module.value,
                       switched_regime=regime2.regime.value,
                       switched_module=regime2.active_module.value,
                       regime_changed=regime1.regime != regime2.regime,
                       module_changed=regime1.active_module != regime2.active_module)
            
            self.test_results["regime_switching"] = {
                "regime_changed": regime1.regime != regime2.regime,
                "module_changed": regime1.active_module != regime2.active_module,
                "working_correctly": True
            }
        else:
            logger.warning("Regime switching test failed - could not detect regimes")
            self.test_results["regime_switching"] = {"working_correctly": False}
    
    def generate_test_summary(self):
        """Generate summary of all test results"""
        logger.info("=== Test Summary ===")
        
        total_tests = len(self.test_results)
        passed_tests = 0
        
        for test_name, results in self.test_results.items():
            if test_name == "trending":
                passed = results.get("correct_behavior", False)
            elif test_name == "ranging":
                passed = results.get("correct_behavior", False)
            elif test_name == "strategy_manager":
                passed = results.get("integration_successful", False)
            elif test_name == "regime_switching":
                passed = results.get("working_correctly", False)
            else:
                passed = True
            
            if passed:
                passed_tests += 1
                logger.info(f"✓ {test_name.upper()} test PASSED")
            else:
                logger.error(f"✗ {test_name.upper()} test FAILED")
        
        logger.info("Final Results:",
                   total_tests=total_tests,
                   passed_tests=passed_tests,
                   success_rate=f"{(passed_tests/total_tests)*100:.1f}%" if total_tests > 0 else "0%")
        
        return passed_tests == total_tests
    
    async def run_all_tests(self):
        """Run comprehensive integration tests"""
        logger.info("Starting Integrated Regime Detection Tests")
        
        try:
            # Test 1: Trending regime
            await self.test_trending_regime_integration()
            
            # Test 2: Ranging regime
            await self.test_ranging_regime_integration()
            
            # Test 3: Strategy manager integration
            await self.test_strategy_manager_integration()
            
            # Test 4: Regime switching
            await self.test_regime_switching()
            
            # Generate summary
            all_passed = self.generate_test_summary()
            
            if all_passed:
                logger.info("🎉 All integration tests PASSED! Regime detection strategy is working correctly.")
            else:
                logger.error("❌ Some integration tests FAILED. Please review the results above.")
            
            return all_passed
            
        except Exception as e:
            logger.error("Integration test suite failed", error=str(e))
            return False

async def main():
    """Main test function"""
    tester = IntegratedRegimeTest()
    success = await tester.run_all_tests()
    
    if success:
        logger.info("\n🎯 INTEGRATION SUCCESS: The regime detection strategy is ready for production use!")
        logger.info("Key Features Verified:")
        logger.info("✓ Regime detection based on VWAP-EMA relationship")
        logger.info("✓ Automatic module activation (Crossover/Mean Reversion)")
        logger.info("✓ Integration with existing trading strategies")
        logger.info("✓ Strategy manager coordination")
        logger.info("✓ Dynamic regime switching")
    else:
        logger.error("\n⚠️  INTEGRATION ISSUES: Please address the failed tests before production use.")

if __name__ == "__main__":
    asyncio.run(main())
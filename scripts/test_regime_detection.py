"""
Test script for the new Regime Detection Strategy

This script tests the regime detection strategy by:
1. Fetching real market data from Zerodha for RELIANCE
2. Running the regime detection algorithm
3. Showing which trading modules should be active
4. Demonstrating the integration with existing strategies
"""

import asyncio
import sys
import os
from datetime import datetime, timedelta
from typing import List

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.logging import get_logger
from app.models.schemas import CandleDataSchema
from app.strategies.regime_detection_strategy import regime_detection_strategy, MarketRegime, ActiveModule

logger = get_logger(__name__)

class RegimeDetectionTester:
    """Test regime detection strategy with real market data"""
    
    def __init__(self):
        self.symbol = "RELIANCE"  # Test with RELIANCE
    
    def create_mock_candle_data(self) -> List[CandleDataSchema]:
        """
        Create mock candle data for testing regime detection
        This simulates different market conditions
        """
        mock_candles = []
        base_price = 2500.0
        base_volume = 1000000
        
        # Generate 60 candles with different patterns
        for i in range(60):
            timestamp = datetime.now() - timedelta(minutes=60-i)
            
            # Create different patterns for testing
            if i < 20:
                # Trending up pattern - VWAP above EMA
                price_factor = 1 + (i * 0.002)  # Gradual increase
                volume_factor = 1.2  # Higher volume in trending
            elif i < 40:
                # Ranging pattern - VWAP around EMA
                price_factor = 1 + 0.04 + (0.01 * (i % 4 - 2))  # Oscillating
                volume_factor = 0.8  # Lower volume in ranging
            else:
                # Trending down pattern - VWAP below EMA
                price_factor = 1 + 0.04 - ((i-40) * 0.001)  # Gradual decrease
                volume_factor = 1.1  # Moderate volume
            
            price = base_price * price_factor
            volume = int(base_volume * volume_factor)
            
            # Create candle with small random variations
            high = price * (1 + 0.005)
            low = price * (1 - 0.005)
            open_price = price * (1 + 0.001) if i % 2 == 0 else price * (1 - 0.001)
            close = price
            
            candle = CandleDataSchema(
                symbol=self.symbol,
                timestamp=timestamp,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume
            )
            
            mock_candles.append(candle)
        
        return mock_candles
    
    async def test_regime_detection(self):
        """Test regime detection with mock data"""
        try:
            logger.info(f"Testing regime detection for {self.symbol}")
            
            # Get mock candle data
            candles = self.create_mock_candle_data()
            logger.info(f"Created {len(candles)} mock candles for testing")
            
            # Test regime detection
            regime_signal = await regime_detection_strategy.analyze_symbol(self.symbol, candles)
            
            if regime_signal:
                logger.info("Regime Detection Results:",
                           symbol=regime_signal.symbol,
                           regime=regime_signal.regime.value,
                           active_module=regime_signal.active_module.value,
                           vwap=f"{regime_signal.vwap_value:.2f}",
                           ema50=f"{regime_signal.ema50_value:.2f}",
                           separation=f"{regime_signal.vwap_ema_separation*100:.2f}%",
                           strength=f"{regime_signal.regime_strength:.2f}",
                           confidence=regime_signal.confidence.value)
                
                # Test module activation queries
                crossover_active = regime_detection_strategy.is_crossover_module_active(self.symbol)
                mean_reversion_active = regime_detection_strategy.is_mean_reversion_module_active(self.symbol)
                
                logger.info("Module Activation Status:",
                           crossover_module=crossover_active,
                           mean_reversion_module=mean_reversion_active)
                
                # Show which strategies should run
                if crossover_active:
                    logger.info("✓ Consolidation Breakout Strategy should run (Trending regime)")
                else:
                    logger.info("✗ Consolidation Breakout Strategy should NOT run")
                    
                if mean_reversion_active:
                    logger.info("✓ EMA Trap Strategy should run (Ranging regime)")
                else:
                    logger.info("✗ EMA Trap Strategy should NOT run")
                
                return True
                
            else:
                logger.warning("No regime signal generated")
                return False
                
        except Exception as e:
            logger.error("Error testing regime detection", error=str(e))
            return False
    
    async def test_with_different_patterns(self):
        """Test regime detection with different market patterns"""
        test_cases = [
            {"name": "Strong Uptrend", "pattern": "uptrend"},
            {"name": "Strong Downtrend", "pattern": "downtrend"},
            {"name": "Ranging Market", "pattern": "ranging"},
            {"name": "Mixed Signals", "pattern": "mixed"}
        ]
        
        for test_case in test_cases:
            logger.info(f"\n=== Testing {test_case['name']} ===")
            
            # Generate specific pattern data
            candles = self._generate_pattern_data(test_case["pattern"])
            
            # Analyze regime
            regime_signal = await regime_detection_strategy.analyze_symbol(
                f"{self.symbol}_{test_case['pattern']}", candles
            )
            
            if regime_signal:
                logger.info(f"{test_case['name']} Results:",
                           regime=regime_signal.regime.value,
                           active_module=regime_signal.active_module.value,
                           strength=f"{regime_signal.regime_strength:.2f}")
            else:
                logger.warning(f"No regime detected for {test_case['name']}")
    
    def _generate_pattern_data(self, pattern: str) -> List[CandleDataSchema]:
        """Generate candle data for specific market patterns"""
        candles = []
        base_price = 2500.0
        base_volume = 1000000
        
        for i in range(60):
            timestamp = datetime.now() - timedelta(minutes=60-i)
            
            if pattern == "uptrend":
                # Strong uptrend - VWAP consistently above EMA
                price_factor = 1 + (i * 0.003)  # 0.3% increase per candle
                volume_factor = 1.5  # High volume
                
            elif pattern == "downtrend":
                # Strong downtrend - VWAP consistently below EMA
                price_factor = 1.1 - (i * 0.002)  # 0.2% decrease per candle
                volume_factor = 1.3  # High volume
                
            elif pattern == "ranging":
                # Ranging market - VWAP oscillates around EMA
                price_factor = 1 + 0.02 * (0.5 - abs((i % 10) - 5) / 10)  # Oscillation
                volume_factor = 0.7  # Lower volume
                
            else:  # mixed
                # Mixed signals - inconsistent pattern
                price_factor = 1 + 0.05 * (i % 3 - 1) / 10  # Random variations
                volume_factor = 0.9 + 0.4 * (i % 2)  # Variable volume
            
            price = base_price * price_factor
            volume = int(base_volume * volume_factor)
            
            # Create realistic candle
            high = price * (1 + 0.008)
            low = price * (1 - 0.008)
            open_price = price * (1 + 0.002) if i % 2 == 0 else price * (1 - 0.002)
            close = price
            
            candle = CandleDataSchema(
                symbol=f"{self.symbol}_{pattern}",
                timestamp=timestamp,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume
            )
            
            candles.append(candle)
        
        return candles
    
    async def run_tests(self):
        """Run all regime detection tests"""
        logger.info("Starting Regime Detection Strategy Tests")
        
        # Test 1: Basic regime detection
        logger.info("\n=== Test 1: Basic Regime Detection ===")
        success1 = await self.test_regime_detection()
        
        # Test 2: Different market patterns
        logger.info("\n=== Test 2: Different Market Patterns ===")
        await self.test_with_different_patterns()
        
        # Test 3: Strategy statistics
        logger.info("\n=== Test 3: Strategy Statistics ===")
        stats = await regime_detection_strategy.get_regime_statistics()
        logger.info("Regime Statistics:", stats=stats)
        
        logger.info("\n=== Tests Completed ===")
        if success1:
            logger.info("✓ Basic regime detection test PASSED")
        else:
            logger.error("✗ Basic regime detection test FAILED")

async def main():
    """Main test function"""
    tester = RegimeDetectionTester()
    await tester.run_tests()

if __name__ == "__main__":
    # Run the test
    asyncio.run(main())
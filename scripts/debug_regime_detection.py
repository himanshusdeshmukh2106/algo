"""
Debug regime detection with detailed analysis

This script helps debug why the regime detection isn't working as expected
by providing detailed metrics and analysis.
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
import numpy as np
import talib

logger = get_logger(__name__)

class RegimeDebugger:
    """Debug regime detection algorithm"""
    
    def create_strong_uptrend_data(self) -> List[CandleDataSchema]:
        """Create very strong uptrend data"""
        candles = []
        base_price = 2500.0
        base_volume = 1000000
        
        for i in range(60):
            timestamp = datetime.now() - timedelta(minutes=60-i)
            
            # Strong continuous uptrend
            price_factor = 1 + (i * 0.01)  # 1% increase per candle
            volume_factor = 1.5  # Consistent high volume
            
            price = base_price * price_factor
            volume = int(base_volume * volume_factor)
            
            # Bullish candles
            open_price = price * 0.995
            close = price * 1.005
            high = close * 1.003
            low = open_price * 0.997
            
            candle = CandleDataSchema(
                symbol="DEBUG_UPTREND",
                timestamp=timestamp,
                open=open_price,
                high=high,
                low=low,
                close=close,
                volume=volume
            )
            
            candles.append(candle)
        
        return candles
    
    def debug_vwap_calculation(self, candles: List[CandleDataSchema]):
        """Debug VWAP calculation step by step"""
        logger.info("=== VWAP Calculation Debug ===")
        
        cumulative_pv = 0.0
        cumulative_volume = 0.0
        vwap_values = []
        
        for i, candle in enumerate(candles):
            typical_price = (candle.high + candle.low + candle.close) / 3
            pv = typical_price * candle.volume
            
            cumulative_pv += pv
            cumulative_volume += candle.volume
            
            vwap = cumulative_pv / cumulative_volume if cumulative_volume > 0 else 0
            vwap_values.append(vwap)
            
            if i % 10 == 0 or i >= 55:  # Log every 10th candle and last 5
                logger.info(f"Candle {i}: price={candle.close:.2f}, volume={candle.volume}, VWAP={vwap:.2f}")
        
        logger.info(f"Final VWAP: {vwap_values[-1]:.2f}")
        return vwap_values
    
    def debug_ema_calculation(self, candles: List[CandleDataSchema]):
        """Debug EMA calculation"""
        logger.info("=== EMA50 Calculation Debug ===")
        
        close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
        ema_values = talib.EMA(close_prices, timeperiod=50)
        
        # Log last few EMA values
        for i in range(max(0, len(ema_values) - 5), len(ema_values)):
            if not np.isnan(ema_values[i]):
                logger.info(f"EMA50[{i}]: {ema_values[i]:.2f}, Close[{i}]: {close_prices[i]:.2f}")
        
        final_ema = ema_values[-1] if not np.isnan(ema_values[-1]) else 0
        logger.info(f"Final EMA50: {final_ema:.2f}")
        return final_ema
    
    def debug_metrics_calculation(self, candles: List[CandleDataSchema]):
        """Debug regime metrics calculation"""
        logger.info("=== Regime Metrics Debug ===")
        
        # Calculate VWAP and EMA
        vwap_values = self.debug_vwap_calculation(candles)
        final_ema = self.debug_ema_calculation(candles)
        
        # Analyze last 20 periods
        analysis_start = max(0, len(candles) - 20)
        analysis_candles = candles[analysis_start:]
        analysis_vwap = vwap_values[analysis_start:]
        
        vwap_above_count = 0
        vwap_below_count = 0
        crossover_count = 0
        separations = []
        
        logger.info("=== Period-by-Period Analysis ===")
        
        for i in range(len(analysis_candles)):
            candle = analysis_candles[i]
            vwap = analysis_vwap[i]
            
            # Calculate EMA for this point (simplified)
            close_prices = np.array([c.close for c in candles[:analysis_start + i + 1]], dtype=np.float64)
            ema_values = talib.EMA(close_prices, timeperiod=min(50, len(close_prices)))
            current_ema = ema_values[-1] if len(ema_values) > 0 and not np.isnan(ema_values[-1]) else final_ema
            
            # Track VWAP vs EMA
            if vwap > current_ema:
                vwap_above_count += 1
                position = "ABOVE"
            else:
                vwap_below_count += 1
                position = "BELOW"
            
            # Calculate separation
            separation = abs(vwap - current_ema) / current_ema if current_ema > 0 else 0
            separations.append(separation)
            
            # Check for crossover
            if i > 0:
                prev_vwap = analysis_vwap[i-1]
                prev_close_prices = np.array([c.close for c in candles[:analysis_start + i]], dtype=np.float64)
                prev_ema_values = talib.EMA(prev_close_prices, timeperiod=min(50, len(prev_close_prices)))
                prev_ema = prev_ema_values[-1] if len(prev_ema_values) > 0 and not np.isnan(prev_ema_values[-1]) else current_ema
                
                if (prev_vwap > prev_ema and vwap < current_ema) or (prev_vwap < prev_ema and vwap > current_ema):
                    crossover_count += 1
                    crossover = "CROSS"
                else:
                    crossover = ""
                    
                logger.info(f"Period {i}: VWAP={vwap:.2f}, EMA={current_ema:.2f}, {position}, Sep={separation*100:.2f}% {crossover}")
        
        total_periods = vwap_above_count + vwap_below_count
        trend_consistency = max(vwap_above_count, vwap_below_count) / total_periods if total_periods > 0 else 0
        avg_separation = np.mean(separations) if separations else 0
        
        logger.info("=== Final Metrics ===")
        logger.info(f"VWAP above EMA: {vwap_above_count}/{total_periods} ({vwap_above_count/total_periods*100:.1f}%)")
        logger.info(f"VWAP below EMA: {vwap_below_count}/{total_periods} ({vwap_below_count/total_periods*100:.1f}%)")
        logger.info(f"Trend consistency: {trend_consistency*100:.1f}%")
        logger.info(f"Crossover count: {crossover_count}")
        logger.info(f"Average separation: {avg_separation*100:.2f}%")
        
        # Determine what regime this should be
        if trend_consistency >= 0.75 and crossover_count <= 4 and avg_separation >= 0.001:
            expected_regime = "TRENDING"
        else:
            expected_regime = "RANGING"
            
        logger.info(f"Expected regime: {expected_regime}")
        
        return {
            "trend_consistency": trend_consistency,
            "crossover_count": crossover_count,
            "avg_separation": avg_separation,
            "expected_regime": expected_regime
        }
    
    async def run_debug(self):
        """Run complete debug analysis"""
        logger.info("Starting Regime Detection Debug")
        
        # Create strong uptrend data
        candles = self.create_strong_uptrend_data()
        
        # Debug the metrics calculation
        metrics = self.debug_metrics_calculation(candles)
        
        # Test actual regime detection
        logger.info("=== Testing Actual Regime Detection ===")
        regime_signal = await regime_detection_strategy.analyze_symbol("DEBUG_UPTREND", candles)
        
        if regime_signal:
            logger.info("Actual Regime Result:",
                       regime=regime_signal.regime.value,
                       active_module=regime_signal.active_module.value,
                       strength=regime_signal.regime_strength,
                       confidence=regime_signal.confidence.value,
                       vwap=f"{regime_signal.vwap_value:.2f}",
                       ema50=f"{regime_signal.ema50_value:.2f}")
        else:
            logger.warning("No regime signal generated")
        
        # Add EMA slope analysis
        close_prices = np.array([c.close for c in candles[-20:]], dtype=np.float64)
        ema_values = talib.EMA(close_prices, timeperiod=min(50, len(close_prices)))
        valid_emas = ema_values[~np.isnan(ema_values)]
        
        if len(valid_emas) >= 5:
            recent_emas = valid_emas[-5:]
            x = np.arange(len(recent_emas))
            slope, _ = np.polyfit(x, recent_emas, 1)
            logger.info(f"EMA Slope Analysis: slope={slope:.2f}, recent_emas={[f'{e:.2f}' for e in recent_emas]}")
        
        # Compare expected vs actual
        if regime_signal:
            actual_regime = regime_signal.regime.value
            expected_regime = metrics["expected_regime"]
            
            if "TRENDING" in expected_regime and "TRENDING" in actual_regime:
                logger.info("✓ SUCCESS: Trending regime correctly detected")
            elif "RANGING" in expected_regime and "RANGING" in actual_regime:
                logger.info("✓ SUCCESS: Ranging regime correctly detected")
            else:
                logger.error(f"✗ MISMATCH: Expected {expected_regime}, got {actual_regime}")
                logger.info("Debug info:", 
                           trend_consistency=f"{metrics['trend_consistency']*100:.1f}%",
                           crossover_count=metrics['crossover_count'],
                           avg_separation=f"{metrics['avg_separation']*100:.2f}%",
                           ema_slope=slope if 'slope' in locals() else "unknown")

async def main():
    debugger = RegimeDebugger()
    await debugger.run_debug()

if __name__ == "__main__":
    asyncio.run(main())
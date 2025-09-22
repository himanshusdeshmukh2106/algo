"""
Slope-Based Regime Filter for NIFTY 50 Trading System

This module implements a responsive, multi-state regime filter that replaces
the binary lagging regime detection with a slope-based approach that can
anticipate and adapt to changing market dynamics more quickly.

Key Features:
1. EMA Slope Calculation: Measures the rate of change of 50-period EMA
2. ATR Normalization: Standardizes slope values using volatility
3. Three-State Logic: STRONG_TREND, WEAK_TREND, RANGE
4. Dynamic Thresholds: Configurable sensitivity parameters

Strategy States:
- STRONG_TREND_UP/DOWN: Both crossover and bounce modules active
- WEAK_TREND_UP/DOWN: Only bounce module or stricter confirmation
- RANGE: Only mean reversion module active

This approach provides more nuanced market regime detection compared to
binary trending/ranging classification.
"""

import asyncio
from datetime import datetime, time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
import talib
import numpy as np

from app.core.logging import get_logger, log_trading_event
from app.core.config import settings
from app.models.schemas import CandleDataSchema, TradingSignalSchema, TradeType, SignalStrength

logger = get_logger(__name__)

class SlopeRegime(Enum):
    """Slope-based regime types (multi-state)"""
    STRONG_TREND_UP = "STRONG_TREND_UP"
    STRONG_TREND_DOWN = "STRONG_TREND_DOWN"
    WEAK_TREND_UP = "WEAK_TREND_UP"
    WEAK_TREND_DOWN = "WEAK_TREND_DOWN"
    RANGE = "RANGE"
    UNKNOWN = "UNKNOWN"

class ModuleActivity(Enum):
    """Module activity levels based on regime"""
    FULL_ACTIVE = "FULL_ACTIVE"        # Both crossover and bounce modules
    BOUNCE_ONLY = "BOUNCE_ONLY"        # Only bounce module with stricter confirmation
    MEAN_REVERSION = "MEAN_REVERSION"  # Only mean reversion module
    NONE = "NONE"                      # No modules active

@dataclass
class SlopeRegimeSignal:
    """Represents a slope-based regime detection signal"""
    symbol: str
    regime: SlopeRegime
    module_activity: ModuleActivity
    ema50_value: float
    ema50_slope: float
    normalized_slope: float
    atr14_value: float
    slope_strength: float
    confidence: SignalStrength
    timestamp: datetime
    candle: CandleDataSchema
    # Slope calculation parameters
    slope_lookback_periods: int
    strong_trend_threshold: float
    range_threshold: float

@dataclass
class SlopeMetrics:
    """Metrics for slope-based regime analysis"""
    current_ema50: float
    ema50_10_periods_ago: float
    raw_slope: float
    normalized_slope: float
    atr14_value: float
    slope_lookback_periods: int
    slope_strength: float

class SlopeBasedRegimeFilter:
    """
    Implements slope-based regime detection using 50-period EMA momentum
    
    Algorithm:
    1. Calculate 50-period EMA for trend direction
    2. Calculate EMA slope over lookback period (default: 10 periods)
    3. Normalize slope using 14-period ATR for cross-asset comparison
    4. Apply three-state logic with configurable thresholds
    
    The slope represents the momentum of the trend, allowing for more
    responsive regime detection compared to binary filters.
    """
    
    def __init__(self):
        self.strategy_name = "SlopeBasedRegimeFilter"
        self.regime_signals: List[SlopeRegimeSignal] = []
        self.regime_history: Dict[str, List[SlopeRegimeSignal]] = {}
        self.current_regimes: Dict[str, SlopeRegime] = {}
        self.current_activities: Dict[str, ModuleActivity] = {}
        
        # Slope calculation parameters
        self.ema_period = 50  # 50-period EMA for trend analysis
        self.slope_lookback_periods = 10  # Lookback for slope calculation
        self.atr_period = 14  # ATR period for normalization
        
        # Regime thresholds (optimizable parameters)
        self.strong_trend_threshold = 0.15  # Normalized slope threshold for strong trend
        self.range_threshold = 0.035  # Normalized slope threshold for range detection
        
        # Minimum candles required for analysis
        self.min_candles_required = max(self.ema_period, self.slope_lookback_periods) + self.atr_period
        
        logger.info(f"Initialized {self.strategy_name}",
                   parameters={
                       "ema_period": self.ema_period,
                       "slope_lookback_periods": self.slope_lookback_periods,
                       "atr_period": self.atr_period,
                       "strong_trend_threshold": self.strong_trend_threshold,
                       "range_threshold": self.range_threshold,
                       "min_candles_required": self.min_candles_required
                   })
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[SlopeRegimeSignal]:
        """
        Analyze slope-based regime for a symbol
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent candle data
            
        Returns:
            SlopeRegimeSignal indicating current regime and module activity
        """
        try:
            # Need sufficient candles for slope analysis
            if len(candles) < self.min_candles_required:
                logger.debug(f"Insufficient candles for slope regime analysis: {symbol}",
                           count=len(candles),
                           required=self.min_candles_required)
                return None
            
            # Calculate 50-period EMA
            current_ema50 = self._calculate_ema50(candles)
            if current_ema50 <= 0:
                logger.debug(f"Failed to calculate EMA50 for {symbol}")
                return None
            
            # Calculate EMA slope
            slope_metrics = self._calculate_slope_metrics(symbol, candles, current_ema50)
            if slope_metrics is None:
                logger.debug(f"Failed to calculate slope metrics for {symbol}")
                return None
            
            # Determine regime based on normalized slope
            current_regime = self._determine_slope_regime(slope_metrics)
            
            # Determine module activity based on regime
            module_activity = self._get_module_activity(current_regime)
            
            # Calculate slope strength and confidence
            slope_strength = self._calculate_slope_strength(slope_metrics)
            confidence = self._determine_confidence(slope_strength)
            
            # Apply slope strength filter for WEAK_TREND regimes
            # BOUNCE_ONLY module disabled - use FULL_ACTIVE only for stronger weak trends
            if current_regime in [SlopeRegime.WEAK_TREND_UP, SlopeRegime.WEAK_TREND_DOWN]:
                if slope_strength > 0.5:  # Threshold for enabling FULL_ACTIVE in weak trends
                    module_activity = ModuleActivity.FULL_ACTIVE
                else:
                    module_activity = ModuleActivity.MEAN_REVERSION  # Filter out weaker signals
            
            # Create regime signal
            regime_signal = SlopeRegimeSignal(
                symbol=symbol,
                regime=current_regime,
                module_activity=module_activity,
                ema50_value=current_ema50,
                ema50_slope=slope_metrics.raw_slope,
                normalized_slope=slope_metrics.normalized_slope,
                atr14_value=slope_metrics.atr14_value,
                slope_strength=slope_strength,
                confidence=confidence,
                timestamp=candles[-1].timestamp,
                candle=candles[-1],
                slope_lookback_periods=self.slope_lookback_periods,
                strong_trend_threshold=self.strong_trend_threshold,
                range_threshold=self.range_threshold
            )
            
            # Store regime signal
            self._store_regime_signal(symbol, regime_signal)
            
            logger.info(f"Slope regime detected for {symbol}",
                       regime=current_regime.value,
                       module_activity=module_activity.value,
                       normalized_slope=f"{slope_metrics.normalized_slope:.4f}",
                       raw_slope=f"{slope_metrics.raw_slope:.2f}",
                       atr14=f"{slope_metrics.atr14_value:.2f}",
                       slope_strength=f"{slope_strength:.2f}",
                       confidence=confidence.value)
            
            return regime_signal
            
        except Exception as e:
            logger.error(f"Error analyzing slope regime for {symbol}", error=str(e))
            return None
    
    def _calculate_ema50(self, candles: List[CandleDataSchema]) -> float:
        """Calculate 50-period EMA"""
        try:
            if len(candles) < self.ema_period:
                return 0.0
            
            # Extract closing prices
            close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
            
            # Calculate EMA using TA-Lib
            ema_values = talib.EMA(close_prices, timeperiod=self.ema_period)
            
            # Get the latest EMA value
            latest_ema = ema_values[-1]
            if np.isnan(latest_ema):
                return 0.0
            
            return float(latest_ema)
            
        except Exception as e:
            logger.error("Error calculating EMA50", error=str(e))
            return 0.0
    
    def _calculate_slope_metrics(self, symbol: str, candles: List[CandleDataSchema], 
                               current_ema50: float) -> Optional[SlopeMetrics]:
        """
        Calculate slope metrics for regime detection
        
        Step 2: Calculate the EMA Slope
        Slope = (Current_EMA_50 - EMA_50_10_periods_ago) / 10
        
        Step 3: Normalize the Slope using ATR
        Normalized_Slope = Slope / ATR_14
        """
        try:
            # Need enough data for slope calculation
            if len(candles) < self.ema_period + self.slope_lookback_periods:
                return None
            
            # Calculate EMA for the period that was 10 candles ago
            ema_data_10_ago = candles[:-self.slope_lookback_periods]
            if len(ema_data_10_ago) < self.ema_period:
                return None
            
            # Calculate EMA 10 periods ago
            close_prices_10_ago = np.array([candle.close for candle in ema_data_10_ago], dtype=np.float64)
            ema_values_10_ago = talib.EMA(close_prices_10_ago, timeperiod=self.ema_period)
            ema50_10_periods_ago = float(ema_values_10_ago[-1])
            
            if np.isnan(ema50_10_periods_ago):
                return None
            
            # Calculate raw slope (price change per candle)
            raw_slope = (current_ema50 - ema50_10_periods_ago) / self.slope_lookback_periods
            
            # Calculate 14-period ATR for normalization
            atr14_value = self._calculate_atr14(candles)
            if atr14_value <= 0:
                return None
            
            # Normalize slope using ATR
            normalized_slope = raw_slope / atr14_value
            
            # Calculate slope strength (absolute value for magnitude)
            slope_strength = abs(normalized_slope)
            
            return SlopeMetrics(
                current_ema50=current_ema50,
                ema50_10_periods_ago=ema50_10_periods_ago,
                raw_slope=raw_slope,
                normalized_slope=normalized_slope,
                atr14_value=atr14_value,
                slope_lookback_periods=self.slope_lookback_periods,
                slope_strength=slope_strength
            )
            
        except Exception as e:
            logger.error(f"Error calculating slope metrics for {symbol}", error=str(e))
            return None
    
    def _calculate_atr14(self, candles: List[CandleDataSchema]) -> float:
        """Calculate 14-period Average True Range for slope normalization"""
        try:
            if len(candles) < self.atr_period + 1:
                return 0.0
            
            # Extract OHLC data
            high_prices = np.array([candle.high for candle in candles], dtype=np.float64)
            low_prices = np.array([candle.low for candle in candles], dtype=np.float64)
            close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
            
            # Calculate ATR using TA-Lib
            atr_values = talib.ATR(high_prices, low_prices, close_prices, timeperiod=self.atr_period)
            
            # Get the latest ATR value
            latest_atr = atr_values[-1]
            if np.isnan(latest_atr):
                return 0.0
            
            return float(latest_atr)
            
        except Exception as e:
            logger.error("Error calculating ATR14", error=str(e))
            return 0.0
    
    def _determine_slope_regime(self, metrics: SlopeMetrics) -> SlopeRegime:
        """
        Determine regime based on normalized slope with three-state logic
        
        Step 4: Define Thresholds and Implement Three-State Logic
        - Strong Trend: |normalized_slope| > strong_trend_threshold (0.15)
        - Weak Trend: range_threshold < |normalized_slope| <= strong_trend_threshold 
        - Range: |normalized_slope| <= range_threshold (0.05)
        """
        try:
            normalized_slope = metrics.normalized_slope
            abs_slope = abs(normalized_slope)
            
            # Check for Strong Trend
            if abs_slope > self.strong_trend_threshold:
                if normalized_slope > 0:
                    return SlopeRegime.STRONG_TREND_UP
                else:
                    return SlopeRegime.STRONG_TREND_DOWN
            
            # Check for Weak Trend
            elif abs_slope > self.range_threshold:
                if normalized_slope > 0:
                    return SlopeRegime.WEAK_TREND_UP
                else:
                    return SlopeRegime.WEAK_TREND_DOWN
            
            # Range Condition
            else:
                return SlopeRegime.RANGE
                
        except Exception as e:
            logger.error("Error determining slope regime", error=str(e))
            return SlopeRegime.UNKNOWN
    
    def _get_module_activity(self, regime: SlopeRegime) -> ModuleActivity:
        """
        Determine module activity based on slope regime
        
        Updated Action Rules (BOUNCE_ONLY module disabled):
        - STRONG_TREND: Both crossover and VWAP bounce modules fully active
        - WEAK_TREND: FULL_ACTIVE if slope_strength > 0.5, otherwise MEAN_REVERSION
        - RANGE: Only mean reversion module active
        
        Note: BOUNCE_ONLY module has been disabled due to poor performance
        and high risk of counter-trend trades in weak market conditions.
        """
        try:
            if regime in [SlopeRegime.STRONG_TREND_UP, SlopeRegime.STRONG_TREND_DOWN]:
                return ModuleActivity.FULL_ACTIVE
            
            elif regime in [SlopeRegime.WEAK_TREND_UP, SlopeRegime.WEAK_TREND_DOWN]:
                # BOUNCE_ONLY module disabled - use FULL_ACTIVE for stronger weak trends
                # This will be determined by slope strength check in the calling method
                return ModuleActivity.FULL_ACTIVE  # Will be overridden if slope_strength <= 0.5
            
            elif regime == SlopeRegime.RANGE:
                return ModuleActivity.MEAN_REVERSION
            
            else:
                return ModuleActivity.NONE
                
        except Exception as e:
            logger.error("Error determining module activity", error=str(e))
            return ModuleActivity.NONE
    
    def _calculate_slope_strength(self, metrics: SlopeMetrics) -> float:
        """Calculate strength of the slope regime signal (0.0 to 1.0)"""
        try:
            # Slope strength is based on the magnitude of normalized slope
            # Scale relative to strong trend threshold for normalization
            raw_strength = metrics.slope_strength / self.strong_trend_threshold
            
            # Clamp between 0 and 1
            slope_strength = min(max(raw_strength, 0.0), 1.0)
            
            return slope_strength
            
        except Exception as e:
            logger.error("Error calculating slope strength", error=str(e))
            return 0.0
    
    def _determine_confidence(self, slope_strength: float) -> SignalStrength:
        """Determine confidence level based on slope strength"""
        try:
            if slope_strength >= 0.8:
                return SignalStrength.HIGH
            elif slope_strength >= 0.6:
                return SignalStrength.MEDIUM
            else:
                return SignalStrength.LOW
                
        except Exception as e:
            logger.error("Error determining confidence", error=str(e))
            return SignalStrength.LOW
    
    def _store_regime_signal(self, symbol: str, signal: SlopeRegimeSignal):
        """Store regime signal and update current state"""
        # Store in history
        self.regime_signals.append(signal)
        
        if symbol not in self.regime_history:
            self.regime_history[symbol] = []
        self.regime_history[symbol].append(signal)
        
        # Update current state
        self.current_regimes[symbol] = signal.regime
        self.current_activities[symbol] = signal.module_activity
        
        # Log trading event
        event_data = {
            "regime": signal.regime.value,
            "module_activity": signal.module_activity.value,
            "ema50_value": signal.ema50_value,
            "ema50_slope": signal.ema50_slope,
            "normalized_slope": signal.normalized_slope,
            "atr14_value": signal.atr14_value,
            "slope_strength": signal.slope_strength,
            "confidence": signal.confidence.value,
            "slope_lookback_periods": signal.slope_lookback_periods,
            "strong_trend_threshold": signal.strong_trend_threshold,
            "range_threshold": signal.range_threshold,
            "regime_filter_type": "slope_based_multi_state"
        }
        
        log_trading_event(logger, "SLOPE_REGIME_DETECTED", symbol, event_data)
        
        # Keep only recent history (last 50 signals)
        if len(self.regime_history[symbol]) > 50:
            self.regime_history[symbol] = self.regime_history[symbol][-25:]
    
    # Public API methods for strategy integration
    
    def get_current_regime(self, symbol: str) -> Optional[SlopeRegime]:
        """Get current regime for a symbol"""
        return self.current_regimes.get(symbol)
    
    def get_current_activity(self, symbol: str) -> Optional[ModuleActivity]:
        """Get current module activity for a symbol"""
        return self.current_activities.get(symbol)
    
    def is_crossover_module_active(self, symbol: str) -> bool:
        """Check if crossover module should be active (full activity)"""
        activity = self.current_activities.get(symbol)
        return activity == ModuleActivity.FULL_ACTIVE
    
    def is_bounce_module_active(self, symbol: str) -> bool:
        """Check if bounce module should be active (bounce only or full activity)"""
        activity = self.current_activities.get(symbol)
        return activity in [ModuleActivity.FULL_ACTIVE, ModuleActivity.BOUNCE_ONLY]
    
    def is_mean_reversion_module_active(self, symbol: str) -> bool:
        """Check if mean reversion module should be active"""
        activity = self.current_activities.get(symbol)
        return activity == ModuleActivity.MEAN_REVERSION
    
    async def get_regime_statistics(self) -> Dict[str, Any]:
        """Get slope-based regime filter statistics"""
        try:
            if not self.regime_signals:
                return {
                    "strategy_name": self.strategy_name,
                    "total_signals": 0,
                    "timestamp": datetime.now().isoformat()
                }
            
            # Calculate regime distribution
            regime_counts = {}
            activity_counts = {}
            
            for signal in self.regime_signals:
                regime_counts[signal.regime.value] = regime_counts.get(signal.regime.value, 0) + 1
                activity_counts[signal.module_activity.value] = activity_counts.get(signal.module_activity.value, 0) + 1
            
            total_signals = len(self.regime_signals)
            
            return {
                "strategy_name": self.strategy_name,
                "total_signals": total_signals,
                "timestamp": datetime.now().isoformat(),
                "regime_distribution": regime_counts,
                "activity_distribution": activity_counts,
                "current_regimes": {symbol: regime.value for symbol, regime in self.current_regimes.items()},
                "current_activities": {symbol: activity.value for symbol, activity in self.current_activities.items()},
                "parameters": {
                    "strong_trend_threshold": self.strong_trend_threshold,
                    "range_threshold": self.range_threshold,
                    "slope_lookback_periods": self.slope_lookback_periods,
                    "ema_period": self.ema_period,
                    "atr_period": self.atr_period
                },
                "recent_signals": [
                    {
                        "symbol": s.symbol,
                        "regime": s.regime.value,
                        "module_activity": s.module_activity.value,
                        "normalized_slope": s.normalized_slope,
                        "slope_strength": s.slope_strength,
                        "timestamp": s.timestamp.isoformat()
                    }
                    for s in self.regime_signals[-10:]
                ]
            }
            
        except Exception as e:
            logger.error("Error generating slope regime statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "timestamp": datetime.now().isoformat()
            }

# Global strategy instance
slope_based_regime_filter = SlopeBasedRegimeFilter()
"""
Regime Detection Strategy for NIFTY 50 Trading System

This module implements the market regime detection strategy that determines
which trading module should be active at any given time:

1. Trending Regime (Crossover Module Active):
   - Intraday VWAP is positioned decisively on one side of 50-period EMA
   - VWAP is moving away from the EMA
   - Uptrend: VWAP consistently above 50 EMA
   - Downtrend: VWAP consistently below 50 EMA

2. Ranging Regime (Mean Reversion Module Active):
   - VWAP line frequently intertwines with relatively flat 50-period EMA
   - Price action is rotational rather than directional

This strategy acts as a controller that enables/disables other trading modules
based on the current market regime.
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
from app.database.operations import db_service

logger = get_logger(__name__)

class MarketRegime(Enum):
    """Market regime types"""
    TRENDING_UP = "TRENDING_UP"
    TRENDING_DOWN = "TRENDING_DOWN"
    RANGING = "RANGING"
    UNKNOWN = "UNKNOWN"

class ActiveModule(Enum):
    """Active trading modules based on regime"""
    CROSSOVER = "CROSSOVER"      # Active during trending regimes
    MEAN_REVERSION = "MEAN_REVERSION"  # Active during ranging regimes
    NONE = "NONE"                # No module active

@dataclass
class RegimeSignal:
    """Represents a regime detection signal"""
    symbol: str
    regime: MarketRegime
    active_module: ActiveModule
    vwap_value: float
    ema50_value: float
    vwap_ema_separation: float
    regime_strength: float
    confidence: SignalStrength
    timestamp: datetime
    candle: CandleDataSchema

@dataclass
class RegimeMetrics:
    """Metrics for regime analysis"""
    vwap_above_ema_periods: int
    vwap_below_ema_periods: int
    crossover_count: int
    avg_separation: float
    ema_slope: float
    trend_consistency: float

class RegimeDetectionStrategy:
    """
    Implements market regime detection based on VWAP and 50-period EMA relationship
    
    Strategy Logic:
    1. Calculate intraday VWAP for each symbol
    2. Calculate 50-period EMA
    3. Analyze the relationship between VWAP and EMA
    4. Determine if market is trending or ranging
    5. Activate appropriate trading modules based on regime
    
    Trending Regime Criteria:
    - VWAP consistently on one side of 50 EMA (>80% of recent periods)
    - VWAP is moving away from EMA (increasing separation)
    - EMA has directional slope
    
    Ranging Regime Criteria:
    - VWAP frequently crosses 50 EMA
    - Separation between VWAP and EMA is minimal
    - EMA is relatively flat
    """
    
    def __init__(self):
        self.strategy_name = "RegimeDetection"
        self.regime_signals: List[RegimeSignal] = []
        self.regime_history: Dict[str, List[RegimeSignal]] = {}
        self.current_regimes: Dict[str, MarketRegime] = {}
        self.active_modules: Dict[str, ActiveModule] = {}
        
        # Strategy parameters
        self.ema_period = 50
        self.analysis_lookback = 20  # Periods to analyze for regime determination
        self.trending_threshold = 0.75  # 75% consistency required for trending (reduced for better detection)
        self.separation_threshold = 0.001  # 0.1% separation threshold (reduced for sensitivity)
        self.crossover_limit = 4  # Max crossovers for trending regime (increased slightly)
        self.regime_confidence_periods = 5  # Periods to confirm regime change
        
        # VWAP calculation parameters
        self.vwap_reset_time = time(9, 15)  # Reset VWAP at market open
        self.vwap_data: Dict[str, Dict] = {}  # Store VWAP calculation data
        
        logger.info(f"Initialized {self.strategy_name} strategy", 
                   parameters={
                       "ema_period": self.ema_period,
                       "analysis_lookback": self.analysis_lookback,
                       "trending_threshold": f"{self.trending_threshold*100:.0f}%",
                       "separation_threshold": f"{self.separation_threshold*100:.1f}%",
                       "crossover_limit": self.crossover_limit
                   })
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[RegimeSignal]:
        """
        Analyze market regime for a symbol
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent candle data (minimum 50 candles for EMA)
            
        Returns:
            RegimeSignal indicating current regime and active module
        """
        try:
            # Need at least 50 candles for EMA calculation
            if len(candles) < 50:
                logger.debug(f"Insufficient candles for regime analysis: {symbol}", 
                           count=len(candles))
                return None
            
            # Calculate VWAP
            vwap_value = self._calculate_vwap(symbol, candles)
            if vwap_value <= 0:
                logger.debug(f"Failed to calculate VWAP for {symbol}")
                return None
            
            # Calculate 50-period EMA
            ema50_value = self._calculate_ema50(candles)
            if ema50_value <= 0:
                logger.debug(f"Failed to calculate EMA50 for {symbol}")
                return None
            
            # Analyze regime using recent data
            regime_metrics = self._analyze_regime_metrics(symbol, candles, vwap_value, ema50_value)
            
            # Determine current regime
            current_regime = self._determine_regime(regime_metrics)
            
            # Determine active module based on regime
            active_module = self._get_active_module(current_regime)
            
            # Calculate regime strength and confidence
            regime_strength = self._calculate_regime_strength(regime_metrics)
            confidence = self._determine_confidence(regime_strength)
            
            # Calculate VWAP-EMA separation
            vwap_ema_separation = abs(vwap_value - ema50_value) / ema50_value
            
            regime_signal = RegimeSignal(
                symbol=symbol,
                regime=current_regime,
                active_module=active_module,
                vwap_value=vwap_value,
                ema50_value=ema50_value,
                vwap_ema_separation=vwap_ema_separation,
                regime_strength=regime_strength,
                confidence=confidence,
                timestamp=candles[-1].timestamp,
                candle=candles[-1]
            )
            
            # Store regime information
            self._store_regime_signal(symbol, regime_signal)
            
            logger.info(f"Regime detected for {symbol}",
                       regime=current_regime.value,
                       active_module=active_module.value,
                       vwap=vwap_value,
                       ema50=ema50_value,
                       separation=f"{vwap_ema_separation*100:.2f}%",
                       strength=regime_strength,
                       confidence=confidence.value)
            
            return regime_signal
            
        except Exception as e:
            logger.error(f"Error analyzing regime for {symbol}", error=str(e))
            return None
    
    def _calculate_vwap(self, symbol: str, candles: List[CandleDataSchema]) -> float:
        """
        Calculate intraday VWAP (Volume Weighted Average Price)
        Resets at market open (9:15 AM)
        """
        try:
            # Initialize VWAP data for symbol if needed
            if symbol not in self.vwap_data:
                self.vwap_data[symbol] = {
                    'cumulative_pv': 0.0,
                    'cumulative_volume': 0.0,
                    'last_reset': None
                }
            
            # Check if we need to reset VWAP (new trading day)
            latest_candle = candles[-1]
            if (self.vwap_data[symbol]['last_reset'] is None or 
                latest_candle.timestamp.time() == self.vwap_reset_time or
                latest_candle.timestamp.date() != self.vwap_data[symbol]['last_reset']):
                
                # Reset VWAP calculation
                self.vwap_data[symbol] = {
                    'cumulative_pv': 0.0,
                    'cumulative_volume': 0.0,
                    'last_reset': latest_candle.timestamp.date()
                }
                
                # Recalculate from today's candles
                today_candles = [c for c in candles if c.timestamp.date() == latest_candle.timestamp.date()]
            else:
                # Use only the latest candle for incremental update
                today_candles = [latest_candle]
            
            # Calculate VWAP incrementally
            for candle in today_candles:
                typical_price = (candle.high + candle.low + candle.close) / 3
                pv = typical_price * candle.volume
                
                self.vwap_data[symbol]['cumulative_pv'] += pv
                self.vwap_data[symbol]['cumulative_volume'] += candle.volume
            
            # Calculate current VWAP
            if self.vwap_data[symbol]['cumulative_volume'] > 0:
                vwap = self.vwap_data[symbol]['cumulative_pv'] / self.vwap_data[symbol]['cumulative_volume']
                return vwap
            else:
                return 0.0
                
        except Exception as e:
            logger.error(f"Error calculating VWAP for {symbol}", error=str(e))
            return 0.0
    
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
    
    def _analyze_regime_metrics(self, symbol: str, candles: List[CandleDataSchema], 
                              current_vwap: float, current_ema: float) -> RegimeMetrics:
        """Analyze metrics to determine regime characteristics"""
        try:
            # Use recent candles for analysis
            analysis_candles = candles[-self.analysis_lookback:] if len(candles) >= self.analysis_lookback else candles
            
            vwap_above_count = 0
            vwap_below_count = 0
            crossover_count = 0
            separations = []
            
            # Calculate EMA values for the analysis period to get proper slope
            close_prices = np.array([c.close for c in analysis_candles], dtype=np.float64)
            ema_values = talib.EMA(close_prices, timeperiod=min(self.ema_period, len(close_prices)))
            
            # Calculate VWAP values for the analysis period
            vwap_values = []
            cumulative_pv = 0.0
            cumulative_volume = 0.0
            
            for candle in analysis_candles:
                typical_price = (candle.high + candle.low + candle.close) / 3
                pv = typical_price * candle.volume
                cumulative_pv += pv
                cumulative_volume += candle.volume
                vwap = cumulative_pv / cumulative_volume if cumulative_volume > 0 else typical_price
                vwap_values.append(vwap)
            
            # Analyze each valid period
            valid_indices = ~np.isnan(ema_values)
            valid_ema_values = ema_values[valid_indices]
            valid_vwap_values = [vwap_values[i] for i in range(len(vwap_values)) if valid_indices[i]]
            
            for i in range(len(valid_ema_values)):
                vwap = valid_vwap_values[i]
                ema = valid_ema_values[i]
                
                # Count VWAP position relative to EMA
                if vwap > ema:
                    vwap_above_count += 1
                else:
                    vwap_below_count += 1
                
                # Calculate separation
                separation = abs(vwap - ema) / ema if ema > 0 else 0
                separations.append(separation)
                
                # Check for crossovers
                if i > 0:
                    prev_vwap = valid_vwap_values[i-1]
                    prev_ema = valid_ema_values[i-1]
                    
                    if ((prev_vwap > prev_ema and vwap < ema) or
                        (prev_vwap < prev_ema and vwap > ema)):
                        crossover_count += 1
            
            # Calculate EMA slope using linear regression on the last 5 EMA values
            if len(valid_ema_values) >= 5:
                recent_emas = valid_ema_values[-5:]
                x = np.arange(len(recent_emas))
                # Calculate slope using linear regression
                slope, _ = np.polyfit(x, recent_emas, 1)
                ema_slope = slope
            else:
                ema_slope = 0.0
            
            # Calculate average separation
            avg_separation = np.mean(separations) if separations else 0.0
            
            # Calculate trend consistency
            total_periods = vwap_above_count + vwap_below_count
            if total_periods > 0:
                trend_consistency = max(vwap_above_count, vwap_below_count) / total_periods
            else:
                trend_consistency = 0.0
            
            return RegimeMetrics(
                vwap_above_ema_periods=vwap_above_count,
                vwap_below_ema_periods=vwap_below_count,
                crossover_count=crossover_count,
                avg_separation=avg_separation,
                ema_slope=ema_slope,
                trend_consistency=trend_consistency
            )
            
        except Exception as e:
            logger.error("Error analyzing regime metrics", error=str(e))
            return RegimeMetrics(0, 0, 0, 0.0, 0.0, 0.0)
    
    def _determine_regime(self, metrics: RegimeMetrics) -> MarketRegime:
        """Determine market regime based on metrics"""
        try:
            # Enhanced trending regime criteria:
            # 1. High trend consistency (>75%)
            # 2. Low crossover count (<= 4)
            # 3. Significant average separation OR strong EMA slope
            
            # Calculate normalized EMA slope (relative to price)
            normalized_ema_slope = abs(metrics.ema_slope) / 2500 if metrics.ema_slope != 0 else 0  # Normalize to price
            
            # More flexible trending criteria
            strong_trend_consistency = metrics.trend_consistency >= 0.75  # 75% consistency
            acceptable_crossovers = metrics.crossover_count <= self.crossover_limit
            significant_separation = metrics.avg_separation >= (self.separation_threshold * 0.5)  # Reduced threshold
            strong_ema_slope = normalized_ema_slope >= 0.001  # Strong directional movement
            
            # Trending if we have good consistency AND (separation OR slope)
            is_trending = (strong_trend_consistency and acceptable_crossovers and 
                          (significant_separation or strong_ema_slope))
            
            if is_trending:
                # Improved trend direction logic
                # Check both EMA slope and price momentum for direction
                upward_trend = (
                    metrics.ema_slope > 0 or  # EMA is rising
                    metrics.vwap_below_ema_periods > metrics.vwap_above_ema_periods  # VWAP below rising EMA (strong uptrend)
                )
                downward_trend = (
                    metrics.ema_slope < 0 or  # EMA is falling  
                    metrics.vwap_above_ema_periods > metrics.vwap_below_ema_periods  # VWAP above falling EMA (strong downtrend)
                )
                
                # Use EMA slope as primary indicator for trend direction
                if metrics.ema_slope > 0:
                    return MarketRegime.TRENDING_UP
                elif metrics.ema_slope < 0:
                    return MarketRegime.TRENDING_DOWN
                else:
                    # If EMA slope is neutral, use VWAP position
                    if metrics.vwap_above_ema_periods > metrics.vwap_below_ema_periods:
                        return MarketRegime.TRENDING_UP
                    else:
                        return MarketRegime.TRENDING_DOWN
            else:
                # Ranging regime - frequent crossovers, low separation, flat EMA
                return MarketRegime.RANGING
                
        except Exception as e:
            logger.error("Error determining regime", error=str(e))
            return MarketRegime.UNKNOWN
    
    def _get_active_module(self, regime: MarketRegime) -> ActiveModule:
        """Determine which trading module should be active based on regime"""
        if regime in [MarketRegime.TRENDING_UP, MarketRegime.TRENDING_DOWN]:
            return ActiveModule.CROSSOVER
        elif regime == MarketRegime.RANGING:
            return ActiveModule.MEAN_REVERSION
        else:
            return ActiveModule.NONE
    
    def _calculate_regime_strength(self, metrics: RegimeMetrics) -> float:
        """Calculate strength of the regime signal (0.0 to 1.0)"""
        try:
            # Factors contributing to regime strength:
            # 1. Trend consistency
            # 2. Separation magnitude
            # 3. Crossover frequency (inverse)
            
            consistency_score = metrics.trend_consistency
            separation_score = min(metrics.avg_separation / (self.separation_threshold * 2), 1.0)
            crossover_score = max(0.0, 1.0 - (metrics.crossover_count / (self.crossover_limit * 2)))
            
            # Weighted average
            regime_strength = (consistency_score * 0.5 + separation_score * 0.3 + crossover_score * 0.2)
            
            return min(max(regime_strength, 0.0), 1.0)  # Clamp between 0 and 1
            
        except Exception as e:
            logger.error("Error calculating regime strength", error=str(e))
            return 0.0
    
    def _determine_confidence(self, regime_strength: float) -> SignalStrength:
        """Determine confidence level based on regime strength"""
        if regime_strength >= 0.8:
            return SignalStrength.HIGH
        elif regime_strength >= 0.6:
            return SignalStrength.MEDIUM
        else:
            return SignalStrength.LOW
    
    def _store_regime_signal(self, symbol: str, signal: RegimeSignal):
        """Store regime signal and update current regime tracking"""
        self.regime_signals.append(signal)
        
        if symbol not in self.regime_history:
            self.regime_history[symbol] = []
        self.regime_history[symbol].append(signal)
        
        # Update current regime tracking
        self.current_regimes[symbol] = signal.regime
        self.active_modules[symbol] = signal.active_module
        
        # Log regime change if different from previous
        if len(self.regime_history[symbol]) > 1:
            previous_regime = self.regime_history[symbol][-2].regime
            if previous_regime != signal.regime:
                log_trading_event(
                    logger, "REGIME_CHANGE",
                    symbol, {
                        "previous_regime": previous_regime.value,
                        "new_regime": signal.regime.value,
                        "previous_module": self._get_active_module(previous_regime).value,
                        "new_module": signal.active_module.value,
                        "vwap": signal.vwap_value,
                        "ema50": signal.ema50_value,
                        "strength": signal.regime_strength,
                        "confidence": signal.confidence.value
                    }
                )
        
        # Keep only recent history
        if len(self.regime_history[symbol]) > 100:
            self.regime_history[symbol] = self.regime_history[symbol][-50:]
    
    def get_current_regime(self, symbol: str) -> Optional[MarketRegime]:
        """Get current regime for a symbol"""
        return self.current_regimes.get(symbol)
    
    def get_active_module(self, symbol: str) -> Optional[ActiveModule]:
        """Get currently active trading module for a symbol"""
        return self.active_modules.get(symbol)
    
    def is_crossover_module_active(self, symbol: str) -> bool:
        """Check if crossover module should be active for this symbol"""
        active_module = self.get_active_module(symbol)
        return active_module == ActiveModule.CROSSOVER
    
    def is_mean_reversion_module_active(self, symbol: str) -> bool:
        """Check if mean reversion module should be active for this symbol"""
        active_module = self.get_active_module(symbol)
        return active_module == ActiveModule.MEAN_REVERSION
    
    async def get_regime_statistics(self) -> Dict[str, Any]:
        """Get regime detection statistics"""
        try:
            if not self.regime_signals:
                return {
                    "strategy_name": self.strategy_name,
                    "total_signals": 0,
                    "timestamp": datetime.now().isoformat()
                }
            
            # Calculate regime distribution
            regime_counts = {}
            module_counts = {}
            confidence_counts = {}
            
            for signal in self.regime_signals:
                regime_counts[signal.regime.value] = regime_counts.get(signal.regime.value, 0) + 1
                module_counts[signal.active_module.value] = module_counts.get(signal.active_module.value, 0) + 1
                confidence_counts[signal.confidence.value] = confidence_counts.get(signal.confidence.value, 0) + 1
            
            total_signals = len(self.regime_signals)
            
            return {
                "strategy_name": self.strategy_name,
                "total_signals": total_signals,
                "timestamp": datetime.now().isoformat(),
                "regime_distribution": regime_counts,
                "active_module_distribution": module_counts,
                "confidence_distribution": confidence_counts,
                "current_regimes": {symbol: regime.value for symbol, regime in self.current_regimes.items()},
                "active_modules": {symbol: module.value for symbol, module in self.active_modules.items()}
            }
            
        except Exception as e:
            logger.error("Error generating regime statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "timestamp": datetime.now().isoformat()
            }

# Global strategy instance
regime_detection_strategy = RegimeDetectionStrategy()
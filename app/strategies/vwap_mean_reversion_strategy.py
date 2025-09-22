"""
VWAP Mean Reversion Strategy (Module 2) for NIFTY 50 Trading System

This module implements the VWAP mean reversion trading strategy that is activated
when the regime detection system identifies a RANGING market regime.

Core Thesis:
The strategy operates on the statistical tendency for asset prices, after making 
an extreme move away from their average (VWAP), to revert back toward that average.

Market Psychology:
- During strong moves, price becomes extended from VWAP
- Buying/selling pressure begins to wane at extremes
- Profit-taking causes price to pull back toward "fair value" (VWAP)
- Strategy identifies statistical overextension points

Volatility Bands Construction:
Upper Volatility Band = VWAP + (N × ATR)
Lower Volatility Band = VWAP - (N × ATR)

Where N is a configurable multiplier (typically 1.5-3.0)

Strategy Rules:
1. Long Entry (Oversold): Price touches/moves below Lower Volatility Band
2. Short Entry (Overbought): Price touches/moves above Upper Volatility Band  
3. Profit Target: VWAP line (the "mean")

This strategy only executes when the regime detection system has determined
that the MEAN_REVERSION module should be active (ranging market conditions).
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
from app.models.schemas import CandleDataSchema, TradingSignalSchema, TradeType
from app.database.operations import db_service

logger = get_logger(__name__)

class VWAPMeanReversionSignalType(Enum):
    """VWAP mean reversion signal types"""
    LONG_ENTRY = "LONG_ENTRY"    # Oversold condition - price below lower band
    SHORT_ENTRY = "SHORT_ENTRY"  # Overbought condition - price above upper band
    NO_SIGNAL = "NO_SIGNAL"

class MeanReversionCondition(Enum):
    """Market condition relative to VWAP bands"""
    OVERSOLD = "OVERSOLD"        # Price below lower volatility band
    OVERBOUGHT = "OVERBOUGHT"    # Price above upper volatility band
    NEUTRAL = "NEUTRAL"          # Price within normal range
    AT_MEAN = "AT_MEAN"          # Price near VWAP (profit target)

@dataclass
class VWAPMeanReversionSignal:
    """Represents a VWAP mean reversion trading signal"""
    symbol: str
    signal_type: VWAPMeanReversionSignalType
    condition: MeanReversionCondition
    entry_price: float
    vwap_value: float
    upper_band: float
    lower_band: float
    atr_value: float
    atr_multiplier: float
    distance_from_vwap: float
    distance_from_band: float
    profit_target: float  # VWAP as target
    # Dynamic Stop Loss Management Fields
    stop_loss: float
    initial_stop_loss: float
    stop_loss_atr_multiplier: float
    risk_amount: float  # Actual risk in currency units
    risk_atr_units: float  # Risk in ATR units (dynamic based on entry distance)
    trade_type: TradeType
    entry_atr_distance: float  # Entry distance from VWAP in ATR units
    entry_distance_from_vwap: float  # Entry distance from VWAP in currency units
    timestamp: datetime
    candle: CandleDataSchema

@dataclass
class VWAPBandMetrics:
    """Metrics for VWAP volatility band analysis"""
    vwap: float
    atr: float
    upper_band: float
    lower_band: float
    current_price: float
    distance_from_vwap: float
    distance_from_upper: float
    distance_from_lower: float
    band_width: float
    price_position: float  # -1 to 1, where 0 is at VWAP

class VWAPMeanReversionStrategy:
    """
    VWAP Mean Reversion Strategy Implementation (Module 2)
    
    This strategy identifies statistical overextension points where price
    has moved significantly away from VWAP, creating high-probability
    mean reversion opportunities.
    
    Key Components:
    1. Dynamic volatility bands using ATR
    2. Oversold/overbought condition detection
    3. Mean reversion entries with VWAP as profit target
    4. Configurable ATR multiplier for band width optimization
    
    The strategy operates on the principle that extreme moves away from
    the session's volume-weighted average price tend to revert back to
    that average due to profit-taking and exhaustion of directional momentum.
    """
    
    def __init__(self, atr_multiplier: float = 2.5, stop_loss_atr_multiplier: float = 3.0):
        self.strategy_name = "VWAPMeanReversion"
        self.mean_reversion_signals: List[VWAPMeanReversionSignal] = []
        self.signal_history: Dict[str, List[VWAPMeanReversionSignal]] = {}
        
        # Strategy parameters
        self.atr_period = 14  # Standard ATR period
        self.rsi_period = 14  # RSI period for momentum confirmation
        self.atr_multiplier = atr_multiplier  # N parameter for entry distance from VWAP (configurable)
        self.stop_loss_atr_multiplier = stop_loss_atr_multiplier  # Stop loss distance from VWAP (configurable)
        self.min_candles_required = 20  # Minimum candles for ATR calculation
        self.proximity_threshold = 0.001  # 0.1% proximity to bands for signal
        self.timeframe = "5minute"  # Use 5-minute candles for analysis (user specified)
        
        # VWAP calculation parameters
        self.vwap_reset_time = time(9, 15)  # Reset VWAP at market open
        self.vwap_data: Dict[str, Dict] = {}  # Store VWAP calculation data
        
        # Signal validation parameters
        self.min_band_separation = 0.005  # Minimum 0.5% band separation for valid signals
        self.max_distance_from_band = 0.002  # Maximum 0.2% distance from band for entry
        
        # NEW: Volatility filter parameters (Recommendation 1)
        self.volatility_filter_enabled = True
        self.min_volatility_class = "MEDIUM"  # Only MEDIUM or HIGH volatility allowed
        
        # NEW: RSI momentum confirmation parameters (Recommendation 2)
        self.rsi_confirmation_enabled = True
        self.rsi_overbought_threshold = 70.0  # RSI > 70 for short signals
        self.rsi_oversold_threshold = 30.0   # RSI < 30 for long signals
        
        logger.info(f"Initialized {self.strategy_name} strategy with enhanced filters", 
                   parameters={
                       "atr_period": self.atr_period,
                       "atr_multiplier": f"{self.atr_multiplier}x",
                       "stop_loss_logic": "Dynamic - Mirror entry distance from VWAP",
                       "risk_calculation": "Risk = 2 × Entry ATR Distance",
                       "min_candles": self.min_candles_required,
                       "proximity_threshold": f"{self.proximity_threshold*100:.1f}%",
                       "min_band_separation": f"{self.min_band_separation*100:.1f}%",
                       "volatility_filter": f"Enabled - Min: {self.min_volatility_class}",
                       "rsi_confirmation": f"Enabled - Overbought: >{self.rsi_overbought_threshold}, Oversold: <{self.rsi_oversold_threshold}"
                   })
    
    def set_atr_multiplier(self, entry_multiplier: float, stop_loss_multiplier: float = None):
        """Set the ATR multipliers for entry and stop loss"""
        self.atr_multiplier = entry_multiplier
        if stop_loss_multiplier is not None:
            self.stop_loss_atr_multiplier = stop_loss_multiplier
        
        risk_atr = self.stop_loss_atr_multiplier - self.atr_multiplier
        logger.info(f"Updated ATR multipliers for {self.strategy_name}",
                   entry_multiplier=f"{self.atr_multiplier}x",
                   stop_loss_multiplier=f"{self.stop_loss_atr_multiplier}x",
                   risk_per_trade=f"{risk_atr}x ATR")
    
    def configure_volatility_filter(self, enabled: bool = True, min_volatility: str = "MEDIUM"):
        """Configure volatility filter settings (Recommendation 1)"""
        self.volatility_filter_enabled = enabled
        self.min_volatility_class = min_volatility
        
        logger.info(f"Updated volatility filter for {self.strategy_name}",
                   enabled=enabled,
                   min_volatility_class=min_volatility)
    
    def configure_rsi_confirmation(self, enabled: bool = True, 
                                 overbought_threshold: float = 70.0, 
                                 oversold_threshold: float = 30.0):
        """Configure RSI momentum confirmation settings (Recommendation 2)"""
        self.rsi_confirmation_enabled = enabled
        self.rsi_overbought_threshold = overbought_threshold
        self.rsi_oversold_threshold = oversold_threshold
        
        logger.info(f"Updated RSI confirmation for {self.strategy_name}",
                   enabled=enabled,
                   overbought_threshold=overbought_threshold,
                   oversold_threshold=oversold_threshold)
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[VWAPMeanReversionSignal]:
        """
        Analyze VWAP mean reversion signals for a symbol with enhanced filtering
        
        Enhanced with three key improvements:
        1. Volatility Filter: Only trades in MEDIUM/HIGH volatility
        2. RSI Momentum Confirmation: Confirms overbought/oversold conditions
        3. Dynamic ATR-based Entry Thresholds: Adaptive band widths
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent candle data
            
        Returns:
            VWAPMeanReversionSignal if valid signal found, None otherwise
        """
        try:
            # Need sufficient candles for ATR and RSI calculation
            if len(candles) < max(self.min_candles_required, self.rsi_period + 1):
                logger.debug(f"Insufficient candles for VWAP mean reversion analysis: {symbol}", 
                           count=len(candles))
                return None
            
            # Calculate VWAP
            vwap_value = self._calculate_vwap(symbol, candles)
            if vwap_value <= 0:
                logger.debug(f"Failed to calculate VWAP for {symbol}")
                return None
            
            # Calculate ATR
            atr_value = self._calculate_atr(candles)
            if atr_value <= 0:
                logger.debug(f"Failed to calculate ATR for {symbol}")
                return None
            
            # NEW: Calculate RSI for momentum confirmation (Recommendation 2)
            rsi_value = self._calculate_rsi(candles)
            if rsi_value is None:
                logger.debug(f"Failed to calculate RSI for {symbol}")
                return None
            
            # NEW: Check volatility filter (Recommendation 1)
            current_price = candles[-1].close
            volatility_class = self._classify_volatility(atr_value, current_price)
            
            if self.volatility_filter_enabled:
                if not self._passes_volatility_filter(volatility_class):
                    logger.debug(f"Volatility filter failed for {symbol}",
                               volatility_class=volatility_class,
                               required=f"Min: {self.min_volatility_class}")
                    return None
            
            # Calculate volatility bands using enhanced ATR method (Recommendation 3)
            band_metrics = self._calculate_enhanced_volatility_bands(
                candles[-1], vwap_value, atr_value
            )
            
            # Analyze mean reversion condition
            condition = self._analyze_mean_reversion_condition(band_metrics)
            
            # Determine preliminary signal type
            signal_type = self._determine_signal_type(condition, band_metrics)
            
            if signal_type == VWAPMeanReversionSignalType.NO_SIGNAL:
                return None
            
            # NEW: Apply RSI momentum confirmation (Recommendation 2)
            if self.rsi_confirmation_enabled:
                if not self._passes_rsi_confirmation(signal_type, rsi_value):
                    logger.debug(f"RSI momentum confirmation failed for {symbol}",
                               signal_type=signal_type.value,
                               rsi_value=f"{rsi_value:.1f}",
                               required_for_short=f"RSI > {self.rsi_overbought_threshold}",
                               required_for_long=f"RSI < {self.rsi_oversold_threshold}")
                    return None
            
            # Validate signal quality with enhanced conditions
            if not self._validate_enhanced_signal_conditions(band_metrics, volatility_class, rsi_value):
                logger.debug(f"Enhanced signal conditions not met for {symbol}",
                           condition=condition.value,
                           volatility_class=volatility_class,
                           rsi_value=f"{rsi_value:.1f}")
                return None
            
            # Calculate distances for analysis
            distance_from_vwap = abs(band_metrics.current_price - vwap_value) / vwap_value
            distance_from_band = self._calculate_distance_from_relevant_band(band_metrics, signal_type)
            
            # Calculate stop loss and risk management parameters
            stop_loss_params = self._calculate_stop_loss_parameters(
                signal_type, candles[-1].close, vwap_value, atr_value
            )
            
            # Create enhanced mean reversion signal
            mean_reversion_signal = VWAPMeanReversionSignal(
                symbol=symbol,
                signal_type=signal_type,
                condition=condition,
                entry_price=candles[-1].close,
                vwap_value=vwap_value,
                upper_band=band_metrics.upper_band,
                lower_band=band_metrics.lower_band,
                atr_value=atr_value,
                atr_multiplier=self.atr_multiplier,
                distance_from_vwap=distance_from_vwap,
                distance_from_band=distance_from_band,
                profit_target=vwap_value,  # VWAP is the profit target
                # Dynamic Stop Loss Management Fields
                stop_loss=stop_loss_params['stop_loss'],
                initial_stop_loss=stop_loss_params['stop_loss'],
                stop_loss_atr_multiplier=self.stop_loss_atr_multiplier,
                risk_amount=stop_loss_params['risk_amount'],
                risk_atr_units=stop_loss_params['risk_atr_units'],
                trade_type=stop_loss_params['trade_type'],
                entry_atr_distance=stop_loss_params['entry_atr_distance'],
                entry_distance_from_vwap=stop_loss_params['entry_distance_from_vwap'],
                timestamp=candles[-1].timestamp,
                candle=candles[-1]
            )
            
            # Store signal
            self._store_mean_reversion_signal(symbol, mean_reversion_signal)
            
            logger.info(f"Enhanced VWAP mean reversion signal generated for {symbol}",
                       signal=signal_type.value,
                       condition=condition.value,
                       entry_price=candles[-1].close,
                       vwap=vwap_value,
                       stop_loss=stop_loss_params['stop_loss'],
                       upper_band=band_metrics.upper_band,
                       lower_band=band_metrics.lower_band,
                       entry_atr_distance=f"{stop_loss_params['entry_atr_distance']:.2f}x",
                       risk_atr_units=f"{stop_loss_params['risk_atr_units']:.2f}x",
                       risk_amount=stop_loss_params['risk_amount'],
                       distance_from_vwap=f"{distance_from_vwap*100:.2f}%",
                       volatility_class=volatility_class,
                       rsi_value=f"{rsi_value:.1f}",
                       enhanced_filters="Volatility + RSI + Dynamic ATR",
                       dynamic_logic="Mirror entry distance on opposite side of VWAP")
            
            return mean_reversion_signal
            
        except Exception as e:
            logger.error(f"Error analyzing enhanced VWAP mean reversion for {symbol}", error=str(e))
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
    
    def _calculate_atr(self, candles: List[CandleDataSchema]) -> float:
        """Calculate Average True Range for volatility measurement"""
        try:
            if len(candles) < self.atr_period:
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
            logger.error("Error calculating ATR", error=str(e))
            return 0.0
    
    def _calculate_rsi(self, candles: List[CandleDataSchema]) -> Optional[float]:
        """Calculate RSI for momentum confirmation (Recommendation 2)"""
        try:
            if len(candles) < self.rsi_period + 1:
                return None
            
            # Extract close prices
            close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
            
            # Calculate RSI using TA-Lib
            rsi_values = talib.RSI(close_prices, timeperiod=self.rsi_period)
            
            # Get the latest RSI value
            latest_rsi = rsi_values[-1]
            if np.isnan(latest_rsi):
                return None
            
            return float(latest_rsi)
            
        except Exception as e:
            logger.error("Error calculating RSI", error=str(e))
            return None
    
    def _classify_volatility(self, atr_value: float, current_price: float) -> str:
        """Classify volatility based on ATR percentage (Recommendation 1)"""
        try:
            if current_price <= 0 or atr_value <= 0:
                return "UNKNOWN"
            
            # Calculate ATR as percentage of current price
            atr_percent = (atr_value / current_price) * 100
            
            # Classify volatility
            if atr_percent < 1.0:
                return "LOW"
            elif atr_percent < 2.5:
                return "MEDIUM"
            elif atr_percent < 4.0:
                return "HIGH"
            else:
                return "EXTREME"
                
        except Exception as e:
            logger.error("Error classifying volatility", error=str(e))
            return "UNKNOWN"
    
    def _calculate_enhanced_volatility_bands(self, current_candle: CandleDataSchema, 
                                           vwap: float, atr: float) -> VWAPBandMetrics:
        """Calculate enhanced volatility bands using dynamic ATR method (Recommendation 3)"""
        try:
            # Use dynamic ATR multiplier for adaptive band width
            # Recommendation 3: VWAP ± (ATR × multiplier) where multiplier is optimized
            band_width = self.atr_multiplier * atr
            upper_band = vwap + band_width
            lower_band = vwap - band_width
            
            current_price = current_candle.close
            
            # Calculate distances
            distance_from_vwap = current_price - vwap
            distance_from_upper = current_price - upper_band
            distance_from_lower = current_price - lower_band
            
            # Calculate relative position (-1 to 1, where 0 is at VWAP)
            if band_width > 0:
                price_position = distance_from_vwap / band_width
            else:
                price_position = 0.0
            
            return VWAPBandMetrics(
                vwap=vwap,
                atr=atr,
                upper_band=upper_band,
                lower_band=lower_band,
                current_price=current_price,
                distance_from_vwap=distance_from_vwap,
                distance_from_upper=distance_from_upper,
                distance_from_lower=distance_from_lower,
                band_width=band_width * 2,  # Total band width
                price_position=price_position
            )
            
        except Exception as e:
            logger.error("Error calculating enhanced volatility bands", error=str(e))
            return VWAPBandMetrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    
    def _passes_volatility_filter(self, volatility_class: str) -> bool:
        """Check if volatility meets minimum requirements (Recommendation 1)"""
        try:
            # Define volatility hierarchy
            volatility_levels = {
                "LOW": 1,
                "MEDIUM": 2,
                "HIGH": 3,
                "EXTREME": 4,
                "UNKNOWN": 0
            }
            
            current_level = volatility_levels.get(volatility_class, 0)
            required_level = volatility_levels.get(self.min_volatility_class, 2)
            
            return current_level >= required_level
            
        except Exception as e:
            logger.error("Error checking volatility filter", error=str(e))
            return False
    
    def _passes_rsi_confirmation(self, signal_type: VWAPMeanReversionSignalType, rsi_value: float) -> bool:
        """Check RSI momentum confirmation (Recommendation 2)"""
        try:
            if signal_type == VWAPMeanReversionSignalType.LONG_ENTRY:
                # For long entries, RSI should be oversold (< 30)
                return rsi_value < self.rsi_oversold_threshold
            
            elif signal_type == VWAPMeanReversionSignalType.SHORT_ENTRY:
                # For short entries, RSI should be overbought (> 70)
                return rsi_value > self.rsi_overbought_threshold
            
            return False
            
        except Exception as e:
            logger.error("Error checking RSI confirmation", error=str(e))
            return False
    
    def _validate_enhanced_signal_conditions(self, metrics: VWAPBandMetrics, 
                                           volatility_class: str, rsi_value: float) -> bool:
        """Validate signal quality with enhanced conditions"""
        try:
            # Original volatility band separation check
            relative_band_width = metrics.band_width / metrics.vwap
            if relative_band_width < self.min_band_separation:
                logger.debug("Insufficient volatility for mean reversion signals",
                           band_width=f"{relative_band_width*100:.2f}%",
                           required=f"{self.min_band_separation*100:.1f}%")
                return False
            
            # Enhanced: Ensure price is actually near the bands (not just outside)
            max_distance = self.max_distance_from_band * metrics.vwap
            
            if (abs(metrics.distance_from_upper) > max_distance and 
                abs(metrics.distance_from_lower) > max_distance):
                logger.debug("Price too far from volatility bands")
                return False
            
            # Enhanced: Additional validation for volatility class
            if volatility_class == "UNKNOWN":
                logger.debug("Cannot determine volatility class")
                return False
            
            # Enhanced: RSI should be in a reasonable range (not extreme)
            if rsi_value < 10 or rsi_value > 90:
                logger.debug("RSI in extreme range, signal may be unreliable",
                           rsi_value=f"{rsi_value:.1f}")
                return False
            
            return True
            
        except Exception as e:
            logger.error("Error validating enhanced signal conditions", error=str(e))
            return False
    
    def _analyze_mean_reversion_condition(self, metrics: VWAPBandMetrics) -> MeanReversionCondition:
        """Analyze current market condition relative to volatility bands"""
        try:
            # Check if price is near VWAP (profit target zone)
            vwap_proximity = abs(metrics.distance_from_vwap) / metrics.vwap
            if vwap_proximity <= self.proximity_threshold:
                return MeanReversionCondition.AT_MEAN
            
            # Check oversold condition (price at or below lower band)
            if metrics.distance_from_lower <= 0:
                return MeanReversionCondition.OVERSOLD
            
            # Check overbought condition (price at or above upper band)
            if metrics.distance_from_upper >= 0:
                return MeanReversionCondition.OVERBOUGHT
            
            # Price is within normal range
            return MeanReversionCondition.NEUTRAL
            
        except Exception as e:
            logger.error("Error analyzing mean reversion condition", error=str(e))
            return MeanReversionCondition.NEUTRAL
    
    def _determine_signal_type(self, condition: MeanReversionCondition, 
                             metrics: VWAPBandMetrics) -> VWAPMeanReversionSignalType:
        """Determine signal type based on mean reversion condition"""
        try:
            if condition == MeanReversionCondition.OVERSOLD:
                # Long entry when price is oversold (below lower band)
                return VWAPMeanReversionSignalType.LONG_ENTRY
            
            elif condition == MeanReversionCondition.OVERBOUGHT:
                # Short entry when price is overbought (above upper band)
                return VWAPMeanReversionSignalType.SHORT_ENTRY
            
            return VWAPMeanReversionSignalType.NO_SIGNAL
            
        except Exception as e:
            logger.error("Error determining signal type", error=str(e))
            return VWAPMeanReversionSignalType.NO_SIGNAL
    
    def _validate_signal_conditions(self, metrics: VWAPBandMetrics) -> bool:
        """Validate signal quality and market conditions"""
        try:
            # Check minimum band separation (volatility requirement)
            relative_band_width = metrics.band_width / metrics.vwap
            if relative_band_width < self.min_band_separation:
                logger.debug("Insufficient volatility for mean reversion signals",
                           band_width=f"{relative_band_width*100:.2f}%",
                           required=f"{self.min_band_separation*100:.1f}%")
                return False
            
            # Ensure price is actually near the bands (not just outside)
            max_distance = self.max_distance_from_band * metrics.vwap
            
            if (abs(metrics.distance_from_upper) > max_distance and 
                abs(metrics.distance_from_lower) > max_distance):
                logger.debug("Price too far from volatility bands")
                return False
            
            return True
            
        except Exception as e:
            logger.error("Error validating signal conditions", error=str(e))
            return False
    
    def _calculate_distance_from_relevant_band(self, metrics: VWAPBandMetrics, 
                                             signal_type: VWAPMeanReversionSignalType) -> float:
        """Calculate distance from the relevant volatility band"""
        try:
            if signal_type == VWAPMeanReversionSignalType.LONG_ENTRY:
                # Distance from lower band for long signals
                return abs(metrics.distance_from_lower) / metrics.vwap
            elif signal_type == VWAPMeanReversionSignalType.SHORT_ENTRY:
                # Distance from upper band for short signals
                return abs(metrics.distance_from_upper) / metrics.vwap
            else:
                return 0.0
                
        except Exception as e:
            logger.error("Error calculating distance from band", error=str(e))
            return 0.0
    
    def _calculate_stop_loss_parameters(self, signal_type: VWAPMeanReversionSignalType,
                                       entry_price: float, vwap_value: float, atr_value: float) -> Dict[str, Any]:
        """Calculate stop loss and risk management parameters with dynamic ATR-based logic
        
        New Dynamic Logic:
        1. Calculate actual entry distance from VWAP in ATR units
        2. Place stop loss at the same ATR distance on the opposite side of VWAP
        3. Risk equals exactly the entry distance from VWAP
        
        Example:
        - Entry at 1.7×ATR below VWAP (LONG) → Stop at 1.7×ATR above VWAP → Risk = 3.4×ATR
        - Entry at 2.3×ATR above VWAP (SHORT) → Stop at 2.3×ATR below VWAP → Risk = 4.6×ATR
        
        This ensures risk is proportional to how far price has deviated from the mean.
        """
        try:
            if signal_type == VWAPMeanReversionSignalType.LONG_ENTRY:
                # Long trade setup
                trade_type = TradeType.BUY
                
                # Calculate actual entry distance from VWAP in ATR units
                entry_distance_from_vwap = abs(entry_price - vwap_value)
                entry_atr_distance = entry_distance_from_vwap / atr_value
                
                # Dynamic stop loss: Place at same ATR distance above VWAP
                # This mirrors the entry deviation on the opposite side
                stop_loss = vwap_value + entry_distance_from_vwap
                
                # Risk is the full distance from entry to stop loss
                risk_amount = abs(stop_loss - entry_price)
                risk_atr_units = risk_amount / atr_value
                
            elif signal_type == VWAPMeanReversionSignalType.SHORT_ENTRY:
                # Short trade setup
                trade_type = TradeType.SELL
                
                # Calculate actual entry distance from VWAP in ATR units
                entry_distance_from_vwap = abs(entry_price - vwap_value)
                entry_atr_distance = entry_distance_from_vwap / atr_value
                
                # Dynamic stop loss: Place at same ATR distance below VWAP
                # This mirrors the entry deviation on the opposite side
                stop_loss = vwap_value - entry_distance_from_vwap
                
                # Risk is the full distance from entry to stop loss
                risk_amount = abs(stop_loss - entry_price)
                risk_atr_units = risk_amount / atr_value
                
            else:
                raise ValueError(f"Invalid signal type: {signal_type}")
            
            return {
                'stop_loss': stop_loss,
                'risk_amount': risk_amount,
                'trade_type': trade_type,
                'entry_atr_distance': entry_atr_distance,
                'risk_atr_units': risk_atr_units,
                'entry_distance_from_vwap': entry_distance_from_vwap
            }
            
        except Exception as e:
            logger.error("Error calculating stop loss parameters", error=str(e))
            # Return default values
            return {
                'stop_loss': entry_price,
                'risk_amount': 0.0,
                'trade_type': TradeType.BUY,
                'entry_atr_distance': 0.0,
                'risk_atr_units': 0.0,
                'entry_distance_from_vwap': 0.0
            }
    
    def check_exit_conditions(self, signal: VWAPMeanReversionSignal, current_price: float) -> Tuple[bool, str]:
        """Check if trade should be closed based on stop-loss or profit target"""
        try:
            if signal.trade_type == TradeType.BUY:
                # Long trade exit conditions
                if current_price <= signal.stop_loss:
                    return True, "STOP_LOSS_HIT"
                elif current_price >= signal.profit_target:
                    return True, "PROFIT_TARGET_HIT"
                    
            elif signal.trade_type == TradeType.SELL:
                # Short trade exit conditions
                if current_price >= signal.stop_loss:
                    return True, "STOP_LOSS_HIT"
                elif current_price <= signal.profit_target:
                    return True, "PROFIT_TARGET_HIT"
            
            return False, "TRADE_ACTIVE"
            
        except Exception as e:
            logger.error("Error checking exit conditions", error=str(e))
            return False, "ERROR"
    
    def calculate_unrealized_pnl(self, signal: VWAPMeanReversionSignal, current_price: float) -> Dict[str, float]:
        """Calculate unrealized P&L for an active trade with dynamic risk calculation"""
        try:
            if signal.trade_type == TradeType.BUY:
                # Long trade P&L
                unrealized_pnl = current_price - signal.entry_price
            else:
                # Short trade P&L
                unrealized_pnl = signal.entry_price - current_price
            
            unrealized_pnl_percent = (unrealized_pnl / signal.entry_price) * 100
            
            # Calculate P&L in terms of ATR units
            pnl_atr_units = unrealized_pnl / signal.atr_value if signal.atr_value > 0 else 0
            
            # Calculate risk-reward ratio using dynamic risk
            risk_reward_ratio = abs(pnl_atr_units / signal.risk_atr_units) if signal.risk_atr_units > 0 else 0
            
            return {
                'unrealized_pnl': unrealized_pnl,
                'unrealized_pnl_percent': unrealized_pnl_percent,
                'pnl_atr_units': pnl_atr_units,
                'risk_reward_ratio': risk_reward_ratio,
                'risk_atr_units': signal.risk_atr_units,
                'entry_atr_distance': signal.entry_atr_distance
            }
            
        except Exception as e:
            logger.error("Error calculating unrealized P&L", error=str(e))
            return {
                'unrealized_pnl': 0.0,
                'unrealized_pnl_percent': 0.0,
                'pnl_atr_units': 0.0,
                'risk_reward_ratio': 0.0,
                'risk_atr_units': 0.0,
                'entry_atr_distance': 0.0
            }
    
    def _store_mean_reversion_signal(self, symbol: str, signal: VWAPMeanReversionSignal):
        """Store mean reversion signal and update history"""
        self.mean_reversion_signals.append(signal)
        
        if symbol not in self.signal_history:
            self.signal_history[symbol] = []
        self.signal_history[symbol].append(signal)
        
        # Log trading event
        log_trading_event(
            logger, "VWAP_MEAN_REVERSION_SIGNAL",
            symbol, {
                "signal_type": signal.signal_type.value,
                "condition": signal.condition.value,
                "entry_price": signal.entry_price,
                "vwap": signal.vwap_value,
                "upper_band": signal.upper_band,
                "lower_band": signal.lower_band,
                "stop_loss": signal.stop_loss,
                "profit_target": signal.profit_target,
                "entry_atr_distance": f"{signal.entry_atr_distance:.2f}x ATR",
                "risk_atr_units": f"{signal.risk_atr_units:.2f}x ATR",
                "risk_amount": signal.risk_amount,
                "entry_distance_from_vwap": signal.entry_distance_from_vwap,
                "trade_type": signal.trade_type.value,
                "distance_from_vwap": f"{signal.distance_from_vwap*100:.2f}%",
                "stop_loss_logic": "Dynamic - Mirror entry distance on opposite side of VWAP"
            }
        )
        
        # Keep only recent history
        if len(self.signal_history[symbol]) > 50:
            self.signal_history[symbol] = self.signal_history[symbol][-25:]
    
    async def get_mean_reversion_statistics(self) -> Dict[str, Any]:
        """Get VWAP mean reversion strategy statistics"""
        try:
            if not self.mean_reversion_signals:
                return {
                    "strategy_name": self.strategy_name,
                    "total_signals": 0,
                    "atr_multiplier": self.atr_multiplier,
                    "timestamp": datetime.now().isoformat()
                }
            
            # Calculate signal distribution
            signal_counts = {}
            condition_counts = {}
            
            for signal in self.mean_reversion_signals:
                signal_counts[signal.signal_type.value] = signal_counts.get(signal.signal_type.value, 0) + 1
                condition_counts[signal.condition.value] = condition_counts.get(signal.condition.value, 0) + 1
            
            total_signals = len(self.mean_reversion_signals)
            
            return {
                "strategy_name": self.strategy_name,
                "total_signals": total_signals,
                "atr_multiplier": f"{self.atr_multiplier}x",
                "timestamp": datetime.now().isoformat(),
                "signal_distribution": signal_counts,
                "condition_distribution": condition_counts,
                "recent_signals": [
                    {
                        "symbol": s.symbol,
                        "signal_type": s.signal_type.value,
                        "condition": s.condition.value,
                        "timestamp": s.timestamp.isoformat()
                    }
                    for s in self.mean_reversion_signals[-10:]
                ]
            }
            
        except Exception as e:
            logger.error("Error generating mean reversion statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "atr_multiplier": self.atr_multiplier,
                "timestamp": datetime.now().isoformat()
            }

# Global strategy instance with enhanced ATR multipliers
# Recommendation 3: Use 2.5x ATR for entry bands (optimized from 2.0x)
# Entry at 2.5x ATR, Stop Loss at 3.0x ATR = Risk of 0.5x ATR per side
vwap_mean_reversion_strategy = VWAPMeanReversionStrategy(
    atr_multiplier=2.5,      # Enhanced entry distance from VWAP (Recommendation 3)
    stop_loss_atr_multiplier=3.0  # Stop loss distance from VWAP
)
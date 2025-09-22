"""
VWAP Crossover Strategy (Module 1) for NIFTY 50 Trading System

This module implements the VWAP crossover trading strategy (Module 1) that is activated
when the regime detection system identifies a TRENDING market regime.

IMPORTANT: This strategy includes both primary crossover signals and secondary bounce signals:
- Primary Entry: VWAP crossover signals (trend initiation)
- Secondary Entry: VWAP bounce signals (trend continuation on pullbacks)

Strategy Rules:
1. Primary Long Entry Signal: Price closes above VWAP line
2. Primary Short Entry Signal: Price closes below VWAP line
3. Secondary Long Entry (VWAP Bounce): Pullback to VWAP in uptrend with reversal
4. Secondary Short Entry (VWAP Bounce): Pullback to VWAP in downtrend with reversal

Confirmation Filters:
1. EMA Confirmation: 5-period EMA must also cross VWAP in trade direction
2. Volume Confirmation: Breakout volume > 150% of 20-period volume MA
3. Momentum Confirmation (Bounce): Current candle must be bullish/bearish for bounce entries
4. Pullback Confirmation (Bounce): Price must touch/approach VWAP and reverse

This strategy only executes when the regime detection system has determined
that the CROSSOVER module should be active (trending market conditions).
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
from app.strategies.slope_based_regime_filter import slope_based_regime_filter, SlopeRegime, ModuleActivity

logger = get_logger(__name__)

class VWAPCrossoverSignalType(Enum):
    """VWAP crossover signal types"""
    LONG_ENTRY = "LONG_ENTRY"
    SHORT_ENTRY = "SHORT_ENTRY"
    LONG_BOUNCE = "LONG_BOUNCE"  # Secondary entry - bounce off VWAP in uptrend
    SHORT_BOUNCE = "SHORT_BOUNCE"  # Secondary entry - bounce off VWAP in downtrend
    NO_SIGNAL = "NO_SIGNAL"

@dataclass
class VWAPCrossoverSignal:
    """Represents a VWAP crossover trading signal (includes both crossover and bounce signals)"""
    # Required fields (no default values)
    symbol: str
    signal_type: VWAPCrossoverSignalType
    entry_price: float
    vwap_value: float
    ema5_value: float
    volume_ratio: float
    volume_ma20: float
    breakout_volume: float
    ema_confirmation: bool
    volume_confirmation: bool
    timestamp: datetime
    candle: CandleDataSchema
    stop_loss: float
    initial_stop_loss: float
    target_1_1: float  # 1:1 Risk-Reward
    target_1_2: float  # 1:2 Risk-Reward 
    atr_value: float
    risk_amount: float
    trade_type: TradeType
    current_stop_loss: float
    profit_threshold_1r: float  # 1R profit threshold to activate chandelier
    chandelier_atr_multiplier: float  # N * ATR for chandelier exit
    highest_high_since_entry: float  # For long positions
    lowest_low_since_entry: float   # For short positions
    # Optional fields with default values (must come after required fields)
    is_bounce_signal: bool = False
    momentum_confirmation: bool = False
    pullback_confirmation: bool = False
    proximity_distance: float = 0.0
    previous_candle: Optional[CandleDataSchema] = None
    chandelier_active: bool = False
    trailing_stop_active: bool = False

@dataclass
class VWAPPositionManager:
    """Position management for VWAP crossover trades with Chandelier Exit"""
    entry_price: float
    stop_loss: float
    target_1_1: float
    target_1_2: float
    atr_value: float
    trade_type: TradeType
    risk_amount: float
    # Chandelier Exit fields
    chandelier_active: bool = False
    chandelier_atr_multiplier: float = 2.5
    highest_high_since_entry: float = 0.0
    lowest_low_since_entry: float = 0.0
    current_stop_loss: float = 0.0
    profit_threshold_1r: float = 0.0
    trailing_stop_active: bool = False
    
    def __post_init__(self):
        if self.current_stop_loss == 0.0:
            self.current_stop_loss = self.stop_loss
        
        # Initialize highest/lowest levels with entry price
        if self.highest_high_since_entry == 0.0:
            self.highest_high_since_entry = self.entry_price
        if self.lowest_low_since_entry == 0.0:
            self.lowest_low_since_entry = self.entry_price
        
        # Calculate 1R profit threshold
        if self.profit_threshold_1r == 0.0:
            if self.trade_type == TradeType.BUY:
                self.profit_threshold_1r = self.entry_price + self.risk_amount
            else:  # SHORT
                self.profit_threshold_1r = self.entry_price - self.risk_amount

@dataclass
class VWAPCrossoverMetrics:
    """Metrics for VWAP crossover analysis"""
    current_vwap: float
    previous_vwap: float
    current_ema5: float
    previous_ema5: float
    volume_ma20: float
    volume_ratio: float
    price_above_vwap: bool
    ema5_above_vwap: bool
    vwap_crossover_occurred: bool
    ema5_crossover_occurred: bool
    volume_surge: bool

class VWAPCrossoverStrategy:
    """
    VWAP Crossover Strategy Implementation
    
    This strategy identifies momentum shifts through VWAP crossovers with
    dual confirmation filters to reduce false signals:
    
    1. Primary Signal: Price closes above/below VWAP
    2. EMA Filter: 5-EMA confirms crossover direction
    3. Volume Filter: Breakout volume > 150% of 20-period volume MA
    
    The strategy only operates when the regime detection system has
    activated the CROSSOVER module (trending market conditions).
    """
    
    def __init__(self):
        self.strategy_name = "VWAPCrossover"
        self.crossover_signals: List[VWAPCrossoverSignal] = []
        self.signal_history: Dict[str, List[VWAPCrossoverSignal]] = {}
        
        # Strategy parameters
        self.ema_period = 5  # Short-period EMA for momentum confirmation
        self.ema21_period = 21  # EMA for pullback entries in STRONG_TREND regime
        self.volume_ma_period = 20  # Volume moving average period
        self.volume_surge_threshold = 1.5  # 150% of volume MA required (minimum)
        self.volume_surge_max_threshold = 4.0  # 400% maximum to filter out climactic reversals
        self.min_candles_required = 25  # Minimum candles for reliable analysis
        self.timeframe = "5minute"  # Use 5-minute candles for analysis (user specified)
        
        # VWAP Bounce parameters (secondary entry logic)
        self.proximity_atr_multiplier = 0.9  # 0.9x ATR for VWAP proximity in bounce signals (optimizable)
        self.enable_bounce_signals = True  # Enable secondary bounce entry logic
        self.use_dynamic_proximity = True  # Use ATR-based dynamic proximity zones
        
        # Chandelier Exit parameters (ATR-based trailing stop)
        self.chandelier_atr_multiplier = 2.5  # N * ATR for chandelier exit (common values: 2.5 or 3)
        self.profit_threshold_for_chandelier = 1.0  # Activate chandelier after 1R profit
        self.enable_chandelier_exit = True  # Enable dynamic trailing stop (trails indefinitely)
        
        # Confirmation Candle parameters (WEAK_TREND regime only)
        self.enable_confirmation_candle = True  # Enable confirmation candle for weak trends
        self.pending_weak_signals: Dict[str, Dict] = {}  # Store pending weak trend signals
        
        # Position Management Parameters
        self.atr_period = 14  # ATR period for stop-loss calculation
        self.atr_multiplier = 1.5  # 1.5x ATR for stop-loss
        self.risk_reward_1_1 = 1.0  # 1:1 risk-reward ratio
        self.risk_reward_1_2 = 2.0  # 1:2 risk-reward ratio
        
        # VWAP calculation parameters
        self.vwap_reset_time = time(9, 15)  # Reset VWAP at market open
        self.vwap_data: Dict[str, Dict] = {}  # Store VWAP calculation data
        
        logger.info(f"Initialized {self.strategy_name} strategy", 
                   parameters={
                       "ema_period": self.ema_period,
                       "volume_ma_period": self.volume_ma_period,
                       "volume_surge_threshold": f"{self.volume_surge_threshold*100:.0f}%",
                       "volume_surge_max_threshold": f"{self.volume_surge_max_threshold*100:.0f}%",
                       "volume_range": f"{self.volume_surge_threshold:.1f} <= ratio < {self.volume_surge_max_threshold:.1f}",
                       "min_candles": self.min_candles_required,
                       "bounce_signals_enabled": self.enable_bounce_signals,
                       "proximity_atr_multiplier": self.proximity_atr_multiplier,
                       "use_dynamic_proximity": self.use_dynamic_proximity,
                       "chandelier_exit_enabled": self.enable_chandelier_exit,
                       "chandelier_atr_multiplier": self.chandelier_atr_multiplier,
                       "profit_threshold_for_chandelier": f"{self.profit_threshold_for_chandelier}R",
                       "confirmation_candle_enabled": self.enable_confirmation_candle,
                       "ema21_period": self.ema21_period
                   })
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema], 
                           regime_trending_up: bool = False, regime_trending_down: bool = False) -> Optional[VWAPCrossoverSignal]:
        """
        Analyze VWAP signals for a symbol (both crossover and bounce signals)
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent candle data
            regime_trending_up: DEPRECATED - replaced by slope-based regime filter
            regime_trending_down: DEPRECATED - replaced by slope-based regime filter
            
        Returns:
            VWAPCrossoverSignal if valid signal found, None otherwise
        """
        try:
            # Need sufficient candles for analysis
            if len(candles) < self.min_candles_required:
                logger.debug(f"Insufficient candles for VWAP analysis: {symbol}", 
                           count=len(candles))
                return None
            
            # Step 1: Check slope-based regime filter first
            regime_signal = await slope_based_regime_filter.analyze_symbol(symbol, candles)
            if not regime_signal:
                logger.debug(f"No regime detected for {symbol} - skipping VWAP analysis")
                return None
            
            # Step 2: Determine which modules should be active based on regime
            crossover_active = slope_based_regime_filter.is_crossover_module_active(symbol)
            bounce_active = slope_based_regime_filter.is_bounce_module_active(symbol)
            mean_reversion_active = slope_based_regime_filter.is_mean_reversion_module_active(symbol)
            # Note: stricter_confirmation removed as BOUNCE_ONLY module is disabled
            
            # Step 3: Only proceed if crossover or bounce modules are active
            if not (crossover_active or bounce_active):
                logger.debug(f"VWAP crossover/bounce modules not active for {symbol}",
                           regime=regime_signal.regime.value,
                           module_activity=regime_signal.module_activity.value,
                           mean_reversion_active=mean_reversion_active)
                return None
            
            # Step 4: Try crossover signals if crossover module is active
            if crossover_active:
                crossover_signal = await self._analyze_crossover_signal(symbol, candles, regime_signal)
                if crossover_signal:
                    return crossover_signal
            
            # Step 5: Try EMA pullback signals for STRONG_TREND regimes
            if regime_signal.regime in [SlopeRegime.STRONG_TREND_UP, SlopeRegime.STRONG_TREND_DOWN]:
                ema_pullback_signal = await self._analyze_ema_pullback_signal(symbol, candles, regime_signal)
                if ema_pullback_signal:
                    return ema_pullback_signal
            
            # Step 6: Check pending weak trend signals for confirmation
            if symbol in self.pending_weak_signals:
                confirmed_signal = await self._check_confirmation_candle(symbol, candles, regime_signal)
                if confirmed_signal:
                    return confirmed_signal
            
            # Step 7: Try bounce signals if bounce module is active
            # Note: BOUNCE_ONLY module disabled - bounce signals only available in FULL_ACTIVE mode
            if bounce_active and regime_signal.module_activity == ModuleActivity.FULL_ACTIVE:
                # Determine trending direction from slope regime
                regime_trending_up = regime_signal.regime in [SlopeRegime.STRONG_TREND_UP, SlopeRegime.WEAK_TREND_UP]
                regime_trending_down = regime_signal.regime in [SlopeRegime.STRONG_TREND_DOWN, SlopeRegime.WEAK_TREND_DOWN]
                
                bounce_signal = await self._analyze_bounce_signal(symbol, candles, regime_trending_up, regime_trending_down, regime_signal)
                if bounce_signal:
                    return bounce_signal
            
            return None
            
        except Exception as e:
            logger.error(f"Error analyzing VWAP signals for {symbol}", error=str(e))
            return None
    
    async def _analyze_crossover_signal(self, symbol: str, candles: List[CandleDataSchema], 
                                       regime_signal) -> Optional[VWAPCrossoverSignal]:
        """
        Analyze primary VWAP crossover signals with slope regime integration
        
        Args:
            symbol: Stock symbol
            candles: Candle data
            regime_signal: Current slope regime signal
        """
        try:
            # Calculate VWAP values
            current_vwap = self._calculate_vwap(symbol, candles)
            if len(candles) > 1:
                previous_vwap = self._calculate_vwap(symbol, candles[:-1])
            else:
                previous_vwap = current_vwap
            
            if current_vwap <= 0 or previous_vwap <= 0:
                logger.debug(f"Failed to calculate VWAP for {symbol}")
                return None
            
            # Calculate 5-period EMA
            current_ema5 = self._calculate_ema5(candles)
            if len(candles) > 1:
                previous_ema5 = self._calculate_ema5(candles[:-1])
            else:
                previous_ema5 = current_ema5
            
            if current_ema5 <= 0 or previous_ema5 <= 0:
                logger.debug(f"Failed to calculate EMA5 for {symbol}")
                return None
            
            # Calculate volume metrics
            volume_ma20 = self._calculate_volume_ma20(candles)
            if volume_ma20 <= 0:
                logger.debug(f"Failed to calculate volume MA20 for {symbol}")
                return None
            
            # Analyze crossover metrics
            metrics = self._analyze_crossover_metrics(
                symbol, candles, current_vwap, previous_vwap,
                current_ema5, previous_ema5, volume_ma20
            )
            
            # Determine signal type
            signal_type = self._determine_signal_type(metrics)
            
            if signal_type == VWAPCrossoverSignalType.NO_SIGNAL:
                return None
            
            # Check confirmation filters (standard confirmation for all regimes)
            ema_confirmation = self._check_ema_confirmation(metrics, signal_type)
            volume_confirmation = self._check_volume_confirmation(metrics)
            
            # Only generate signal if both confirmations are met
            if not (ema_confirmation and volume_confirmation):
                logger.debug(f"VWAP crossover signal filtered out for {symbol}",
                           signal=signal_type.value,
                           ema_confirmation=ema_confirmation,
                           volume_confirmation=volume_confirmation,
                           regime=regime_signal.regime.value)
                return None
            
            # Calculate ATR for position management
            atr_value = self._calculate_atr(candles)
            if atr_value <= 0:
                logger.debug(f"Failed to calculate ATR for {symbol}")
                return None
            
            # Calculate position management parameters
            position_mgmt = self._calculate_position_management(
                signal_type, candles[-1].close, atr_value
            )
            
            # Create crossover signal with position management
            crossover_signal = VWAPCrossoverSignal(
                symbol=symbol,
                signal_type=signal_type,
                entry_price=candles[-1].close,
                vwap_value=current_vwap,
                ema5_value=current_ema5,
                volume_ratio=metrics.volume_ratio,
                volume_ma20=volume_ma20,
                breakout_volume=candles[-1].volume,
                ema_confirmation=ema_confirmation,
                volume_confirmation=volume_confirmation,
                timestamp=candles[-1].timestamp,
                candle=candles[-1],
                # Position Management Fields (required)
                stop_loss=position_mgmt.stop_loss,
                initial_stop_loss=position_mgmt.stop_loss,
                target_1_1=position_mgmt.target_1_1,
                target_1_2=position_mgmt.target_1_2,
                atr_value=atr_value,
                risk_amount=position_mgmt.risk_amount,
                trade_type=position_mgmt.trade_type,
                current_stop_loss=position_mgmt.current_stop_loss,
                profit_threshold_1r=position_mgmt.profit_threshold_1r,
                chandelier_atr_multiplier=position_mgmt.chandelier_atr_multiplier,
                highest_high_since_entry=position_mgmt.highest_high_since_entry,
                lowest_low_since_entry=position_mgmt.lowest_low_since_entry,
                # Optional fields with defaults
                is_bounce_signal=False,
                momentum_confirmation=False,
                pullback_confirmation=False,
                proximity_distance=0.0,
                previous_candle=None,
                chandelier_active=position_mgmt.chandelier_active,
                trailing_stop_active=position_mgmt.trailing_stop_active
            )
            
            # Store signal
            self._store_crossover_signal(symbol, crossover_signal)
            
            logger.info(f"VWAP crossover signal generated for {symbol}",
                       signal=signal_type.value,
                       entry_price=candles[-1].close,
                       vwap=current_vwap,
                       ema5=current_ema5,
                       volume_ratio=f"{metrics.volume_ratio*100:.0f}%",
                       stop_loss=position_mgmt.stop_loss,
                       target_1_1=position_mgmt.target_1_1,
                       target_1_2=position_mgmt.target_1_2,
                       atr_value=atr_value,
                       risk_amount=position_mgmt.risk_amount,
                       # Slope regime details
                       regime=regime_signal.regime.value,
                       module_activity=regime_signal.module_activity.value,
                       normalized_slope=f"{regime_signal.normalized_slope:.4f}",
                       slope_strength=f"{regime_signal.slope_strength:.2f}")
            
            return crossover_signal
            
        except Exception as e:
            logger.error(f"Error analyzing VWAP crossover for {symbol}", error=str(e))
            return None
    
    async def _analyze_bounce_signal(self, symbol: str, candles: List[CandleDataSchema],
                                   regime_trending_up: bool, regime_trending_down: bool,
                                   regime_signal) -> Optional[VWAPCrossoverSignal]:
        """
        Analyze secondary VWAP bounce signals (pullback entries in trending markets) with slope regime integration
        
        Args:
            symbol: Stock symbol
            candles: Candle data
            regime_trending_up: Whether slope regime indicates upward trend
            regime_trending_down: Whether slope regime indicates downward trend
            regime_signal: Current slope regime signal
        """
        try:
            # Need at least 2 candles for pullback analysis
            if len(candles) < 2:
                return None
            
            current_candle = candles[-1]
            previous_candle = candles[-2]
            
            # Calculate VWAP values
            current_vwap = self._calculate_vwap(symbol, candles)
            if len(candles) > 1:
                previous_vwap = self._calculate_vwap(symbol, candles[:-1])
            else:
                previous_vwap = current_vwap
            
            if current_vwap <= 0 or previous_vwap <= 0:
                return None
            
            # Calculate 5-period EMA
            current_ema5 = self._calculate_ema5(candles)
            if len(candles) > 1:
                previous_ema5 = self._calculate_ema5(candles[:-1])
            else:
                previous_ema5 = current_ema5
            
            if current_ema5 <= 0 or previous_ema5 <= 0:
                return None
            
            # Calculate volume metrics
            volume_ma20 = self._calculate_volume_ma20(candles)
            if volume_ma20 <= 0:
                return None
            
            # Calculate ATR for proximity calculation
            atr_value = self._calculate_atr(candles)
            if atr_value <= 0:
                return None
            
            # Analyze bounce conditions
            bounce_signal_type, bounce_metrics = self._analyze_bounce_conditions(
                symbol, candles, current_vwap, previous_vwap, current_ema5, previous_ema5,
                volume_ma20, atr_value, regime_trending_up, regime_trending_down
            )
            
            if bounce_signal_type == VWAPCrossoverSignalType.NO_SIGNAL:
                return None
            
            # Check all confirmation filters for bounce (standard confirmation)
            ema_confirmation = self._check_bounce_ema_confirmation(bounce_metrics, bounce_signal_type)
            volume_confirmation = self._check_volume_confirmation_bounce(bounce_metrics)
            momentum_confirmation = self._check_momentum_confirmation(bounce_metrics, bounce_signal_type)
            pullback_confirmation = self._check_pullback_confirmation(bounce_metrics)
            
            # Only generate signal if ALL confirmations are met
            if not (ema_confirmation and volume_confirmation and momentum_confirmation and pullback_confirmation):
                logger.debug(f"VWAP bounce signal filtered out for {symbol}",
                           signal=bounce_signal_type.value,
                           ema_confirmation=ema_confirmation,
                           volume_confirmation=volume_confirmation,
                           momentum_confirmation=momentum_confirmation,
                           pullback_confirmation=pullback_confirmation,
                           regime=regime_signal.regime.value)
                return None
            
            # Calculate position management parameters
            position_mgmt = self._calculate_position_management(
                bounce_signal_type, current_candle.close, atr_value
            )
            
            # Create bounce signal
            bounce_signal = VWAPCrossoverSignal(
                symbol=symbol,
                signal_type=bounce_signal_type,
                entry_price=current_candle.close,
                vwap_value=current_vwap,
                ema5_value=current_ema5,
                volume_ratio=bounce_metrics["volume_ratio"],
                volume_ma20=volume_ma20,
                breakout_volume=current_candle.volume,
                ema_confirmation=ema_confirmation,
                volume_confirmation=volume_confirmation,
                timestamp=current_candle.timestamp,
                candle=current_candle,
                # Position Management Fields (required)
                stop_loss=position_mgmt.stop_loss,
                initial_stop_loss=position_mgmt.stop_loss,
                target_1_1=position_mgmt.target_1_1,
                target_1_2=position_mgmt.target_1_2,
                atr_value=atr_value,
                risk_amount=position_mgmt.risk_amount,
                trade_type=position_mgmt.trade_type,
                current_stop_loss=position_mgmt.current_stop_loss,
                profit_threshold_1r=position_mgmt.profit_threshold_1r,
                chandelier_atr_multiplier=position_mgmt.chandelier_atr_multiplier,
                highest_high_since_entry=position_mgmt.highest_high_since_entry,
                lowest_low_since_entry=position_mgmt.lowest_low_since_entry,
                # Bounce-specific fields
                is_bounce_signal=True,
                momentum_confirmation=momentum_confirmation,
                pullback_confirmation=pullback_confirmation,
                proximity_distance=bounce_metrics["proximity_distance"],
                previous_candle=previous_candle,
                chandelier_active=position_mgmt.chandelier_active,
                trailing_stop_active=position_mgmt.trailing_stop_active
            )
            
            # Store signal
            self._store_crossover_signal(symbol, bounce_signal)
            
            logger.info(f"VWAP bounce signal generated for {symbol}",
                       signal=bounce_signal_type.value,
                       entry_price=current_candle.close,
                       vwap=current_vwap,
                       ema5=current_ema5,
                       volume_ratio=f"{bounce_metrics['volume_ratio']*100:.0f}%",
                       proximity_distance=bounce_metrics["proximity_distance"],
                       proximity_zone_long=bounce_metrics.get("proximity_zone_long", 0),
                       proximity_zone_short=bounce_metrics.get("proximity_zone_short", 0),
                       atr_multiplier=bounce_metrics["atr_multiplier_used"],
                       current_atr=bounce_metrics["current_atr"],
                       pullback_method=bounce_metrics["pullback_method"],
                       exact_vwap_touch=bounce_metrics.get("exact_vwap_touch", False),
                       stop_loss=position_mgmt.stop_loss,
                       target_1_1=position_mgmt.target_1_1,
                       target_1_2=position_mgmt.target_1_2,
                       atr_value=atr_value,
                       risk_amount=position_mgmt.risk_amount,
                       # Slope regime details
                       regime=regime_signal.regime.value,
                       module_activity=regime_signal.module_activity.value,
                       normalized_slope=f"{regime_signal.normalized_slope:.4f}",
                       slope_strength=f"{regime_signal.slope_strength:.2f}")
            
            return bounce_signal
            
        except Exception as e:
            logger.error(f"Error analyzing VWAP bounce for {symbol}", error=str(e))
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
    
    def _calculate_ema5(self, candles: List[CandleDataSchema]) -> float:
        """Calculate 5-period EMA"""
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
            logger.error("Error calculating EMA5", error=str(e))
            return 0.0
    
    def _calculate_ema21(self, candles: List[CandleDataSchema]) -> float:
        """Calculate 21-period EMA for pullback entries in STRONG_TREND regime"""
        try:
            if len(candles) < self.ema21_period:
                return 0.0
            
            # Extract closing prices
            close_prices = np.array([candle.close for candle in candles], dtype=np.float64)
            
            # Calculate EMA using TA-Lib
            ema_values = talib.EMA(close_prices, timeperiod=self.ema21_period)
            
            # Get the latest EMA value
            latest_ema = ema_values[-1]
            if np.isnan(latest_ema):
                return 0.0
            
            return float(latest_ema)
            
        except Exception as e:
            logger.error("Error calculating EMA21", error=str(e))
            return 0.0
    
    def _calculate_volume_ma20(self, candles: List[CandleDataSchema]) -> float:
        """Calculate 20-period volume moving average"""
        try:
            if len(candles) < self.volume_ma_period:
                return 0.0
            
            # Extract volumes
            volumes = np.array([candle.volume for candle in candles], dtype=np.float64)
            
            # Calculate volume MA using TA-Lib
            volume_ma = talib.SMA(volumes, timeperiod=self.volume_ma_period)
            
            # Get the latest volume MA value
            latest_volume_ma = volume_ma[-1]
            if np.isnan(latest_volume_ma):
                return 0.0
            
            return float(latest_volume_ma)
            
        except Exception as e:
            logger.error("Error calculating volume MA20", error=str(e))
            return 0.0
    
    def _analyze_crossover_metrics(self, symbol: str, candles: List[CandleDataSchema],
                                 current_vwap: float, previous_vwap: float,
                                 current_ema5: float, previous_ema5: float,
                                 volume_ma20: float) -> VWAPCrossoverMetrics:
        """Analyze crossover metrics for signal detection"""
        try:
            current_candle = candles[-1]
            previous_candle = candles[-2] if len(candles) > 1 else candles[-1]
            
            # Current positions
            price_above_vwap = current_candle.close > current_vwap
            ema5_above_vwap = current_ema5 > current_vwap
            
            # Crossover detection
            vwap_crossover_occurred = (
                (previous_candle.close <= previous_vwap and current_candle.close > current_vwap) or
                (previous_candle.close >= previous_vwap and current_candle.close < current_vwap)
            )
            
            ema5_crossover_occurred = (
                (previous_ema5 <= previous_vwap and current_ema5 > current_vwap) or
                (previous_ema5 >= previous_vwap and current_ema5 < current_vwap)
            )
            
            # Volume analysis
            volume_ratio = current_candle.volume / volume_ma20 if volume_ma20 > 0 else 0
            volume_surge = (self.volume_surge_threshold <= volume_ratio < self.volume_surge_max_threshold)
            
            return VWAPCrossoverMetrics(
                current_vwap=current_vwap,
                previous_vwap=previous_vwap,
                current_ema5=current_ema5,
                previous_ema5=previous_ema5,
                volume_ma20=volume_ma20,
                volume_ratio=volume_ratio,
                price_above_vwap=price_above_vwap,
                ema5_above_vwap=ema5_above_vwap,
                vwap_crossover_occurred=vwap_crossover_occurred,
                ema5_crossover_occurred=ema5_crossover_occurred,
                volume_surge=volume_surge
            )
            
        except Exception as e:
            logger.error("Error analyzing crossover metrics", error=str(e))
            return VWAPCrossoverMetrics(0, 0, 0, 0, 0, 0, False, False, False, False, False)
    
    def _determine_signal_type(self, metrics: VWAPCrossoverMetrics) -> VWAPCrossoverSignalType:
        """Determine signal type based on VWAP crossover"""
        try:
            # Check for primary signals
            if metrics.vwap_crossover_occurred:
                if metrics.price_above_vwap:
                    # Price closed above VWAP (bullish crossover)
                    return VWAPCrossoverSignalType.LONG_ENTRY
                else:
                    # Price closed below VWAP (bearish crossover)
                    return VWAPCrossoverSignalType.SHORT_ENTRY
            
            return VWAPCrossoverSignalType.NO_SIGNAL
            
        except Exception as e:
            logger.error("Error determining signal type", error=str(e))
            return VWAPCrossoverSignalType.NO_SIGNAL
    
    def _check_ema_confirmation(self, metrics: VWAPCrossoverMetrics, 
                              signal_type: VWAPCrossoverSignalType) -> bool:
        """Check EMA confirmation filter"""
        try:
            if signal_type == VWAPCrossoverSignalType.LONG_ENTRY:
                # For long entry, EMA5 should also be above VWAP and have crossed up
                return (metrics.ema5_above_vwap and 
                       (metrics.ema5_crossover_occurred or metrics.current_ema5 > metrics.previous_ema5))
            
            elif signal_type == VWAPCrossoverSignalType.SHORT_ENTRY:
                # For short entry, EMA5 should also be below VWAP and have crossed down
                return (not metrics.ema5_above_vwap and 
                       (metrics.ema5_crossover_occurred or metrics.current_ema5 < metrics.previous_ema5))
            
            return False
            
        except Exception as e:
            logger.error("Error checking EMA confirmation", error=str(e))
            return False
    
    def _check_volume_confirmation(self, metrics: VWAPCrossoverMetrics) -> bool:
        """Check volume confirmation filter with anti-climactic volume protection"""
        try:
            # Volume must be between 150% and 400% of 20-period MA
            # This filters out extreme climactic volume that correlates with reversals
            return metrics.volume_surge
            
        except Exception as e:
            logger.error("Error checking volume confirmation", error=str(e))
            return False
    
    def _calculate_atr(self, candles: List[CandleDataSchema]) -> float:
        """Calculate Average True Range for stop-loss calculation"""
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
            logger.error("Error calculating ATR", error=str(e))
            return 0.0
    
    def _calculate_position_management(self, signal_type: VWAPCrossoverSignalType, 
                                     entry_price: float, atr_value: float) -> VWAPPositionManager:
        """Calculate position management parameters with Chandelier Exit"""
        try:
            if signal_type in [VWAPCrossoverSignalType.LONG_ENTRY, VWAPCrossoverSignalType.LONG_BOUNCE]:
                # Long trade setup
                trade_type = TradeType.BUY
                stop_loss = entry_price - (self.atr_multiplier * atr_value)
                risk_amount = entry_price - stop_loss
                target_1_1 = entry_price + (risk_amount * self.risk_reward_1_1)
                target_1_2 = entry_price + (risk_amount * self.risk_reward_1_2)
                
            elif signal_type in [VWAPCrossoverSignalType.SHORT_ENTRY, VWAPCrossoverSignalType.SHORT_BOUNCE]:
                # Short trade setup
                trade_type = TradeType.SELL
                stop_loss = entry_price + (self.atr_multiplier * atr_value)
                risk_amount = stop_loss - entry_price
                target_1_1 = entry_price - (risk_amount * self.risk_reward_1_1)
                target_1_2 = entry_price - (risk_amount * self.risk_reward_1_2)
                
            else:
                raise ValueError(f"Invalid signal type: {signal_type}")
            
            return VWAPPositionManager(
                entry_price=entry_price,
                stop_loss=stop_loss,
                target_1_1=target_1_1,
                target_1_2=target_1_2,
                atr_value=atr_value,
                trade_type=trade_type,
                risk_amount=risk_amount,
                # Chandelier Exit initialization
                chandelier_active=False,  # Will be activated after 1R profit
                chandelier_atr_multiplier=self.chandelier_atr_multiplier,
                highest_high_since_entry=entry_price,  # Initialize with entry price
                lowest_low_since_entry=entry_price,   # Initialize with entry price
                current_stop_loss=stop_loss,
                profit_threshold_1r=0.0,  # Will be calculated in __post_init__
                trailing_stop_active=False
            )
            
        except Exception as e:
            logger.error("Error calculating position management", error=str(e))
            # Return default values
            return VWAPPositionManager(
                entry_price=entry_price,
                stop_loss=entry_price,
                target_1_1=entry_price,
                target_1_2=entry_price,
                atr_value=atr_value,
                trade_type=TradeType.BUY,
                risk_amount=0.0
            )
    
    def update_chandelier_exit(self, signal: VWAPCrossoverSignal, current_high: float, current_low: float, current_close: float, current_atr: float) -> VWAPCrossoverSignal:
        """
        Update Chandelier Exit (ATR-based trailing stop) based on current price action
        
        The Chandelier Exit trails indefinitely - no fixed profit targets.
        Exit occurs only when the trailing stop-loss is hit.
        
        Args:
            signal: The VWAP signal to update
            current_high: Current candle high
            current_low: Current candle low  
            current_close: Current candle close
            current_atr: Current ATR value
            
        Returns:
            Updated signal with new stop-loss levels
        """
        try:
            entry_price = signal.entry_price
            
            # Update highest high and lowest low since entry
            if current_high > signal.highest_high_since_entry:
                signal.highest_high_since_entry = current_high
            if current_low < signal.lowest_low_since_entry:
                signal.lowest_low_since_entry = current_low
            
            # Check if we should activate Chandelier Exit (after 1R profit)
            if not signal.chandelier_active:
                profit_achieved = False
                
                if signal.trade_type == TradeType.BUY:
                    # Check if long position achieved 1R profit
                    profit_achieved = current_close >= signal.profit_threshold_1r
                elif signal.trade_type == TradeType.SELL:
                    # Check if short position achieved 1R profit
                    profit_achieved = current_close <= signal.profit_threshold_1r
                
                if profit_achieved:
                    signal.chandelier_active = True
                    signal.trailing_stop_active = True
                    logger.info(f"Chandelier Exit activated for {signal.symbol} after 1R profit - now trailing indefinitely",
                               entry_price=entry_price,
                               current_close=current_close,
                               profit_threshold=signal.profit_threshold_1r,
                               trailing_behavior="infinite_until_stop_hit")
            
            # Calculate Chandelier Exit stop-loss if active
            if signal.chandelier_active:
                new_chandelier_stop = 0.0
                
                if signal.trade_type == TradeType.BUY:
                    # Long Position: Stop = Highest High Since Entry - (N * ATR)
                    new_chandelier_stop = signal.highest_high_since_entry - (signal.chandelier_atr_multiplier * current_atr)
                    
                    # Chandelier stop can only move up (in direction of trade)
                    if new_chandelier_stop > signal.current_stop_loss:
                        old_stop = signal.current_stop_loss
                        signal.current_stop_loss = new_chandelier_stop
                        
                        logger.info(f"Chandelier Exit updated for LONG {signal.symbol}",
                                   highest_high=signal.highest_high_since_entry,
                                   atr_multiplier=signal.chandelier_atr_multiplier,
                                   current_atr=current_atr,
                                   old_stop=old_stop,
                                   new_stop=signal.current_stop_loss,
                                   stop_movement=signal.current_stop_loss - old_stop)
                
                elif signal.trade_type == TradeType.SELL:
                    # Short Position: Stop = Lowest Low Since Entry + (N * ATR)
                    new_chandelier_stop = signal.lowest_low_since_entry + (signal.chandelier_atr_multiplier * current_atr)
                    
                    # Chandelier stop can only move down (in direction of trade)
                    if new_chandelier_stop < signal.current_stop_loss:
                        old_stop = signal.current_stop_loss
                        signal.current_stop_loss = new_chandelier_stop
                        
                        logger.info(f"Chandelier Exit updated for SHORT {signal.symbol}",
                                   lowest_low=signal.lowest_low_since_entry,
                                   atr_multiplier=signal.chandelier_atr_multiplier,
                                   current_atr=current_atr,
                                   old_stop=old_stop,
                                   new_stop=signal.current_stop_loss,
                                   stop_movement=old_stop - signal.current_stop_loss)
            
            return signal
            
        except Exception as e:
            logger.error("Error updating Chandelier Exit", error=str(e))
            return signal
    
    def check_exit_conditions(self, signal: VWAPCrossoverSignal, current_price: float) -> Tuple[bool, str]:
        """Check if trade should be closed based on Chandelier Exit trailing stop only"""
        try:
            if signal.trade_type == TradeType.BUY:
                # Long trade exit conditions - only trailing stop-loss
                if current_price <= signal.current_stop_loss:
                    exit_reason = "CHANDELIER_STOP_HIT" if signal.chandelier_active else "INITIAL_STOP_LOSS_HIT"
                    return True, exit_reason
                # Remove target exits - let Chandelier trail indefinitely
                    
            elif signal.trade_type == TradeType.SELL:
                # Short trade exit conditions - only trailing stop-loss
                if current_price >= signal.current_stop_loss:
                    exit_reason = "CHANDELIER_STOP_HIT" if signal.chandelier_active else "INITIAL_STOP_LOSS_HIT"
                    return True, exit_reason
                # Remove target exits - let Chandelier trail indefinitely
            
            return False, "TRADE_ACTIVE"
            
        except Exception as e:
            logger.error("Error checking exit conditions", error=str(e))
            return False, "ERROR"
    
    def _store_crossover_signal(self, symbol: str, signal: VWAPCrossoverSignal):
        """Store crossover signal and update history"""
        self.crossover_signals.append(signal)
        
        if symbol not in self.signal_history:
            self.signal_history[symbol] = []
        self.signal_history[symbol].append(signal)
        
        # Log trading event
        event_type = "VWAP_BOUNCE_SIGNAL" if signal.is_bounce_signal else "VWAP_CROSSOVER_SIGNAL"
        event_data = {
            "signal_type": signal.signal_type.value,
            "entry_price": signal.entry_price,
            "vwap": signal.vwap_value,
            "ema5": signal.ema5_value,
            "volume_ratio": f"{signal.volume_ratio*100:.0f}%",
            "ema_confirmation": signal.ema_confirmation,
            "volume_confirmation": signal.volume_confirmation,
            "initial_stop_loss": signal.initial_stop_loss,
            "current_stop_loss": signal.current_stop_loss,
            "target_1_1": signal.target_1_1,
            "target_1_2": signal.target_1_2,
            "atr_value": signal.atr_value,
            "risk_amount": signal.risk_amount,
            "trade_type": signal.trade_type.value,
            # Chandelier Exit details
            "chandelier_active": signal.chandelier_active,
            "chandelier_atr_multiplier": signal.chandelier_atr_multiplier,
            "profit_threshold_1r": signal.profit_threshold_1r,
            "highest_high_since_entry": signal.highest_high_since_entry,
            "lowest_low_since_entry": signal.lowest_low_since_entry,
            "trailing_stop_mechanism": "Chandelier_Exit_ATR_Based"
        }
        
        # Add bounce-specific data if it's a bounce signal
        if signal.is_bounce_signal:
            event_data.update({
                "momentum_confirmation": signal.momentum_confirmation,
                "pullback_confirmation": signal.pullback_confirmation,
                "proximity_distance": signal.proximity_distance,
                # Enhanced proximity zone logging (if available from bounce_metrics)
                "pullback_method": "dynamic_atr_proximity",
                "proximity_atr_multiplier": self.proximity_atr_multiplier,
                "use_dynamic_proximity": self.use_dynamic_proximity
            })
        
        # Add slope regime data
        current_regime = slope_based_regime_filter.get_current_regime(symbol)
        current_activity = slope_based_regime_filter.get_current_activity(symbol)
        if current_regime and current_activity:
            event_data.update({
                "slope_regime": current_regime.value,
                "module_activity": current_activity.value,
                "regime_filter_type": "slope_based_multi_state",
                "stricter_confirmation_used": slope_based_regime_filter.requires_stricter_confirmation(symbol)
            })
        
        log_trading_event(logger, event_type, symbol, event_data)
        
        # Keep only recent history
        if len(self.signal_history[symbol]) > 50:
            self.signal_history[symbol] = self.signal_history[symbol][-25:]
    
    async def get_crossover_statistics(self) -> Dict[str, Any]:
        """Get VWAP crossover strategy statistics"""
        try:
            if not self.crossover_signals:
                return {
                    "strategy_name": self.strategy_name,
                    "total_signals": 0,
                    "timestamp": datetime.now().isoformat()
                }
            
            # Calculate signal distribution
            signal_counts = {}
            
            for signal in self.crossover_signals:
                signal_counts[signal.signal_type.value] = signal_counts.get(signal.signal_type.value, 0) + 1
            
            total_signals = len(self.crossover_signals)
            
            return {
                "strategy_name": self.strategy_name,
                "total_signals": total_signals,
                "timestamp": datetime.now().isoformat(),
                "signal_distribution": signal_counts,
                "recent_signals": [
                    {
                        "symbol": s.symbol,
                        "signal_type": s.signal_type.value,
                        "timestamp": s.timestamp.isoformat()
                    }
                    for s in self.crossover_signals[-10:]
                ]
            }
            
        except Exception as e:
            logger.error("Error generating crossover statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "timestamp": datetime.now().isoformat()
            }
    
    def _analyze_bounce_conditions(self, symbol: str, candles: List[CandleDataSchema],
                                 current_vwap: float, previous_vwap: float,
                                 current_ema5: float, previous_ema5: float,
                                 volume_ma20: float, atr_value: float,
                                 regime_trending_up: bool, regime_trending_down: bool) -> Tuple[VWAPCrossoverSignalType, Dict[str, Any]]:
        """Analyze bounce conditions for VWAP pullback signals with dynamic ATR-based proximity zones"""
        try:
            current_candle = candles[-1]
            previous_candle = candles[-2]
            
            # Calculate dynamic proximity thresholds using ATR
            # Long Entry Proximity Zone: VWAP + (N * ATR) - allows entry above VWAP within proximity
            # Short Entry Proximity Zone: VWAP - (N * ATR) - allows entry below VWAP within proximity
            proximity_zone_long = current_vwap + (self.proximity_atr_multiplier * atr_value)
            proximity_zone_short = current_vwap - (self.proximity_atr_multiplier * atr_value)
            
            # Volume analysis
            volume_ratio = current_candle.volume / volume_ma20 if volume_ma20 > 0 else 0
            volume_surge = (self.volume_surge_threshold <= volume_ratio < self.volume_surge_max_threshold)
            
            # Initialize metrics with enhanced proximity tracking
            bounce_metrics = {
                "volume_ratio": volume_ratio,
                "volume_surge": volume_surge,
                "proximity_distance": 0.0,
                "proximity_zone_long": proximity_zone_long,
                "proximity_zone_short": proximity_zone_short,
                "atr_multiplier_used": self.proximity_atr_multiplier,
                "current_atr": atr_value,
                "pullback_occurred": False,
                "reversal_confirmed": False,
                "momentum_bullish": current_candle.close > current_candle.open,
                "momentum_bearish": current_candle.close < current_candle.open,
                "ema5_confirmation": False,
                "previous_candle_positioned": False,
                "pullback_method": "dynamic_atr_proximity"  # Track which method was used
            }
            
            signal_type = VWAPCrossoverSignalType.NO_SIGNAL
            
            if regime_trending_up:
                # Long bounce conditions with enhanced proximity logic
                # Previous candle should be above VWAP (trend continuation context)
                previous_candle_above_vwap = previous_candle.close > previous_vwap
                
                # Enhanced Pullback Logic: current_candle_low <= (vwap_value + (N * atr_value))
                # This allows pullbacks that come NEAR the VWAP, not just touch it perfectly
                pullback_occurred = current_candle.low <= proximity_zone_long
                
                # Reversal confirmation: current candle should close above VWAP
                reversal_confirmed = current_candle.close > current_vwap
                
                # EMA5 confirmation: trending up and above VWAP
                ema5_confirmation = current_ema5 > current_vwap and current_ema5 > previous_ema5
                
                # Calculate precise proximity distance for logging
                proximity_distance = min(
                    abs(current_candle.low - current_vwap),
                    abs(current_candle.low - proximity_zone_long)
                )
                
                bounce_metrics.update({
                    "proximity_distance": proximity_distance,
                    "pullback_occurred": pullback_occurred,
                    "reversal_confirmed": reversal_confirmed,
                    "ema5_confirmation": ema5_confirmation,
                    "previous_candle_positioned": previous_candle_above_vwap,
                    "candle_low_vs_vwap": current_candle.low - current_vwap,
                    "candle_low_vs_proximity_zone": current_candle.low - proximity_zone_long,
                    "proximity_zone_breach": current_candle.low <= proximity_zone_long,
                    "exact_vwap_touch": abs(current_candle.low - current_vwap) <= (atr_value * 0.1)  # Within 10% of ATR
                })
                
                if (previous_candle_above_vwap and pullback_occurred and reversal_confirmed):
                    signal_type = VWAPCrossoverSignalType.LONG_BOUNCE
            
            elif regime_trending_down:
                # Short bounce conditions with enhanced proximity logic
                # Previous candle should be below VWAP (trend continuation context)
                previous_candle_below_vwap = previous_candle.close < previous_vwap
                
                # Enhanced Pullback Logic: current_candle_high >= (vwap_value - (N * atr_value))
                # This allows pullbacks that come NEAR the VWAP, not just touch it perfectly
                pullback_occurred = current_candle.high >= proximity_zone_short
                
                # Reversal confirmation: current candle should close below VWAP
                reversal_confirmed = current_candle.close < current_vwap
                
                # EMA5 confirmation: trending down and below VWAP
                ema5_confirmation = current_ema5 < current_vwap and current_ema5 < previous_ema5
                
                # Calculate precise proximity distance for logging
                proximity_distance = min(
                    abs(current_candle.high - current_vwap),
                    abs(current_candle.high - proximity_zone_short)
                )
                
                bounce_metrics.update({
                    "proximity_distance": proximity_distance,
                    "pullback_occurred": pullback_occurred,
                    "reversal_confirmed": reversal_confirmed,
                    "ema5_confirmation": ema5_confirmation,
                    "previous_candle_positioned": previous_candle_below_vwap,
                    "candle_high_vs_vwap": current_candle.high - current_vwap,
                    "candle_high_vs_proximity_zone": current_candle.high - proximity_zone_short,
                    "proximity_zone_breach": current_candle.high >= proximity_zone_short,
                    "exact_vwap_touch": abs(current_candle.high - current_vwap) <= (atr_value * 0.1)  # Within 10% of ATR
                })
                
                if (previous_candle_below_vwap and pullback_occurred and reversal_confirmed):
                    signal_type = VWAPCrossoverSignalType.SHORT_BOUNCE
            
            return signal_type, bounce_metrics
            
        except Exception as e:
            logger.error("Error analyzing bounce conditions", error=str(e))
            return VWAPCrossoverSignalType.NO_SIGNAL, {}
    
    def _check_bounce_ema_confirmation(self, metrics: Dict[str, Any], signal_type: VWAPCrossoverSignalType) -> bool:
        """Check EMA confirmation for bounce signals"""
        try:
            return metrics.get("ema5_confirmation", False)
        except Exception as e:
            logger.error("Error checking bounce EMA confirmation", error=str(e))
            return False
    
    def _check_volume_confirmation_bounce(self, metrics: Dict[str, Any]) -> bool:
        """Check volume confirmation for bounce signals with anti-climactic volume protection"""
        try:
            # Volume must be between 150% and 400% of 20-period MA
            # This filters out extreme climactic volume that correlates with reversals
            return metrics.get("volume_surge", False)
        except Exception as e:
            logger.error("Error checking bounce volume confirmation", error=str(e))
            return False
    
    def _check_momentum_confirmation(self, metrics: Dict[str, Any], signal_type: VWAPCrossoverSignalType) -> bool:
        """Check momentum confirmation for bounce signals"""
        try:
            if signal_type == VWAPCrossoverSignalType.LONG_BOUNCE:
                return metrics.get("momentum_bullish", False)
            elif signal_type == VWAPCrossoverSignalType.SHORT_BOUNCE:
                return metrics.get("momentum_bearish", False)
            return False
        except Exception as e:
            logger.error("Error checking momentum confirmation", error=str(e))
            return False
    
    def _check_pullback_confirmation(self, metrics: Dict[str, Any]) -> bool:
        """Check pullback and reversal confirmation for bounce signals"""
        try:
            return (metrics.get("pullback_occurred", False) and 
                   metrics.get("reversal_confirmed", False) and
                   metrics.get("previous_candle_positioned", False))
        except Exception as e:
            logger.error("Error checking pullback confirmation", error=str(e))
            return False
    
    async def _analyze_ema_pullback_signal(self, symbol: str, candles: List[CandleDataSchema], 
                                         regime_signal) -> Optional[VWAPCrossoverSignal]:
        """
        Analyze EMA pullback signals for STRONG_TREND regimes
        
        This method looks for pullbacks to the 21-period EMA during strong trends
        where price may not reach VWAP but still offers good continuation entries.
        """
        try:
            # Need at least 2 candles for pullback analysis
            if len(candles) < max(self.ema21_period, 2):
                return None
            
            current_candle = candles[-1]
            previous_candle = candles[-2]
            
            # Calculate 21-period EMA
            current_ema21 = self._calculate_ema21(candles)
            if current_ema21 <= 0:
                return None
            
            # Calculate 5-period EMA for confirmation
            current_ema5 = self._calculate_ema5(candles)
            if current_ema5 <= 0:
                return None
            
            # Calculate volume metrics
            volume_ma20 = self._calculate_volume_ma20(candles)
            if volume_ma20 <= 0:
                return None
            
            # Calculate ATR for position management
            atr_value = self._calculate_atr(candles)
            if atr_value <= 0:
                return None
            
            # Determine signal type based on regime direction
            signal_type = VWAPCrossoverSignalType.NO_SIGNAL
            
            if regime_signal.regime == SlopeRegime.STRONG_TREND_UP:
                # Long EMA pullback conditions
                # 1. Price touches or comes close to 21-EMA
                # 2. Current candle closes back above 21-EMA (reversal)
                # 3. EMA5 is above EMA21 (trend confirmation)
                ema_touch = current_candle.low <= (current_ema21 + (atr_value * 0.2))  # Within 0.2 ATR of EMA21
                ema_reversal = current_candle.close > current_ema21
                ema_trend_confirmation = current_ema5 > current_ema21
                
                if ema_touch and ema_reversal and ema_trend_confirmation:
                    signal_type = VWAPCrossoverSignalType.LONG_ENTRY
            
            elif regime_signal.regime == SlopeRegime.STRONG_TREND_DOWN:
                # Short EMA pullback conditions
                # 1. Price touches or comes close to 21-EMA
                # 2. Current candle closes back below 21-EMA (reversal)
                # 3. EMA5 is below EMA21 (trend confirmation)
                ema_touch = current_candle.high >= (current_ema21 - (atr_value * 0.2))  # Within 0.2 ATR of EMA21
                ema_reversal = current_candle.close < current_ema21
                ema_trend_confirmation = current_ema5 < current_ema21
                
                if ema_touch and ema_reversal and ema_trend_confirmation:
                    signal_type = VWAPCrossoverSignalType.SHORT_ENTRY
            
            if signal_type == VWAPCrossoverSignalType.NO_SIGNAL:
                return None
            
            # Volume confirmation
            volume_ratio = current_candle.volume / volume_ma20
            volume_confirmation = (self.volume_surge_threshold <= volume_ratio < self.volume_surge_max_threshold)
            
            if not volume_confirmation:
                return None
            
            # Calculate position management parameters
            position_mgmt = self._calculate_position_management(
                signal_type, current_candle.close, atr_value
            )
            
            # Create EMA pullback signal
            ema_pullback_signal = VWAPCrossoverSignal(
                symbol=symbol,
                signal_type=signal_type,
                entry_price=current_candle.close,
                vwap_value=self._calculate_vwap(symbol, candles),
                ema5_value=current_ema5,
                volume_ratio=volume_ratio,
                volume_ma20=volume_ma20,
                breakout_volume=current_candle.volume,
                ema_confirmation=True,  # Already confirmed by EMA logic
                volume_confirmation=volume_confirmation,
                timestamp=current_candle.timestamp,
                candle=current_candle,
                # Position Management Fields
                stop_loss=position_mgmt.stop_loss,
                initial_stop_loss=position_mgmt.stop_loss,
                target_1_1=position_mgmt.target_1_1,
                target_1_2=position_mgmt.target_1_2,
                atr_value=atr_value,
                risk_amount=position_mgmt.risk_amount,
                trade_type=position_mgmt.trade_type,
                current_stop_loss=position_mgmt.current_stop_loss,
                profit_threshold_1r=position_mgmt.profit_threshold_1r,
                chandelier_atr_multiplier=position_mgmt.chandelier_atr_multiplier,
                highest_high_since_entry=position_mgmt.highest_high_since_entry,
                lowest_low_since_entry=position_mgmt.lowest_low_since_entry,
                # EMA pullback specific fields
                is_bounce_signal=False,  # This is an EMA pullback, not VWAP bounce
                momentum_confirmation=True,
                pullback_confirmation=True,
                proximity_distance=abs(current_candle.close - current_ema21),
                previous_candle=previous_candle,
                chandelier_active=position_mgmt.chandelier_active,
                trailing_stop_active=position_mgmt.trailing_stop_active
            )
            
            # Store signal
            self._store_crossover_signal(symbol, ema_pullback_signal)
            
            logger.info(f"EMA pullback signal generated for {symbol}",
                       signal=signal_type.value,
                       entry_price=current_candle.close,
                       ema21=current_ema21,
                       ema5=current_ema5,
                       volume_ratio=f"{volume_ratio*100:.0f}%",
                       regime=regime_signal.regime.value,
                       signal_source="EMA21_PULLBACK")
            
            return ema_pullback_signal
            
        except Exception as e:
            logger.error(f"Error analyzing EMA pullback for {symbol}", error=str(e))
            return None
    
    async def _store_pending_weak_signal(self, symbol: str, signal: VWAPCrossoverSignal, 
                                       candles: List[CandleDataSchema]):
        """
        Store a weak trend signal pending confirmation
        """
        try:
            self.pending_weak_signals[symbol] = {
                "signal": signal,
                "signal_candle": candles[-1],
                "timestamp": signal.timestamp,
                "confirmation_required": True
            }
            
            logger.info(f"Weak trend signal stored for confirmation: {symbol}",
                       signal_type=signal.signal_type.value,
                       entry_price=signal.entry_price,
                       awaiting_confirmation=True)
            
        except Exception as e:
            logger.error(f"Error storing pending weak signal for {symbol}", error=str(e))
    
    async def _check_confirmation_candle(self, symbol: str, candles: List[CandleDataSchema], 
                                       regime_signal) -> Optional[VWAPCrossoverSignal]:
        """
        Check if pending weak trend signal should be confirmed by current candle
        
        Confirmation Logic:
        - For LONG signals: Current candle close > Signal candle close (higher close)
        - For SHORT signals: Current candle close < Signal candle close (lower close)
        """
        try:
            if symbol not in self.pending_weak_signals:
                return None
            
            pending_data = self.pending_weak_signals[symbol]
            pending_signal = pending_data["signal"]
            signal_candle = pending_data["signal_candle"]
            current_candle = candles[-1]
            
            # Check if this is the next candle after the signal
            if current_candle.timestamp <= signal_candle.timestamp:
                return None  # Not the confirmation candle yet
            
            confirmation_passed = False
            
            if pending_signal.signal_type in [VWAPCrossoverSignalType.LONG_ENTRY, VWAPCrossoverSignalType.LONG_BOUNCE]:
                # Long confirmation: Current close > Signal close
                confirmation_passed = current_candle.close > signal_candle.close
            elif pending_signal.signal_type in [VWAPCrossoverSignalType.SHORT_ENTRY, VWAPCrossoverSignalType.SHORT_BOUNCE]:
                # Short confirmation: Current close < Signal close
                confirmation_passed = current_candle.close < signal_candle.close
            
            # Remove from pending regardless of confirmation result
            del self.pending_weak_signals[symbol]
            
            if confirmation_passed:
                # Update signal with confirmation candle timestamp and return
                pending_signal.timestamp = current_candle.timestamp
                pending_signal.candle = current_candle
                
                logger.info(f"Weak trend signal CONFIRMED for {symbol}",
                           signal_type=pending_signal.signal_type.value,
                           signal_close=signal_candle.close,
                           confirmation_close=current_candle.close,
                           confirmation_passed=True)
                
                return pending_signal
            else:
                logger.info(f"Weak trend signal REJECTED for {symbol}",
                           signal_type=pending_signal.signal_type.value,
                           signal_close=signal_candle.close,
                           confirmation_close=current_candle.close,
                           confirmation_passed=False)
                
                return None
            
        except Exception as e:
            logger.error(f"Error checking confirmation candle for {symbol}", error=str(e))
            # Clean up pending signal on error
            if symbol in self.pending_weak_signals:
                del self.pending_weak_signals[symbol]
            return None

# Global strategy instance
vwap_crossover_strategy = VWAPCrossoverStrategy()
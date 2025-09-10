"""
EMA Trap Strategy for NIFTY 50 Trading System

This module implements the EMA trap strategy with specific entry slots and conditions:
1. Entry slots: 9:15-9:30 AM and 10:00-11:00 AM
2. Timeframe: 5-minute candles
3. Entry conditions:
   - Candle body ≤ 0.20%
   - ADX ≥ 25 (no upper limit)
   - Price breaks above 21 EMA, wait for trap down → bearish entry
   - Price breaks below 21 EMA, wait for trap up → bullish entry
4. No trades on Mondays

Strategy Components:
1. Time-based Entry Filtering: Two specific time windows for entries
2. EMA(21) Breakout Detection: Identify price breaks from 21-period EMA
3. Trap Confirmation: Wait for reversal confirmation after initial breakout
4. ADX Filtering: Validate trend strength (minimum 25, no upper limit)
5. Day-of-Week Filter: No trading on Mondays
6. Trailing Stop Loss: Move stop loss to breakeven at 1:2 target, then to 1:2 price at 1:3 target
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

class TrapDirection(Enum):
    """Direction of trap confirmation"""
    UPWARD = "UPWARD"     # Trap up after downward breakout
    DOWNWARD = "DOWNWARD" # Trap down after upward breakout
    NONE = "NONE"         # No trap detected

class EntryType(Enum):
    """Type of entry signal"""
    DIRECT = "DIRECT"     # Direct entry after trap confirmation
    NONE = "NONE"         # No entry

@dataclass
class TrapSignal:
    """Represents a valid trap trading signal with complete trade setup"""
    symbol: str
    direction: TrapDirection
    entry_price: float
    stop_loss: float
    target: float
    ema_value: float
    adx_value: float
    trap_candle: CandleDataSchema
    average_true_range: float = 0.0  # 20-period ATR before signal candle
    signal_true_range: float = 0.0   # True Range of signal candle
    risk_reward_ratio: float = 2.0
    confidence: SignalStrength = SignalStrength.MEDIUM
    trade_type: TradeType = TradeType.BUY
    entry_type: EntryType = EntryType.DIRECT
    initial_stop_loss: float = 0.0
    initial_target: float = 0.0
    breakeven_price: float = 0.0  # Price at which we move stop loss to breakeven
    target_1_3: float = 0.0       # 1:3 target price
    target_1_4: float = 0.0       # 1:4 target price
    # Added trailing stop loss tracking fields
    trailing_stop_levels: list = None  # List of trailing stop levels
    current_stop_loss: float = 0.0  # Current stop loss price

class EMATrapStrategy:
    """
    Implements the EMA trap strategy with two entry time slots and trailing stop loss
    
    Strategy Logic:
    1. Monitor 5-minute candles during specific time windows (9:15-9:30 AM, 10:00-11:00 AM)
    2. Calculate 21-period EMA and ADX(14)
    3. Detect price breaks from EMA
    4. Wait for trap confirmation (reversal back toward EMA)
    5. Validate ADX is above 25 for trend strength (no upper limit)
    6. Generate trade signal with 1:2 risk-reward ratio
    7. Implement trailing stop loss:
       - At 1:2 target, move stop loss to breakeven
       - At 1:3 target, move stop loss to 1:2 target price
    8. Exclude Mondays from trading
    """
    
    def __init__(self):
        self.strategy_name = "EMATrap"
        self.generated_signals: List[TrapSignal] = []
        self.signal_history: Dict[str, List[TrapSignal]] = {}
        
        # Strategy parameters
        self.body_size_threshold = 0.0020  # 0.20% as decimal (body size = open-close difference)
        self.min_body_size = 0.0005       # Minimum body size: ≥ 0.05% of current price
        self.ema_period = 21
        self.adx_period = 14
        self.adx_min = 25                 
        self.adx_max = float('inf')      # No upper limit for ADX
        self.risk_reward_ratio = 2.0
        self.risk_reward_1_3 = 3.0        # 1:3 risk-reward ratio
        self.risk_reward_1_4 = 4.0        # 1:4 risk-reward ratio
        
        # Trading time windows
        self.entry_slot_1_start = time(9, 15)  # First entry slot start
        self.entry_slot_1_end = time(9, 30)    # First entry slot end
        self.entry_slot_2_start = time(10, 0)  # Second entry slot start
        self.entry_slot_2_end = time(11, 0)    # Second entry slot end
        
        # Risk management parameters
        self.stop_loss_buffer = 0.001  # 0.1% buffer for stop loss
        
        logger.info(f"Initialized {self.strategy_name} strategy", 
                   parameters={
                       "body_threshold": f"{self.min_body_size*100:.2f}% to {self.body_size_threshold*100:.2f}% (open-close difference)",
                       "ema_period": self.ema_period,
                       "adx_range": "25+ (no upper limit)",
                       "risk_reward": f"1:{self.risk_reward_ratio}",
                       "entry_slots": [
                           f"{self.entry_slot_1_start.strftime('%H:%M')}-{self.entry_slot_1_end.strftime('%H:%M')}",
                           f"{self.entry_slot_2_start.strftime('%H:%M')}-{self.entry_slot_2_end.strftime('%H:%M')}"
                       ]
                   })
    
    def _is_context_safe(self, all_candles: List[CandleDataSchema], signal_direction: TrapDirection) -> Tuple[bool, float, float]:
        """
        Check if the context is safe for entry based on ATR volatility filter and EMA cleanliness filter
        (Removed momentum cooldown filter as per user request)
        
        Args:
            all_candles: All available candles (need at least 21 for proper ATR calculation)
            signal_direction: The direction of the signal (UPWARD for long, DOWNWARD for short)
            
        Returns:
            Tuple of (is_safe, average_true_range, signal_true_range)
        """
        if len(all_candles) < 21:
            logger.debug("Insufficient candles for context safety check", count=len(all_candles))
            return (True, 0.0, 0.0)  # If we don't have enough context, we'll assume it's safe
        
        logger.debug("Starting context safety checks", 
                   total_candles=len(all_candles),
                   required_candles=21)
        
        try:
            # Check EMA cleanliness filter
            logger.debug("Checking EMA cleanliness filter")
            ema_clean = self._check_ema_cleanliness(all_candles)
            if not ema_clean:
                logger.info("Context safety check failed - EMA cleanliness filter rejected trade")
                return (False, 0.0, 0.0)
            
            # Calculate 20-period ATR using the 20 candles before the signal candle
            # We need at least 21 candles: 20 for ATR calculation + 1 signal candle
            context_candles = all_candles[-21:-1]  # Last 20 candles before signal candle
            signal_candle = all_candles[-1]  # The signal candle
            
            # Calculate True Range for each context candle using vectorized operations
            if len(context_candles) > 1:
                highs = np.array([candle.high for candle in context_candles])
                lows = np.array([candle.low for candle in context_candles])
                closes = np.array([candle.close for candle in context_candles])
                
                # Calculate True Range components
                tr1 = highs[1:] - lows[1:]  # Current high - current low
                tr2 = np.abs(highs[1:] - closes[:-1])  # Abs(current high - previous close)
                tr3 = np.abs(lows[1:] - closes[:-1])   # Abs(current low - previous close)
                
                # True Range is the maximum of the three
                tr_values = np.maximum(np.maximum(tr1, tr2), tr3)
            else:
                tr_values = np.array([])
            
            # Calculate 20-period ATR (average of the True Ranges)
            if len(tr_values) >= 20:
                average_true_range = np.mean(tr_values[-20:])
            else:
                logger.debug("Insufficient TR values for 20-period ATR calculation", count=len(tr_values))
                return (True, 0.0, 0.0)  # If we can't calculate ATR properly, assume it's safe
            
            # Calculate True Range for the signal candle
            previous_candle = all_candles[-2]  # Candle before the signal candle
            signal_true_range = max(
                signal_candle.high - signal_candle.low,
                abs(signal_candle.high - previous_candle.close),
                abs(signal_candle.low - previous_candle.close)
            )
            
            # Apply the filter: if true_range_of_signal_candle > (average_true_range * 2), reject trade
            is_safe = signal_true_range <= (average_true_range * 2)
            
            logger.debug("ATR-based context safety check completed",
                        signal_true_range=signal_true_range,
                        average_true_range=average_true_range,
                        threshold=average_true_range * 2,
                        is_safe=is_safe)
            
            if not is_safe:
                logger.info("Context safety check failed - ATR filter rejected trade")
            elif is_safe:
                logger.info("All context safety checks passed - trade is allowed")
            
            return (is_safe, average_true_range, signal_true_range)
        except Exception as e:
            logger.error("Error checking context safety", error=str(e))
            return (True, 0.0, 0.0)  # If there's an error, we'll assume it's safe to proceed
    
    def _check_ema_cleanliness(self, all_candles: List[CandleDataSchema]) -> bool:
        """
        Check EMA cleanliness by counting how many times price crosses the EMA over a 15-candle period.
        Too many crossings indicate a choppy market rather than a trending one.
        
        Args:
            all_candles: All available candles
            
        Returns:
            True if EMA is clean (≤ 4 crossings), False otherwise
        """
        # Need at least 16 candles (15 for checking + 1 for previous reference)
        if len(all_candles) < 16:
            logger.debug("Insufficient candles for EMA cleanliness check", count=len(all_candles))
            return True  # If we don't have enough context, we'll assume it's safe
        
        try:
            # Get the last 16 candles
            analysis_candles = all_candles[-16:]
            
            # Calculate EMA values for all analysis candles
            close_prices = np.array([float(candle.close) for candle in analysis_candles])
            ema_values = talib.EMA(close_prices, timeperiod=self.ema_period)
            
            # Vectorized approach to count EMA crossings
            # Get valid EMA values (not NaN)
            valid_indices = ~np.isnan(ema_values)
            if np.sum(valid_indices) < 2:
                logger.debug("Insufficient valid EMA values for cleanliness check")
                return True
            
            # Extract valid data
            valid_ema = ema_values[valid_indices]
            valid_closes = close_prices[valid_indices]
            
            # Calculate price position relative to EMA (1 if above, -1 if below, 0 if equal)
            price_positions = np.sign(valid_closes - valid_ema)
            
            # Count crossings (when position changes from one side to another)
            # crossings occur when consecutive positions have different signs
            position_changes = np.diff(price_positions)
            ema_cross_count = np.sum(position_changes != 0)
            
            # Apply the threshold: if more than 4 crossings, market is too choppy
            is_clean = ema_cross_count <= 4
            
            logger.debug("EMA cleanliness check",
                       ema_cross_count=ema_cross_count,
                       max_allowed=4,
                       is_clean=is_clean)
            
            if not is_clean:
                logger.info("EMA cleanliness filter triggered - too many EMA crossings indicating choppy market",
                           ema_cross_count=ema_cross_count,
                           max_allowed=4)
                return False
            
            logger.debug("EMA cleanliness filter passed - EMA is clean")
            return is_clean
            
        except Exception as e:
            logger.error("Error checking EMA cleanliness", error=str(e))
            return True  # If there's an error, we'll assume it's safe to proceed
    
    # _check_momentum_cooldown method removed as per user request
    
    def _calculate_atr(self, candles: List[CandleDataSchema], period: int = 14) -> Optional[float]:
        """
        Calculate Average True Range for the given candles
        
        Args:
            candles: List of candle data
            period: ATR period (default 14)
            
        Returns:
            ATR value or None if calculation fails
        """
        if len(candles) < period + 1:
            logger.debug("Insufficient candles for ATR calculation", required=period+1, available=len(candles))
            return None
        
        try:
            # Calculate True Range for each candle using vectorized operations
            if len(candles) > 1:
                highs = np.array([candle.high for candle in candles])
                lows = np.array([candle.low for candle in candles])
                closes = np.array([candle.close for candle in candles])
                
                # Calculate True Range components
                tr1 = highs[1:] - lows[1:]  # Current high - current low
                tr2 = np.abs(highs[1:] - closes[:-1])  # Abs(current high - previous close)
                tr3 = np.abs(lows[1:] - closes[:-1])   # Abs(current low - previous close)
                
                # True Range is the maximum of the three
                tr_values = np.maximum(np.maximum(tr1, tr2), tr3)
                
                # Calculate ATR using simple moving average for the last 'period' values
                if len(tr_values) >= period:
                    return np.mean(tr_values[-period:])
            
            return None
        except Exception as e:
            logger.error("Error calculating ATR", error=str(e))
            return None
    
    def _calculate_average_volume(self, candles: List[CandleDataSchema], period: int = 20) -> Optional[float]:
        """
        Calculate average volume for the given candles
        
        Args:
            candles: List of candle data
            period: Volume period (default 20)
            
        Returns:
            Average volume or None if calculation fails
        """
        if len(candles) < period:
            logger.debug("Insufficient candles for average volume calculation", required=period, available=len(candles))
            return None
        
        try:
            # Calculate average volume using numpy for better performance
            volumes = np.array([candle.volume for candle in candles[-period:]])
            return np.mean(volumes)
        except Exception as e:
            logger.error("Error calculating average volume", error=str(e))
            return None
    
    def _is_volume_valid(self, current_candle: CandleDataSchema, candles: List[CandleDataSchema]) -> bool:
        """
        Check if current candle volume is at least 1.5x the average volume of the last 20 candles
        and not more than 3x average volume
        
        Args:
            current_candle: The current candle to check
            candles: List of recent candle data
            
        Returns:
            True if volume is valid, False otherwise
        """
        # Calculate average volume of last 20 candles
        avg_volume = self._calculate_average_volume(candles, 20)
        
        if avg_volume is None or avg_volume <= 0:
            logger.debug("Unable to calculate average volume for volume validation")
            return True  # If we can't calculate average volume, we'll assume it's valid
        
        try:
            # Check if current candle volume is at least 1.5x average volume
            volume_ratio = current_candle.volume / avg_volume
            # Volume is valid if it's between 1.5x and 3x average volume
            is_valid = 1.5 <= volume_ratio <= 3.0
            
            logger.debug("Volume validation check",
                        current_volume=current_candle.volume,
                        average_volume=avg_volume,
                        volume_ratio=volume_ratio,
                        required_ratio="1.5-3.0",
                        is_valid=is_valid)
            
            return is_valid
        except Exception as e:
            logger.error("Error checking volume validity", error=str(e))
            return True  # If there's an error, we'll assume it's valid to proceed
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema], bypass_monday_check: bool = False) -> Optional[TrapSignal]:
        """
        Analyze a symbol for EMA trap opportunities
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent 5-minute candle data (minimum 25 candles for indicators)
            bypass_monday_check: If True, bypass the Monday trading restriction (for backtesting)
            
        Returns:
            TrapSignal if valid trap entry detected, None otherwise
        """
        # Early validation checks
        if len(candles) < 25:  # Need sufficient data for indicator calculation
            logger.debug(f"Insufficient candle data for {symbol}", count=len(candles))
            return None
        
        # Check if today is Monday (no trading on Mondays) - unless bypassed for backtesting
        if not bypass_monday_check and datetime.now().weekday() == 0:  # Monday is 0
            logger.debug(f"No trading on Monday for {symbol}")
            return None
        
        # Check if we're in an active trading time window
        current_time = candles[-1].timestamp.time()
        if not self._is_in_entry_window(current_time):
            logger.debug(f"Not in entry window for {symbol} at {current_time}")
            return None
        
        logger.debug(f"Analyzing {symbol} at {current_time} in entry window")
        
        try:
            # Volume filter - New Rule: Check if current candle volume is at least 1.5x average volume
            # This should be checked BEFORE looking for trap patterns
            latest_candle = candles[-1]
            if not self._is_volume_valid(latest_candle, candles):
                logger.debug(f"Volume filter failed for {symbol} - insufficient volume")
                # Calculate and log volume details for better analysis
                avg_volume = self._calculate_average_volume(candles, 20)
                if avg_volume is not None and avg_volume > 0:
                    volume_ratio = latest_candle.volume / avg_volume
                    logger.debug(f"Volume details for {symbol}: current_volume={latest_candle.volume}, average_volume={avg_volume}, volume_ratio={volume_ratio}")
                return None
            
            # Additional volume filter - Check if volume exceeds 3x average volume (max cap)
            avg_volume = self._calculate_average_volume(candles, 20)
            if avg_volume is not None and avg_volume > 0:
                volume_ratio = latest_candle.volume / avg_volume
                if volume_ratio > 3.0:
                    logger.debug(f"Volume filter failed for {symbol} - volume exceeds max cap (3x average)")
                    logger.debug(f"Volume details for {symbol}: current_volume={latest_candle.volume}, average_volume={avg_volume}, volume_ratio={volume_ratio}")
                    return None
            
            # Calculate indicators
            ema_value = self._calculate_ema(candles)
            
            if ema_value is None:
                logger.debug(f"Failed to calculate EMA for {symbol}")
                return None
            
            # Calculate ADX (mandatory - will not trade if ADX < 25)
            adx_value = self._calculate_adx(candles)
            
            # Log indicator values
            logger.debug(f"Indicators for {symbol}: EMA={ema_value}, ADX={adx_value}")
            
            # Validate ADX conditions - mandatory (fixed rule)
            if adx_value is None or adx_value < self.adx_min:
                logger.debug(f"ADX validation failed for {symbol}", 
                           adx=adx_value, min_required=self.adx_min)
                return None  # Do not trade if ADX is below 25
            
            logger.debug(f"ADX validation passed for {symbol}: {adx_value}")
            
            # Check for EMA breakout and trap confirmation
            trap_direction = self._detect_ema_trap(candles, ema_value)
            
            logger.debug(f"EMA trap detection result for {symbol}: {trap_direction}")
            
            if trap_direction == TrapDirection.NONE:
                logger.debug(f"No EMA trap detected for {symbol}")
                return None
            
            # Check if this is a definitive candle (with updated criteria)
            if not self._is_definitive_candle(latest_candle):
                logger.debug(f"Candle is not definitive for {symbol}")
                return None
            
            # Context safety check - need at least 21 candles for proper ATR calculation
            average_true_range = 0.0
            signal_true_range = 0.0
            if len(candles) >= 21:
                is_safe, average_true_range, signal_true_range = self._is_context_safe(candles, trap_direction)
                if not is_safe:
                    logger.debug(f"Context is not safe for {symbol}")
                    return None
            else:
                logger.debug(f"Insufficient candles for context safety check for {symbol}", count=len(candles))
            
            logger.debug(f"Definitive candle confirmed for {symbol}")
            
            # Generate trap signal - pass ADX value and ATR information
            trap_signal = self._generate_trap_signal(
                symbol, latest_candle, trap_direction, ema_value, adx_value, 
                average_true_range, signal_true_range, candles, len(candles) - 1
            )
            
            if trap_signal:
                self._store_signal(symbol, trap_signal)
                logger.info(f"Generated trap signal for {symbol}")
                return trap_signal
            
            logger.debug(f"Failed to generate trap signal for {symbol}")
            return None
        except Exception as e:
            logger.error(f"Error analyzing {symbol} for EMA trap", error=str(e))
            return None
    
    def _is_in_entry_window(self, current_time: time) -> bool:
        """
        Check if current time is within active entry windows
        
        Args:
            current_time: Current time to check
            
        Returns:
            True if in entry window, False otherwise
        """
        # First entry slot: 9:15-9:30 AM
        in_slot_1 = self.entry_slot_1_start <= current_time <= self.entry_slot_1_end
        
        # Second entry slot: 10:00-11:00 AM
        in_slot_2 = self.entry_slot_2_start <= current_time <= self.entry_slot_2_end
        
        is_in_window = in_slot_1 or in_slot_2
        
        if is_in_window:
            logger.debug("In entry window", 
                        slot_1=in_slot_1, 
                        slot_2=in_slot_2,
                        current_time=current_time.strftime("%H:%M:%S"))
        
        return is_in_window
    
    def _calculate_ema(self, candles: List[CandleDataSchema]) -> Optional[float]:
        """
        Calculate 21-period EMA
        
        Args:
            candles: List of candle data
            
        Returns:
            EMA value or None if calculation fails
        """
        if len(candles) < self.ema_period:
            logger.debug("Insufficient candles for EMA calculation", count=len(candles))
            return None
        
        try:
            # Extract closing prices for EMA calculation
            close_prices = np.array([float(candle.close) for candle in candles[-self.ema_period:]])
            
            # Calculate EMA using TA-Lib
            ema_values = talib.EMA(close_prices, timeperiod=self.ema_period)
            
            # Return the latest EMA value
            current_ema = ema_values[-1] if not np.isnan(ema_values[-1]) else None
            
            logger.debug("EMA calculated", value=current_ema)
            return float(current_ema) if current_ema is not None else None
        except Exception as e:
            logger.error("Error calculating EMA", error=str(e))
            return None
    
    def _calculate_adx(self, candles: List[CandleDataSchema]) -> Optional[float]:
        """
        Calculate ADX(14) for trend strength validation
        
        Args:
            candles: List of candle data (need at least 28 candles for first valid ADX value)
            
        Returns:
            ADX value or None if calculation fails
        """
        # ADX requires at least 2*period + 1 data points (2*14 + 1 = 29)
        # But the first valid value appears at index 27 (28th data point)
        min_required_candles = 28
        
        if len(candles) < min_required_candles:
            logger.debug("Insufficient candles for ADX calculation", 
                       required=min_required_candles, 
                       available=len(candles))
            return None
        
        try:
            # Start with 28 candles
            candle_count = min(len(candles), 28)
            
            # Extract price arrays for ADX calculation
            high_prices = np.array([float(candle.high) for candle in candles[-candle_count:]])
            low_prices = np.array([float(candle.low) for candle in candles[-candle_count:]])
            close_prices = np.array([float(candle.close) for candle in candles[-candle_count:]])
            
            logger.debug(f"Price arrays for ADX calculation - Candle count: {candle_count}")
            
            # Calculate ADX using TA-Lib
            adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=self.adx_period)
            
            # Check if we have valid ADX values (skip initial NaN values)
            valid_adx_values = adx_values[~np.isnan(adx_values)]
            logger.debug(f"Valid ADX values count: {len(valid_adx_values)}")
            
            # If we don't have valid values, try with more data (up to 50 candles)
            if len(valid_adx_values) == 0 and len(candles) > 28:
                for test_count in [35, 50]:
                    if len(candles) >= test_count:
                        logger.debug(f"Trying with {test_count} candles for ADX calculation")
                        high_prices = np.array([float(candle.high) for candle in candles[-test_count:]])
                        low_prices = np.array([float(candle.low) for candle in candles[-test_count:]])
                        close_prices = np.array([float(candle.close) for candle in candles[-test_count:]])
                        adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=self.adx_period)
                        valid_adx_values = adx_values[~np.isnan(adx_values)]
                        logger.debug(f"With {test_count} candles, valid ADX values count: {len(valid_adx_values)}")
                        
                        if len(valid_adx_values) > 0:
                            break
            
            if len(valid_adx_values) == 0:
                logger.debug("No valid ADX values calculated")
                return None
            
            # Return the latest valid ADX value
            current_adx = valid_adx_values[-1] if len(valid_adx_values) > 0 else None
            
            logger.debug("ADX calculated successfully", value=current_adx)
            return float(current_adx) if current_adx is not None else None
            
        except Exception as e:
            logger.error("Error calculating ADX", error=str(e), exc_info=True)
            return None
    
    def _is_adx_valid(self, adx_value: float) -> bool:
        """
        Validate if ADX is within the required range (25-60)
        
        Args:
            adx_value: Current ADX value
            
        Returns:
            True if ADX is between 25-60, False otherwise
        """
        # Only allow trades if ADX is between 25-60
        is_valid = self.adx_min <= adx_value <= self.adx_max
        logger.debug("ADX validation", 
                    value=adx_value, 
                    min_required=self.adx_min,
                    max_required=self.adx_max,
                    valid=is_valid)
        return is_valid
    
    def _detect_ema_trap(self, candles: List[CandleDataSchema], ema_value: float) -> TrapDirection:
        """
        Detect EMA breakout and trap confirmation
        
        Args:
            candles: List of recent candle data
            ema_value: Current EMA value
            
        Returns:
            TrapDirection indicating trap type or NONE
        """
        if len(candles) < 3:
            logger.debug("Insufficient candles for EMA trap detection", count=len(candles))
            return TrapDirection.NONE
        
        try:
            latest_candle = candles[-1]
            previous_candle = candles[-2]
            
            # Check for upward breakout (price above EMA) followed by trap down
            if previous_candle.close > ema_value and latest_candle.close < previous_candle.close:
                # Price was above EMA and now showing weakness - potential bearish trap
                logger.info("Potential bearish trap detected",
                           previous_close=previous_candle.close,
                           latest_close=latest_candle.close,
                           ema=ema_value)
                return TrapDirection.DOWNWARD
            
            # Check for downward breakout (price below EMA) followed by trap up
            elif previous_candle.close < ema_value and latest_candle.close > previous_candle.close:
                # Price was below EMA and now showing strength - potential bullish trap
                logger.info("Potential bullish trap detected",
                           previous_close=previous_candle.close,
                           latest_close=latest_candle.close,
                           ema=ema_value)
                return TrapDirection.UPWARD
            
            logger.debug("No EMA trap detected - conditions not met")
            return TrapDirection.NONE
            
        except Exception as e:
            logger.error("Error detecting EMA trap", error=str(e))
            return TrapDirection.NONE
    
    def _is_definitive_candle(self, candle: CandleDataSchema) -> bool:
        """
        Check if candle is definitive based on candle body size criteria for entry candle
        (Removed the requirement for body to be ≥ 50% of total range as per user request)
        
        Args:
            candle: Candle to analyze
            
        Returns:
            True if candle meets definitive criteria, False otherwise
        """
        # Calculate candle body size (difference between open and close)
        body_size = abs(candle.open - candle.close)
        
        # Calculate body size as percentage of current price (closing price)
        stock_price = candle.close
        if stock_price <= 0:
            return False
            
        body_size_percent_of_price = body_size / stock_price
        
        # Check if body size is within the required range
        is_definitive = (self.min_body_size <= body_size_percent_of_price <= self.body_size_threshold)
        
        if not is_definitive:
            logger.debug(f"Candle not definitive for {candle.timestamp}: "
                        f"body_size={body_size:.4f}, "
                        f"stock_price={stock_price:.4f}, "
                        f"percentage={body_size_percent_of_price*100:.3f}%, "
                        f"required={self.min_body_size*100:.2f}%-{self.body_size_threshold*100:.2f}%")
        else:
            logger.debug(f"Candle is definitive for {candle.timestamp}: "
                        f"body_size={body_size:.4f}, "
                        f"stock_price={stock_price:.4f}, "
                        f"percentage={body_size_percent_of_price*100:.3f}%")
        
        return is_definitive
    
    def _generate_trap_signal(
        self, 
        symbol: str, 
        trap_candle: CandleDataSchema,
        trap_direction: TrapDirection,
        ema_value: float,
        adx_value: float,
        average_true_range: float = 0.0,
        signal_true_range: float = 0.0,
        all_candles: List[CandleDataSchema] = None,
        entry_index: int = None
    ) -> Optional[TrapSignal]:
        """
        Generate a complete trap trading signal with proper risk management and trailing stop loss
        
        Args:
            symbol: Stock symbol
            trap_candle: The 5-minute candle that confirmed the trap
            trap_direction: Direction of trap (UPWARD/DOWNWARD)
            ema_value: Current EMA value
            adx_value: Current ADX value
            average_true_range: 20-period ATR before signal candle
            signal_true_range: True Range of signal candle
            all_candles: All candles for swing level calculation
            entry_index: Index of entry candle in all_candles list
            
        Returns:
            TrapSignal with entry, stop loss, and target prices including trailing stop levels
        """
        try:
            # Entry price is the closing price of the trap candle
            entry_price = trap_candle.close
            
            # Calculate candle size (high - low)
            candle_size = trap_candle.high - trap_candle.low
            
            if trap_direction == TrapDirection.UPWARD:
                # Trap up after downward breakout - BUY signal
                trade_type = TradeType.BUY
                # Calculate stop loss using 1.5x ATR
                if average_true_range > 0:
                    stop_loss = self._calculate_stop_loss_price(trade_type, entry_price, all_candles, entry_index, average_true_range)
                else:
                    # Fallback to original calculation if ATR is not available
                    stop_loss = entry_price - (candle_size * 1.5)
                risk = entry_price - stop_loss
                # Target levels
                target_1_1 = entry_price + (risk * 1.0)        # 1:1 target
                target_1_2 = entry_price + (risk * self.risk_reward_ratio)    # 1:2 target
                target_1_3 = entry_price + (risk * self.risk_reward_1_3)      # 1:3 target
                target_1_4 = entry_price + (risk * self.risk_reward_1_4)      # 1:4 target
                # Breakeven price is the entry price
                breakeven_price = entry_price
                
            elif trap_direction == TrapDirection.DOWNWARD:
                # Trap down after upward breakout - SELL signal
                trade_type = TradeType.SELL
                # Calculate stop loss using 1.5x ATR
                if average_true_range > 0:
                    stop_loss = self._calculate_stop_loss_price(trade_type, entry_price, all_candles, entry_index, average_true_range)
                else:
                    # Fallback to original calculation if ATR is not available
                    stop_loss = entry_price + (candle_size * 1.5)
                risk = stop_loss - entry_price
                # Target levels
                target_1_1 = entry_price - (risk * 1.0)        # 1:1 target
                target_1_2 = entry_price - (risk * self.risk_reward_ratio)    # 1:2 target
                target_1_3 = entry_price - (risk * self.risk_reward_1_3)      # 1:3 target
                target_1_4 = entry_price - (risk * self.risk_reward_1_4)      # 1:4 target
                # Breakeven price is the entry price
                breakeven_price = entry_price
                
            else:
                return None
            
            # Determine signal confidence based on ADX strength
            confidence = self._determine_signal_confidence(adx_value)
            
            # Define trailing stop levels with clear documentation
            trailing_stop_levels = [
                {"level": "breakeven", "target_hit": "1:1", "stop_loss_price": breakeven_price, "description": "Move stop loss to breakeven when 1:1 target is hit"},
                {"level": "1:2_target", "target_hit": "1:2", "stop_loss_price": target_1_1, "description": "Move stop loss to 1:1 target price when 1:2 target is hit"},
                {"level": "1:3_target", "target_hit": "1:3", "stop_loss_price": target_1_2, "description": "Move stop loss to 1:2 target price when 1:3 target is hit"},
                {"level": "1:4_target", "target_hit": "1:4", "stop_loss_price": target_1_3, "description": "Move stop loss to 1:3 target price when 1:4 target is hit"}
            ]
            
            trap_signal = TrapSignal(
                symbol=symbol,
                direction=trap_direction,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target_1_2,  # Initial target is 1:2
                ema_value=ema_value,
                adx_value=adx_value,
                trap_candle=trap_candle,
                average_true_range=average_true_range,
                signal_true_range=signal_true_range,
                risk_reward_ratio=self.risk_reward_ratio,
                confidence=confidence,
                trade_type=trade_type,
                entry_type=EntryType.DIRECT,
                initial_stop_loss=stop_loss,
                initial_target=target_1_2,
                breakeven_price=target_1_1,  # Changed to 1:1 target instead of breakeven
                target_1_3=target_1_3,
                target_1_4=target_1_4,
                trailing_stop_levels=trailing_stop_levels,
                current_stop_loss=stop_loss
            )
            
            logger.info(f"Generated trap signal for {symbol}",
                       trade_type=trade_type.value,
                       entry_price=entry_price,
                       stop_loss=stop_loss,
                       target_1_2=target_1_2,
                       target_1_3=target_1_3,
                       target_1_4=target_1_4,
                       breakeven_price=breakeven_price,
                       risk=risk,
                       confidence=confidence.value,
                       trap_direction=trap_direction.value,
                       stop_loss_strategy="Trailing stop loss strategy: 1) At 1:1 target, move SL to breakeven; 2) At 1:2 target, move SL to 1:1 price; 3) At 1:3 target, move SL to 1:2 price")  #Clear explanation of stop loss strategy
            
            return trap_signal
            
        except Exception as e:
            logger.error(f"Error generating trap signal for {symbol}", error=str(e))
            return None
    
    def _determine_signal_confidence(self, adx_value: float) -> SignalStrength:
        """
        Determine signal confidence based on ADX strength
        (Simplified as per user request - either signal is generated or it isn't)
        
        Args:
            adx_value: Current ADX value
            
        Returns:
            SignalStrength (Always returns MEDIUM as confidence system is removed)
        """
        # Simplified confidence system - either signal is generated or it isn't
        # No intermediate confidence levels
        return SignalStrength.MEDIUM
    
    def _store_signal(self, symbol: str, signal: TrapSignal):
        """Store generated signal and update history"""
        self.generated_signals.append(signal)
        if symbol not in self.signal_history:
            self.signal_history[symbol] = []
        self.signal_history[symbol].append(signal)
        
        # Prepare trailing stop levels for logging
        trailing_levels_info = []
        if signal.trailing_stop_levels:
            for level in signal.trailing_stop_levels:
                trailing_levels_info.append({
                    "level": level["level"],
                    "target_hit": level["target_hit"],
                    "stop_loss_price": level["stop_loss_price"]
                })
        
        # Log the trading event with trailing stop information
        log_trading_event(
            logger, "EMA_TRAP_SIGNAL",
            symbol, {
                "entry_type": signal.entry_type.value,
                "direction": signal.direction.value,
                "entry_price": signal.entry_price,
                "initial_stop_loss": signal.initial_stop_loss,
                "current_stop_loss": signal.current_stop_loss,
                "target": signal.target,
                "breakeven_price": signal.breakeven_price,
                "target_1_3": signal.target_1_3,
                "target_1_4": signal.target_1_4,
                "ema": signal.ema_value,
                "adx": signal.adx_value,
                "average_true_range": signal.average_true_range,
                "signal_true_range": signal.signal_true_range,
                "atr_filter_result": signal.signal_true_range <= (signal.average_true_range * 2) if signal.average_true_range > 0 else True,
                "confidence": signal.confidence.value,
                "risk_reward": signal.risk_reward_ratio,
                "trailing_stop_levels": trailing_levels_info,
                "stop_loss_mechanism": "At 1:1 target, move stop loss to breakeven; at 1:2 target, move stop loss to 1:1 price; at 1:3 target, move stop loss to 1:2 price",  # Clear explanation of stop loss mechanism
            }
        )
        
        logger.info(f"Generated {signal.entry_type.value.lower()} signal for {symbol}",
                   direction=signal.direction.value,
                   entry=signal.entry_price,
                   initial_stop_loss=signal.initial_stop_loss,
                   current_stop_loss=signal.current_stop_loss,
                   target=signal.target,
                   breakeven_price=signal.breakeven_price,
                   target_1_3=signal.target_1_3,
                   target_1_4=signal.target_1_4,
                   ema=signal.ema_value,
                   adx=signal.adx_value,
                   average_true_range=signal.average_true_range,
                   signal_true_range=signal.signal_true_range,
                   atr_filter_passed=signal.signal_true_range <= (signal.average_true_range * 2) if signal.average_true_range > 0 else True,
                   confidence=signal.confidence.value,
                   trailing_stop_levels=trailing_levels_info,
                   stop_loss_strategy="At 1:1 target, move stop loss to breakeven price; at 1:2 target, move to 1:1 target price; at 1:3 target, move to 1:2 target price")  # Clear explanation of stop loss strategy
    
    async def get_strategy_statistics(self) -> Dict[str, Any]:
        """Get strategy performance statistics"""
        try:
            total_signals = len(self.generated_signals)
            if total_signals == 0:
                return {
                    "strategy_name": self.strategy_name,
                    "total_signals": 0,
                    "timestamp": datetime.now().isoformat()
                }
            
            # Calculate statistics
            buy_signals = sum(1 for s in self.generated_signals if s.trade_type == TradeType.BUY)
            sell_signals = sum(1 for s in self.generated_signals if s.trade_type == TradeType.SELL)
            
            high_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.HIGH)
            medium_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.MEDIUM)
            low_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.LOW)
            
            avg_adx = sum(s.adx_value for s in self.generated_signals) / total_signals
            
            # Symbols with signals
            symbols_with_history = len([s for s in self.signal_history.values() if s])
            
            statistics = {
                "strategy_name": self.strategy_name,
                "total_signals": total_signals,
                "timestamp": datetime.now().isoformat(),
                "trade_type_distribution": {
                    "buy_signals": buy_signals,
                    "sell_signals": sell_signals,
                    "buy_percentage": f"{(buy_signals/total_signals)*100:.1f}%",
                    "sell_percentage": f"{(sell_signals/total_signals)*100:.1f}%"
                },
                "confidence_distribution": {
                    "HIGH": high_confidence,
                    "MEDIUM": medium_confidence,
                    "LOW": low_confidence,
                    "high_percentage": f"{(high_confidence/total_signals)*100:.1f}%"
                },
                "average_metrics": {
                    "adx": round(avg_adx, 2),
                    "signals_per_symbol": round(total_signals / symbols_with_history, 2) if symbols_with_history > 0 else 0
                }
            }
            
            return statistics
            
        except Exception as e:
            logger.error("Error generating strategy statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "timestamp": datetime.now().isoformat()
            }
    
    def get_recent_signals(self, limit: int = 10) -> List[TrapSignal]:
        """Get most recent trap signals"""
        return self.generated_signals[-limit:] if self.generated_signals else []
    
    def get_symbol_signals(self, symbol: str) -> List[TrapSignal]:
        """Get all signals for a specific symbol"""
        return self.signal_history.get(symbol, [])
    
    def _find_swing_low(self, candles: List[CandleDataSchema], entry_index: int) -> Optional[CandleDataSchema]:
        """
        Find the most recent swing low before the entry candle.
        A swing low is when a candle's low is lower than the lows of candles on both sides.
        
        Args:
            candles: List of candle data
            entry_index: Index of the entry candle
            
        Returns:
            Swing low candle or None if not found
        """
        # Look back up to 15 candles (as specified in requirements)
        start_index = max(1, entry_index - 15)
        
        # Search backwards from the entry candle
        for i in range(entry_index - 1, start_index, -1):
            current_candle = candles[i]
            previous_candle = candles[i - 1]
            next_candle = candles[i + 1] if i + 1 < len(candles) else None
            
            # Check if we have valid next candle
            if next_candle is None:
                continue
            
            # Check if current candle is a swing low
            # Low is lower than both previous and next candle lows
            if (current_candle.low < previous_candle.low and 
                current_candle.low < next_candle.low):
                logger.debug(f"Swing low found at index {i}", 
                           timestamp=current_candle.timestamp,
                           low_price=current_candle.low)
                return current_candle
        
        logger.debug("No swing low found within lookback period")
        return None
    
    def _find_swing_high(self, candles: List[CandleDataSchema], entry_index: int) -> Optional[CandleDataSchema]:
        """
        Find the most recent swing high before the entry candle.
        A swing high is when a candle's high is higher than the highs of candles on both sides.
        
        Args:
            candles: List of candle data
            entry_index: Index of the entry candle
            
        Returns:
            Swing high candle or None if not found
        """
        # Look back up to 15 candles (as specified in requirements)
        start_index = max(1, entry_index - 15)
        
        # Search backwards from the entry candle
        for i in range(entry_index - 1, start_index, -1):
            current_candle = candles[i]
            previous_candle = candles[i - 1]
            next_candle = candles[i + 1] if i + 1 < len(candles) else None
            
            # Check if we have valid next candle
            if next_candle is None:
                continue
            
            # Check if current candle is a swing high
            # High is higher than both previous and next candle highs
            if (current_candle.high > previous_candle.high and 
                current_candle.high > next_candle.high):
                logger.debug(f"Swing high found at index {i}", 
                           timestamp=current_candle.timestamp,
                           high_price=current_candle.high)
                return current_candle
        
        logger.debug("No swing high found within lookback period")
        return None
    
    def _calculate_stop_loss_price(self, trade_type: TradeType, entry_price: float, 
                                  candles: List[CandleDataSchema], entry_index: int, 
                                  average_true_range: float) -> float:
        """
        Calculate stop loss price based on 1.5x ATR.
        
        Args:
            trade_type: Type of trade (BUY/SELL)
            entry_price: Entry price
            candles: List of candle data
            entry_index: Index of entry candle in candles list
            average_true_range: 20-period ATR value
            
        Returns:
            Stop loss price
        """
        # Calculate stop loss based on 1.5x ATR
        atr_offset = average_true_range * 1.5
        
        if trade_type == TradeType.BUY:
            # For BUY trades, stop loss is below entry price
            stop_loss = entry_price - atr_offset
            logger.debug("BUY stop loss calculation",
                       entry_price=entry_price,
                       atr_offset=atr_offset,
                       stop_loss=stop_loss,
                       method="1.5x_ATR")
        else:  # SELL trade
            # For SELL trades, stop loss is above entry price
            stop_loss = entry_price + atr_offset
            logger.debug("SELL stop loss calculation",
                       entry_price=entry_price,
                       atr_offset=atr_offset,
                       stop_loss=stop_loss,
                       method="1.5x_ATR")
        
        return stop_loss

# Global strategy instance
ema_trap_strategy = EMATrapStrategy()
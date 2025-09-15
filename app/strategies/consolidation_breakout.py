"""
Consolidation Box Breakout Strategy for NIFTY 50 Trading System (CONSOLIDATION-ONLY)

This module implements the 3-candle consolidation pattern detection and breakout trading strategy
with ADX filtering for trend strength validation.

IMPORTANT: This strategy ONLY generates signals from consolidation breakouts.
Direct breakouts without prior consolidation are NOT considered.

Strategy Components:
1. Consolidation Detection: 3 candles with body size ≤ 0.05% of stock price (MANDATORY)
2. Box Formation: Support/resistance levels from highest/lowest points of 3 candles (including wicks)
3. Breakout Entry: Trade ONLY when 1-minute candle breaks above/below the consolidation box
4. ADX Filter: ADX(14) between 21-45 for valid breakout signals
5. Volume Conviction: Breakout candle volume > 1.5x 20-period volume MA
6. RSI Filter: BUY signals require RSI(14) > 50, SELL signals require RSI(14) < 50
7. Risk Management: ATR-based stop loss (1.5x ATR) and target (3.0x ATR)

Time Window: Active from 9:18 AM to 10:30 AM

Signal Generation Rule: Signals are generated ONLY when consolidation is detected AND broken.
No direct breakouts, no price action breakouts without consolidation.
"""

import asyncio
from datetime import datetime, time, timedelta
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

class BoxBreakoutDirection(Enum):
    """Direction of consolidation box breakout"""
    UPWARD = "UPWARD"
    DOWNWARD = "DOWNWARD"
    NONE = "NONE"

class ReversalEntryType(Enum):
    """Type of reversal entry signal"""
    BREAKOUT = "BREAKOUT"  # Direct breakout entry
    REVERSAL = "REVERSAL"  # Reversal entry after weak breakout

class TargetState(Enum):
    """Target management states for trailing stop loss"""
    INITIAL = "INITIAL"          # Initial stop loss and target
    BREAKEVEN = "BREAKEVEN"      # Moved to breakeven (1:1)
    TRAIL_1_2 = "TRAIL_1_2"      # Moved to 1:1 after reaching 1:2
    TRAIL_1_3 = "TRAIL_1_3"      # Moved to 1:2 after reaching 1:3
    TRAIL_1_4 = "TRAIL_1_4"      # Moved to 1:3 after reaching 1:4
    TRAIL_1_5 = "TRAIL_1_5"      # Moved to 1:4 after reaching 1:5
    TRAIL_MAX = "TRAIL_MAX"      # Maximum trailing level

@dataclass
class SwingPoint:
    """Represents a swing high or swing low point"""
    index: int
    timestamp: datetime
    price: float
    is_high: bool  # True for swing high, False for swing low
    candle: CandleDataSchema

@dataclass
class ReversalMonitoring:
    """Tracks reversal monitoring state for a consolidation box"""
    symbol: str
    consolidation_box: 'ConsolidationBox'
    initial_breakout_direction: BoxBreakoutDirection
    initial_breakout_candle: CandleDataSchema
    initial_adx: float
    start_monitoring_time: datetime
    candles_monitored: int = 0
    max_monitoring_candles: int = 15
    reversal_attempts: int = 0
    max_reversal_attempts: int = 2
    is_active: bool = True

@dataclass
class TrailingStopMonitoring:
    """Tracks trailing stop loss for active trades"""
    symbol: str
    signal: 'BreakoutSignal'
    entry_time: datetime
    entry_price: float
    original_stop_loss: float
    current_stop_loss: float
    current_target: float
    target_state: TargetState
    candles_monitored: int = 0
    max_monitoring_candles: int = 180
    risk_amount: float = 0.0
    is_active: bool = True
    trailing_history: List[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Initialize trailing history"""
        if self.trailing_history is None:
            self.trailing_history = []
        self.risk_amount = abs(self.entry_price - self.original_stop_loss)

@dataclass
class ConsolidationBox:
    """Represents a 3-candle consolidation box with support and resistance levels"""
    symbol: str
    start_time: datetime
    end_time: datetime
    resistance_level: float  # Highest point (including wicks)
    support_level: float     # Lowest point (including wicks)
    candle_count: int
    avg_body_percent: float
    candles: List[CandleDataSchema]
    is_valid: bool = False
    box_height: float = 0.0
    
    def __post_init__(self):
        """Calculate box height after initialization"""
        self.box_height = self.resistance_level - self.support_level if self.resistance_level > self.support_level else 0.0

@dataclass
class BreakoutSignal:
    """Represents a valid breakout or reversal trading signal with complete trade setup"""
    symbol: str
    direction: BoxBreakoutDirection
    entry_price: float
    stop_loss: float
    target: float
    consolidation_box: ConsolidationBox
    adx_value: float
    breakout_candle: CandleDataSchema
    risk_reward_ratio: float = 2.0
    confidence: SignalStrength = SignalStrength.MEDIUM
    trade_type: TradeType = TradeType.BUY
    entry_type: ReversalEntryType = ReversalEntryType.BREAKOUT
    swing_reference: Optional['SwingPoint'] = None
    target_state: TargetState = TargetState.INITIAL
    initial_stop_loss: float = 0.0
    initial_target: float = 0.0
    breakeven_price: float = 0.0
    extended_target: float = 0.0

class ConsolidationBreakoutStrategy:
    """
    Implements the 3-candle consolidation box breakout strategy (CONSOLIDATION-ONLY)
    
    Strategy Logic:
    1. Monitor 3 consecutive 1-minute candles starting from 9:18 AM
    2. Validate each candle's body size ≤ 0.05% of stock price
    3. Create consolidation box using highest and lowest points (including wicks)
    4. Detect breakout when candle closes above/below box levels
    5. Validate ADX(14) is between 21-45 for valid breakout signals
    6. Check volume conviction: breakout volume > 1.5x 20-period volume MA
    7. Apply RSI filter: BUY signals need RSI(14) > 50, SELL signals need RSI(14) < 50
    8. Generate trade signal with ATR-based stop loss and targets
    
    IMPORTANT: This strategy ONLY generates signals when consolidation is detected.
    Direct breakouts without prior consolidation detection are NOT processed.
    """
    
    def __init__(self):
        self.strategy_name = "ConsolidationBreakout"
        self.active_boxes: Dict[str, ConsolidationBox] = {}
        self.generated_signals: List[BreakoutSignal] = []
        self.signal_history: Dict[str, List[BreakoutSignal]] = {}
        self.reversal_monitoring: Dict[str, ReversalMonitoring] = {}
        self.trailing_stop_monitoring: Dict[str, TrailingStopMonitoring] = {}
        
        # Strategy parameters (updated per user specifications)
        self.body_size_threshold = 0.0005  # 0.05% as specified by user
        self.consolidation_candles = 3
        self.adx_period = 14
        self.adx_min = 21  # User specified 21-45 range
        self.adx_max = 45  # User specified 21-45 range
        self.risk_reward_ratio = 2.0
        
        # Volume conviction parameters
        self.volume_ma_period = 20  # 20-period moving average for volume
        self.volume_conviction_multiplier = 1.5  # Volume must be > 1.5x average
        
        # RSI filter parameters
        self.rsi_period = 14  # 14-period RSI
        self.rsi_buy_threshold = 50  # RSI > 50 for BUY signals
        self.rsi_sell_threshold = 50  # RSI < 50 for SELL signals
        self.rsi_min_range = 30  # RSI must be >= 30 (not oversold)
        self.rsi_max_range = 70  # RSI must be <= 70 (not overbought)
        
        # Reversal strategy parameters
        self.adx_reversal_threshold = 21  # Use same threshold as main ADX min
        self.box_break_in_threshold = 0.20  # 20% of candle must be in box
        self.swing_lookback_candles = 15  # Look back 15 candles for swings
        self.swing_detection_period = 2  # N=2 for swing detection
        self.reversal_monitoring_candles = 15  # Monitor for 15 candles
        self.max_reversal_attempts = 2  # Maximum reversal attempts
        
        # Trading time window
        self.trading_start_time = time(9, 18)  # Strategy starts at 9:18 AM
        self.strategy_end_time = time(10, 30)  # Strategy ends at 10:30 AM
        
        # Risk management parameters
        self.stop_loss_buffer = 0.001  # 0.1% buffer outside box for stop loss
        
        logger.info(f"Initialized {self.strategy_name} strategy (CONSOLIDATION-ONLY)", 
                   parameters={
                       "strategy_type": "Consolidation-Only Breakouts",
                       "body_threshold": f"≤{self.body_size_threshold*100:.2f}%",  # Updated to show 0.05%
                       "consolidation_candles": self.consolidation_candles,
                       "adx_range": f"{self.adx_min}-{self.adx_max}",  # Updated ADX range 21-45
                       "volume_conviction": f"> {self.volume_conviction_multiplier}x {self.volume_ma_period}-period MA",
                       "rsi_filter": f"BUY: RSI>{self.rsi_buy_threshold}, SELL: RSI<{self.rsi_sell_threshold}, Range: {self.rsi_min_range}-{self.rsi_max_range}",
                       "risk_reward": f"1:{self.risk_reward_ratio}",
                       "trading_window": f"{self.trading_start_time}-{self.strategy_end_time}",
                       "signal_generation": "ONLY from detected consolidation patterns",
                       "direct_breakouts": "DISABLED - Consolidation detection REQUIRED"
                   })
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[BreakoutSignal]:
        """
        Analyze a symbol for consolidation patterns and breakout opportunities
        
        CONSOLIDATION-ONLY STRATEGY RULES:
        - Signal is generated ONLY when consolidation is detected AND broken
        - No direct breakouts, no price action breakouts without consolidation
        - ALL other conditions must also be satisfied (ADX, RSI, volume, etc.)
        - Either generate a consolidation breakout signal or don't - no in-between states
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent 1-minute candle data (minimum 42 candles for ADX)
            
        Returns:
            BreakoutSignal if consolidation detected AND broken AND all conditions met, None otherwise
        """
        try:
            # STRICT VALIDATION: Need at least 42 candles for stable ADX calculation
            if len(candles) < 42:
                logger.debug(f"Insufficient candles for {symbol}: {len(candles)} < 42")
                return None
            
            # STRICT VALIDATION: Check trading time window based on candle timestamp
            if candles:
                latest_candle_time = candles[-1].timestamp.time()
                if not (self.trading_start_time <= latest_candle_time <= self.strategy_end_time):
                    logger.debug(f"Outside trading window for {symbol}: {latest_candle_time}")
                    return None
            
            # STEP 1: STRICT consolidation pattern detection - REQUIRED FOR ALL SIGNALS
            consolidation_candles_for_analysis = candles[:-1]  # Exclude the latest candle
            consolidation_box = await self._detect_consolidation_pattern(symbol, consolidation_candles_for_analysis)
            if not consolidation_box:
                logger.debug(f"No valid consolidation pattern for {symbol}")
                return None
            
            # STEP 2: STRICT breakout detection - ONLY from consolidation boxes
            latest_candle = candles[-1]
            breakout_direction = self._detect_box_breakout(consolidation_box, latest_candle)
            
            if breakout_direction == BoxBreakoutDirection.NONE:
                logger.debug(f"No breakout detected for {symbol}")
                # CONSOLIDATION-ONLY STRATEGY: No signal without consolidation breakout
                return None
            
            # STEP 2.1: MANDATORY consolidation validation - Signal ONLY when consolidation detected
            logger.debug(f"Consolidation-based breakout detected for {symbol} - proceeding with signal generation")
            
            # STEP 3: STRICT ADX validation
            adx_value = self._calculate_adx(candles)
            if adx_value <= 0:
                logger.debug(f"Invalid ADX calculation for {symbol}")
                return None
            
            if not (adx_value >= self.adx_min and self._is_adx_valid(adx_value)):
                logger.debug(f"ADX condition not met for {symbol}: {adx_value} not in range {self.adx_min}-{self.adx_max}")
                return None
            
            # STEP 4: STRICT volume conviction check
            if not self._check_volume_conviction(latest_candle, candles):
                logger.debug(f"Volume conviction failed for {symbol}")
                return None
            
            # STEP 5: STRICT RSI filter check
            rsi_value = self._calculate_rsi(candles)
            if rsi_value <= 0:
                logger.debug(f"Invalid RSI calculation for {symbol}")
                return None
            
            # STRICT RSI RANGE VALIDATION: RSI must be between 30-70
            if not (self.rsi_min_range <= rsi_value <= self.rsi_max_range):
                logger.debug(f"RSI out of valid range for {symbol}: {rsi_value:.2f} not in range {self.rsi_min_range}-{self.rsi_max_range}")
                return None
            
            # Determine trade type for RSI filter
            if breakout_direction == BoxBreakoutDirection.UPWARD:
                trade_type = TradeType.BUY
            elif breakout_direction == BoxBreakoutDirection.DOWNWARD:
                trade_type = TradeType.SELL
            else:
                logger.debug(f"Invalid breakout direction for {symbol}")
                return None
            
            if not self._check_rsi_filter(rsi_value, trade_type):
                logger.debug(f"RSI filter failed for {symbol} {trade_type.value}, RSI: {rsi_value:.2f}")
                return None
            
            # STEP 6: STRICT ATR validation for risk management
            atr_value = self._calculate_atr(candles, period=14)
            if atr_value <= 0:
                logger.debug(f"Invalid ATR calculation for {symbol}")
                return None
            
            # ALL CONDITIONS MET - Generate consolidation-based breakout signal
            logger.info(f"ALL CONDITIONS MET for {symbol} - generating CONSOLIDATION BREAKOUT signal",
                       adx=adx_value,
                       rsi=rsi_value,
                       rsi_range=f"{self.rsi_min_range}-{self.rsi_max_range}",
                       volume_conviction=True,
                       breakout_direction=breakout_direction.value,
                       consolidation_detected=True)  # Always True in this strategy
            
            breakout_signal = self._generate_breakout_signal(
                symbol, consolidation_box, latest_candle, breakout_direction, adx_value, candles, ReversalEntryType.BREAKOUT
            )
            
            if breakout_signal:
                self._store_signal(symbol, breakout_signal)
                logger.info(f"CONSOLIDATION BREAKOUT SIGNAL GENERATED for {symbol}: {trade_type.value} at {breakout_signal.entry_price}")
                return breakout_signal
            else:
                logger.warning(f"Consolidation breakout signal generation failed despite all conditions being met for {symbol}")
                return None
            
        except Exception as e:
            logger.error(f"Error analyzing {symbol} for consolidation breakout", error=str(e))
            return None
    
    def _store_signal(self, symbol: str, signal: BreakoutSignal):
        """Store generated signal and update history"""
        self.generated_signals.append(signal)
        if symbol not in self.signal_history:
            self.signal_history[symbol] = []
        self.signal_history[symbol].append(signal)
        
        # Start trailing stop monitoring for this signal
        self._start_trailing_stop_monitoring(symbol, signal)
        
        # Log the trading event
        log_trading_event(
            logger, "CONSOLIDATION_BREAKOUT_SIGNAL",
            symbol, {
                "entry_type": signal.entry_type.value,
                "direction": signal.direction.value,
                "entry_price": signal.entry_price,
                "stop_loss": signal.stop_loss,
                "target": signal.target,
                "adx": signal.adx_value,
                "volume": signal.breakout_candle.volume,
                "box_height": signal.consolidation_box.box_height,
                "resistance": signal.consolidation_box.resistance_level,
                "support": signal.consolidation_box.support_level,
                "confidence": signal.confidence.value,
                "risk_reward": signal.risk_reward_ratio,
                "consolidation_detected": True  # Always True in consolidation-only strategy
            }
        )
        
        logger.info(f"Generated {signal.entry_type.value.lower()} consolidation breakout signal for {symbol}",
                   direction=signal.direction.value,
                   entry=signal.entry_price,
                   stop_loss=signal.stop_loss,
                   target=signal.target,
                   box_range=f"{signal.consolidation_box.support_level:.2f}-{signal.consolidation_box.resistance_level:.2f}",
                   adx=signal.adx_value,
                   consolidation_detected=True)
    
    async def _detect_consolidation_pattern(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[ConsolidationBox]:
        """
        Detect 3-candle consolidation pattern starting from 9:18 AM
        
        Requirements:
        - Each of the 3 CONSOLIDATION candles' body size ≤ 0.05% of stock price
        - Use highest and lowest points (including wicks) for box formation
        - This does NOT apply to breakout candles - they can have any body size
        """
        try:
            # Find eligible candles from 9:18 AM onwards
            eligible_candles = [
                candle for candle in candles[-20:]  # Look at more candles to find patterns
                if candle.timestamp.time() >= self.trading_start_time
            ]
            
            logger.debug(f"Found {len(eligible_candles)} eligible candles for {symbol} from {self.trading_start_time}")
            
            if len(eligible_candles) < self.consolidation_candles:
                logger.debug(f"Not enough eligible candles for {symbol}: {len(eligible_candles)} < {self.consolidation_candles}")
                return None
            
            # Analyze the LAST 3 eligible candles for consolidation pattern
            # These are the consolidation candles - breakout candles are analyzed separately
            consolidation_candles = eligible_candles[-self.consolidation_candles:]
            
            # Validate body size ONLY for the 3 consolidation candles
            total_body_percent = 0.0
            body_details = []
            
            for i, candle in enumerate(consolidation_candles):
                body_percent = abs(candle.close - candle.open) / candle.close if candle.close > 0 else 0
                body_details.append({
                    "candle_index": i,
                    "timestamp": candle.timestamp.strftime('%H:%M:%S'),
                    "body_percent": body_percent * 100,
                    "threshold_percent": self.body_size_threshold * 100,
                    "meets_criteria": body_percent <= self.body_size_threshold
                })
                
                # Only consolidation candles must meet the small body criteria
                if body_percent > self.body_size_threshold:
                    logger.debug(f"Consolidation failed for {symbol}: consolidation candle {i+1} body {body_percent*100:.3f}% > threshold {self.body_size_threshold*100:.3f}%")
                    logger.debug(f"Body details: {body_details}")
                    return None  # Early exit if any consolidation candle doesn't meet criteria
                
                total_body_percent += body_percent
            
            # Create consolidation box from the 3 consolidation candles
            resistance_level = max(candle.high for candle in consolidation_candles)
            support_level = min(candle.low for candle in consolidation_candles)
            avg_body_percent = total_body_percent / len(consolidation_candles)
            
            consolidation_box = ConsolidationBox(
                symbol=symbol,
                start_time=consolidation_candles[0].timestamp,
                end_time=consolidation_candles[-1].timestamp,
                resistance_level=resistance_level,
                support_level=support_level,
                candle_count=len(consolidation_candles),
                avg_body_percent=avg_body_percent,
                candles=consolidation_candles.copy(),
                is_valid=True
            )
            
            # Store active box for this symbol
            self.active_boxes[symbol] = consolidation_box
            
            logger.info(f"Consolidation box formed for {symbol}",
                       time_range=f"{consolidation_box.start_time.strftime('%H:%M:%S')}-{consolidation_box.end_time.strftime('%H:%M:%S')}",
                       resistance=consolidation_box.resistance_level,
                       support=consolidation_box.support_level,
                       box_height=consolidation_box.box_height,
                       avg_body_percent=f"{avg_body_percent*100:.3f}%")
            
            logger.debug(f"Consolidation candle details for {symbol}: {body_details}")
            
            return consolidation_box
            
        except Exception as e:
            logger.error(f"Error detecting consolidation pattern for {symbol}", error=str(e))
            return None
    
    def _detect_box_breakout(self, box: ConsolidationBox, candle: CandleDataSchema) -> BoxBreakoutDirection:
        """
        Detect if the current 1-minute candle breaks out of the consolidation box
        
        Args:
            box: The consolidation box with support/resistance levels
            candle: Current 1-minute candle to evaluate
            
        Returns:
            BoxBreakoutDirection indicating breakout direction or NONE
        """
        try:
            # Check for upward breakout (candle closes above resistance level)
            if candle.close > box.resistance_level:
                logger.info(f"Upward breakout detected for {box.symbol}",
                           close_price=candle.close,
                           resistance_level=box.resistance_level,
                           breakout_amount=f"{candle.close - box.resistance_level:.2f}")
                return BoxBreakoutDirection.UPWARD
            
            # Check for downward breakout (candle closes below support level)
            elif candle.close < box.support_level:
                logger.info(f"Downward breakout detected for {box.symbol}",
                           close_price=candle.close,
                           support_level=box.support_level,
                           breakout_amount=f"{box.support_level - candle.close:.2f}")
                return BoxBreakoutDirection.DOWNWARD
            
            # No breakout detected
            return BoxBreakoutDirection.NONE
            
        except Exception as e:
            logger.error(f"Error detecting breakout for {box.symbol}", error=str(e))
            return BoxBreakoutDirection.NONE
    
    def _calculate_atr(self, candles: List[CandleDataSchema], period: int = 14) -> float:
        """
        Calculate Average True Range (ATR) for the given candles
        
        Args:
            candles: List of candle data (need at least period+1 candles)
            period: ATR period (default 14)
            
        Returns:
            ATR value or 0.0 if calculation fails or insufficient data
        """
        # ATR requires at least period+1 candles for calculation
        min_required_candles = period + 1
        
        if len(candles) < min_required_candles:
            logger.debug(f"Insufficient candles for ATR calculation: {len(candles)} < {min_required_candles}")
            return 0.0
        
        try:
            # Use the most recent candles for calculation
            recent_candles = candles[-min_required_candles:]
            
            # Extract price arrays (vectorized)
            high_prices = np.array([candle.high for candle in recent_candles], dtype=np.float64)
            low_prices = np.array([candle.low for candle in recent_candles], dtype=np.float64)
            close_prices = np.array([candle.close for candle in recent_candles], dtype=np.float64)
            
            # Validate price data
            if len(high_prices) != len(low_prices) or len(low_prices) != len(close_prices):
                logger.error("Price array length mismatch in ATR calculation")
                return 0.0
            
            # Check for invalid price data
            if np.any(high_prices <= 0) or np.any(low_prices <= 0) or np.any(close_prices <= 0):
                logger.error("Invalid price data found (zero or negative prices)")
                return 0.0
            
            # Calculate ATR using TA-Lib
            atr_values = talib.ATR(high_prices, low_prices, close_prices, timeperiod=period)
            
            # Get valid ATR values (skip NaN)
            valid_atr_values = atr_values[~np.isnan(atr_values)]
            
            if len(valid_atr_values) > 0:
                current_atr = float(valid_atr_values[-1])
                logger.debug(f"ATR calculated successfully: {current_atr:.2f} from {len(valid_atr_values)} valid values")
                return current_atr
            else:
                logger.debug("No valid ATR values calculated")
                return 0.0
            
        except Exception as e:
            logger.error(f"Error calculating ATR: {str(e)}")
            return 0.0
    
    def _calculate_adx(self, candles: List[CandleDataSchema]) -> float:
        """
        Calculate ADX(14) for trend strength validation
        
        Args:
            candles: List of candle data (need at least 42 candles for stable calculation)
            
        Returns:
            ADX value or 0.0 if calculation fails or insufficient data
        """
        # ADX(14) requires at least 2*period + smoothing = 2*14 + 14 = 42 candles for stable calculation
        min_required_candles = 42
        
        if len(candles) < min_required_candles:
            logger.debug(f"Insufficient candles for ADX calculation: {len(candles)} < {min_required_candles}")
            return 0.0
        
        try:
            # Use the most recent candles for calculation
            recent_candles = candles[-min_required_candles:]
            
            # Extract price arrays (vectorized)
            high_prices = np.array([candle.high for candle in recent_candles], dtype=np.float64)
            low_prices = np.array([candle.low for candle in recent_candles], dtype=np.float64)
            close_prices = np.array([candle.close for candle in recent_candles], dtype=np.float64)
            
            # Validate price data
            if len(high_prices) != len(low_prices) or len(low_prices) != len(close_prices):
                logger.error("Price array length mismatch in ADX calculation")
                return 0.0
            
            # Check for invalid price data
            if np.any(high_prices <= 0) or np.any(low_prices <= 0) or np.any(close_prices <= 0):
                logger.error("Invalid price data found (zero or negative prices)")
                return 0.0
            
            # Calculate ADX using TA-Lib with period 14
            adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=self.adx_period)
            
            # Get valid ADX values (skip NaN)
            valid_adx_values = adx_values[~np.isnan(adx_values)]
            
            if len(valid_adx_values) > 0:
                current_adx = float(valid_adx_values[-1])
                logger.debug(f"ADX calculated successfully: {current_adx:.2f} from {len(valid_adx_values)} valid values")
                return current_adx
            else:
                logger.debug("No valid ADX values calculated")
                return 0.0
            
        except Exception as e:
            logger.error(f"Error calculating ADX: {str(e)}")
            return 0.0
    
    def _calculate_volume_ma(self, candles: List[CandleDataSchema], period: int = 20) -> float:
        """
        Calculate Volume Moving Average for the given candles
        
        Args:
            candles: List of candle data (need at least period candles)
            period: Volume MA period (default 20)
            
        Returns:
            Volume MA value or 0.0 if calculation fails or insufficient data
        """
        if len(candles) < period:
            logger.debug(f"Insufficient candles for Volume MA calculation: {len(candles)} < {period}")
            return 0.0
        
        try:
            # Use the most recent candles for calculation
            recent_candles = candles[-period:]
            
            # Extract volume values
            volumes = [candle.volume for candle in recent_candles]
            
            # Calculate simple moving average
            volume_ma = sum(volumes) / len(volumes)
            
            logger.debug(f"Volume MA({period}) calculated: {volume_ma:.0f}")
            return volume_ma
            
        except Exception as e:
            logger.error(f"Error calculating Volume MA: {str(e)}")
            return 0.0
    
    def _check_volume_conviction(self, breakout_candle: CandleDataSchema, candles: List[CandleDataSchema]) -> bool:
        """
        Check if breakout candle has volume conviction
        
        Volume must be > 1.5x the 20-period moving average of volume
        
        Args:
            breakout_candle: The candle breaking out of consolidation
            candles: Historical candles for volume MA calculation
            
        Returns:
            True if volume conviction is met, False otherwise
        """
        try:
            # Calculate 20-period volume moving average
            volume_ma = self._calculate_volume_ma(candles, self.volume_ma_period)
            
            if volume_ma <= 0:
                logger.debug("Invalid volume MA, skipping volume conviction check")
                return False
            
            # Check if breakout candle volume > 1.5x volume MA
            required_volume = volume_ma * self.volume_conviction_multiplier
            volume_conviction = breakout_candle.volume > required_volume
            
            logger.debug(f"Volume conviction check: {breakout_candle.volume:.0f} vs {required_volume:.0f} (MA: {volume_ma:.0f}) = {volume_conviction}")
            
            return volume_conviction
            
        except Exception as e:
            logger.error(f"Error checking volume conviction: {str(e)}")
            return False
    
    def _calculate_rsi(self, candles: List[CandleDataSchema], period: int = 14) -> float:
        """
        Calculate RSI(14) for trend direction validation
        
        Args:
            candles: List of candle data (need at least period+1 candles)
            period: RSI period (default 14)
            
        Returns:
            RSI value or 0.0 if calculation fails or insufficient data
        """
        # RSI requires at least period+1 candles for calculation
        min_required_candles = period + 1
        
        if len(candles) < min_required_candles:
            logger.debug(f"Insufficient candles for RSI calculation: {len(candles)} < {min_required_candles}")
            return 0.0
        
        try:
            # Use the most recent candles for calculation
            recent_candles = candles[-min_required_candles:]
            
            # Extract close prices
            close_prices = np.array([candle.close for candle in recent_candles], dtype=np.float64)
            
            # Validate price data
            if np.any(close_prices <= 0):
                logger.error("Invalid price data found (zero or negative prices)")
                return 0.0
            
            # Calculate RSI using TA-Lib
            rsi_values = talib.RSI(close_prices, timeperiod=period)
            
            # Get valid RSI values (skip NaN)
            valid_rsi_values = rsi_values[~np.isnan(rsi_values)]
            
            if len(valid_rsi_values) > 0:
                current_rsi = float(valid_rsi_values[-1])
                logger.debug(f"RSI calculated successfully: {current_rsi:.2f} from {len(valid_rsi_values)} valid values")
                return current_rsi
            else:
                logger.debug("No valid RSI values calculated")
                return 0.0
            
        except Exception as e:
            logger.error(f"Error calculating RSI: {str(e)}")
            return 0.0
    
    def _check_rsi_filter(self, rsi_value: float, trade_type: TradeType) -> bool:
        """
        Check if RSI filter conditions are met for the trade type
        
        RSI must be:
        1. Between 30-70 (not oversold/overbought)
        2. > 50 for BUY signals
        3. < 50 for SELL signals
        
        Args:
            rsi_value: Current RSI value (already validated to be in 30-70 range)
            trade_type: BUY or SELL trade type
            
        Returns:
            True if RSI filter is satisfied, False otherwise
        """
        try:
            if rsi_value <= 0:
                logger.debug("Invalid RSI value, failing RSI filter")
                return False
            
            # Double-check RSI range (should already be validated)
            if not (self.rsi_min_range <= rsi_value <= self.rsi_max_range):
                logger.debug(f"RSI out of range: {rsi_value:.2f} not in {self.rsi_min_range}-{self.rsi_max_range}")
                return False
            
            if trade_type == TradeType.BUY:
                # BUY signal requires RSI > 50 AND within 30-70 range
                rsi_check = rsi_value > self.rsi_buy_threshold
                logger.debug(f"RSI filter for BUY: {rsi_value:.2f} > {self.rsi_buy_threshold} AND in range {self.rsi_min_range}-{self.rsi_max_range} = {rsi_check}")
                return rsi_check
            
            elif trade_type == TradeType.SELL:
                # SELL signal requires RSI < 50 AND within 30-70 range
                rsi_check = rsi_value < self.rsi_sell_threshold
                logger.debug(f"RSI filter for SELL: {rsi_value:.2f} < {self.rsi_sell_threshold} AND in range {self.rsi_min_range}-{self.rsi_max_range} = {rsi_check}")
                return rsi_check
            
            else:
                logger.debug(f"Unknown trade type: {trade_type}")
                return False
            
        except Exception as e:
            logger.error(f"Error checking RSI filter: {str(e)}")
            return False
    
    def _is_adx_valid(self, adx_value: float) -> bool:
        """
        Validate if ADX is within the required range for breakout trading
        
        Args:
            adx_value: Current ADX value
            
        Returns:
            True if ADX is between 21-45 (inclusive), False otherwise
        """
        return self.adx_min <= adx_value <= self.adx_max
    
    def _generate_breakout_signal(
        self, 
        symbol: str, 
        box: ConsolidationBox, 
        breakout_candle: CandleDataSchema,
        direction: BoxBreakoutDirection,
        adx_value: float,
        candles: List[CandleDataSchema],
        entry_type: ReversalEntryType = ReversalEntryType.BREAKOUT,
        swing_point: Optional[SwingPoint] = None
    ) -> Optional[BreakoutSignal]:
        """
        Generate a consolidation breakout trading signal with STRICT validation
        
        IMPORTANT: This method assumes consolidation has been detected and ALL conditions validated.
        It will generate signals ONLY for BREAKOUT entries from detected consolidation patterns.
        
        Args:
            symbol: Stock symbol
            box: Consolidation box that was broken (REQUIRED - must be valid)
            breakout_candle: The 1-minute candle that broke the box
            direction: Direction of breakout (UPWARD/DOWNWARD)
            adx_value: Current ADX value (already validated)
            candles: List of recent candles for ATR calculation
            entry_type: Must be BREAKOUT (reversal entries disabled)
            swing_point: Not used for breakout entries
            
        Returns:
            BreakoutSignal with ATR-based stop loss and target prices
        """
        try:
            # STRICT VALIDATION: Only process BREAKOUT entries from consolidation patterns
            if entry_type != ReversalEntryType.BREAKOUT:
                logger.warning(f"Invalid entry type {entry_type.value} for {symbol} - only CONSOLIDATION BREAKOUT entries allowed")
                return None
            
            # STRICT VALIDATION: Ensure consolidation box is valid
            if not box or not box.is_valid:
                logger.error(f"Invalid consolidation box for {symbol}, cannot generate signal")
                return None
            
            # Entry price is the closing price of the breakout candle
            entry_price = breakout_candle.close
            
            # STRICT VALIDATION: ATR must be valid for risk management
            atr_value = self._calculate_atr(candles, period=14)
            if atr_value <= 0:
                logger.error(f"Invalid ATR value ({atr_value}) for {symbol}, cannot generate signal")
                return None
            
            # Generate stop loss and target based on direction
            if direction == BoxBreakoutDirection.UPWARD:
                # For upward breakout: BUY signal
                # Stop loss at 1.5x ATR below entry price
                stop_loss = entry_price - (1.5 * atr_value)
                # Target at 3.0x ATR above entry price
                target = entry_price + (3.0 * atr_value)
                trade_type = TradeType.BUY
                risk = entry_price - stop_loss
                
            elif direction == BoxBreakoutDirection.DOWNWARD:
                # For downward breakout: SELL signal
                # Stop loss at 1.5x ATR above entry price
                stop_loss = entry_price + (1.5 * atr_value)
                # Target at 3.0x ATR below entry price
                target = entry_price - (3.0 * atr_value)
                trade_type = TradeType.SELL
                risk = stop_loss - entry_price
                
            else:
                logger.error(f"Invalid breakout direction {direction} for {symbol}")
                return None
            
            # STRICT VALIDATION: Ensure valid risk calculation
            if risk <= 0:
                logger.error(f"Invalid risk calculation for {symbol}: {risk}")
                return None
            
            # Calculate actual risk-reward ratio
            actual_risk_reward = abs(target - entry_price) / abs(entry_price - stop_loss) if abs(entry_price - stop_loss) > 0 else 0
            
            # STRICT VALIDATION: Ensure valid risk-reward ratio
            if actual_risk_reward <= 0:
                logger.error(f"Invalid risk-reward ratio for {symbol}: {actual_risk_reward}")
                return None
            
            # Signal confidence is always MEDIUM as per user specifications
            confidence = SignalStrength.MEDIUM
            
            breakout_signal = BreakoutSignal(
                symbol=symbol,
                direction=direction,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                consolidation_box=box,
                adx_value=adx_value,
                breakout_candle=breakout_candle,
                risk_reward_ratio=actual_risk_reward,
                confidence=confidence,
                trade_type=trade_type,
                entry_type=entry_type,
                swing_reference=None,  # Not used for breakout entries
                target_state=TargetState.INITIAL,
                initial_stop_loss=stop_loss,
                initial_target=target,
                breakeven_price=entry_price,
                extended_target=target
            )
            
            logger.info(f"Generated CONSOLIDATION BREAKOUT signal for {symbol} with ATR-based levels",
                       trade_type=trade_type.value,
                       entry_price=entry_price,
                       stop_loss=stop_loss,
                       target=target,
                       atr_value=atr_value,
                       risk=risk,
                       risk_reward_ratio=f"1:{actual_risk_reward:.1f}",
                       consolidation_detected=True)
            
            return breakout_signal
            
        except Exception as e:
            logger.error(f"Error generating breakout signal for {symbol}", error=str(e))
            return None
    
    def _determine_signal_confidence(self, adx_value: float, box: ConsolidationBox, entry_type: ReversalEntryType = ReversalEntryType.BREAKOUT) -> SignalStrength:
        """
        Determine signal confidence - always returns MEDIUM as per user specifications
        
        Args:
            adx_value: Current ADX value
            box: Consolidation box characteristics
            entry_type: Type of entry (BREAKOUT/REVERSAL)
            
        Returns:
            SignalStrength.MEDIUM (always per user requirement)
        """
        # User specified: only MEDIUM confidence levels should be returned
        return SignalStrength.MEDIUM
    
    async def _start_reversal_monitoring(
        self,
        symbol: str,
        consolidation_box: ConsolidationBox,
        breakout_direction: BoxBreakoutDirection,
        breakout_candle: CandleDataSchema,
        adx_value: float
    ):
        """
        Start monitoring for reversal entry after weak breakout
        
        Args:
            symbol: Stock symbol
            consolidation_box: The consolidation box that was broken
            breakout_direction: Direction of the initial breakout
            breakout_candle: Candle that broke out of the box
            adx_value: ADX value at time of breakout
        """
        try:
            reversal_monitoring = ReversalMonitoring(
                symbol=symbol,
                consolidation_box=consolidation_box,
                initial_breakout_direction=breakout_direction,
                initial_breakout_candle=breakout_candle,
                initial_adx=adx_value,
                start_monitoring_time=datetime.now()
            )
            
            self.reversal_monitoring[symbol] = reversal_monitoring
            
            logger.info(f"Started reversal monitoring for {symbol}",
                       breakout_direction=breakout_direction.value,
                       adx=adx_value,
                       monitoring_candles=self.reversal_monitoring_candles)
            
        except Exception as e:
            logger.error(f"Error starting reversal monitoring for {symbol}", error=str(e))
    
    async def _check_reversal_entry(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[BreakoutSignal]:
        """
        Check for reversal entry opportunities for symbols under monitoring
        
        Args:
            symbol: Stock symbol
            candles: List of recent candle data
            
        Returns:
            BreakoutSignal if valid reversal entry found, None otherwise
        """
        try:
            if symbol not in self.reversal_monitoring:
                return None
            
            monitoring = self.reversal_monitoring[symbol]
            if not monitoring.is_active:
                return None
            
            # Update monitoring state
            monitoring.candles_monitored += 1
            
            # Check if monitoring period has expired
            if monitoring.candles_monitored > monitoring.max_monitoring_candles:
                logger.info(f"Reversal monitoring expired for {symbol}",
                           candles_monitored=monitoring.candles_monitored)
                monitoring.is_active = False
                return None
            
            latest_candle = candles[-1]
            
            # Check if candle breaks back into the box
            if self._is_reversal_break_in(monitoring.consolidation_box, latest_candle, monitoring.initial_breakout_direction):
                # Generate reversal signal (removed strong candle requirement)
                reversal_signal = await self._generate_reversal_signal(
                    symbol, monitoring, latest_candle, candles
                )
                
                if reversal_signal:
                    monitoring.reversal_attempts += 1
                    
                    # Stop monitoring after successful reversal or max attempts
                    if monitoring.reversal_attempts >= monitoring.max_reversal_attempts:
                        monitoring.is_active = False
                    
                    self._store_signal(symbol, reversal_signal)
                    return reversal_signal
                
                else:
                    monitoring.reversal_attempts += 1
                    logger.debug(f"Reversal signal generation failed for {symbol}, attempt {monitoring.reversal_attempts}")
                    
                    # Stop monitoring if max attempts reached
                    if monitoring.reversal_attempts >= monitoring.max_reversal_attempts:
                        logger.info(f"Max reversal attempts reached for {symbol}")
                        monitoring.is_active = False
            
            return None
            
        except Exception as e:
            logger.error(f"Error checking reversal entry for {symbol}", error=str(e))
            return None
    
    def _is_reversal_break_in(self, box: ConsolidationBox, candle: CandleDataSchema, original_breakout: BoxBreakoutDirection) -> bool:
        """
        Check if candle breaks back into the consolidation box
        
        Requirements:
        - At least 20% of candle size must be inside the box
        - Closing price must be inside the box
        - Candle color must match reversal direction
        
        Args:
            box: Consolidation box
            candle: Candle to check
            original_breakout: Direction of original breakout
            
        Returns:
            True if valid reversal break-in detected
        """
        try:
            # Check if closing price is inside the box
            if not (box.support_level <= candle.close <= box.resistance_level):
                return False
            
            # Check candle color requirements
            is_red_candle = candle.close < candle.open
            is_green_candle = candle.close > candle.open
            
            if original_breakout == BoxBreakoutDirection.UPWARD:
                # After upward breakout, need red candle for reversal
                if not is_red_candle:
                    return False
            elif original_breakout == BoxBreakoutDirection.DOWNWARD:
                # After downward breakout, need green candle for reversal
                if not is_green_candle:
                    return False
            else:
                return False
            
            # Check if at least 20% of candle is inside the box
            candle_range = candle.high - candle.low
            if candle_range == 0:
                return False
            
            # Calculate overlap with box
            overlap_high = min(candle.high, box.resistance_level)
            overlap_low = max(candle.low, box.support_level)
            overlap_range = max(0, overlap_high - overlap_low)
            
            overlap_percentage = overlap_range / candle_range
            
            if overlap_percentage >= self.box_break_in_threshold:
                logger.debug(f"Valid reversal break-in detected",
                           candle_close=candle.close,
                           box_range=f"{box.support_level:.2f}-{box.resistance_level:.2f}",
                           overlap_percentage=f"{overlap_percentage*100:.1f}%",
                           candle_color="red" if is_red_candle else "green")
                return True
            
            return False
            
        except Exception as e:
            logger.error("Error checking reversal break-in", error=str(e))
            return False
    

    
    async def _generate_reversal_signal(
        self,
        symbol: str,
        monitoring: ReversalMonitoring,
        reversal_candle: CandleDataSchema,
        candles: List[CandleDataSchema]
    ) -> Optional[BreakoutSignal]:
        """
        Generate reversal trading signal with swing-based stop loss
        
        Args:
            symbol: Stock symbol
            monitoring: Reversal monitoring state
            reversal_candle: Candle that broke back into box
            candles: Recent candle history for swing detection
            
        Returns:
            BreakoutSignal for reversal entry
        """
        try:
            # Determine reversal direction (opposite of original breakout)
            if monitoring.initial_breakout_direction == BoxBreakoutDirection.UPWARD:
                reversal_direction = BoxBreakoutDirection.DOWNWARD  # Short after upward breakout
            else:
                reversal_direction = BoxBreakoutDirection.UPWARD   # Long after downward breakout
            
            # Find most recent swing point for stop loss
            swing_point = self._find_recent_swing_point(
                candles, reversal_candle, reversal_direction
            )
            
            if not swing_point:
                logger.warning(f"No swing point found for reversal signal {symbol}")
                return None
            
            # Generate reversal signal
            reversal_signal = self._generate_breakout_signal(
                symbol=symbol,
                box=monitoring.consolidation_box,
                breakout_candle=reversal_candle,
                direction=reversal_direction,
                adx_value=monitoring.initial_adx,
                candles=candles,
                entry_type=ReversalEntryType.REVERSAL,
                swing_point=swing_point
            )
            
            if reversal_signal:
                logger.info(f"Generated reversal signal for {symbol}",
                           original_breakout=monitoring.initial_breakout_direction.value,
                           reversal_direction=reversal_direction.value,
                           swing_stop=swing_point.price,
                           entry=reversal_signal.entry_price)
            
            return reversal_signal
            
        except Exception as e:
            logger.error(f"Error generating reversal signal for {symbol}", error=str(e))
            return None
    
    def _find_recent_swing_point(self, candles: List[CandleDataSchema], current_candle: CandleDataSchema, direction: BoxBreakoutDirection) -> Optional[SwingPoint]:
        """
        Find the most recent swing high or swing low for stop loss placement (optimized)
        
        Args:
            candles: Historical candle data
            current_candle: Current reversal candle
            direction: Direction of reversal trade (determines if we need swing high or low)
            
        Returns:
            SwingPoint if found, None otherwise
        """
        try:
            # Look back specified number of candles
            lookback_candles = candles[-self.swing_lookback_candles:] if len(candles) >= self.swing_lookback_candles else candles
            
            if len(lookback_candles) < (2 * self.swing_detection_period + 1):
                return None
            
            # Pre-extract high/low values for performance
            highs = [candle.high for candle in lookback_candles]
            lows = [candle.low for candle in lookback_candles]
            
            swing_points = []
            
            # Check each candle for swing high/low (excluding edges)
            for i in range(self.swing_detection_period, len(lookback_candles) - self.swing_detection_period):
                center_candle = lookback_candles[i]
                
                # Check for swing high (optimized comparison)
                if all(highs[j] < center_candle.high for j in range(i - self.swing_detection_period, i + self.swing_detection_period + 1) if j != i):
                    swing_points.append(SwingPoint(
                        index=i,
                        timestamp=center_candle.timestamp,
                        price=center_candle.high,
                        is_high=True,
                        candle=center_candle
                    ))
                
                # Check for swing low (optimized comparison)
                if all(lows[j] > center_candle.low for j in range(i - self.swing_detection_period, i + self.swing_detection_period + 1) if j != i):
                    swing_points.append(SwingPoint(
                        index=i,
                        timestamp=center_candle.timestamp,
                        price=center_candle.low,
                        is_high=False,
                        candle=center_candle
                    ))
            
            # Filter swing points based on trade direction
            relevant_swings = [
                sp for sp in swing_points 
                if (direction == BoxBreakoutDirection.UPWARD and not sp.is_high) or 
                   (direction == BoxBreakoutDirection.DOWNWARD and sp.is_high)
            ]
            
            if not relevant_swings:
                return None
            
            # Return most recent swing point
            return max(relevant_swings, key=lambda sp: sp.timestamp)
            
        except Exception as e:
            logger.error("Error finding swing point", error=str(e))
            return None
    
    def update_reversal_targets(self, symbol: str, current_price: float) -> Optional[BreakoutSignal]:
        """
        Update targets for reversal trades based on price movement
        
        Args:
            symbol: Stock symbol
            current_price: Current market price
            
        Returns:
            Updated signal if target was modified, None otherwise
        """
        try:
            # Find active reversal signals for this symbol
            reversal_signals = [
                signal for signal in self.generated_signals 
                if (signal.symbol == symbol and 
                    signal.entry_type == ReversalEntryType.REVERSAL and
                    signal.target_state != TargetState.EXTENDED)
            ]
            
            for signal in reversal_signals:
                if signal.target_state == TargetState.INITIAL:
                    # Check if price has moved beyond breakeven
                    if self._has_crossed_breakeven(signal, current_price):
                        # Move to breakeven
                        signal.stop_loss = signal.breakeven_price
                        signal.target_state = TargetState.BREAKEVEN
                        
                        logger.info(f"Moved {symbol} to breakeven",
                                   entry=signal.entry_price,
                                   breakeven=signal.breakeven_price,
                                   current_price=current_price)
                        
                        return signal
                
                elif signal.target_state == TargetState.BREAKEVEN:
                    # Check if price continues beyond breakeven
                    if self._should_extend_target(signal, current_price):
                        # Extend to 1:2 target
                        signal.target = signal.extended_target
                        signal.risk_reward_ratio = 2.0
                        signal.target_state = TargetState.EXTENDED
                        
                        logger.info(f"Extended {symbol} target to 1:2",
                                   entry=signal.entry_price,
                                   new_target=signal.target,
                                   current_price=current_price)
                        
                        return signal
            
            return None
            
        except Exception as e:
            logger.error(f"Error updating reversal targets for {symbol}", error=str(e))
            return None
    
    def _has_crossed_breakeven(self, signal: BreakoutSignal, current_price: float) -> bool:
        """
        Check if candle body has completely crossed beyond breakeven
        
        Args:
            signal: Reversal signal to check
            current_price: Current market price
            
        Returns:
            True if breakeven has been crossed
        """
        try:
            if signal.trade_type == TradeType.BUY:
                return current_price > signal.breakeven_price
            else:
                return current_price < signal.breakeven_price
                
        except Exception as e:
            logger.error("Error checking breakeven cross", error=str(e))
            return False
    
    def _should_extend_target(self, signal: BreakoutSignal, current_price: float) -> bool:
        """
        Check if target should be extended to 1:2 ratio
        
        Args:
            signal: Reversal signal to check
            current_price: Current market price
            
        Returns:
            True if target should be extended
        """
        try:
            # Simple implementation: extend if price continues in favorable direction
            if signal.trade_type == TradeType.BUY:
                return current_price > signal.breakeven_price * 1.001  # 0.1% beyond breakeven
            else:
                return current_price < signal.breakeven_price * 0.999  # 0.1% beyond breakeven
                
        except Exception as e:
            logger.error("Error checking target extension", error=str(e))
            return False

    def _start_trailing_stop_monitoring(self, symbol: str, signal: BreakoutSignal):
        """Start trailing stop loss monitoring for a signal"""
        try:
            trailing_monitor = TrailingStopMonitoring(
                symbol=symbol,
                signal=signal,
                entry_time=datetime.now(),
                entry_price=signal.entry_price,
                original_stop_loss=signal.stop_loss,
                current_stop_loss=signal.stop_loss,
                current_target=signal.target,
                target_state=TargetState.INITIAL
            )
            
            self.trailing_stop_monitoring[symbol] = trailing_monitor
            
            logger.info(f"Started trailing stop monitoring for {symbol}",
                       entry_price=signal.entry_price,
                       initial_stop=signal.stop_loss,
                       initial_target=signal.target,
                       risk_amount=trailing_monitor.risk_amount)
            
        except Exception as e:
            logger.error(f"Error starting trailing stop monitoring for {symbol}", error=str(e))
    
    def update_trailing_stop_loss(self, symbol: str, current_candle: CandleDataSchema) -> Optional[Dict[str, Any]]:
        """Update trailing stop loss based on current price movement"""
        try:
            if symbol not in self.trailing_stop_monitoring:
                return None
            
            monitor = self.trailing_stop_monitoring[symbol]
            if not monitor.is_active:
                return None
            
            # Update monitoring state
            monitor.candles_monitored += 1
            current_price = current_candle.close
            
            # Check if monitoring period has expired
            if monitor.candles_monitored > monitor.max_monitoring_candles:
                logger.info(f"Trailing stop monitoring expired for {symbol}",
                           candles_monitored=monitor.candles_monitored,
                           final_price=current_price,
                           exit_reason="TIME_EXPIRED")
                monitor.is_active = False
                return {
                    "action": "EXPIRED",
                    "candles_monitored": monitor.candles_monitored,
                    "final_price": current_price,
                    "exit_reason": "TIME_EXPIRED"
                }
            
            # Check if stop loss is hit
            stop_loss_hit = self._check_stop_loss_hit(monitor, current_price)
            if stop_loss_hit:
                exit_info = {
                    "action": "STOP_LOSS_HIT",
                    "exit_price": monitor.current_stop_loss,
                    "current_price": current_price,
                    "trailing_level": monitor.target_state.value,
                    "candles_monitored": monitor.candles_monitored,
                    "profit_loss": self._calculate_profit_loss(monitor, monitor.current_stop_loss)
                }
                
                logger.info(f"Trailing stop loss hit for {symbol}",
                           **exit_info)
                
                monitor.is_active = False
                return exit_info
            
            # Check for trailing stop updates
            trailing_update = self._check_trailing_update(monitor, current_price)
            if trailing_update:
                return trailing_update
            
            return None
            
        except Exception as e:
            logger.error(f"Error updating trailing stop for {symbol}", error=str(e))
            return None
    
    def _check_stop_loss_hit(self, monitor: TrailingStopMonitoring, current_price: float) -> bool:
        """Check if current price has hit the trailing stop loss"""
        try:
            if monitor.signal.trade_type == TradeType.BUY:
                return current_price <= monitor.current_stop_loss
            else:
                return current_price >= monitor.current_stop_loss
        except Exception as e:
            logger.error("Error checking stop loss hit", error=str(e))
            return False
    
    def _check_trailing_update(self, monitor: TrailingStopMonitoring, current_price: float) -> Optional[Dict[str, Any]]:
        """Check if trailing stop loss should be updated"""
        try:
            entry_price = monitor.entry_price
            risk_amount = monitor.risk_amount
            
            # Calculate profit levels
            if monitor.signal.trade_type == TradeType.BUY:
                profit_1_1 = entry_price + risk_amount  # 1:1 reward
                profit_1_2 = entry_price + (risk_amount * 2)  # 1:2 reward
                profit_1_3 = entry_price + (risk_amount * 3)  # 1:3 reward
                profit_1_4 = entry_price + (risk_amount * 4)  # 1:4 reward
                profit_1_5 = entry_price + (risk_amount * 5)  # 1:5 reward
            else:
                profit_1_1 = entry_price - risk_amount  # 1:1 reward
                profit_1_2 = entry_price - (risk_amount * 2)  # 1:2 reward
                profit_1_3 = entry_price - (risk_amount * 3)  # 1:3 reward
                profit_1_4 = entry_price - (risk_amount * 4)  # 1:4 reward
                profit_1_5 = entry_price - (risk_amount * 5)  # 1:5 reward
            
            # Check for trailing updates based on current state
            if monitor.target_state == TargetState.INITIAL:
                if self._price_reached_level(current_price, profit_1_1, monitor.signal.trade_type):
                    return self._update_trailing_stop(monitor, entry_price, TargetState.BREAKEVEN, "1:1 - Move to Breakeven")
            
            elif monitor.target_state == TargetState.BREAKEVEN:
                if self._price_reached_level(current_price, profit_1_2, monitor.signal.trade_type):
                    return self._update_trailing_stop(monitor, profit_1_1, TargetState.TRAIL_1_2, "1:2 - Move to 1:1")
            
            elif monitor.target_state == TargetState.TRAIL_1_2:
                if self._price_reached_level(current_price, profit_1_3, monitor.signal.trade_type):
                    return self._update_trailing_stop(monitor, profit_1_2, TargetState.TRAIL_1_3, "1:3 - Move to 1:2")
            
            elif monitor.target_state == TargetState.TRAIL_1_3:
                if self._price_reached_level(current_price, profit_1_4, monitor.signal.trade_type):
                    return self._update_trailing_stop(monitor, profit_1_3, TargetState.TRAIL_1_4, "1:4 - Move to 1:3")
            
            elif monitor.target_state == TargetState.TRAIL_1_4:
                if self._price_reached_level(current_price, profit_1_5, monitor.signal.trade_type):
                    return self._update_trailing_stop(monitor, profit_1_4, TargetState.TRAIL_1_5, "1:5 - Move to 1:4")
            
            return None
            
        except Exception as e:
            logger.error("Error checking trailing update", error=str(e))
            return None
    
    def _price_reached_level(self, current_price: float, target_level: float, trade_type: TradeType) -> bool:
        """Check if current price has reached the target level"""
        if trade_type == TradeType.BUY:
            return current_price >= target_level
        else:
            return current_price <= target_level
    
    def _update_trailing_stop(self, monitor: TrailingStopMonitoring, new_stop_loss: float, 
                              new_state: TargetState, description: str) -> Dict[str, Any]:
        """Update the trailing stop loss"""
        try:
            old_stop_loss = monitor.current_stop_loss
            old_state = monitor.target_state
            
            # Update monitoring state
            monitor.current_stop_loss = new_stop_loss
            monitor.target_state = new_state
            
            # Record the trailing history
            trailing_record = {
                "timestamp": datetime.now().isoformat(),
                "candles_monitored": monitor.candles_monitored,
                "old_stop_loss": old_stop_loss,
                "new_stop_loss": new_stop_loss,
                "old_state": old_state.value,
                "new_state": new_state.value,
                "description": description
            }
            
            monitor.trailing_history.append(trailing_record)
            
            logger.info(f"Trailing stop updated for {monitor.symbol}",
                       description=description,
                       old_stop=old_stop_loss,
                       new_stop=new_stop_loss,
                       candles_monitored=monitor.candles_monitored)
            
            return {
                "action": "TRAILING_UPDATE",
                "description": description,
                "old_stop_loss": old_stop_loss,
                "new_stop_loss": new_stop_loss,
                "old_state": old_state.value,
                "new_state": new_state.value,
                "candles_monitored": monitor.candles_monitored
            }
            
        except Exception as e:
            logger.error("Error updating trailing stop", error=str(e))
            return None
    
    def _calculate_profit_loss(self, monitor: TrailingStopMonitoring, exit_price: float) -> float:
        """Calculate profit/loss for the trade"""
        try:
            if monitor.signal.trade_type == TradeType.BUY:
                return exit_price - monitor.entry_price
            else:
                return monitor.entry_price - exit_price
        except Exception as e:
            logger.error("Error calculating profit/loss", error=str(e))
            return 0.0

    async def get_strategy_statistics(self) -> Dict[str, Any]:
        """Get comprehensive strategy performance statistics (optimized)"""
        try:
            total_signals = len(self.generated_signals)
            active_boxes = len(self.active_boxes)
            symbols_with_history = len(self.signal_history)
            
            statistics = {
                "strategy_name": self.strategy_name,
                "total_signals_generated": total_signals,
                "active_consolidation_boxes": active_boxes,
                "symbols_with_signals": symbols_with_history,
                "active_reversal_monitoring": sum(1 for m in self.reversal_monitoring.values() if m.is_active),
                "strategy_parameters": {
                    "body_size_threshold": f"≤{self.body_size_threshold*100:.3f}%",
                    "consolidation_candles": self.consolidation_candles,
                    "adx_range": f"{self.adx_min}-{self.adx_max}",
                    "adx_reversal_threshold": f"<{self.adx_reversal_threshold}",
                    "risk_reward_ratio": f"1:{self.risk_reward_ratio}",
                    "trading_window": f"{self.trading_start_time}-{self.strategy_end_time}",
                    "reversal_monitoring_candles": self.reversal_monitoring_candles,
                    "swing_detection": f"N={self.swing_detection_period}, lookback={self.swing_lookback_candles}"
                }
            }
            
            if total_signals > 0:
                # Use list comprehensions for better performance
                upward_signals = sum(1 for s in self.generated_signals if s.direction == BoxBreakoutDirection.UPWARD)
                breakout_signals = sum(1 for s in self.generated_signals if s.entry_type == ReversalEntryType.BREAKOUT)
                high_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.HIGH)
                medium_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.MEDIUM)
                low_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.LOW)
                
                # Calculate averages efficiently
                avg_adx = sum(s.adx_value for s in self.generated_signals) / total_signals
                avg_box_height = sum(s.consolidation_box.box_height for s in self.generated_signals) / total_signals
                
                downward_signals = total_signals - upward_signals
                reversal_signals = total_signals - breakout_signals
                
                statistics.update({
                    "signal_distribution": {
                        "upward_breakouts": upward_signals,
                        "downward_breakouts": downward_signals,
                        "upward_percentage": f"{(upward_signals/total_signals)*100:.1f}%",
                        "downward_percentage": f"{(downward_signals/total_signals)*100:.1f}%"
                    },
                    "entry_type_distribution": {
                        "breakout_entries": breakout_signals,
                        "reversal_entries": reversal_signals,
                        "breakout_percentage": f"{(breakout_signals/total_signals)*100:.1f}%",
                        "reversal_percentage": f"{(reversal_signals/total_signals)*100:.1f}%"
                    },
                    "confidence_distribution": {
                        "HIGH": high_confidence,
                        "MEDIUM": medium_confidence,
                        "LOW": low_confidence,
                        "high_percentage": f"{(high_confidence/total_signals)*100:.1f}%"
                    },
                    "average_metrics": {
                        "adx": round(avg_adx, 2),
                        "box_height": round(avg_box_height, 4),
                        "signals_per_symbol": round(total_signals / symbols_with_history, 2) if symbols_with_history > 0 else 0
                    }
                })
            
            return statistics
            
        except Exception as e:
            logger.error("Error generating strategy statistics", error=str(e))
            return {
                "strategy_name": self.strategy_name,
                "error": "Failed to generate statistics",
                "timestamp": datetime.now().isoformat()
            }
    
    def get_active_boxes(self) -> Dict[str, ConsolidationBox]:
        """Get all currently active consolidation boxes"""
        return self.active_boxes.copy()
    
    def get_recent_signals(self, limit: int = 10) -> List[BreakoutSignal]:
        """Get most recent breakout signals"""
        return self.generated_signals[-limit:] if self.generated_signals else []
    
    def get_symbol_signals(self, symbol: str) -> List[BreakoutSignal]:
        """Get all signals for a specific symbol"""
        return self.signal_history.get(symbol, [])
    
    def get_reversal_monitoring_status(self) -> Dict[str, Dict[str, Any]]:
        """Get current reversal monitoring status for all symbols"""
        monitoring_status = {}
        
        for symbol, monitoring in self.reversal_monitoring.items():
            if monitoring.is_active:
                monitoring_status[symbol] = {
                    "initial_breakout_direction": monitoring.initial_breakout_direction.value,
                    "initial_adx": monitoring.initial_adx,
                    "candles_monitored": monitoring.candles_monitored,
                    "max_monitoring_candles": monitoring.max_monitoring_candles,
                    "reversal_attempts": monitoring.reversal_attempts,
                    "max_reversal_attempts": monitoring.max_reversal_attempts,
                    "start_time": monitoring.start_monitoring_time,
                    "box_range": f"{monitoring.consolidation_box.support_level:.2f}-{monitoring.consolidation_box.resistance_level:.2f}"
                }
        
        return monitoring_status

# Global strategy instance
consolidation_breakout_strategy = ConsolidationBreakoutStrategy()
                                                            
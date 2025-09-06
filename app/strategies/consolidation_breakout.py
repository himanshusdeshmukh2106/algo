"""
Consolidation Box Breakout Strategy for NIFTY 50 Trading System

This module implements the 3-candle consolidation pattern detection and breakout trading strategy
with ADX filtering for trend strength validation.

Strategy Components:
1. Consolidation Detection: 3 candles with body size ≤ 0.05% of stock price
2. Box Formation: Support/resistance levels from highest/lowest points of 3 candles (including wicks)
3. Breakout Entry: Trade when 1-minute candle breaks above/below the consolidation box
4. ADX Filter: ADX(14) between 21-28 for valid breakout signals
5. Risk Management: 1:2 risk-reward ratio with stop loss outside box

Time Window: Active from 9:18 AM to 10:30 AM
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
    """Target management states"""
    INITIAL = "INITIAL"      # Initial stop loss and target
    BREAKEVEN = "BREAKEVEN"  # Moved to breakeven
    EXTENDED = "EXTENDED"    # Extended to 1:2 target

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
    Implements the 3-candle consolidation box breakout strategy
    
    Strategy Logic:
    1. Monitor 3 consecutive 1-minute candles starting from 9:18 AM
    2. Validate each candle's body size ≤ 0.05% of stock price
    3. Create consolidation box using highest and lowest points (including wicks)
    4. Detect breakout when candle closes above/below box levels
    5. Validate ADX(14) is between 21-28 for trend strength
    6. Generate trade signal with 1:2 risk-reward ratio
    """
    
    def __init__(self):
        self.strategy_name = "ConsolidationBreakout"
        self.active_boxes: Dict[str, ConsolidationBox] = {}
        self.generated_signals: List[BreakoutSignal] = []
        self.signal_history: Dict[str, List[BreakoutSignal]] = {}
        self.reversal_monitoring: Dict[str, ReversalMonitoring] = {}
        
        # Strategy parameters (corrected specifications)
        self.body_size_threshold = 0.0005  # 0.05% as decimal (≤ 0.05%)
        self.consolidation_candles = 3
        self.adx_period = 14
        self.adx_min = 21
        self.adx_max = 28
        self.risk_reward_ratio = 2.0
        
        # Reversal strategy parameters
        self.adx_reversal_threshold = 21  # ADX < 21 triggers reversal monitoring
        self.strong_candle_threshold = 0.50  # Body ≥ 50% of candle range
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
        
        logger.info(f"Initialized {self.strategy_name} strategy", 
                   parameters={
                       "body_threshold": f"≤{self.body_size_threshold*100:.3f}%",
                       "consolidation_candles": self.consolidation_candles,
                       "adx_range": f"{self.adx_min}-{self.adx_max}",
                       "risk_reward": f"1:{self.risk_reward_ratio}",
                       "trading_window": f"{self.trading_start_time}-{self.strategy_end_time}",
                       "reversal_monitoring": f"{self.reversal_monitoring_candles} candles",
                       "strong_candle_threshold": f"≥{self.strong_candle_threshold*100:.0f}% body",
                       "swing_detection": f"N={self.swing_detection_period}, lookback={self.swing_lookback_candles}"
                   })
    
    async def analyze_symbol(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[BreakoutSignal]:
        """
        Analyze a symbol for consolidation patterns and breakout opportunities
        
        Args:
            symbol: Stock symbol to analyze
            candles: List of recent 1-minute candle data (minimum 25 candles for ADX)
            
        Returns:
            BreakoutSignal if valid breakout detected, None otherwise
        """
        try:
            if len(candles) < 25:  # Need sufficient data for ADX calculation
                logger.debug(f"Insufficient candle data for {symbol}", count=len(candles))
                return None
            
            # Check if we're in the active trading time window
            current_time = datetime.now().time()
            if not (self.trading_start_time <= current_time <= self.strategy_end_time):
                return None
            
            # Step 1: Detect consolidation pattern from recent candles
            consolidation_box = await self._detect_consolidation_pattern(symbol, candles)
            
            if not consolidation_box or not consolidation_box.is_valid:
                return None
            
            # Step 2: Check for breakout from the consolidation box
            latest_candle = candles[-1]
            breakout_direction = self._detect_box_breakout(consolidation_box, latest_candle)
            
            if breakout_direction == BoxBreakoutDirection.NONE:
                # Check for reversal entry if we're monitoring
                reversal_signal = await self._check_reversal_entry(symbol, candles)
                return reversal_signal
            
            # Step 3: Validate ADX conditions for trend strength
            adx_value = self._calculate_adx(candles)
            
            # Check if this is a strong breakout (ADX >= 21) or weak breakout (ADX < 21)
            if adx_value >= self.adx_min and self._is_adx_valid(adx_value):
                # Strong breakout - direct entry
                breakout_signal = self._generate_breakout_signal(
                    symbol, consolidation_box, latest_candle, breakout_direction, adx_value, ReversalEntryType.BREAKOUT
                )
                
                if breakout_signal:
                    self._store_signal(symbol, breakout_signal)
                    
                return breakout_signal
                
            elif adx_value < self.adx_reversal_threshold:
                # Weak breakout - start reversal monitoring
                await self._start_reversal_monitoring(
                    symbol, consolidation_box, breakout_direction, latest_candle, adx_value
                )
                
                logger.info(f"Started reversal monitoring for {symbol}",
                           adx=adx_value, 
                           breakout_direction=breakout_direction.value,
                           threshold=self.adx_reversal_threshold)
                
                return None
            
            else:
                logger.debug(f"ADX validation failed for {symbol}", 
                           adx=adx_value, required_range=f"{self.adx_min}-{self.adx_max}")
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
                "box_height": signal.consolidation_box.box_height,
                "resistance": signal.consolidation_box.resistance_level,
                "support": signal.consolidation_box.support_level,
                "confidence": signal.confidence.value,
                "risk_reward": signal.risk_reward_ratio
            }
        )
        
        logger.info(f"Generated {signal.entry_type.value.lower()} signal for {symbol}",
                   direction=signal.direction.value,
                   entry=signal.entry_price,
                   stop_loss=signal.stop_loss,
                   target=signal.target,
                   box_range=f"{signal.consolidation_box.support_level:.2f}-{signal.consolidation_box.resistance_level:.2f}",
                   adx=signal.adx_value)
    
    async def _detect_consolidation_pattern(self, symbol: str, candles: List[CandleDataSchema]) -> Optional[ConsolidationBox]:
        """
        Detect 3-candle consolidation pattern starting from 9:18 AM
        
        Requirements:
        - Each candle's body size ≤ 0.05% of stock price
        - Use highest and lowest points (including wicks) for box formation
        """
        try:
            # Find candles from 9:18 AM onwards
            eligible_candles = []
            for candle in candles[-15:]:  # Check last 15 candles for patterns
                candle_time = candle.timestamp.time()
                if candle_time >= self.trading_start_time:
                    eligible_candles.append(candle)
            
            if len(eligible_candles) < self.consolidation_candles:
                logger.debug(f"Insufficient eligible candles for {symbol}", count=len(eligible_candles))
                return None
            
            # Check the last 3 eligible candles for consolidation pattern
            consolidation_candles = eligible_candles[-self.consolidation_candles:]
            
            # Validate body size for each candle (≤ 0.05%)
            valid_candles = []
            total_body_percent = 0.0
            
            for candle in consolidation_candles:
                body_size = abs(candle.close - candle.open)
                stock_price = candle.close  # Use closing price as reference
                body_percent = body_size / stock_price if stock_price > 0 else 0
                
                # Check if body size is ≤ 0.05% (corrected specification)
                if body_percent <= self.body_size_threshold:
                    valid_candles.append(candle)
                    total_body_percent += body_percent
                    logger.debug(f"Valid consolidation candle for {symbol}",
                               timestamp=candle.timestamp.strftime("%H:%M:%S"),
                               body_percent=f"{body_percent*100:.3f}%",
                               threshold=f"{self.body_size_threshold*100:.3f}%")
                else:
                    logger.debug(f"Candle body too large for {symbol}",
                               timestamp=candle.timestamp.strftime("%H:%M:%S"),
                               body_percent=f"{body_percent*100:.3f}%",
                               threshold=f"≤{self.body_size_threshold*100:.3f}%")
                    return None
            
            # If all 3 candles are valid, create consolidation box
            if len(valid_candles) == self.consolidation_candles:
                # Box formation: Use highest and lowest points including wicks
                resistance_level = max(candle.high for candle in valid_candles)
                support_level = min(candle.low for candle in valid_candles)
                avg_body_percent = total_body_percent / len(valid_candles)
                
                consolidation_box = ConsolidationBox(
                    symbol=symbol,
                    start_time=valid_candles[0].timestamp,
                    end_time=valid_candles[-1].timestamp,
                    resistance_level=resistance_level,
                    support_level=support_level,
                    candle_count=len(valid_candles),
                    avg_body_percent=avg_body_percent,
                    candles=valid_candles.copy(),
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
                
                return consolidation_box
            
            return None
            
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
            
            # No breakout detected - price still within consolidation box
            return BoxBreakoutDirection.NONE
            
        except Exception as e:
            logger.error(f"Error detecting breakout for {box.symbol}", error=str(e))
            return BoxBreakoutDirection.NONE
    
    def _calculate_adx(self, candles: List[CandleDataSchema]) -> float:
        """
        Calculate ADX(14) for trend strength validation
        
        Args:
            candles: List of candle data (need at least 25 candles for accurate ADX)
            
        Returns:
            ADX value or 0.0 if calculation fails
        """
        try:
            if len(candles) < 25:
                logger.debug("Insufficient candles for ADX calculation", count=len(candles))
                return 0.0
            
            # Extract price arrays for ADX calculation
            high_prices = np.array([float(candle.high) for candle in candles[-25:]])
            low_prices = np.array([float(candle.low) for candle in candles[-25:]])
            close_prices = np.array([float(candle.close) for candle in candles[-25:]])
            
            # Calculate ADX using TA-Lib
            adx_values = talib.ADX(high_prices, low_prices, close_prices, timeperiod=self.adx_period)
            
            # Return the latest ADX value
            current_adx = adx_values[-1] if not np.isnan(adx_values[-1]) else 0.0
            
            logger.debug("ADX calculated", value=current_adx)
            return float(current_adx)
            
        except Exception as e:
            logger.error("Error calculating ADX", error=str(e))
            return 0.0
    
    def _is_adx_valid(self, adx_value: float) -> bool:
        """
        Validate if ADX is within the required range for breakout trading
        
        Args:
            adx_value: Current ADX value
            
        Returns:
            True if ADX is between 21-28 (inclusive), False otherwise
        """
        is_valid = self.adx_min <= adx_value <= self.adx_max
        logger.debug("ADX validation", 
                    value=adx_value, 
                    range=f"{self.adx_min}-{self.adx_max}", 
                    valid=is_valid)
        return is_valid
    
    def _generate_breakout_signal(
        self, 
        symbol: str, 
        box: ConsolidationBox, 
        breakout_candle: CandleDataSchema,
        direction: BoxBreakoutDirection,
        adx_value: float,
        entry_type: ReversalEntryType = ReversalEntryType.BREAKOUT,
        swing_point: Optional[SwingPoint] = None
    ) -> Optional[BreakoutSignal]:
        """
        Generate a complete breakout or reversal trading signal with proper risk management
        
        Args:
            symbol: Stock symbol
            box: Consolidation box that was broken
            breakout_candle: The 1-minute candle that broke the box
            direction: Direction of breakout (UPWARD/DOWNWARD)
            adx_value: Current ADX value
            entry_type: Type of entry (BREAKOUT/REVERSAL)
            swing_point: Swing point for reversal stop loss calculation
            
        Returns:
            BreakoutSignal with entry, stop loss, and target prices
        """
        try:
            # Entry price is the closing price of the breakout candle
            entry_price = breakout_candle.close
            
            if entry_type == ReversalEntryType.BREAKOUT:
                # Standard breakout entry
                if direction == BoxBreakoutDirection.UPWARD:
                    # For upward breakout: BUY signal
                    # Stop loss below support level with buffer
                    stop_loss = box.support_level * (1 - self.stop_loss_buffer)
                    risk = entry_price - stop_loss
                    target = entry_price + (risk * self.risk_reward_ratio)
                    trade_type = TradeType.BUY
                    
                elif direction == BoxBreakoutDirection.DOWNWARD:
                    # For downward breakout: SELL signal
                    # Stop loss above resistance level with buffer
                    stop_loss = box.resistance_level * (1 + self.stop_loss_buffer)
                    risk = stop_loss - entry_price
                    target = entry_price - (risk * self.risk_reward_ratio)
                    trade_type = TradeType.SELL
                    
                else:
                    return None
            
            elif entry_type == ReversalEntryType.REVERSAL:
                # Reversal entry using swing points
                if not swing_point:
                    logger.error(f"Swing point required for reversal entry for {symbol}")
                    return None
                
                if direction == BoxBreakoutDirection.UPWARD:
                    # Reversal after downward breakout - BUY signal
                    # Stop loss at recent swing low
                    stop_loss = swing_point.price
                    risk = entry_price - stop_loss
                    target = entry_price  # Initial target is breakeven
                    trade_type = TradeType.BUY
                    
                elif direction == BoxBreakoutDirection.DOWNWARD:
                    # Reversal after upward breakout - SELL signal
                    # Stop loss at recent swing high
                    stop_loss = swing_point.price
                    risk = stop_loss - entry_price
                    target = entry_price  # Initial target is breakeven
                    trade_type = TradeType.SELL
                    
                else:
                    return None
            
            else:
                return None
            
            # Determine signal confidence based on ADX and consolidation quality
            confidence = self._determine_signal_confidence(adx_value, box, entry_type)
            
            breakout_signal = BreakoutSignal(
                symbol=symbol,
                direction=direction,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                consolidation_box=box,
                adx_value=adx_value,
                breakout_candle=breakout_candle,
                risk_reward_ratio=self.risk_reward_ratio if entry_type == ReversalEntryType.BREAKOUT else 1.0,
                confidence=confidence,
                trade_type=trade_type,
                entry_type=entry_type,
                swing_reference=swing_point,
                target_state=TargetState.INITIAL,
                initial_stop_loss=stop_loss,
                initial_target=target,
                breakeven_price=entry_price,
                extended_target=entry_price + (risk * self.risk_reward_ratio) if trade_type == TradeType.BUY else entry_price - (risk * self.risk_reward_ratio)
            )
            
            logger.info(f"Generated {entry_type.value.lower()} signal for {symbol}",
                       trade_type=trade_type.value,
                       entry_price=entry_price,
                       stop_loss=stop_loss,
                       target=target,
                       risk=risk,
                       confidence=confidence.value,
                       swing_reference=swing_point.price if swing_point else "N/A")
            
            return breakout_signal
            
        except Exception as e:
            logger.error(f"Error generating breakout signal for {symbol}", error=str(e))
            return None
    
    def _determine_signal_confidence(self, adx_value: float, box: ConsolidationBox, entry_type: ReversalEntryType = ReversalEntryType.BREAKOUT) -> SignalStrength:
        """
        Determine signal confidence based on ADX strength, consolidation quality, and entry type
        
        Factors:
        - ADX position within valid range (21-28)
        - Tightness of consolidation (smaller average body size = better)
        - Box height relative to price
        - Entry type (breakout vs reversal)
        
        Args:
            adx_value: Current ADX value
            box: Consolidation box characteristics
            entry_type: Type of entry (BREAKOUT/REVERSAL)
            
        Returns:
            SignalStrength (LOW, MEDIUM, HIGH)
        """
        try:
            # ADX score: Higher within range indicates stronger trend momentum
            if entry_type == ReversalEntryType.BREAKOUT:
                adx_score = (adx_value - self.adx_min) / (self.adx_max - self.adx_min)
            else:
                # For reversal, lower ADX is actually better (indicates weaker trend)
                adx_score = 1.0 - (adx_value / self.adx_reversal_threshold)
            
            # Consolidation quality: Tighter consolidation = better setup
            body_score = 1.0 - (box.avg_body_percent / self.body_size_threshold)
            
            # Box tightness: Smaller box relative to price = better consolidation
            avg_price = sum(candle.close for candle in box.candles) / len(box.candles)
            box_height_percent = box.box_height / avg_price
            box_score = 1.0 - min(box_height_percent / 0.02, 1.0)  # Normalize to 2%
            
            # Entry type score: Breakout generally higher confidence than reversal
            entry_score = 1.0 if entry_type == ReversalEntryType.BREAKOUT else 0.7
            
            # Combined confidence score
            confidence_score = (adx_score + body_score + box_score + entry_score) / 4.0
            
            if confidence_score >= 0.75:
                return SignalStrength.HIGH
            elif confidence_score >= 0.5:
                return SignalStrength.MEDIUM
            else:
                return SignalStrength.LOW
                
        except Exception as e:
            logger.error("Error determining signal confidence", error=str(e))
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
                # Check if this is a strong candle
                if self._is_strong_candle(latest_candle):
                    # Generate reversal signal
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
                    logger.debug(f"Weak reversal candle for {symbol}, attempt {monitoring.reversal_attempts}")
                    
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
    
    def _is_strong_candle(self, candle: CandleDataSchema) -> bool:
        """
        Check if candle is strong based on body size relative to total range
        
        Args:
            candle: Candle to analyze
            
        Returns:
            True if candle body ≥ 50% of total range
        """
        try:
            candle_range = candle.high - candle.low
            if candle_range == 0:
                return False
            
            body_size = abs(candle.close - candle.open)
            body_percentage = body_size / candle_range
            
            is_strong = body_percentage >= self.strong_candle_threshold
            
            logger.debug(f"Candle strength analysis",
                        body_percentage=f"{body_percentage*100:.1f}%",
                        threshold=f"{self.strong_candle_threshold*100:.0f}%",
                        is_strong=is_strong)
            
            return is_strong
            
        except Exception as e:
            logger.error("Error checking candle strength", error=str(e))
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
        Find the most recent swing high or swing low for stop loss placement
        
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
                logger.debug(f"Insufficient candles for swing detection", available=len(lookback_candles))
                return None
            
            # Detect swing points
            swing_points = []
            
            # Check each candle for swing high/low (excluding edges)
            for i in range(self.swing_detection_period, len(lookback_candles) - self.swing_detection_period):
                center_candle = lookback_candles[i]
                
                # Check for swing high
                is_swing_high = True
                for j in range(i - self.swing_detection_period, i + self.swing_detection_period + 1):
                    if j != i and lookback_candles[j].high >= center_candle.high:
                        is_swing_high = False
                        break
                
                if is_swing_high:
                    swing_points.append(SwingPoint(
                        index=i,
                        timestamp=center_candle.timestamp,
                        price=center_candle.high,
                        is_high=True,
                        candle=center_candle
                    ))
                
                # Check for swing low
                is_swing_low = True
                for j in range(i - self.swing_detection_period, i + self.swing_detection_period + 1):
                    if j != i and lookback_candles[j].low <= center_candle.low:
                        is_swing_low = False
                        break
                
                if is_swing_low:
                    swing_points.append(SwingPoint(
                        index=i,
                        timestamp=center_candle.timestamp,
                        price=center_candle.low,
                        is_high=False,
                        candle=center_candle
                    ))
            
            # Filter swing points based on trade direction
            if direction == BoxBreakoutDirection.UPWARD:
                # For long trades, need swing low for stop loss
                relevant_swings = [sp for sp in swing_points if not sp.is_high]
            else:
                # For short trades, need swing high for stop loss
                relevant_swings = [sp for sp in swing_points if sp.is_high]
            
            if not relevant_swings:
                logger.debug(f"No relevant swing points found for {direction.value} trade")
                return None
            
            # Return most recent swing point
            most_recent_swing = max(relevant_swings, key=lambda sp: sp.timestamp)
            
            logger.debug(f"Found swing point for stop loss",
                        swing_type="high" if most_recent_swing.is_high else "low",
                        price=most_recent_swing.price,
                        timestamp=most_recent_swing.timestamp.strftime("%H:%M:%S"))
            
            return most_recent_swing
            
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

    async def get_strategy_statistics(self) -> Dict[str, Any]:
        """Get comprehensive strategy performance statistics"""
        try:
            total_signals = len(self.generated_signals)
            active_boxes = len(self.active_boxes)
            symbols_with_history = len(self.signal_history)
            
            statistics = {
                "strategy_name": self.strategy_name,
                "total_signals_generated": total_signals,
                "active_consolidation_boxes": active_boxes,
                "symbols_with_signals": symbols_with_history,
                "active_reversal_monitoring": len([m for m in self.reversal_monitoring.values() if m.is_active]),
                "strategy_parameters": {
                    "body_size_threshold": f"≤{self.body_size_threshold*100:.3f}%",
                    "consolidation_candles": self.consolidation_candles,
                    "adx_range": f"{self.adx_min}-{self.adx_max}",
                    "adx_reversal_threshold": f"<{self.adx_reversal_threshold}",
                    "risk_reward_ratio": f"1:{self.risk_reward_ratio}",
                    "trading_window": f"{self.trading_start_time}-{self.strategy_end_time}",
                    "reversal_monitoring_candles": self.reversal_monitoring_candles,
                    "strong_candle_threshold": f"≥{self.strong_candle_threshold*100:.0f}%",
                    "swing_detection": f"N={self.swing_detection_period}, lookback={self.swing_lookback_candles}"
                }
            }
            
            if total_signals > 0:
                # Signal direction distribution
                upward_signals = sum(1 for s in self.generated_signals if s.direction == BoxBreakoutDirection.UPWARD)
                downward_signals = sum(1 for s in self.generated_signals if s.direction == BoxBreakoutDirection.DOWNWARD)
                
                # Entry type distribution
                breakout_signals = sum(1 for s in self.generated_signals if s.entry_type == ReversalEntryType.BREAKOUT)
                reversal_signals = sum(1 for s in self.generated_signals if s.entry_type == ReversalEntryType.REVERSAL)
                
                # Confidence distribution
                high_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.HIGH)
                medium_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.MEDIUM)
                low_confidence = sum(1 for s in self.generated_signals if s.confidence == SignalStrength.LOW)
                
                # Average metrics
                avg_adx = sum(s.adx_value for s in self.generated_signals) / total_signals
                avg_box_height = sum(s.consolidation_box.box_height for s in self.generated_signals) / total_signals
                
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
                                                            
"""
Trading Signal Generation Service for the NIFTY 50 Trading System

This module generates trading signals based on consolidation patterns,
ADX values, and breakout/reversal conditions according to the strategy rules.
"""

import asyncio
from datetime import datetime, time, timedelta
from typing import List, Dict, Optional, Any, Tuple
from enum import Enum
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger
from app.models.schemas import TradingSignalSchema, SignalType, CandleDataSchema
from app.services.pattern_detection import ConsolidationPattern
from app.services.pattern_lifecycle import PatternLifecycleData, PatternState, pattern_lifecycle_manager
from app.services.indicator_manager import indicator_manager
from app.services.market_data import market_data_service
from app.database.operations import db_service

logger = get_logger(__name__)

class SignalQuality(Enum):
    """Signal quality levels"""
    EXCELLENT = "EXCELLENT"
    GOOD = "GOOD"
    FAIR = "FAIR"
    POOR = "POOR"

@dataclass
class SignalContext:
    """Context information for signal generation"""
    symbol: str
    current_price: float
    current_time: datetime
    pattern: ConsolidationPattern
    adx_value: float
    recent_candles: List[CandleDataSchema]
    volume_profile: Dict[str, Any]
    market_conditions: Dict[str, Any]

@dataclass
class GeneratedSignal:
    """Generated trading signal with metadata"""
    signal: TradingSignalSchema
    quality: SignalQuality
    confidence: float
    context: SignalContext
    risk_reward_ratio: float
    expected_duration_minutes: int
    notes: List[str]

class TradingTimeValidator:
    """Validates trading time restrictions"""
    
    def __init__(self):
        self.trading_start = settings.trading.trading_start_time_obj
        self.trading_end = settings.trading.trading_end_time_obj
        self.market_close = settings.trading.market_close_time_obj
    
    def is_trading_time(self, current_time: datetime = None) -> bool:
        """Check if current time is within trading hours"""
        if current_time is None:
            current_time = datetime.now()
        
        current_time_obj = current_time.time()
        return self.trading_start <= current_time_obj <= self.trading_end
    
    def is_market_open(self, current_time: datetime = None) -> bool:
        """Check if market is open"""
        if current_time is None:
            current_time = datetime.now()
        
        current_time_obj = current_time.time()
        return time(9, 15) <= current_time_obj <= self.market_close
    
    def minutes_until_trading_end(self, current_time: datetime = None) -> int:
        """Get minutes until trading window ends"""
        if current_time is None:
            current_time = datetime.now()
        
        current_time_obj = current_time.time()
        
        if current_time_obj > self.trading_end:
            return 0
        
        # Calculate minutes until trading end
        trading_end_datetime = datetime.combine(current_time.date(), self.trading_end)
        time_diff = trading_end_datetime - current_time
        return int(time_diff.total_seconds() / 60)

class BreakoutSignalGenerator:
    """Generates breakout trading signals"""
    
    def __init__(self):
        self.time_validator = TradingTimeValidator()
        self.min_adx = settings.trading.ADX_BREAKOUT_MIN
        self.max_adx = settings.trading.ADX_BREAKOUT_MAX
        self.risk_reward_ratio = settings.trading.RISK_REWARD_RATIO
    
    async def generate_breakout_signal(self, context: SignalContext) -> Optional[GeneratedSignal]:
        """Generate breakout signal based on context"""
        try:
            # Validate trading time
            if not self.time_validator.is_trading_time(context.current_time):
                return None
            
            # Validate ADX range for breakout
            if not (self.min_adx <= context.adx_value <= self.max_adx):
                return None
            
            # Determine breakout direction
            breakout_direction = self._detect_breakout_direction(context)
            if not breakout_direction:
                return None
            
            # Generate signal based on direction
            if breakout_direction == "UP":
                signal = await self._generate_long_breakout_signal(context)
            else:
                signal = await self._generate_short_breakout_signal(context)
            
            if signal:
                # Calculate signal quality and confidence
                quality = self._assess_signal_quality(context, signal)
                confidence = self._calculate_confidence(context, signal)
                
                # Add contextual notes
                notes = self._generate_signal_notes(context, signal)
                
                return GeneratedSignal(
                    signal=signal,
                    quality=quality,
                    confidence=confidence,
                    context=context,
                    risk_reward_ratio=self.risk_reward_ratio,
                    expected_duration_minutes=self._estimate_trade_duration(context),
                    notes=notes
                )
            
            return None
        
        except Exception as e:
            logger.error(f"Breakout signal generation failed for {context.symbol}", error=str(e))
            return None
    
    def _detect_breakout_direction(self, context: SignalContext) -> Optional[str]:
        """Detect breakout direction from consolidation pattern"""
        pattern = context.pattern
        current_price = context.current_price
        
        # Check for breakout above box
        if current_price > pattern.high:
            # Confirm breakout strength (at least 0.1% above high)
            breakout_strength = (current_price - pattern.high) / pattern.high * 100
            if breakout_strength >= 0.1:
                return "UP"
        
        # Check for breakout below box
        elif current_price < pattern.low:
            # Confirm breakout strength (at least 0.1% below low)
            breakout_strength = (pattern.low - current_price) / pattern.low * 100
            if breakout_strength >= 0.1:
                return "DOWN"
        
        return None
    
    async def _generate_long_breakout_signal(self, context: SignalContext) -> Optional[TradingSignalSchema]:
        """Generate long breakout signal"""
        try:
            pattern = context.pattern
            entry_price = context.current_price
            
            # Set stop loss at pattern low
            stop_loss = pattern.low
            
            # Calculate target based on risk-reward ratio
            risk = entry_price - stop_loss
            target = entry_price + (risk * self.risk_reward_ratio)
            
            signal = TradingSignalSchema(
                symbol=context.symbol,
                signal_type=SignalType.BREAKOUT_LONG,
                timestamp=context.current_time,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                adx_value=context.adx_value,
                consolidation_box_id=None  # Will be set when stored
            )
            
            return signal
        
        except Exception as e:
            logger.error(f"Failed to generate long breakout signal for {context.symbol}", error=str(e))
            return None
    
    async def _generate_short_breakout_signal(self, context: SignalContext) -> Optional[TradingSignalSchema]:
        """Generate short breakout signal"""
        try:
            pattern = context.pattern
            entry_price = context.current_price
            
            # Set stop loss at pattern high
            stop_loss = pattern.high
            
            # Calculate target based on risk-reward ratio
            risk = stop_loss - entry_price
            target = entry_price - (risk * self.risk_reward_ratio)
            
            signal = TradingSignalSchema(
                symbol=context.symbol,
                signal_type=SignalType.BREAKOUT_SHORT,
                timestamp=context.current_time,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                adx_value=context.adx_value,
                consolidation_box_id=None  # Will be set when stored
            )
            
            return signal
        
        except Exception as e:
            logger.error(f"Failed to generate short breakout signal for {context.symbol}", error=str(e))
            return None
    
    def _assess_signal_quality(self, context: SignalContext, signal: TradingSignalSchema) -> SignalQuality:
        """Assess the quality of the generated signal"""
        score = 0
        
        # ADX strength (higher is better for breakouts)
        if context.adx_value >= 25:
            score += 2
        elif context.adx_value >= 22:
            score += 1
        
        # Pattern confidence
        if context.pattern.confidence_score >= 0.9:
            score += 2
        elif context.pattern.confidence_score >= 0.8:
            score += 1
        
        # Breakout strength
        if signal.signal_type == SignalType.BREAKOUT_LONG:
            breakout_strength = (signal.entry_price - context.pattern.high) / context.pattern.high * 100
        else:
            breakout_strength = (context.pattern.low - signal.entry_price) / context.pattern.low * 100
        
        if breakout_strength >= 0.3:
            score += 2
        elif breakout_strength >= 0.2:
            score += 1
        
        # Time factor (earlier in trading window is better)
        minutes_remaining = self.time_validator.minutes_until_trading_end(context.current_time)
        if minutes_remaining >= 60:
            score += 1
        
        # Volume confirmation (if available)
        if context.recent_candles:
            recent_volumes = [c.volume for c in context.recent_candles[-3:]]
            avg_volume = sum(recent_volumes) / len(recent_volumes)
            current_volume = context.recent_candles[-1].volume
            
            if current_volume > avg_volume * 1.5:  # 50% above average
                score += 1
        
        # Map score to quality
        if score >= 7:
            return SignalQuality.EXCELLENT
        elif score >= 5:
            return SignalQuality.GOOD
        elif score >= 3:
            return SignalQuality.FAIR
        else:
            return SignalQuality.POOR
    
    def _calculate_confidence(self, context: SignalContext, signal: TradingSignalSchema) -> float:
        """Calculate confidence score for the signal"""
        confidence = 0.5  # Base confidence
        
        # ADX contribution
        adx_optimal = (self.min_adx + self.max_adx) / 2
        adx_distance = abs(context.adx_value - adx_optimal)
        adx_score = max(0, 1 - (adx_distance / adx_optimal))
        confidence += adx_score * 0.3
        
        # Pattern confidence contribution
        confidence += context.pattern.confidence_score * 0.2
        
        # Time factor
        minutes_remaining = self.time_validator.minutes_until_trading_end(context.current_time)
        time_score = min(1.0, minutes_remaining / 60)  # Full score if 60+ minutes remaining
        confidence += time_score * 0.1
        
        return min(1.0, confidence)
    
    def _generate_signal_notes(self, context: SignalContext, signal: TradingSignalSchema) -> List[str]:
        """Generate contextual notes for the signal"""
        notes = []
        
        # ADX note
        notes.append(f"ADX: {context.adx_value:.1f} (Breakout range: {self.min_adx}-{self.max_adx})")
        
        # Pattern note
        notes.append(f"Pattern confidence: {context.pattern.confidence_score:.2f}")
        
        # Breakout strength
        if signal.signal_type == SignalType.BREAKOUT_LONG:
            strength = (signal.entry_price - context.pattern.high) / context.pattern.high * 100
            notes.append(f"Upward breakout strength: {strength:.2f}%")
        else:
            strength = (context.pattern.low - signal.entry_price) / context.pattern.low * 100
            notes.append(f"Downward breakout strength: {strength:.2f}%")
        
        # Risk-reward
        notes.append(f"Risk-reward ratio: 1:{self.risk_reward_ratio}")
        
        # Time remaining
        minutes_remaining = self.time_validator.minutes_until_trading_end(context.current_time)
        notes.append(f"Trading window: {minutes_remaining} minutes remaining")
        
        return notes
    
    def _estimate_trade_duration(self, context: SignalContext) -> int:
        """Estimate expected trade duration in minutes"""
        # Base duration based on pattern size and volatility
        box_height_percent = (context.pattern.box_height / context.pattern.box_midpoint) * 100
        
        if box_height_percent < 0.5:
            return 15  # Tight consolidation, quick moves
        elif box_height_percent < 1.0:
            return 30  # Medium consolidation
        else:
            return 60  # Wide consolidation, longer moves

class ReversalSignalGenerator:
    """Generates reversal trading signals"""
    
    def __init__(self):
        self.time_validator = TradingTimeValidator()
        self.max_adx_for_reversal = settings.trading.ADX_REVERSAL_MAX
        self.risk_reward_ratio = settings.trading.RISK_REWARD_RATIO
        self.reversal_confirmation_minutes = 2  # Wait for price to return inside box
    
    async def generate_reversal_signal(self, context: SignalContext, 
                                     failed_breakout_data: Dict[str, Any]) -> Optional[GeneratedSignal]:
        """Generate reversal signal after failed breakout"""
        try:
            # Validate trading time
            if not self.time_validator.is_trading_time(context.current_time):
                return None
            
            # Validate ADX for reversal (should be < 21)
            if context.adx_value >= self.max_adx_for_reversal:
                return None
            
            # Check if price has returned inside the box
            if not self._is_price_inside_box(context):
                return None
            
            # Determine reversal direction (opposite to failed breakout)
            reversal_direction = self._get_reversal_direction(failed_breakout_data)
            if not reversal_direction:
                return None
            
            # Generate signal based on direction
            if reversal_direction == "LONG":
                signal = await self._generate_long_reversal_signal(context, failed_breakout_data)
            else:
                signal = await self._generate_short_reversal_signal(context, failed_breakout_data)
            
            if signal:
                # Calculate signal quality and confidence
                quality = self._assess_reversal_quality(context, signal, failed_breakout_data)
                confidence = self._calculate_reversal_confidence(context, signal, failed_breakout_data)
                
                # Add contextual notes
                notes = self._generate_reversal_notes(context, signal, failed_breakout_data)
                
                return GeneratedSignal(
                    signal=signal,
                    quality=quality,
                    confidence=confidence,
                    context=context,
                    risk_reward_ratio=self.risk_reward_ratio,
                    expected_duration_minutes=self._estimate_reversal_duration(context),
                    notes=notes
                )
            
            return None
        
        except Exception as e:
            logger.error(f"Reversal signal generation failed for {context.symbol}", error=str(e))
            return None
    
    def _is_price_inside_box(self, context: SignalContext) -> bool:
        """Check if current price is inside the consolidation box"""
        pattern = context.pattern
        current_price = context.current_price
        
        return pattern.low <= current_price <= pattern.high
    
    def _get_reversal_direction(self, failed_breakout_data: Dict[str, Any]) -> Optional[str]:
        """Determine reversal direction based on failed breakout"""
        breakout_direction = failed_breakout_data.get("breakout_direction")
        
        if breakout_direction == "UP":
            return "SHORT"  # Failed upward breakout -> short reversal
        elif breakout_direction == "DOWN":
            return "LONG"   # Failed downward breakout -> long reversal
        
        return None
    
    async def _generate_long_reversal_signal(self, context: SignalContext, 
                                           failed_breakout_data: Dict[str, Any]) -> Optional[TradingSignalSchema]:
        """Generate long reversal signal"""
        try:
            pattern = context.pattern
            entry_price = context.current_price
            
            # Set stop loss at the failed breakout level (below box)
            breakout_price = failed_breakout_data.get("breakout_price", pattern.low)
            stop_loss = min(breakout_price, pattern.low * 0.999)  # Slightly below breakout level
            
            # Set target at opposite box boundary
            target = pattern.high
            
            signal = TradingSignalSchema(
                symbol=context.symbol,
                signal_type=SignalType.REVERSAL_LONG,
                timestamp=context.current_time,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                adx_value=context.adx_value,
                consolidation_box_id=None  # Will be set when stored
            )
            
            return signal
        
        except Exception as e:
            logger.error(f"Failed to generate long reversal signal for {context.symbol}", error=str(e))
            return None
    
    async def _generate_short_reversal_signal(self, context: SignalContext, 
                                            failed_breakout_data: Dict[str, Any]) -> Optional[TradingSignalSchema]:
        """Generate short reversal signal"""
        try:
            pattern = context.pattern
            entry_price = context.current_price
            
            # Set stop loss at the failed breakout level (above box)
            breakout_price = failed_breakout_data.get("breakout_price", pattern.high)
            stop_loss = max(breakout_price, pattern.high * 1.001)  # Slightly above breakout level
            
            # Set target at opposite box boundary
            target = pattern.low
            
            signal = TradingSignalSchema(
                symbol=context.symbol,
                signal_type=SignalType.REVERSAL_SHORT,
                timestamp=context.current_time,
                entry_price=entry_price,
                stop_loss=stop_loss,
                target=target,
                adx_value=context.adx_value,
                consolidation_box_id=None  # Will be set when stored
            )
            
            return signal
        
        except Exception as e:
            logger.error(f"Failed to generate short reversal signal for {context.symbol}", error=str(e))
            return None
    
    def _assess_reversal_quality(self, context: SignalContext, signal: TradingSignalSchema, 
                               failed_breakout_data: Dict[str, Any]) -> SignalQuality:
        """Assess the quality of the reversal signal"""
        score = 0
        
        # ADX strength (lower is better for reversals)
        if context.adx_value <= 18:
            score += 2
        elif context.adx_value <= 20:
            score += 1
        
        # Pattern confidence
        if context.pattern.confidence_score >= 0.9:
            score += 2
        elif context.pattern.confidence_score >= 0.8:
            score += 1
        
        # Failed breakout strength (weaker breakout = better reversal)
        breakout_strength = failed_breakout_data.get("breakout_strength", 0)
        if breakout_strength <= 0.2:  # Weak breakout
            score += 2
        elif breakout_strength <= 0.3:
            score += 1
        
        # Time since failed breakout (sooner is better)
        breakout_time = failed_breakout_data.get("breakout_time")
        if breakout_time:
            minutes_since_breakout = (context.current_time - breakout_time).total_seconds() / 60
            if minutes_since_breakout <= 3:
                score += 2
            elif minutes_since_breakout <= 5:
                score += 1
        
        # Position within box (closer to opposite side is better)
        if signal.signal_type == SignalType.REVERSAL_LONG:
            # For long reversal, closer to box low is better
            box_position = (context.current_price - context.pattern.low) / context.pattern.box_height
            if box_position <= 0.3:
                score += 1
        else:
            # For short reversal, closer to box high is better
            box_position = (context.pattern.high - context.current_price) / context.pattern.box_height
            if box_position <= 0.3:
                score += 1
        
        # Map score to quality
        if score >= 7:
            return SignalQuality.EXCELLENT
        elif score >= 5:
            return SignalQuality.GOOD
        elif score >= 3:
            return SignalQuality.FAIR
        else:
            return SignalQuality.POOR
    
    def _calculate_reversal_confidence(self, context: SignalContext, signal: TradingSignalSchema,
                                     failed_breakout_data: Dict[str, Any]) -> float:
        """Calculate confidence score for reversal signal"""
        confidence = 0.4  # Base confidence (lower than breakout)
        
        # ADX contribution (lower is better for reversals)
        adx_score = max(0, 1 - (context.adx_value / self.max_adx_for_reversal))
        confidence += adx_score * 0.3
        
        # Pattern confidence contribution
        confidence += context.pattern.confidence_score * 0.2
        
        # Failed breakout strength (weaker = better for reversal)
        breakout_strength = failed_breakout_data.get("breakout_strength", 0)
        if breakout_strength > 0:
            strength_score = max(0, 1 - (breakout_strength / 0.5))  # Normalize to 0.5%
            confidence += strength_score * 0.1
        
        # Time factor
        minutes_remaining = self.time_validator.minutes_until_trading_end(context.current_time)
        time_score = min(1.0, minutes_remaining / 60)
        confidence += time_score * 0.1
        
        return min(1.0, confidence)
    
    def _generate_reversal_notes(self, context: SignalContext, signal: TradingSignalSchema,
                               failed_breakout_data: Dict[str, Any]) -> List[str]:
        """Generate contextual notes for reversal signal"""
        notes = []
        
        # ADX note
        notes.append(f"ADX: {context.adx_value:.1f} (Reversal threshold: <{self.max_adx_for_reversal})")
        
        # Failed breakout info
        breakout_direction = failed_breakout_data.get("breakout_direction", "Unknown")
        breakout_strength = failed_breakout_data.get("breakout_strength", 0)
        notes.append(f"Failed {breakout_direction.lower()} breakout (strength: {breakout_strength:.2f}%)")
        
        # Pattern note
        notes.append(f"Pattern confidence: {context.pattern.confidence_score:.2f}")
        
        # Reversal setup
        reversal_type = "Long" if signal.signal_type == SignalType.REVERSAL_LONG else "Short"
        notes.append(f"{reversal_type} reversal setup after failed breakout")
        
        # Target info
        target_distance = abs(signal.target - signal.entry_price)
        target_percent = (target_distance / signal.entry_price) * 100
        notes.append(f"Target: {target_percent:.2f}% move to opposite box boundary")
        
        return notes
    
    def _estimate_reversal_duration(self, context: SignalContext) -> int:
        """Estimate expected reversal trade duration"""
        # Reversals typically move faster than breakouts
        box_height_percent = (context.pattern.box_height / context.pattern.box_midpoint) * 100
        
        if box_height_percent < 0.5:
            return 10  # Quick reversal in tight range
        elif box_height_percent < 1.0:
            return 20  # Medium reversal
        else:
            return 40  # Slower reversal in wide range

class SignalGenerator:
    """Main signal generation service"""
    
    def __init__(self):
        self.breakout_generator = BreakoutSignalGenerator()
        self.reversal_generator = ReversalSignalGenerator()
        self.time_validator = TradingTimeValidator()
        self.generated_signals: Dict[str, List[GeneratedSignal]] = {}
        self.signal_history: List[GeneratedSignal] = []
        self.failed_breakouts: Dict[str, List[Dict[str, Any]]] = {}  # Track failed breakouts
    
    async def scan_for_signals(self, symbols: List[str]) -> Dict[str, List[GeneratedSignal]]:
        """Scan multiple symbols for trading signals"""
        results = {}
        
        if not self.time_validator.is_trading_time():
            logger.info("Outside trading hours, skipping signal generation")
            return results
        
        # Process symbols in batches
        batch_size = 5
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            batch_tasks = []
            
            for symbol in batch:
                task = self._generate_signals_for_symbol(symbol)
                batch_tasks.append(task)
            
            # Wait for batch completion
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            # Process results
            for j, result in enumerate(batch_results):
                symbol = batch[j]
                if isinstance(result, Exception):
                    logger.error(f"Signal generation failed for {symbol}", error=str(result))
                    results[symbol] = []
                else:
                    results[symbol] = result or []
            
            # Small delay between batches
            await asyncio.sleep(0.5)
        
        # Update generated signals cache
        self.generated_signals.update(results)
        
        # Add to history
        for symbol_signals in results.values():
            self.signal_history.extend(symbol_signals)
        
        # Keep history manageable
        if len(self.signal_history) > 1000:
            self.signal_history = self.signal_history[-500:]
        
        return results
    
    async def _generate_signals_for_symbol(self, symbol: str) -> List[GeneratedSignal]:
        """Generate signals for a single symbol"""
        try:
            signals = []
            
            # Get active patterns for the symbol
            active_patterns = pattern_lifecycle_manager.get_active_patterns(symbol)
            
            if not active_patterns:
                return signals
            
            # Get current market data
            market_data = await market_data_service.fetch_live_data([symbol])
            if symbol not in market_data:
                logger.warning(f"No market data available for {symbol}")
                return signals
            
            current_candle = market_data[symbol]
            current_price = current_candle.close
            
            # Get ADX value
            adx_data = await indicator_manager.get_adx_for_trading(symbol)
            if not adx_data:
                logger.warning(f"No ADX data available for {symbol}")
                return signals
            
            adx_value = adx_data["adx_value"]
            
            # Get recent candles for context
            recent_candles = await db_service.get_recent_candles(symbol, limit=10)
            candle_schemas = []
            for candle in recent_candles:
                schema = CandleDataSchema(
                    symbol=candle.symbol,
                    timestamp=candle.timestamp,
                    open=float(candle.open),
                    high=float(candle.high),
                    low=float(candle.low),
                    close=float(candle.close),
                    volume=candle.volume
                )
                candle_schemas.append(schema)
            
            # Check each active pattern for signals
            for pattern_id, lifecycle_data in active_patterns.items():
                pattern = lifecycle_data.pattern
                
                # Create signal context
                context = SignalContext(
                    symbol=symbol,
                    current_price=current_price,
                    current_time=datetime.now(),
                    pattern=pattern,
                    adx_value=adx_value,
                    recent_candles=candle_schemas,
                    volume_profile={},  # Could be enhanced
                    market_conditions={}  # Could be enhanced
                )
                
                # Check for breakout signals
                breakout_signal = await self.breakout_generator.generate_breakout_signal(context)
                if breakout_signal:
                    signals.append(breakout_signal)
                    
                    # Update pattern lifecycle
                    await pattern_lifecycle_manager.check_pattern_breakout(pattern_id, current_price)
                
                # Check for reversal signals (after failed breakouts)
                reversal_signal = await self._check_for_reversal_signal(context, pattern_id)
                if reversal_signal:
                    signals.append(reversal_signal)
            
            return signals
        
        except Exception as e:
            logger.error(f"Signal generation failed for {symbol}", error=str(e))
            return []
    
    async def _check_for_reversal_signal(self, context: SignalContext, pattern_id: str) -> Optional[GeneratedSignal]:
        """Check for reversal signals after failed breakouts with enhanced logic"""
        try:
            symbol = context.symbol
            
            # Check if there are any failed breakouts for this symbol
            if symbol not in self.failed_breakouts:
                return None
            
            # Look for recent failed breakouts
            recent_failures = []
            cutoff_time = context.current_time - timedelta(minutes=10)  # Look back 10 minutes
            
            for failure in self.failed_breakouts[symbol]:
                if failure.get("timestamp", datetime.min) > cutoff_time:
                    recent_failures.append(failure)
            
            if not recent_failures:
                return None
            
            # Check each recent failure for reversal opportunity
            for failed_breakout in recent_failures:
                # Verify this failure is related to current pattern
                if failed_breakout.get("pattern_id") == pattern_id:
                    # Enhanced reversal signal conditions
                    conditions_met = (
                        context.adx_value < self.reversal_generator.max_adx_for_reversal and
                        self.reversal_generator._is_price_inside_box(context) and
                        self._is_reversal_timing_optimal(context, failed_breakout) and
                        self._validate_reversal_volume_profile(context)
                    )
                    
                    if conditions_met:
                        # Generate enhanced reversal signal
                        reversal_signal = await self.reversal_generator.generate_reversal_signal(
                            context, failed_breakout
                        )
                        
                        if reversal_signal:
                            # Mark this failure as used
                            failed_breakout["used_for_reversal"] = True
                            
                            # Add reversal-specific metadata
                            reversal_signal.notes.extend([
                                f"Failure strength: {failed_breakout.get('failure_strength', 0):.2f}%",
                                f"Time since failure: {(context.current_time - failed_breakout.get('failure_time', context.current_time)).total_seconds() / 60:.1f} minutes",
                                "Enhanced reversal validation passed"
                            ])
                            
                            return reversal_signal
            
            return None
        
        except Exception as e:
            logger.error(f"Enhanced reversal signal check failed for {context.symbol}", error=str(e))
            return None
    
    def _is_reversal_timing_optimal(self, context: SignalContext, failed_breakout: Dict[str, Any]) -> bool:
        """Check if timing is optimal for reversal entry"""
        try:
            failure_time = failed_breakout.get("failure_time", datetime.min)
            time_since_failure = (context.current_time - failure_time).total_seconds() / 60
            
            # Optimal reversal timing: 2-8 minutes after failed breakout
            return 2 <= time_since_failure <= 8
        
        except Exception:
            return False
    
    def _validate_reversal_volume_profile(self, context: SignalContext) -> bool:
        """Validate volume profile for reversal signals"""
        try:
            if not context.recent_candles or len(context.recent_candles) < 3:
                return True  # Skip validation if insufficient data
            
            # Check if recent volume supports reversal
            recent_volumes = [c.volume for c in context.recent_candles[-3:]]
            avg_volume = sum(recent_volumes) / len(recent_volumes)
            current_volume = context.recent_candles[-1].volume
            
            # Reversal is better with above-average volume
            return current_volume >= avg_volume * 0.8  # At least 80% of average
        
        except Exception:
            return True  # Default to true if validation fails
    
    async def record_failed_breakout(self, symbol: str, pattern_id: str, breakout_data: Dict[str, Any]) -> None:
        """Record a failed breakout for potential reversal signals"""
        try:
            if symbol not in self.failed_breakouts:
                self.failed_breakouts[symbol] = []
            
            failure_record = {
                "pattern_id": pattern_id,
                "timestamp": datetime.now(),
                "breakout_direction": breakout_data.get("breakout_direction"),
                "breakout_price": breakout_data.get("breakout_price"),
                "breakout_strength": breakout_data.get("breakout_strength", 0),
                "used_for_reversal": False
            }
            
            self.failed_breakouts[symbol].append(failure_record)
            
            # Keep only recent failures (last 1 hour)
            cutoff_time = datetime.now() - timedelta(hours=1)
            self.failed_breakouts[symbol] = [
                f for f in self.failed_breakouts[symbol]
                if f.get("timestamp", datetime.min) > cutoff_time
            ]
            
            logger.info(f"Recorded failed breakout for {symbol}: {breakout_data.get('breakout_direction')}")
        
        except Exception as e:
            logger.error(f"Failed to record breakout failure for {symbol}", error=str(e))
    
    async def detect_failed_breakouts(self, symbols: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """Detect failed breakouts by monitoring price action after breakout signals"""
        failed_breakouts = {}
        
        try:
            for symbol in symbols:
                # Get recent signals for this symbol
                recent_signals = self.get_recent_signals(symbol, limit=5)
                
                if not recent_signals:
                    continue
                
                # Get current market data
                market_data = await market_data_service.fetch_live_data([symbol])
                if symbol not in market_data:
                    continue
                
                current_price = market_data[symbol].close
                current_time = datetime.now()
                
                symbol_failures = []
                
                for generated_signal in recent_signals:
                    signal = generated_signal.signal
                    
                    # Only check breakout signals
                    if signal.signal_type not in [SignalType.BREAKOUT_LONG, SignalType.BREAKOUT_SHORT]:
                        continue
                    
                    # Check if signal is recent enough (within last 30 minutes)
                    signal_age = (current_time - signal.timestamp).total_seconds() / 60
                    if signal_age > 30:
                        continue
                    
                    # Check if breakout failed
                    pattern = generated_signal.context.pattern
                    
                    if signal.signal_type == SignalType.BREAKOUT_LONG:
                        # Long breakout failed if price returned below box high
                        if current_price < pattern.high:
                            failure_data = {
                                "signal_id": str(id(signal)),
                                "breakout_direction": "UP",
                                "breakout_price": signal.entry_price,
                                "current_price": current_price,
                                "failure_time": current_time,
                                "pattern": pattern,
                                "signal_age_minutes": signal_age,
                                "failure_strength": (pattern.high - current_price) / pattern.high * 100
                            }
                            symbol_failures.append(failure_data)
                    
                    elif signal.signal_type == SignalType.BREAKOUT_SHORT:
                        # Short breakout failed if price returned above box low
                        if current_price > pattern.low:
                            failure_data = {
                                "signal_id": str(id(signal)),
                                "breakout_direction": "DOWN",
                                "breakout_price": signal.entry_price,
                                "current_price": current_price,
                                "failure_time": current_time,
                                "pattern": pattern,
                                "signal_age_minutes": signal_age,
                                "failure_strength": (current_price - pattern.low) / pattern.low * 100
                            }
                            symbol_failures.append(failure_data)
                
                if symbol_failures:
                    failed_breakouts[symbol] = symbol_failures
                    
                    # Record failed breakouts for reversal detection
                    for failure in symbol_failures:
                        await self.record_failed_breakout(symbol, failure["signal_id"], failure)
            
            return failed_breakouts
        
        except Exception as e:
            logger.error("Failed breakout detection failed", error=str(e))
            return {}
    
    async def get_signal_by_pattern(self, pattern_id: str) -> Optional[GeneratedSignal]:
        """Get signal associated with a specific pattern"""
        for symbol_signals in self.generated_signals.values():
            for signal in symbol_signals:
                if hasattr(signal.context.pattern, 'pattern_id') and signal.context.pattern.pattern_id == pattern_id:
                    return signal
        return None
    
    def get_recent_signals(self, symbol: str = None, limit: int = 10) -> List[GeneratedSignal]:
        """Get recent signals"""
        if symbol:
            symbol_signals = self.generated_signals.get(symbol, [])
            return symbol_signals[-limit:]
        
        return self.signal_history[-limit:]
    
    def get_signal_statistics(self) -> Dict[str, Any]:
        """Get signal generation statistics"""
        total_signals = len(self.signal_history)
        
        if not self.signal_history:
            return {"total_signals": 0}
        
        # Count by type
        signal_types = {}
        quality_distribution = {}
        
        for signal in self.signal_history:
            signal_type = signal.signal.signal_type.value
            signal_types[signal_type] = signal_types.get(signal_type, 0) + 1
            
            quality = signal.quality.value
            quality_distribution[quality] = quality_distribution.get(quality, 0) + 1
        
        # Calculate average confidence
        avg_confidence = sum(s.confidence for s in self.signal_history) / total_signals
        
        return {
            "total_signals": total_signals,
            "signal_types": signal_types,
            "quality_distribution": quality_distribution,
            "average_confidence": avg_confidence,
            "active_symbols": len(self.generated_signals),
            "timestamp": datetime.now()
        }

# Global signal generator instance
signal_generator = SignalGenerator()
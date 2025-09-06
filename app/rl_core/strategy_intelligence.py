"""
Strategy Intelligence Feature Extraction

This module extracts intelligent features from the existing pattern detection
and signal generation services. It transforms the strategy logic into features
for the RL agent to make optimal trading decisions.
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from app.core.logging import get_logger
from app.services.pattern_detection import ConsolidationDetector, ConsolidationPattern
from app.services.signal_generator import BreakoutSignalGenerator, ReversalSignalGenerator
from app.services.indicator_manager import indicator_manager
from app.services.data_manager import data_manager
from app.models.schemas import CandleDataSchema

from .interfaces import IStrategyIntelligence
from .base_types import StrategyFeatures, SignalType

logger = get_logger(__name__)


@dataclass
class StrategyState:
    """Current state of strategy analysis for a symbol"""
    symbol: str
    last_updated: datetime
    pattern: Optional[ConsolidationPattern]
    recent_candles: List[CandleDataSchema]
    adx_value: Optional[float]
    current_signals: List[Any]  # Generated signals
    confidence_score: float


class StrategyIntelligence(IStrategyIntelligence):
    """
    Extracts core strategy intelligence from existing pattern detection
    and signal generation services. Provides high-level features for RL agent.
    """
    
    def __init__(self):
        self.consolidation_detector = ConsolidationDetector()
        self.breakout_generator = BreakoutSignalGenerator()
        self.reversal_generator = ReversalSignalGenerator()
        
        # Cache for strategy states to avoid repeated calculations
        self.strategy_cache: Dict[str, StrategyState] = {}
        self.cache_ttl_seconds = 60  # Cache for 1 minute
    
    async def extract_core_strategy_features(self, symbol: str) -> StrategyFeatures:
        """
        Extract core strategy features from pattern detection and signal generation.
        
        This method provides the RL agent with high-level intelligence from the
        existing strategy without requiring the RL agent to understand the
        complex pattern detection logic.
        """
        try:
            # Get or update strategy state
            strategy_state = await self._get_strategy_state(symbol)
            
            # Extract pattern detection features
            pattern_detected = strategy_state.pattern is not None and strategy_state.pattern.is_valid
            pattern_confidence = strategy_state.pattern.confidence_score if strategy_state.pattern else 0.0
            
            # Extract signal generation features
            signal_type, signal_strength = await self._extract_signal_features(strategy_state)
            
            # Get ADX for trend confirmation
            adx_value = strategy_state.adx_value or 0.0
            
            return StrategyFeatures(
                pattern_detected=pattern_detected,
                pattern_confidence=pattern_confidence,
                signal_type=signal_type,
                signal_strength=signal_strength,
                adx_value=adx_value
            )
        
        except Exception as e:
            logger.error(f"Failed to extract strategy features for {symbol}", error=str(e))
            # Return default features on error
            return StrategyFeatures(
                pattern_detected=False,
                pattern_confidence=0.0,
                signal_type=SignalType.HOLD,
                signal_strength=0.0,
                adx_value=0.0
            )
    
    async def get_signal_state(self, symbol: str) -> Dict[str, Any]:
        """
        Get current signal state from the existing signal generator.
        Provides context about what the strategy is currently seeing.
        """
        try:
            strategy_state = await self._get_strategy_state(symbol)
            
            return {
                'symbol': symbol,
                'pattern_active': strategy_state.pattern is not None,
                'pattern_confidence': strategy_state.pattern.confidence_score if strategy_state.pattern else 0.0,
                'adx_value': strategy_state.adx_value,
                'signals_count': len(strategy_state.current_signals),
                'last_updated': strategy_state.last_updated.isoformat(),
                'candles_analyzed': len(strategy_state.recent_candles)
            }
        
        except Exception as e:
            logger.error(f"Failed to get signal state for {symbol}", error=str(e))
            return {
                'symbol': symbol,
                'error': str(e),
                'pattern_active': False,
                'pattern_confidence': 0.0
            }
    
    async def get_pattern_confidence(self, symbol: str) -> float:
        """
        Get confidence score for current pattern detection.
        High confidence patterns should influence RL decisions more strongly.
        """
        try:
            strategy_state = await self._get_strategy_state(symbol)
            if strategy_state.pattern and strategy_state.pattern.is_valid:
                return strategy_state.pattern.confidence_score
            return 0.0
        
        except Exception as e:
            logger.error(f"Failed to get pattern confidence for {symbol}", error=str(e))
            return 0.0
    
    async def _get_strategy_state(self, symbol: str) -> StrategyState:
        """
        Get or update cached strategy state for a symbol.
        Uses caching to avoid repeated expensive calculations.
        """
        current_time = datetime.now()
        
        # Check if we have a valid cached state
        if symbol in self.strategy_cache:
            cached_state = self.strategy_cache[symbol]
            time_diff = (current_time - cached_state.last_updated).total_seconds()
            
            if time_diff < self.cache_ttl_seconds:
                return cached_state
        
        # Update strategy state
        strategy_state = await self._update_strategy_state(symbol, current_time)
        self.strategy_cache[symbol] = strategy_state
        
        return strategy_state
    
    async def _update_strategy_state(self, symbol: str, current_time: datetime) -> StrategyState:
        """
        Update strategy state by analyzing current market data with existing services.
        This leverages all the existing strategy logic without reimplementing it.
        """
        try:
            # Get recent candle data for analysis
            recent_candles = await self._get_recent_candles(symbol, count=20)
            
            # Detect consolidation patterns using existing detector
            pattern = None
            if len(recent_candles) >= 3:
                pattern = self.consolidation_detector.detect_consolidation_pattern(recent_candles)
            
            # Calculate ADX using existing indicator service
            adx_value = None
            if len(recent_candles) >= 14:
                try:
                    adx_value = await indicator_manager.calculate_adx(symbol, recent_candles[-14:])
                except Exception as e:
                    logger.debug(f"ADX calculation failed for {symbol}: {e}")
            
            # Generate current signals using existing generators
            current_signals = await self._generate_current_signals(symbol, pattern, recent_candles, adx_value)
            
            # Calculate overall confidence score
            confidence_score = self._calculate_overall_confidence(pattern, adx_value, current_signals)
            
            return StrategyState(
                symbol=symbol,
                last_updated=current_time,
                pattern=pattern,
                recent_candles=recent_candles,
                adx_value=adx_value,
                current_signals=current_signals,
                confidence_score=confidence_score
            )
        
        except Exception as e:
            logger.error(f"Failed to update strategy state for {symbol}", error=str(e))
            # Return minimal state on error
            return StrategyState(
                symbol=symbol,
                last_updated=current_time,
                pattern=None,
                recent_candles=[],
                adx_value=None,
                current_signals=[],
                confidence_score=0.0
            )
    
    async def _get_recent_candles(self, symbol: str, count: int = 20) -> List[CandleDataSchema]:
        """Get recent candle data for analysis"""
        try:
            # Use existing data manager to get candle data
            candles = await data_manager.get_recent_candles(symbol, count)
            return candles if candles else []
        
        except Exception as e:
            logger.error(f"Failed to get recent candles for {symbol}", error=str(e))
            return []
    
    async def _generate_current_signals(self, 
                                      symbol: str, 
                                      pattern: Optional[ConsolidationPattern],
                                      candles: List[CandleDataSchema],
                                      adx_value: Optional[float]) -> List[Any]:
        """
        Generate current trading signals using existing signal generators.
        This provides context about what the strategy would do right now.
        """
        signals = []
        
        if not pattern or not candles or adx_value is None:
            return signals
        
        try:
            current_price = candles[-1].close if candles else 0.0
            current_time = datetime.now()
            
            # Create signal context (simplified version of the full context)
            from app.services.signal_generator import SignalContext
            context = SignalContext(
                symbol=symbol,
                current_price=current_price,
                current_time=current_time,
                pattern=pattern,
                adx_value=adx_value,
                recent_candles=candles,
                volume_profile={},
                market_conditions={}
            )
            
            # Try to generate breakout signal
            breakout_signal = await self.breakout_generator.generate_breakout_signal(context)
            if breakout_signal:
                signals.append(breakout_signal)
            
            # Try to generate reversal signal
            try:
                reversal_signal = await self.reversal_generator.generate_reversal_signal(context)
                if reversal_signal:
                    signals.append(reversal_signal)
            except Exception as e:
                logger.debug(f"Reversal signal generation failed for {symbol}: {e}")
        
        except Exception as e:
            logger.debug(f"Signal generation failed for {symbol}: {e}")
        
        return signals
    
    async def _extract_signal_features(self, strategy_state: StrategyState) -> tuple[SignalType, float]:
        """
        Extract signal type and strength from current strategy state.
        This determines what the existing strategy is recommending.
        """
        if not strategy_state.current_signals:
            return SignalType.HOLD, 0.0
        
        # Get the highest confidence signal
        best_signal = max(strategy_state.current_signals, 
                         key=lambda s: s.confidence if hasattr(s, 'confidence') else 0.0)
        
        # Map signal types from existing system to RL types
        signal_type_mapping = {
            'BREAKOUT_LONG': SignalType.BREAKOUT_LONG,
            'BREAKOUT_SHORT': SignalType.BREAKOUT_SHORT,
            'REVERSAL_LONG': SignalType.REVERSAL_LONG,
            'REVERSAL_SHORT': SignalType.REVERSAL_SHORT,
        }
        
        # Extract signal type
        if hasattr(best_signal, 'signal') and hasattr(best_signal.signal, 'signal_type'):
            signal_type_str = str(best_signal.signal.signal_type.value)
            signal_type = signal_type_mapping.get(signal_type_str, SignalType.HOLD)
        else:
            signal_type = SignalType.HOLD
        
        # Extract signal strength (confidence)
        signal_strength = getattr(best_signal, 'confidence', 0.0)
        
        return signal_type, signal_strength
    
    def _calculate_overall_confidence(self, 
                                    pattern: Optional[ConsolidationPattern],
                                    adx_value: Optional[float],
                                    signals: List[Any]) -> float:
        """
        Calculate overall confidence in current strategy analysis.
        This helps the RL agent understand how reliable the strategy features are.
        """
        confidence_factors = []
        
        # Pattern confidence factor
        if pattern and pattern.is_valid:
            confidence_factors.append(pattern.confidence_score)
        
        # ADX confidence factor (stronger trends are more reliable)
        if adx_value is not None:
            # Normalize ADX to 0-1 scale (25-75 range is good for trading)
            adx_confidence = min(1.0, max(0.0, (adx_value - 20) / 30))
            confidence_factors.append(adx_confidence)
        
        # Signal confidence factor
        if signals:
            signal_confidences = [getattr(s, 'confidence', 0.0) for s in signals]
            avg_signal_confidence = sum(signal_confidences) / len(signal_confidences)
            confidence_factors.append(avg_signal_confidence)
        
        # Calculate weighted average confidence
        if confidence_factors:
            return sum(confidence_factors) / len(confidence_factors)
        
        return 0.0
    
    async def get_strategy_summary(self, symbol: str) -> Dict[str, Any]:
        """
        Get comprehensive summary of strategy analysis for debugging and monitoring.
        This provides full transparency into what the strategy is doing.
        """
        try:
            strategy_state = await self._get_strategy_state(symbol)
            strategy_features = await self.extract_core_strategy_features(symbol)
            
            return {
                'symbol': symbol,
                'timestamp': strategy_state.last_updated.isoformat(),
                'pattern_analysis': {
                    'detected': strategy_features.pattern_detected,
                    'confidence': strategy_features.pattern_confidence,
                    'pattern_details': {
                        'high': strategy_state.pattern.high if strategy_state.pattern else None,
                        'low': strategy_state.pattern.low if strategy_state.pattern else None,
                        'duration_minutes': strategy_state.pattern.duration_minutes if strategy_state.pattern else None
                    } if strategy_state.pattern else None
                },
                'signal_analysis': {
                    'type': strategy_features.signal_type.value,
                    'strength': strategy_features.signal_strength,
                    'signals_count': len(strategy_state.current_signals)
                },
                'market_analysis': {
                    'adx_value': strategy_features.adx_value,
                    'trend_strength': self._interpret_adx(strategy_features.adx_value)
                },
                'overall_confidence': strategy_state.confidence_score,
                'data_quality': {
                    'candles_available': len(strategy_state.recent_candles),
                    'cache_age_seconds': (datetime.now() - strategy_state.last_updated).total_seconds()
                }
            }
        
        except Exception as e:
            logger.error(f"Failed to get strategy summary for {symbol}", error=str(e))
            return {'symbol': symbol, 'error': str(e)}
    
    def _interpret_adx(self, adx_value: float) -> str:
        """Interpret ADX value for human-readable output"""
        if adx_value < 20:
            return "Weak/No Trend"
        elif adx_value < 25:
            return "Weak Trend"
        elif adx_value < 50:
            return "Strong Trend"
        elif adx_value < 75:
            return "Very Strong Trend"
        else:
            return "Extremely Strong Trend"


# Global instance for use throughout the application
strategy_intelligence = StrategyIntelligence()
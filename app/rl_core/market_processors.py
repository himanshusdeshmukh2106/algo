"""
Market Context Processors

This module implements RSI and Volume processors that provide essential
market context for RL decision making. These processors focus only on
the most important market signals to avoid feature noise.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from app.core.logging import get_logger
from app.services.indicators import TechnicalIndicators
from app.services.data_manager import data_manager
from app.models.schemas import CandleDataSchema

from .interfaces import IRSIProcessor, IVolumeProcessor

logger = get_logger(__name__)


@dataclass
class RSIState:
    """Current RSI state for a symbol"""
    symbol: str
    last_updated: datetime
    rsi_value: float
    signal: str  # OVERSOLD/OVERBOUGHT/NEUTRAL
    momentum_strength: float  # 0-1 scale


@dataclass
class VolumeState:
    """Current volume state for a symbol"""
    symbol: str
    last_updated: datetime
    current_volume: float
    average_volume: float
    volume_ratio: float
    is_surge: bool
    confirmation_signal: bool


class RSIProcessor(IRSIProcessor):
    """
    RSI processor for momentum confirmation.
    Provides essential momentum context without complexity.
    """
    
    def __init__(self, rsi_period: int = 14, cache_ttl_seconds: int = 60):
        self.rsi_period = rsi_period
        self.cache_ttl_seconds = cache_ttl_seconds
        
        # RSI thresholds for clear signals
        self.oversold_threshold = 30.0
        self.overbought_threshold = 70.0
        self.neutral_upper = 60.0
        self.neutral_lower = 40.0
        
        # Cache to avoid repeated calculations
        self.rsi_cache: Dict[str, RSIState] = {}
    
    async def get_current_rsi(self, symbol: str) -> float:
        """
        Get current RSI value for momentum confirmation.
        Uses caching to avoid expensive recalculations.
        """
        try:
            rsi_state = await self._get_rsi_state(symbol)
            return rsi_state.rsi_value
        
        except Exception as e:
            logger.error(f"Failed to get RSI for {symbol}", error=str(e))
            return 50.0  # Neutral RSI on error
    
    def get_rsi_signal(self, rsi_value: float) -> str:
        """
        Get RSI-based signal for clear momentum indication.
        
        Returns:
        - OVERSOLD: RSI < 30 (potential buy signal)
        - OVERBOUGHT: RSI > 70 (potential sell signal)  
        - NEUTRAL: RSI between 40-60 (no clear momentum)
        - BULLISH: RSI between 30-40 (recovering from oversold)
        - BEARISH: RSI between 60-70 (weakening from overbought)
        """
        if rsi_value <= self.oversold_threshold:
            return "OVERSOLD"
        elif rsi_value >= self.overbought_threshold:
            return "OVERBOUGHT"
        elif self.neutral_lower <= rsi_value <= self.neutral_upper:
            return "NEUTRAL"
        elif self.oversold_threshold < rsi_value < self.neutral_lower:
            return "BULLISH"  # Recovering from oversold
        else:  # neutral_upper < rsi_value < overbought_threshold
            return "BEARISH"  # Weakening from overbought
    
    def is_oversold(self, rsi_value: float, threshold: float = None) -> bool:
        """Check if RSI indicates oversold condition"""
        threshold = threshold or self.oversold_threshold
        return rsi_value <= threshold
    
    def is_overbought(self, rsi_value: float, threshold: float = None) -> bool:
        """Check if RSI indicates overbought condition"""
        threshold = threshold or self.overbought_threshold
        return rsi_value >= threshold
    
    def get_momentum_strength(self, rsi_value: float) -> float:
        """
        Calculate momentum strength on 0-1 scale.
        
        Returns:
        - 0.0: Extremely oversold (RSI = 0)
        - 0.5: Neutral momentum (RSI = 50)
        - 1.0: Extremely overbought (RSI = 100)
        """
        return rsi_value / 100.0
    
    def get_momentum_direction(self, current_rsi: float, previous_rsi: float) -> str:
        """
        Get momentum direction based on RSI change.
        
        Returns:
        - STRENGTHENING: RSI increasing
        - WEAKENING: RSI decreasing  
        - STABLE: RSI unchanged
        """
        if abs(current_rsi - previous_rsi) < 1.0:
            return "STABLE"
        elif current_rsi > previous_rsi:
            return "STRENGTHENING"
        else:
            return "WEAKENING"
    
    async def _get_rsi_state(self, symbol: str) -> RSIState:
        """Get or update cached RSI state"""
        current_time = datetime.now()
        
        # Check cache validity
        if symbol in self.rsi_cache:
            cached_state = self.rsi_cache[symbol]
            time_diff = (current_time - cached_state.last_updated).total_seconds()
            
            if time_diff < self.cache_ttl_seconds:
                return cached_state
        
        # Calculate new RSI state
        rsi_state = await self._calculate_rsi_state(symbol, current_time)
        self.rsi_cache[symbol] = rsi_state
        
        return rsi_state
    
    async def _calculate_rsi_state(self, symbol: str, current_time: datetime) -> RSIState:
        """Calculate current RSI state from market data"""
        try:
            # Get enough candles for RSI calculation
            required_candles = self.rsi_period + 5  # Extra buffer for accuracy
            candles = await data_manager.get_recent_candles(symbol, required_candles)
            
            if len(candles) < self.rsi_period + 1:
                logger.warning(f"Insufficient candles for RSI calculation: {len(candles)} < {self.rsi_period + 1}")
                return RSIState(
                    symbol=symbol,
                    last_updated=current_time,
                    rsi_value=50.0,  # Neutral RSI
                    signal="NEUTRAL",
                    momentum_strength=0.5
                )
            
            # Calculate RSI using existing technical indicators
            rsi_value = TechnicalIndicators.calculate_rsi(candles, self.rsi_period)
            
            if rsi_value is None:
                rsi_value = 50.0  # Default to neutral
            
            # Generate signal and strength
            signal = self.get_rsi_signal(rsi_value)
            momentum_strength = self.get_momentum_strength(rsi_value)
            
            return RSIState(
                symbol=symbol,
                last_updated=current_time,
                rsi_value=rsi_value,
                signal=signal,
                momentum_strength=momentum_strength
            )
        
        except Exception as e:
            logger.error(f"RSI calculation failed for {symbol}", error=str(e))
            # Return neutral RSI on error
            return RSIState(
                symbol=symbol,
                last_updated=current_time,
                rsi_value=50.0,
                signal="NEUTRAL",
                momentum_strength=0.5
            )
    
    async def get_rsi_analysis(self, symbol: str) -> Dict[str, Any]:
        """Get comprehensive RSI analysis for debugging"""
        try:
            rsi_state = await self._get_rsi_state(symbol)
            
            return {
                'symbol': symbol,
                'rsi_value': rsi_state.rsi_value,
                'signal': rsi_state.signal,
                'momentum_strength': rsi_state.momentum_strength,
                'is_oversold': self.is_oversold(rsi_state.rsi_value),
                'is_overbought': self.is_overbought(rsi_state.rsi_value),
                'last_updated': rsi_state.last_updated.isoformat(),
                'thresholds': {
                    'oversold': self.oversold_threshold,
                    'overbought': self.overbought_threshold,
                    'neutral_range': [self.neutral_lower, self.neutral_upper]
                }
            }
        
        except Exception as e:
            logger.error(f"RSI analysis failed for {symbol}", error=str(e))
            return {'symbol': symbol, 'error': str(e)}


class VolumeProcessor(IVolumeProcessor):
    """
    Volume processor for trade confirmation signals.
    Provides volume context for validating trading opportunities.
    """
    
    def __init__(self, volume_lookback_days: int = 20, cache_ttl_seconds: int = 60):
        self.volume_lookback_days = volume_lookback_days
        self.cache_ttl_seconds = cache_ttl_seconds
        
        # Volume thresholds for clear signals
        self.surge_threshold = 2.0  # 2x average volume
        self.confirmation_threshold = 1.5  # 1.5x average volume
        self.low_volume_threshold = 0.5  # 0.5x average volume
        
        # Cache to avoid repeated calculations
        self.volume_cache: Dict[str, VolumeState] = {}
    
    async def get_volume_ratio(self, symbol: str) -> float:
        """Get current volume ratio vs average volume"""
        try:
            volume_state = await self._get_volume_state(symbol)
            return volume_state.volume_ratio
        
        except Exception as e:
            logger.error(f"Failed to get volume ratio for {symbol}", error=str(e))
            return 1.0  # Neutral volume ratio on error
    
    async def get_average_volume(self, symbol: str, days: int = None) -> float:
        """Get average volume for specified period"""
        try:
            days = days or self.volume_lookback_days
            volume_state = await self._get_volume_state(symbol)
            return volume_state.average_volume
        
        except Exception as e:
            logger.error(f"Failed to get average volume for {symbol}", error=str(e))
            return 0.0
    
    def get_volume_confirmation(self, volume_ratio: float) -> bool:
        """Check if current volume confirms trading signal"""
        return volume_ratio >= self.confirmation_threshold
    
    def is_volume_surge(self, volume_ratio: float, threshold: float = None) -> bool:
        """Check if current volume represents a surge"""
        threshold = threshold or self.surge_threshold
        return volume_ratio >= threshold
    
    def is_low_volume(self, volume_ratio: float) -> bool:
        """Check if current volume is unusually low"""
        return volume_ratio <= self.low_volume_threshold
    
    def get_volume_signal(self, volume_ratio: float) -> str:
        """
        Get volume-based signal for trade confirmation.
        
        Returns:
        - SURGE: Volume > 2x average (strong confirmation)
        - CONFIRMATION: Volume > 1.5x average (good confirmation)
        - NORMAL: Volume 0.5x - 1.5x average (neutral)
        - LOW: Volume < 0.5x average (weak confirmation)
        """
        if volume_ratio >= self.surge_threshold:
            return "SURGE"
        elif volume_ratio >= self.confirmation_threshold:
            return "CONFIRMATION"
        elif volume_ratio >= self.low_volume_threshold:
            return "NORMAL"
        else:
            return "LOW"
    
    async def _get_volume_state(self, symbol: str) -> VolumeState:
        """Get or update cached volume state"""
        current_time = datetime.now()
        
        # Check cache validity
        if symbol in self.volume_cache:
            cached_state = self.volume_cache[symbol]
            time_diff = (current_time - cached_state.last_updated).total_seconds()
            
            if time_diff < self.cache_ttl_seconds:
                return cached_state
        
        # Calculate new volume state
        volume_state = await self._calculate_volume_state(symbol, current_time)
        self.volume_cache[symbol] = volume_state
        
        return volume_state
    
    async def _calculate_volume_state(self, symbol: str, current_time: datetime) -> VolumeState:
        """Calculate current volume state from market data"""
        try:
            # Get enough candles for volume analysis
            required_candles = self.volume_lookback_days * 375  # Approximate candles per day (6.25 hours * 60)
            candles = await data_manager.get_recent_candles(symbol, required_candles)
            
            if len(candles) < 2:
                logger.warning(f"Insufficient candles for volume analysis: {len(candles)} < 2")
                return VolumeState(
                    symbol=symbol,
                    last_updated=current_time,
                    current_volume=0.0,
                    average_volume=0.0,
                    volume_ratio=1.0,
                    is_surge=False,
                    confirmation_signal=False
                )
            
            # Get current volume (latest candle)
            current_volume = candles[-1].volume
            
            # Calculate average volume (excluding current candle)
            if len(candles) > 1:
                historical_volumes = [candle.volume for candle in candles[:-1]]
                average_volume = sum(historical_volumes) / len(historical_volumes)
            else:
                average_volume = current_volume
            
            # Calculate volume ratio
            if average_volume > 0:
                volume_ratio = current_volume / average_volume
            else:
                volume_ratio = 1.0
            
            # Generate signals
            is_surge = self.is_volume_surge(volume_ratio)
            confirmation_signal = self.get_volume_confirmation(volume_ratio)
            
            return VolumeState(
                symbol=symbol,
                last_updated=current_time,
                current_volume=current_volume,
                average_volume=average_volume,
                volume_ratio=volume_ratio,
                is_surge=is_surge,
                confirmation_signal=confirmation_signal
            )
        
        except Exception as e:
            logger.error(f"Volume calculation failed for {symbol}", error=str(e))
            # Return neutral volume state on error
            return VolumeState(
                symbol=symbol,
                last_updated=current_time,
                current_volume=0.0,
                average_volume=0.0,
                volume_ratio=1.0,
                is_surge=False,
                confirmation_signal=False
            )
    
    async def get_volume_analysis(self, symbol: str) -> Dict[str, Any]:
        """Get comprehensive volume analysis for debugging"""
        try:
            volume_state = await self._get_volume_state(symbol)
            volume_signal = self.get_volume_signal(volume_state.volume_ratio)
            
            return {
                'symbol': symbol,
                'current_volume': volume_state.current_volume,
                'average_volume': volume_state.average_volume,
                'volume_ratio': volume_state.volume_ratio,
                'volume_signal': volume_signal,
                'is_surge': volume_state.is_surge,
                'confirmation_signal': volume_state.confirmation_signal,
                'is_low_volume': self.is_low_volume(volume_state.volume_ratio),
                'last_updated': volume_state.last_updated.isoformat(),
                'thresholds': {
                    'surge': self.surge_threshold,
                    'confirmation': self.confirmation_threshold,
                    'low_volume': self.low_volume_threshold
                },
                'lookback_days': self.volume_lookback_days
            }
        
        except Exception as e:
            logger.error(f"Volume analysis failed for {symbol}", error=str(e))
            return {'symbol': symbol, 'error': str(e)}


# Global instances for use throughout the application
rsi_processor = RSIProcessor()
volume_processor = VolumeProcessor()
"""
Technical Indicators Service for the NIFTY 50 Trading System

This module implements technical indicator calculations including ADX,
with proper mathematical formulas and validation for trading decisions.
"""

import asyncio
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from decimal import Decimal

from app.core.config import settings
from app.core.logging import get_logger
from app.models.schemas import CandleDataSchema, IndicatorSchema
from app.database.operations import db_service

logger = get_logger(__name__)

class TechnicalIndicators:
    """Technical indicator calculation engine"""
    
    @staticmethod
    def calculate_true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
        """Calculate True Range for ADX calculation"""
        prev_close = np.roll(close, 1)
        prev_close[0] = close[0]  # Handle first value
        
        tr1 = high - low
        tr2 = np.abs(high - prev_close)
        tr3 = np.abs(low - prev_close)
        
        true_range = np.maximum(tr1, np.maximum(tr2, tr3))
        return true_range
    
    @staticmethod
    def calculate_directional_movement(high: np.ndarray, low: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Calculate Directional Movement (+DM and -DM)"""
        prev_high = np.roll(high, 1)
        prev_low = np.roll(low, 1)
        
        # Handle first values
        prev_high[0] = high[0]
        prev_low[0] = low[0]
        
        up_move = high - prev_high
        down_move = prev_low - low
        
        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
        
        return plus_dm, minus_dm
    
    @staticmethod
    def wilder_smoothing(data: np.ndarray, period: int) -> np.ndarray:
        """Apply Wilder's smoothing (used in ADX calculation)"""
        result = np.zeros_like(data)
        result[0] = data[0]
        
        for i in range(1, len(data)):
            if i < period:
                result[i] = np.mean(data[:i+1])
            else:
                result[i] = (result[i-1] * (period - 1) + data[i]) / period
        
        return result
    
    @classmethod
    def calculate_adx(cls, candles: List[CandleDataSchema], period: int = 14) -> Optional[float]:
        """
        Calculate Average Directional Index (ADX)
        
        ADX measures trend strength on a scale of 0-100:
        - 0-25: Weak trend
        - 25-50: Strong trend  
        - 50-75: Very strong trend
        - 75-100: Extremely strong trend
        """
        if len(candles) < period * 2:  # Need enough data for calculation
            return None
        
        try:
            # Convert to numpy arrays
            high = np.array([float(c.high) for c in candles])
            low = np.array([float(c.low) for c in candles])
            close = np.array([float(c.close) for c in candles])
            
            # Calculate True Range
            tr = cls.calculate_true_range(high, low, close)
            
            # Calculate Directional Movement
            plus_dm, minus_dm = cls.calculate_directional_movement(high, low)
            
            # Apply Wilder's smoothing
            atr = cls.wilder_smoothing(tr, period)
            plus_di_raw = cls.wilder_smoothing(plus_dm, period)
            minus_di_raw = cls.wilder_smoothing(minus_dm, period)
            
            # Calculate Directional Indicators
            plus_di = 100 * (plus_di_raw / atr)
            minus_di = 100 * (minus_di_raw / atr)
            
            # Calculate Directional Index (DX)
            dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
            
            # Handle division by zero
            dx = np.where(np.isnan(dx) | np.isinf(dx), 0, dx)
            
            # Calculate ADX (smoothed DX)
            adx = cls.wilder_smoothing(dx, period)
            
            # Return the latest ADX value
            return float(adx[-1])
        
        except Exception as e:
            logger.error("ADX calculation failed", error=str(e))
            return None
    
    @staticmethod
    def calculate_sma(values: List[float], period: int) -> Optional[float]:
        """Calculate Simple Moving Average"""
        if len(values) < period:
            return None
        
        return sum(values[-period:]) / period
    
    @staticmethod
    def calculate_ema(values: List[float], period: int) -> Optional[float]:
        """Calculate Exponential Moving Average"""
        if len(values) < period:
            return None
        
        multiplier = 2 / (period + 1)
        ema = values[0]
        
        for value in values[1:]:
            ema = (value * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    @staticmethod
    def calculate_rsi(candles: List[CandleDataSchema], period: int = 14) -> Optional[float]:
        """Calculate Relative Strength Index"""
        if len(candles) < period + 1:
            return None
        
        try:
            closes = [float(c.close) for c in candles]
            deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
            
            gains = [d if d > 0 else 0 for d in deltas]
            losses = [-d if d < 0 else 0 for d in deltas]
            
            avg_gain = sum(gains[-period:]) / period
            avg_loss = sum(losses[-period:]) / period
            
            if avg_loss == 0:
                return 100.0
            
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
            
            return rsi
        
        except Exception as e:
            logger.error("RSI calculation failed", error=str(e))
            return None
    
    @staticmethod
    def calculate_bollinger_bands(candles: List[CandleDataSchema], period: int = 20, std_dev: float = 2) -> Optional[Dict[str, float]]:
        """Calculate Bollinger Bands"""
        if len(candles) < period:
            return None
        
        try:
            closes = [float(c.close) for c in candles[-period:]]
            sma = sum(closes) / period
            
            variance = sum((x - sma) ** 2 for x in closes) / period
            std = variance ** 0.5
            
            upper_band = sma + (std_dev * std)
            lower_band = sma - (std_dev * std)
            
            return {
                "upper": upper_band,
                "middle": sma,
                "lower": lower_band
            }
        
        except Exception as e:
            logger.error("Bollinger Bands calculation failed", error=str(e))
            return None

class IndicatorService:
    """Service for managing indicator calculations and storage"""
    
    def __init__(self):
        self.calculator = TechnicalIndicators()
        self.cache = {}
        self.cache_ttl = 300  # 5 minutes
    
    async def calculate_and_store_adx(self, symbol: str, period: int = 14) -> Optional[float]:
        """Calculate ADX and store in database"""
        try:
            # Get required historical data (need 2x period for accurate calculation)
            required_candles = period * 2
            candles = await db_service.get_recent_candles(symbol, limit=required_candles)
            
            if len(candles) < required_candles:
                logger.warning(f"Insufficient data for ADX calculation: {symbol} ({len(candles)}/{required_candles})")
                return None
            
            # Convert database models to schemas
            candle_schemas = []
            for candle in candles:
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
            
            # Calculate ADX
            adx_value = self.calculator.calculate_adx(candle_schemas, period)
            
            if adx_value is not None:
                # Store in database
                timestamp = candles[-1].timestamp  # Use timestamp of latest candle
                await db_service.store_indicator_value(
                    symbol=symbol,
                    indicator_type="ADX",
                    value=adx_value,
                    timestamp=timestamp,
                    period=period
                )
                
                # Update cache
                cache_key = f"{symbol}_ADX_{period}"
                self.cache[cache_key] = {
                    "value": adx_value,
                    "timestamp": datetime.now()
                }
                
                logger.debug(f"ADX calculated for {symbol}: {adx_value:.2f}")
                return adx_value
            
            return None
        
        except Exception as e:
            logger.error(f"Failed to calculate ADX for {symbol}", error=str(e))
            return None
    
    async def get_latest_adx(self, symbol: str, period: int = 14) -> Optional[float]:
        """Get latest ADX value (from cache or database)"""
        try:
            # Check cache first
            cache_key = f"{symbol}_ADX_{period}"
            if cache_key in self.cache:
                cache_entry = self.cache[cache_key]
                age = (datetime.now() - cache_entry["timestamp"]).total_seconds()
                if age < self.cache_ttl:
                    return cache_entry["value"]
            
            # Get from database
            adx_value = await db_service.get_latest_indicator_value(symbol, "ADX", period)
            
            if adx_value is not None:
                # Update cache
                self.cache[cache_key] = {
                    "value": adx_value,
                    "timestamp": datetime.now()
                }
                return adx_value
            
            # Calculate new ADX if not available
            return await self.calculate_and_store_adx(symbol, period)
        
        except Exception as e:
            logger.error(f"Failed to get ADX for {symbol}", error=str(e))
            return None
    
    async def calculate_multiple_indicators(self, symbol: str) -> Dict[str, Optional[float]]:
        """Calculate multiple indicators for a symbol"""
        try:
            # Get sufficient historical data
            candles = await db_service.get_recent_candles(symbol, limit=50)
            
            if len(candles) < 20:
                logger.warning(f"Insufficient data for indicator calculations: {symbol}")
                return {}
            
            # Convert to schemas
            candle_schemas = []
            for candle in candles:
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
            
            # Calculate indicators
            indicators = {}
            
            # ADX (primary indicator for our strategy)
            adx = self.calculator.calculate_adx(candle_schemas, 14)
            if adx is not None:
                indicators["ADX_14"] = adx
                # Store in database
                await db_service.store_indicator_value(
                    symbol, "ADX", adx, candles[-1].timestamp, 14
                )
            
            # RSI
            rsi = self.calculator.calculate_rsi(candle_schemas, 14)
            if rsi is not None:
                indicators["RSI_14"] = rsi
                await db_service.store_indicator_value(
                    symbol, "RSI", rsi, candles[-1].timestamp, 14
                )
            
            # Moving averages
            closes = [float(c.close) for c in candle_schemas]
            
            sma_20 = self.calculator.calculate_sma(closes, 20)
            if sma_20 is not None:
                indicators["SMA_20"] = sma_20
                await db_service.store_indicator_value(
                    symbol, "SMA", sma_20, candles[-1].timestamp, 20
                )
            
            ema_20 = self.calculator.calculate_ema(closes, 20)
            if ema_20 is not None:
                indicators["EMA_20"] = ema_20
                await db_service.store_indicator_value(
                    symbol, "EMA", ema_20, candles[-1].timestamp, 20
                )
            
            # Bollinger Bands
            bb = self.calculator.calculate_bollinger_bands(candle_schemas, 20, 2)
            if bb is not None:
                indicators["BB_UPPER"] = bb["upper"]
                indicators["BB_MIDDLE"] = bb["middle"]
                indicators["BB_LOWER"] = bb["lower"]
                
                # Store each band separately
                timestamp = candles[-1].timestamp
                await db_service.store_indicator_value(symbol, "BB_UPPER", bb["upper"], timestamp, 20)
                await db_service.store_indicator_value(symbol, "BB_MIDDLE", bb["middle"], timestamp, 20)
                await db_service.store_indicator_value(symbol, "BB_LOWER", bb["lower"], timestamp, 20)
            
            return indicators
        
        except Exception as e:
            logger.error(f"Failed to calculate indicators for {symbol}", error=str(e))
            return {}
    
    async def update_indicators_for_symbols(self, symbols: List[str]) -> Dict[str, Dict[str, Optional[float]]]:
        """Update indicators for multiple symbols"""
        results = {}
        
        for symbol in symbols:
            try:
                indicators = await self.calculate_multiple_indicators(symbol)
                results[symbol] = indicators
                
                if indicators:
                    logger.info(f"Updated {len(indicators)} indicators for {symbol}")
                
                # Small delay to avoid overwhelming the system
                await asyncio.sleep(0.1)
            
            except Exception as e:
                logger.error(f"Failed to update indicators for {symbol}", error=str(e))
                results[symbol] = {}
        
        return results
    
    def is_adx_in_breakout_range(self, adx_value: float) -> bool:
        """Check if ADX is in breakout range (21-28)"""
        return (settings.trading.ADX_BREAKOUT_MIN <= adx_value <= settings.trading.ADX_BREAKOUT_MAX)
    
    def is_adx_in_reversal_range(self, adx_value: float) -> bool:
        """Check if ADX is in reversal range (<21)"""
        return adx_value < settings.trading.ADX_REVERSAL_MAX
    
    def is_adx_too_strong(self, adx_value: float) -> bool:
        """Check if ADX is too strong (>28) - ignore signals"""
        return adx_value > settings.trading.ADX_BREAKOUT_MAX
    
    def get_adx_interpretation(self, adx_value: float) -> Dict[str, Any]:
        """Get ADX interpretation for trading decisions"""
        if adx_value < 21:
            strength = "weak"
            action = "reversal"
        elif 21 <= adx_value <= 28:
            strength = "moderate"
            action = "breakout"
        elif 28 < adx_value <= 50:
            strength = "strong"
            action = "ignore"
        else:
            strength = "very_strong"
            action = "ignore"
        
        return {
            "value": adx_value,
            "strength": strength,
            "recommended_action": action,
            "breakout_suitable": self.is_adx_in_breakout_range(adx_value),
            "reversal_suitable": self.is_adx_in_reversal_range(adx_value),
            "too_strong": self.is_adx_too_strong(adx_value)
        }
    
    async def get_indicator_history(self, symbol: str, indicator_type: str, 
                                  period: int, days: int = 7) -> List[Dict[str, Any]]:
        """Get indicator history for analysis"""
        try:
            # This would require a custom database query
            # For now, return empty list as placeholder
            logger.info(f"Getting {indicator_type} history for {symbol}")
            return []
        
        except Exception as e:
            logger.error(f"Failed to get indicator history for {symbol}", error=str(e))
            return []

# Global indicator service instance
indicator_service = IndicatorService()
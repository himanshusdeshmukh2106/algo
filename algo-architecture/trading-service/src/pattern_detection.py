"""
Pattern Detection Service for the NIFTY 50 Trading System

This module implements consolidation pattern detection algorithms
for identifying 3-candle consolidation patterns with body size ≤ 0.05%.
"""

import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
from decimal import Decimal

from app.core.config import settings
from app.core.logging import get_logger
from app.models.schemas import CandleDataSchema, ConsolidationBoxSchema
from app.database.operations import db_service

logger = get_logger(__name__)

@dataclass
class ConsolidationPattern:
    """Data class for consolidation pattern analysis"""
    symbol: str
    candles: List[CandleDataSchema]
    start_time: datetime
    end_time: datetime
    high: float
    low: float
    avg_body_size_percent: float
    is_valid: bool
    confidence_score: float
    
    @property
    def box_height(self) -> float:
        """Calculate consolidation box height"""
        return self.high - self.low
    
    @property
    def box_midpoint(self) -> float:
        """Calculate consolidation box midpoint"""
        return (self.high + self.low) / 2
    
    @property
    def duration_minutes(self) -> int:
        """Get pattern duration in minutes"""
        return int((self.end_time - self.start_time).total_seconds() / 60)
    
    def to_consolidation_box_schema(self) -> ConsolidationBoxSchema:
        """Convert to ConsolidationBoxSchema"""
        return ConsolidationBoxSchema(
            symbol=self.symbol,
            start_time=self.start_time,
            end_time=self.end_time,
            high=self.high,
            low=self.low,
            candle_count=len(self.candles),
            avg_body_size_percent=self.avg_body_size_percent
        )

class ConsolidationDetector:
    """Consolidation pattern detection engine"""
    
    def __init__(self):
        self.body_size_threshold = settings.trading.CONSOLIDATION_BODY_SIZE_THRESHOLD
        self.required_candles = settings.trading.CONSOLIDATION_CANDLE_COUNT
        self.min_confidence = 0.7  # Minimum confidence score for valid patterns
    
    def calculate_candle_body_size_percent(self, candle: CandleDataSchema) -> float:
        """Calculate candle body size as percentage of open price"""
        if candle.open == 0:
            return 0.0
        
        body_size = abs(candle.close - candle.open)
        return (body_size / candle.open) * 100
    
    def validate_candle_sequence(self, candles: List[CandleDataSchema]) -> bool:
        """Validate that candles form a proper sequence"""
        if len(candles) < self.required_candles:
            return False
        
        # Check time sequence (should be consecutive 1-minute candles)
        for i in range(1, len(candles)):
            time_diff = candles[i].timestamp - candles[i-1].timestamp
            expected_diff = timedelta(minutes=1)
            
            # Allow some tolerance for timing differences
            if abs(time_diff.total_seconds() - expected_diff.total_seconds()) > 30:
                logger.debug(f"Invalid time sequence: {time_diff} vs expected {expected_diff}")
                return False
        
        return True
    
    def check_body_size_criteria(self, candles: List[CandleDataSchema]) -> Tuple[bool, float]:
        """Check if all candles meet body size criteria"""
        body_sizes = []
        
        for candle in candles:
            body_size_percent = self.calculate_candle_body_size_percent(candle)
            body_sizes.append(body_size_percent)
            
            if body_size_percent > self.body_size_threshold:
                return False, sum(body_sizes) / len(body_sizes)
        
        avg_body_size = sum(body_sizes) / len(body_sizes)
        return True, avg_body_size
    
    def calculate_consolidation_box(self, candles: List[CandleDataSchema]) -> Tuple[float, float]:
        """Calculate consolidation box high and low including wicks"""
        if not candles:
            return 0.0, 0.0
        
        # Include wicks (high and low of all candles)
        highs = [candle.high for candle in candles]
        lows = [candle.low for candle in candles]
        
        box_high = max(highs)
        box_low = min(lows)
        
        return box_high, box_low
    
    def calculate_confidence_score(self, pattern: ConsolidationPattern) -> float:
        """Calculate confidence score for the consolidation pattern"""
        score = 1.0
        
        # Factor 1: Body size consistency (lower is better)
        if pattern.avg_body_size_percent > self.body_size_threshold * 0.8:
            score -= 0.2
        elif pattern.avg_body_size_percent > self.body_size_threshold * 0.6:
            score -= 0.1
        
        # Factor 2: Box height relative to price (tighter consolidation is better)
        box_height_percent = (pattern.box_height / pattern.box_midpoint) * 100
        if box_height_percent > 2.0:  # Box height > 2% of price
            score -= 0.3
        elif box_height_percent > 1.0:  # Box height > 1% of price
            score -= 0.1
        
        # Factor 3: Volume consistency (if available)
        volumes = [candle.volume for candle in pattern.candles]
        if volumes and len(set(volumes)) > 1:  # Volume variation exists
            avg_volume = sum(volumes) / len(volumes)
            volume_variation = max(volumes) / avg_volume if avg_volume > 0 else 1
            if volume_variation > 3.0:  # High volume variation
                score -= 0.1
        
        # Factor 4: Time of day (consolidations during market hours are better)
        market_start = settings.trading.trading_start_time_obj
        market_end = settings.trading.trading_end_time_obj
        
        pattern_time = pattern.start_time.time()
        if market_start <= pattern_time <= market_end:
            score += 0.1
        
        return max(0.0, min(1.0, score))  # Clamp between 0 and 1
    
    def detect_consolidation_pattern(self, candles: List[CandleDataSchema]) -> Optional[ConsolidationPattern]:
        """Detect consolidation pattern in candle sequence"""
        if len(candles) < self.required_candles:
            return None
        
        # Take the last N candles for analysis
        analysis_candles = candles[-self.required_candles:]
        
        # Validate candle sequence
        if not self.validate_candle_sequence(analysis_candles):
            return None
        
        # Check body size criteria
        meets_criteria, avg_body_size = self.check_body_size_criteria(analysis_candles)
        if not meets_criteria:
            return None
        
        # Calculate consolidation box
        box_high, box_low = self.calculate_consolidation_box(analysis_candles)
        
        # Create pattern object
        pattern = ConsolidationPattern(
            symbol=analysis_candles[0].symbol,
            candles=analysis_candles,
            start_time=analysis_candles[0].timestamp,
            end_time=analysis_candles[-1].timestamp,
            high=box_high,
            low=box_low,
            avg_body_size_percent=avg_body_size,
            is_valid=True,
            confidence_score=0.0  # Will be calculated next
        )
        
        # Calculate confidence score
        pattern.confidence_score = self.calculate_confidence_score(pattern)
        
        # Validate confidence threshold
        if pattern.confidence_score < self.min_confidence:
            pattern.is_valid = False
            logger.debug(f"Low confidence consolidation pattern: {pattern.confidence_score:.2f}")
        
        return pattern
    
    def scan_for_patterns(self, candles: List[CandleDataSchema], 
                         window_size: int = 10) -> List[ConsolidationPattern]:
        """Scan candle data for multiple consolidation patterns"""
        patterns = []
        
        if len(candles) < self.required_candles:
            return patterns
        
        # Use sliding window to find patterns
        for i in range(len(candles) - self.required_candles + 1):
            window_candles = candles[i:i + window_size] if i + window_size <= len(candles) else candles[i:]
            
            pattern = self.detect_consolidation_pattern(window_candles)
            if pattern and pattern.is_valid:
                # Check for overlapping patterns
                if not self._is_overlapping_pattern(pattern, patterns):
                    patterns.append(pattern)
        
        return patterns
    
    def _is_overlapping_pattern(self, new_pattern: ConsolidationPattern, 
                              existing_patterns: List[ConsolidationPattern]) -> bool:
        """Check if pattern overlaps with existing patterns"""
        for existing in existing_patterns:
            # Check time overlap
            if (new_pattern.start_time <= existing.end_time and 
                new_pattern.end_time >= existing.start_time):
                return True
        
        return False

class PatternManager:
    """Manages consolidation pattern detection and storage"""
    
    def __init__(self):
        self.detector = ConsolidationDetector()
        self.active_patterns: Dict[str, List[ConsolidationPattern]] = {}
        self.pattern_history: Dict[str, List[ConsolidationPattern]] = {}
    
    async def detect_patterns_for_symbol(self, symbol: str, 
                                       lookback_minutes: int = 60) -> List[ConsolidationPattern]:
        """Detect consolidation patterns for a specific symbol"""
        try:
            # Get recent candle data
            end_time = datetime.now()
            start_time = end_time - timedelta(minutes=lookback_minutes)
            
            candles = await db_service.get_candles_in_range(symbol, start_time, end_time)
            
            if len(candles) < self.detector.required_candles:
                logger.debug(f"Insufficient candle data for {symbol}: {len(candles)} candles")
                return []
            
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
            
            # Detect patterns
            patterns = self.detector.scan_for_patterns(candle_schemas)
            
            # Update active patterns
            self.active_patterns[symbol] = [p for p in patterns if p.is_valid]
            
            logger.info(f"Detected {len(patterns)} consolidation patterns for {symbol}")
            return patterns
        
        except Exception as e:
            logger.error(f"Pattern detection failed for {symbol}", error=str(e))
            return []
    
    async def detect_current_consolidation(self, symbol: str) -> Optional[ConsolidationPattern]:
        """Detect current consolidation pattern (most recent)"""
        try:
            # Get recent candles for analysis
            recent_candles = await db_service.get_recent_candles(symbol, limit=10)
            
            if len(recent_candles) < self.detector.required_candles:
                return None
            
            # Convert to schemas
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
            
            # Detect pattern in most recent candles
            pattern = self.detector.detect_consolidation_pattern(candle_schemas)
            
            if pattern and pattern.is_valid:
                logger.info(f"Current consolidation detected for {symbol}: confidence {pattern.confidence_score:.2f}")
                return pattern
            
            return None
        
        except Exception as e:
            logger.error(f"Current consolidation detection failed for {symbol}", error=str(e))
            return None
    
    async def store_consolidation_pattern(self, pattern: ConsolidationPattern) -> Optional[int]:
        """Store consolidation pattern in database"""
        try:
            box_data = {
                "symbol": pattern.symbol,
                "start_time": pattern.start_time,
                "end_time": pattern.end_time,
                "high": pattern.high,
                "low": pattern.low,
                "candle_count": len(pattern.candles),
                "avg_body_size_percent": pattern.avg_body_size_percent
            }
            
            box = await db_service.store_consolidation_box(box_data)
            
            if box:
                logger.info(f"Stored consolidation pattern for {pattern.symbol}: ID {box.id}")
                return box.id
            
            return None
        
        except Exception as e:
            logger.error(f"Failed to store consolidation pattern for {pattern.symbol}", error=str(e))
            return None
    
    async def get_active_consolidations(self, symbol: str = None) -> Dict[str, List[ConsolidationPattern]]:
        """Get active consolidation patterns"""
        if symbol:
            return {symbol: self.active_patterns.get(symbol, [])}
        
        return self.active_patterns.copy()
    
    async def scan_all_symbols(self, symbols: List[str]) -> Dict[str, List[ConsolidationPattern]]:
        """Scan all symbols for consolidation patterns"""
        results = {}
        
        # Process symbols in batches to avoid overwhelming the system
        batch_size = 5
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            batch_tasks = []
            
            for symbol in batch:
                task = self.detect_patterns_for_symbol(symbol)
                batch_tasks.append(task)
            
            # Wait for batch to complete
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            # Process results
            for j, result in enumerate(batch_results):
                symbol = batch[j]
                if isinstance(result, Exception):
                    logger.error(f"Pattern scan failed for {symbol}", error=str(result))
                    results[symbol] = []
                else:
                    results[symbol] = result
                    
                    # Store valid patterns in database
                    for pattern in result:
                        if pattern.is_valid:
                            await self.store_consolidation_pattern(pattern)
            
            # Small delay between batches
            await asyncio.sleep(1)
        
        return results
    
    async def validate_pattern_breakout(self, pattern: ConsolidationPattern, 
                                      current_price: float) -> Dict[str, Any]:
        """Validate if current price breaks out of consolidation pattern"""
        try:
            breakout_info = {
                "symbol": pattern.symbol,
                "pattern_id": id(pattern),
                "current_price": current_price,
                "box_high": pattern.high,
                "box_low": pattern.low,
                "is_breakout": False,
                "breakout_direction": None,
                "breakout_strength": 0.0
            }
            
            # Check for breakout above box
            if current_price > pattern.high:
                breakout_info["is_breakout"] = True
                breakout_info["breakout_direction"] = "UP"
                breakout_info["breakout_strength"] = (current_price - pattern.high) / pattern.high * 100
            
            # Check for breakout below box
            elif current_price < pattern.low:
                breakout_info["is_breakout"] = True
                breakout_info["breakout_direction"] = "DOWN"
                breakout_info["breakout_strength"] = (pattern.low - current_price) / pattern.low * 100
            
            # Check if price is inside box
            else:
                breakout_info["inside_box"] = True
                breakout_info["distance_to_high"] = pattern.high - current_price
                breakout_info["distance_to_low"] = current_price - pattern.low
            
            return breakout_info
        
        except Exception as e:
            logger.error(f"Breakout validation failed for {pattern.symbol}", error=str(e))
            return {"error": str(e)}
    
    async def cleanup_old_patterns(self, max_age_hours: int = 24) -> int:
        """Clean up old consolidation patterns"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            cleaned_count = 0
            
            # Clean up active patterns
            for symbol in list(self.active_patterns.keys()):
                patterns = self.active_patterns[symbol]
                active_patterns = [p for p in patterns if p.end_time > cutoff_time]
                
                if len(active_patterns) != len(patterns):
                    cleaned_count += len(patterns) - len(active_patterns)
                    self.active_patterns[symbol] = active_patterns
                
                # Remove empty entries
                if not active_patterns:
                    del self.active_patterns[symbol]
            
            # Move old patterns to history
            for symbol, patterns in self.active_patterns.items():
                old_patterns = [p for p in patterns if p.end_time <= cutoff_time]
                if old_patterns:
                    if symbol not in self.pattern_history:
                        self.pattern_history[symbol] = []
                    self.pattern_history[symbol].extend(old_patterns)
            
            logger.info(f"Cleaned up {cleaned_count} old consolidation patterns")
            return cleaned_count
        
        except Exception as e:
            logger.error("Failed to cleanup old patterns", error=str(e))
            return 0
    
    def get_pattern_statistics(self) -> Dict[str, Any]:
        """Get consolidation pattern statistics"""
        total_active = sum(len(patterns) for patterns in self.active_patterns.values())
        total_history = sum(len(patterns) for patterns in self.pattern_history.values())
        
        # Calculate average confidence scores
        all_patterns = []
        for patterns in self.active_patterns.values():
            all_patterns.extend(patterns)
        
        avg_confidence = 0.0
        if all_patterns:
            avg_confidence = sum(p.confidence_score for p in all_patterns) / len(all_patterns)
        
        return {
            "active_patterns": total_active,
            "historical_patterns": total_history,
            "symbols_with_patterns": len(self.active_patterns),
            "average_confidence": avg_confidence,
            "timestamp": datetime.now()
        }

# Global pattern manager instance
pattern_manager = PatternManager()
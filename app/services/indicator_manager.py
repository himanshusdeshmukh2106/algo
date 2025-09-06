"""
Indicator Management Service for the NIFTY 50 Trading System

This module manages indicator calculations, caching, real-time updates,
and provides efficient access to indicator data for trading decisions.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from collections import defaultdict
import json
from dataclasses import dataclass, asdict

from app.core.config import settings
from app.core.logging import get_logger
from app.services.indicators import indicator_service, TechnicalIndicators
from app.database.operations import db_service
from app.models.schemas import CandleDataSchema

logger = get_logger(__name__)

@dataclass
class IndicatorValue:
    """Data class for indicator values with metadata"""
    symbol: str
    indicator_type: str
    value: float
    timestamp: datetime
    period: int
    confidence: float = 1.0  # Confidence level (0-1)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)
    
    def is_stale(self, max_age_seconds: int = 300) -> bool:
        """Check if indicator value is stale"""
        age = (datetime.now() - self.timestamp).total_seconds()
        return age > max_age_seconds

class IndicatorCache:
    """High-performance caching system for indicator values"""
    
    def __init__(self, max_size: int = 10000, ttl_seconds: int = 300):
        self.cache: Dict[str, IndicatorValue] = {}
        self.access_times: Dict[str, datetime] = {}
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
    
    def _generate_key(self, symbol: str, indicator_type: str, period: int) -> str:
        """Generate cache key"""
        return f"{symbol}_{indicator_type}_{period}"
    
    def get(self, symbol: str, indicator_type: str, period: int) -> Optional[IndicatorValue]:
        """Get indicator value from cache"""
        key = self._generate_key(symbol, indicator_type, period)
        
        if key in self.cache:
            indicator = self.cache[key]
            
            # Check if stale
            if indicator.is_stale(self.ttl_seconds):
                self.remove(symbol, indicator_type, period)
                return None
            
            # Update access time
            self.access_times[key] = datetime.now()
            return indicator
        
        return None
    
    def set(self, indicator: IndicatorValue) -> None:
        """Set indicator value in cache"""
        key = self._generate_key(indicator.symbol, indicator.indicator_type, indicator.period)
        
        # Check cache size and evict if necessary
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_oldest()
        
        self.cache[key] = indicator
        self.access_times[key] = datetime.now()
    
    def remove(self, symbol: str, indicator_type: str, period: int) -> bool:
        """Remove indicator from cache"""
        key = self._generate_key(symbol, indicator_type, period)
        
        if key in self.cache:
            del self.cache[key]
            del self.access_times[key]
            return True
        
        return False
    
    def _evict_oldest(self) -> None:
        """Evict oldest accessed item"""
        if not self.access_times:
            return
        
        oldest_key = min(self.access_times.keys(), key=lambda k: self.access_times[k])
        del self.cache[oldest_key]
        del self.access_times[oldest_key]
    
    def clear_symbol(self, symbol: str) -> int:
        """Clear all indicators for a symbol"""
        keys_to_remove = [key for key in self.cache.keys() if key.startswith(f"{symbol}_")]
        
        for key in keys_to_remove:
            del self.cache[key]
            del self.access_times[key]
        
        return len(keys_to_remove)
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        now = datetime.now()
        stale_count = 0
        
        for indicator in self.cache.values():
            if indicator.is_stale(self.ttl_seconds):
                stale_count += 1
        
        return {
            "total_items": len(self.cache),
            "stale_items": stale_count,
            "cache_hit_ratio": getattr(self, '_hit_count', 0) / max(getattr(self, '_total_requests', 1), 1),
            "memory_usage_mb": len(str(self.cache)) / (1024 * 1024)  # Rough estimate
        }

class IndicatorSubscriptionManager:
    """Manages real-time indicator subscriptions and updates"""
    
    def __init__(self):
        self.subscriptions: Dict[str, Set[str]] = defaultdict(set)  # symbol -> set of indicator types
        self.update_callbacks: List[callable] = []
        self.update_interval = 60  # seconds
        self.is_running = False
    
    def subscribe(self, symbol: str, indicator_types: List[str]) -> None:
        """Subscribe to indicator updates for a symbol"""
        for indicator_type in indicator_types:
            self.subscriptions[symbol].add(indicator_type)
        
        logger.info(f"Subscribed to {indicator_types} for {symbol}")
    
    def unsubscribe(self, symbol: str, indicator_types: List[str] = None) -> None:
        """Unsubscribe from indicator updates"""
        if indicator_types is None:
            # Remove all subscriptions for symbol
            if symbol in self.subscriptions:
                del self.subscriptions[symbol]
        else:
            # Remove specific indicator types
            for indicator_type in indicator_types:
                self.subscriptions[symbol].discard(indicator_type)
            
            # Clean up empty subscriptions
            if not self.subscriptions[symbol]:
                del self.subscriptions[symbol]
        
        logger.info(f"Unsubscribed from indicators for {symbol}")
    
    def add_update_callback(self, callback: callable) -> None:
        """Add callback for indicator updates"""
        self.update_callbacks.append(callback)
    
    async def start_updates(self) -> None:
        """Start real-time indicator updates"""
        if self.is_running:
            return
        
        self.is_running = True
        logger.info("Starting indicator subscription updates")
        
        try:
            while self.is_running:
                await self._update_subscribed_indicators()
                await asyncio.sleep(self.update_interval)
        
        except Exception as e:
            logger.error("Indicator subscription updates failed", error=str(e))
        finally:
            self.is_running = False
    
    def stop_updates(self) -> None:
        """Stop real-time indicator updates"""
        self.is_running = False
        logger.info("Stopping indicator subscription updates")
    
    async def _update_subscribed_indicators(self) -> None:
        """Update all subscribed indicators"""
        for symbol, indicator_types in self.subscriptions.items():
            try:
                for indicator_type in indicator_types:
                    if indicator_type == "ADX":
                        # Update ADX
                        adx_value = await indicator_service.calculate_and_store_adx(symbol, 14)
                        if adx_value is not None:
                            await self._notify_callbacks(symbol, "ADX", adx_value)
                    
                    # Add other indicator types as needed
                
                # Small delay between symbols
                await asyncio.sleep(0.1)
            
            except Exception as e:
                logger.error(f"Failed to update indicators for {symbol}", error=str(e))
    
    async def _notify_callbacks(self, symbol: str, indicator_type: str, value: float) -> None:
        """Notify all callbacks of indicator updates"""
        for callback in self.update_callbacks:
            try:
                await callback(symbol, indicator_type, value)
            except Exception as e:
                logger.error("Indicator callback failed", error=str(e))

class IndicatorManager:
    """Main indicator management service"""
    
    def __init__(self):
        self.cache = IndicatorCache()
        self.subscription_manager = IndicatorSubscriptionManager()
        self.calculator = TechnicalIndicators()
        self.update_tasks: Dict[str, asyncio.Task] = {}
    
    async def get_indicator(self, symbol: str, indicator_type: str, period: int = 14, 
                          force_refresh: bool = False) -> Optional[IndicatorValue]:
        """Get indicator value with caching"""
        try:
            # Check cache first (unless force refresh)
            if not force_refresh:
                cached_value = self.cache.get(symbol, indicator_type, period)
                if cached_value is not None:
                    return cached_value
            
            # Calculate new value
            if indicator_type == "ADX":
                value = await indicator_service.calculate_and_store_adx(symbol, period)
            else:
                # Get from database or calculate
                value = await db_service.get_latest_indicator_value(symbol, indicator_type, period)
            
            if value is not None:
                indicator = IndicatorValue(
                    symbol=symbol,
                    indicator_type=indicator_type,
                    value=value,
                    timestamp=datetime.now(),
                    period=period
                )
                
                # Cache the value
                self.cache.set(indicator)
                return indicator
            
            return None
        
        except Exception as e:
            logger.error(f"Failed to get indicator {indicator_type} for {symbol}", error=str(e))
            return None
    
    async def get_adx_for_trading(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get ADX value with trading interpretation"""
        try:
            adx_indicator = await self.get_indicator(symbol, "ADX", 14)
            
            if adx_indicator is None:
                return None
            
            # Get trading interpretation
            interpretation = indicator_service.get_adx_interpretation(adx_indicator.value)
            
            return {
                "symbol": symbol,
                "adx_value": adx_indicator.value,
                "timestamp": adx_indicator.timestamp,
                "interpretation": interpretation,
                "is_stale": adx_indicator.is_stale(300)  # 5 minutes
            }
        
        except Exception as e:
            logger.error(f"Failed to get ADX for trading: {symbol}", error=str(e))
            return None
    
    async def get_multiple_indicators(self, symbol: str, 
                                    indicator_types: List[str] = None) -> Dict[str, IndicatorValue]:
        """Get multiple indicators for a symbol"""
        if indicator_types is None:
            indicator_types = ["ADX", "RSI", "SMA", "EMA"]
        
        results = {}
        
        for indicator_type in indicator_types:
            try:
                period = 14 if indicator_type in ["ADX", "RSI"] else 20
                indicator = await self.get_indicator(symbol, indicator_type, period)
                
                if indicator is not None:
                    results[indicator_type] = indicator
            
            except Exception as e:
                logger.error(f"Failed to get {indicator_type} for {symbol}", error=str(e))
        
        return results
    
    async def update_indicators_batch(self, symbols: List[str], 
                                    indicator_types: List[str] = None) -> Dict[str, Dict[str, Any]]:
        """Update indicators for multiple symbols in batch"""
        if indicator_types is None:
            indicator_types = ["ADX"]
        
        results = {}
        
        # Process symbols in batches to avoid overwhelming the system
        batch_size = 10
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            batch_tasks = []
            
            for symbol in batch:
                task = self._update_symbol_indicators(symbol, indicator_types)
                batch_tasks.append(task)
            
            # Wait for batch to complete
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            # Process results
            for j, result in enumerate(batch_results):
                symbol = batch[j]
                if isinstance(result, Exception):
                    logger.error(f"Batch update failed for {symbol}", error=str(result))
                    results[symbol] = {"error": str(result)}
                else:
                    results[symbol] = result
            
            # Small delay between batches
            await asyncio.sleep(1)
        
        return results
    
    async def _update_symbol_indicators(self, symbol: str, indicator_types: List[str]) -> Dict[str, Any]:
        """Update indicators for a single symbol"""
        try:
            results = {}
            
            for indicator_type in indicator_types:
                if indicator_type == "ADX":
                    value = await indicator_service.calculate_and_store_adx(symbol, 14)
                    if value is not None:
                        results[indicator_type] = {
                            "value": value,
                            "timestamp": datetime.now(),
                            "interpretation": indicator_service.get_adx_interpretation(value)
                        }
                
                # Add other indicator types as needed
            
            return results
        
        except Exception as e:
            logger.error(f"Failed to update indicators for {symbol}", error=str(e))
            return {"error": str(e)}
    
    async def start_real_time_updates(self, symbols: List[str], 
                                    indicator_types: List[str] = None) -> None:
        """Start real-time indicator updates for symbols"""
        if indicator_types is None:
            indicator_types = ["ADX"]
        
        # Subscribe to updates
        for symbol in symbols:
            self.subscription_manager.subscribe(symbol, indicator_types)
        
        # Start update task if not already running
        if not self.subscription_manager.is_running:
            update_task = asyncio.create_task(self.subscription_manager.start_updates())
            self.update_tasks["subscription_updates"] = update_task
    
    def stop_real_time_updates(self) -> None:
        """Stop real-time indicator updates"""
        self.subscription_manager.stop_updates()
        
        # Cancel update tasks
        for task_name, task in self.update_tasks.items():
            if not task.done():
                task.cancel()
        
        self.update_tasks.clear()
    
    async def get_indicator_summary(self, symbols: List[str]) -> Dict[str, Any]:
        """Get indicator summary for multiple symbols"""
        summary = {
            "timestamp": datetime.now(),
            "symbols_count": len(symbols),
            "indicators": {},
            "cache_stats": self.cache.get_cache_stats()
        }
        
        # Get ADX for all symbols
        adx_tasks = [self.get_adx_for_trading(symbol) for symbol in symbols]
        adx_results = await asyncio.gather(*adx_tasks, return_exceptions=True)
        
        breakout_candidates = []
        reversal_candidates = []
        ignored_symbols = []
        
        for i, result in enumerate(adx_results):
            symbol = symbols[i]
            
            if isinstance(result, Exception):
                logger.error(f"Failed to get ADX summary for {symbol}", error=str(result))
                continue
            
            if result is None:
                continue
            
            adx_data = result
            interpretation = adx_data["interpretation"]
            
            summary["indicators"][symbol] = {
                "adx": adx_data["adx_value"],
                "action": interpretation["recommended_action"],
                "strength": interpretation["strength"]
            }
            
            # Categorize symbols
            if interpretation["breakout_suitable"]:
                breakout_candidates.append(symbol)
            elif interpretation["reversal_suitable"]:
                reversal_candidates.append(symbol)
            else:
                ignored_symbols.append(symbol)
        
        summary["trading_candidates"] = {
            "breakout": breakout_candidates,
            "reversal": reversal_candidates,
            "ignored": ignored_symbols
        }
        
        return summary
    
    async def cleanup_stale_cache(self) -> int:
        """Clean up stale cache entries"""
        stale_count = 0
        keys_to_remove = []
        
        for key, indicator in self.cache.cache.items():
            if indicator.is_stale(self.cache.ttl_seconds):
                keys_to_remove.append(key)
                stale_count += 1
        
        for key in keys_to_remove:
            del self.cache.cache[key]
            if key in self.cache.access_times:
                del self.cache.access_times[key]
        
        if stale_count > 0:
            logger.info(f"Cleaned up {stale_count} stale cache entries")
        
        return stale_count
    
    async def export_indicator_data(self, symbol: str, days: int = 7) -> Dict[str, Any]:
        """Export indicator data for analysis"""
        try:
            # This would require custom database queries
            # For now, return current indicator values
            indicators = await self.get_multiple_indicators(symbol)
            
            export_data = {
                "symbol": symbol,
                "export_timestamp": datetime.now(),
                "period_days": days,
                "current_indicators": {}
            }
            
            for indicator_type, indicator in indicators.items():
                export_data["current_indicators"][indicator_type] = indicator.to_dict()
            
            return export_data
        
        except Exception as e:
            logger.error(f"Failed to export indicator data for {symbol}", error=str(e))
            return {"error": str(e)}

# Global indicator manager instance
indicator_manager = IndicatorManager()
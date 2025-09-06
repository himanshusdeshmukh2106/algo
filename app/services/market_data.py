"""
Market Data Service for the NIFTY 50 Trading System

This module handles fetching, validation, and caching of real-time and
historical market data exclusively through Zerodha Kite API.
"""

import asyncio
import time
from datetime import datetime
from typing import List, Dict, Optional, Any

from app.core.config import settings
from app.core.logging import get_logger, log_exception, ErrorHandler
from app.models.schemas import CandleDataSchema
from app.database.operations import db_service

logger = get_logger(__name__)

class MarketDataProvider:
    """Base class for market data providers"""
    
    async def fetch_live_data(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch live market data for symbols"""
        raise NotImplementedError
    
    async def fetch_historical_data(self, symbol: str, periods: int) -> List[Dict[str, Any]]:
        """Fetch historical candle data"""
        raise NotImplementedError
    
    async def validate_connection(self) -> bool:
        """Validate API connection"""
        raise NotImplementedError

class MarketDataService:
    """Market data service exclusively for Zerodha integration"""
    
    def __init__(self):
        # This service is deprecated - use zerodha_market_data_service directly
        self.cache = {}
        self.cache_ttl = 60  # 1 minute cache
        self.error_handler = ErrorHandler(logger, "MarketDataService")
        logger.warning("MarketDataService is deprecated - use zerodha_market_data_service directly")
    
    async def fetch_live_data(self, symbols: List[str]) -> Dict[str, CandleDataSchema]:
        """Deprecated: Use zerodha_market_data_service directly"""
        logger.error("MarketDataService.fetch_live_data is deprecated - use zerodha_market_data_service.fetch_live_data")
        return {}
    
    async def get_historical_data(self, symbol: str, periods: int) -> List[CandleDataSchema]:
        """Deprecated: Use zerodha_market_data_service directly"""
        logger.error("MarketDataService.get_historical_data is deprecated - use zerodha_market_data_service.fetch_historical_data")
        return []
    
    def _validate_candle_data(self, candle: CandleDataSchema) -> bool:
        """Validate candle data for business logic"""
        # Check for reasonable price ranges
        if candle.close <= 0 or candle.high <= 0 or candle.low <= 0 or candle.open <= 0:
            return False
        
        # Check OHLC relationships
        if candle.high < max(candle.open, candle.close):
            return False
        
        if candle.low > min(candle.open, candle.close):
            return False
        
        # Check for extreme price movements (>20% in 1 minute)
        max_change = max(abs(candle.high - candle.low) / candle.open,
                        abs(candle.close - candle.open) / candle.open)
        
        if max_change > 0.20:  # 20% threshold
            logger.warning(f"Extreme price movement detected for {candle.symbol}: {max_change:.2%}")
            return False
        
        # Check timestamp is recent (within last 5 minutes)
        time_diff = abs((datetime.now() - candle.timestamp).total_seconds())
        if time_diff > 300:  # 5 minutes
            logger.warning(f"Stale data detected for {candle.symbol}: {time_diff}s old")
            return False
        
        return True
    
    def _update_cache(self, symbol: str, candle: CandleDataSchema):
        """Update cache with new candle data"""
        self.cache[symbol] = {
            "data": candle,
            "timestamp": time.time()
        }
    
    def get_cached_data(self, symbol: str) -> Optional[CandleDataSchema]:
        """Get cached data if still valid"""
        if symbol in self.cache:
            cache_entry = self.cache[symbol]
            if time.time() - cache_entry["timestamp"] < self.cache_ttl:
                return cache_entry["data"]
        return None
    
    async def store_market_data(self, candles: List[CandleDataSchema]) -> int:
        """Store market data to database"""
        try:
            candle_dicts = []
            for candle in candles:
                candle_dict = candle.dict()
                candle_dicts.append(candle_dict)
            
            count = await db_service.store_candle_data(candle_dicts)
            logger.info(f"Stored {count} candle records to database")
            return count
        
        except Exception as e:
            logger.error("Failed to store market data", error=str(e))
            return 0

# Global market data service instance (DEPRECATED)
market_data_service = MarketDataService()

# DEPRECATED: Use zerodha_market_data_service directly instead
def set_zerodha_provider(zerodha_market_data_service):
    """DEPRECATED: This function is no longer needed"""
    logger.warning("set_zerodha_provider is deprecated - use zerodha_market_data_service directly")
    logger.info("Market data should be accessed via zerodha_market_data_service directly")
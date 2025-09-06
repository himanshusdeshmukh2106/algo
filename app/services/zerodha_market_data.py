"""
Zerodha Market Data Provider for the NIFTY 50 Trading System

This module provides market data integration with Zerodha Kite API,
replacing mock data with real-time market data from Zerodha.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from decimal import Decimal

from app.services.market_data import MarketDataProvider
from app.services.zerodha_client import ZerodhaKiteClient, get_zerodha_client
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity,
    with_retry, RetryConfig, safe_execute_async
)
from app.core.config import settings

logger = get_logger(__name__)

# Zerodha market data retry configuration
ZERODHA_MARKET_DATA_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=1.0,
    max_delay=5.0,
    exponential_base=2.0
)

class ZerodhaMarketDataProvider(MarketDataProvider):
    """Zerodha Kite API market data provider with comprehensive error handling"""
    
    def __init__(self, zerodha_client: ZerodhaKiteClient):
        self.zerodha_client = zerodha_client
        self.error_handler = ErrorHandler(logger, "ZerodhaMarketDataProvider")
        
        # Symbol validation cache (keep this for efficiency)
        self.valid_symbols_cache = set()
        self.invalid_symbols_cache = set()
        
    async def validate_connection(self) -> bool:
        """Validate Zerodha API connection"""
        try:
            return await self.zerodha_client.validate_session()
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
                "ZerodhaMarketDataProvider", "validate_connection"
            )
            return False
    
    async def fetch_live_data(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch live market data from Zerodha Kite API for all NIFTY 50 stocks"""
        
        async def _fetch_operation():
            # Use all NIFTY 50 symbols if none specified
            target_symbols = symbols
            if not target_symbols:
                from app.core.config import settings
                target_symbols = settings.nifty50_symbols_list
            
            # Validate symbols first
            valid_symbols = await self._validate_symbols(target_symbols)
            
            if not valid_symbols:
                logger.warning("No valid NIFTY 50 symbols found", symbols=target_symbols)
                return {}
            
            with PerformanceMonitor(logger, "zerodha_fetch_live_data") as monitor:
                # Get quotes from Zerodha for all valid NIFTY 50 stocks
                quotes = await self.zerodha_client.get_quote(valid_symbols)
                
                # Convert to our standard format
                market_data = {}
                for symbol, quote_data in quotes.items():
                    try:
                        # Calculate body size percentage for consolidation detection
                        body_size_percent = self._calculate_body_size_percent(quote_data)
                        
                        formatted_data = {
                            "symbol": symbol,
                            "timestamp": quote_data.get("timestamp", datetime.now()),
                            "open": float(quote_data.get("open", 0)),
                            "high": float(quote_data.get("high", 0)),
                            "low": float(quote_data.get("low", 0)),
                            "close": float(quote_data.get("close", 0)),
                            "volume": int(quote_data.get("volume", 0)),
                            "last_price": float(quote_data.get("last_price", 0)),
                            "change": float(quote_data.get("change", 0)),
                            "change_percent": float(quote_data.get("change_percent", 0)),
                            "body_size_percent": body_size_percent,
                            "data_type": "realtime_ohlc",
                            "source": "zerodha_kite"
                        }
                        
                        market_data[symbol] = formatted_data
                    
                    except (ValueError, KeyError) as e:
                        logger.warning("Failed to format market data", 
                                     symbol=symbol, error=str(e))
                        continue
                
                monitor.add_context(
                    requested_symbols=len(target_symbols),
                    valid_symbols=len(valid_symbols),
                    successful_fetches=len(market_data)
                )
                
                logger.info("Fetched live market data for NIFTY 50", 
                          symbols_count=len(market_data),
                          symbols=list(market_data.keys()))
                
                return market_data
        
        try:
            return await with_retry(_fetch_operation, ZERODHA_MARKET_DATA_RETRY_CONFIG)
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaMarketDataProvider", "fetch_live_data",
                {"symbols": symbols}
            )
            
            # Return empty data on error (no cache fallback)
            return {}
    
    async def fetch_all_nifty50_data(self) -> Dict[str, Dict[str, Any]]:
        """Fetch real-time data for all NIFTY 50 stocks efficiently"""
        try:
            from app.core.config import settings
            nifty50_symbols = settings.nifty50_symbols_list
            
            logger.info(f"Fetching real-time data for all {len(nifty50_symbols)} NIFTY 50 stocks")
            
            # Fetch data for all NIFTY 50 stocks
            market_data = await self.fetch_live_data(nifty50_symbols)
            
            if market_data:
                logger.info(f"Successfully fetched real-time data for {len(market_data)} NIFTY 50 stocks")
            else:
                logger.warning("No real-time data received for NIFTY 50 stocks")
            
            return market_data
            
        except Exception as e:
            self.error_handler.handle_error(e, "fetch_all_nifty50_data")
            return {}
    

    
    async def fetch_historical_data(self, symbol: str, periods: int) -> List[Dict[str, Any]]:
        """Fetch historical candle data from Zerodha Kite API"""
        
        async def _fetch_historical_operation():
            # Calculate date range
            to_date = datetime.now()
            from_date = to_date - timedelta(minutes=periods + 10)  # Extra buffer
            
            logger.info(f"Fetching historical data for {symbol} from {from_date} to {to_date}")
            
            with PerformanceMonitor(logger, "zerodha_fetch_historical_data") as monitor:
                # Use the zerodha client directly instead of the provider
                from app.services.zerodha_client import get_zerodha_client
                zerodha_client = get_zerodha_client()
                
                if zerodha_client:
                    candles = await zerodha_client.get_historical_data(
                        symbol, from_date, to_date, "minute"
                    )
                else:
                    logger.error("Zerodha client not available")
                    return []
                
                # Limit to requested periods
                if len(candles) > periods:
                    candles = candles[-periods:]
                
                # Add body size calculation for each candle
                for candle in candles:
                    candle["body_size_percent"] = self._calculate_body_size_percent(candle)
                
                monitor.add_context(
                    symbol=symbol,
                    requested_periods=periods,
                    fetched_candles=len(candles)
                )
                
                logger.info("Fetched historical data", 
                          symbol=symbol, 
                          candles_count=len(candles),
                          periods=periods)
                
                return candles
        
        try:
            return await with_retry(_fetch_historical_operation, ZERODHA_MARKET_DATA_RETRY_CONFIG)
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaMarketDataProvider", "fetch_historical_data",
                {"symbol": symbol, "periods": periods}
            )
            return []
    
    async def _validate_symbols(self, symbols: List[str]) -> List[str]:
        """Validate symbols against Zerodha instruments"""
        valid_symbols = []
        
        try:
            # Get instruments if not cached
            instruments = await self.zerodha_client.get_instruments()
            
            for symbol in symbols:
                # Check cache first
                if symbol in self.valid_symbols_cache:
                    valid_symbols.append(symbol)
                    continue
                
                if symbol in self.invalid_symbols_cache:
                    continue
                
                # Check if symbol exists in Zerodha mapping and instruments
                kite_symbol = self.zerodha_client.nifty50_symbol_mapping.get(symbol)
                
                if kite_symbol and kite_symbol in instruments:
                    self.valid_symbols_cache.add(symbol)
                    valid_symbols.append(symbol)
                    logger.debug("Symbol validated", symbol=symbol, kite_symbol=kite_symbol)
                else:
                    self.invalid_symbols_cache.add(symbol)
                    logger.warning("Invalid symbol", symbol=symbol)
        
        except Exception as e:
            self.error_handler.handle_error(e, "_validate_symbols")
            # If validation fails, assume all symbols are valid to avoid blocking
            valid_symbols = symbols
        
        return valid_symbols
    
    def _calculate_body_size_percent(self, candle_data: Dict[str, Any]) -> float:
        """Calculate body size percentage for consolidation detection"""
        try:
            open_price = float(candle_data.get("open", 0))
            close_price = float(candle_data.get("close", 0))
            high_price = float(candle_data.get("high", 0))
            low_price = float(candle_data.get("low", 0))
            
            if high_price <= low_price:
                return 0.0
            
            # Calculate body size as percentage of the total range
            body_size = abs(close_price - open_price)
            total_range = high_price - low_price
            
            if total_range > 0:
                body_size_percent = (body_size / total_range) * 100
                return round(body_size_percent, 4)
            
            return 0.0
        
        except (ValueError, ZeroDivisionError):
            return 0.0
    
    async def get_market_status(self) -> Dict[str, Any]:
        """Get market status information"""
        try:
            # Check if market is open based on current time
            now = datetime.now()
            current_time = now.time()
            
            # Indian market hours: 9:15 AM to 3:30 PM IST
            market_open = settings.trading.trading_start_time_obj
            market_close = settings.trading.market_close_time_obj
            
            is_market_open = market_open <= current_time <= market_close
            
            # Additional checks for weekends and holidays could be added here
            is_weekday = now.weekday() < 5  # Monday=0, Sunday=6
            
            market_status = {
                "is_open": is_market_open and is_weekday,
                "current_time": current_time.strftime("%H:%M:%S"),
                "market_open_time": market_open.strftime("%H:%M:%S"),
                "market_close_time": market_close.strftime("%H:%M:%S"),
                "is_weekday": is_weekday,
                "session_valid": await self.validate_connection()
            }
            
            return market_status
        
        except Exception as e:
            self.error_handler.handle_error(e, "get_market_status")
            return {
                "is_open": False,
                "current_time": "unknown",
                "session_valid": False,
                "error": str(e)
            }
    
    async def get_provider_info(self) -> Dict[str, Any]:
        """Get provider information and statistics"""
        try:
            connection_status = self.zerodha_client.get_connection_status()
            
            return {
                "provider": "Zerodha Kite API",
                "connection_status": connection_status,
                "valid_symbols_cache": len(self.valid_symbols_cache),
                "invalid_symbols_cache": len(self.invalid_symbols_cache)
            }
        
        except Exception as e:
            self.error_handler.handle_error(e, "get_provider_info")
            return {
                "provider": "Zerodha Kite API",
                "error": str(e)
            }


class ZerodhaMarketDataService:
    """Zerodha-only market data service without fallbacks"""
    
    def __init__(self):
        self.zerodha_provider: Optional[ZerodhaMarketDataProvider] = None
        self.error_handler = ErrorHandler(logger, "ZerodhaMarketDataService")
    
    def initialize_zerodha_provider(self, zerodha_client: ZerodhaKiteClient):
        """Initialize Zerodha market data provider"""
        self.zerodha_provider = ZerodhaMarketDataProvider(zerodha_client)
        logger.info("Zerodha market data provider initialized")
    
    async def fetch_live_data(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Fetch live data exclusively from Zerodha"""
        
        if not self.zerodha_provider:
            logger.error("Zerodha provider not initialized")
            return {}
        
        # Validate connection
        if not await self.zerodha_provider.validate_connection():
            logger.error("Zerodha connection validation failed")
            return {}
        
        try:
            data = await self.zerodha_provider.fetch_live_data(symbols)
            
            if data:
                logger.debug("Live data fetched from Zerodha", symbols_count=len(data))
                return data
            else:
                logger.warning("No data returned from Zerodha")
                return {}
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
                "ZerodhaMarketDataService", "fetch_live_data"
            )
            return {}
    
    async def fetch_historical_data(self, symbol: str, periods: int) -> List[Dict[str, Any]]:
        """Fetch historical data exclusively from Zerodha"""
        
        if not self.zerodha_provider:
            logger.error("Zerodha provider not initialized")
            return []
        
        # Validate connection
        if not await self.zerodha_provider.validate_connection():
            logger.error("Zerodha connection validation failed")
            return []
        
        try:
            data = await self.zerodha_provider.fetch_historical_data(symbol, periods)
            
            if data:
                logger.debug("Historical data fetched from Zerodha", 
                           symbol=symbol, periods=len(data))
                return data
            else:
                logger.warning(f"No historical data returned from Zerodha for {symbol}")
                return []
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
                "ZerodhaMarketDataService", "fetch_historical_data",
                {"symbol": symbol, "periods": periods}
            )
            return []
    
    async def fetch_all_nifty50_realtime(self) -> Dict[str, Dict[str, Any]]:
        """Fetch real-time data for all NIFTY 50 stocks efficiently"""
        
        if not self.zerodha_provider:
            logger.error("Zerodha provider not initialized for NIFTY 50 data")
            return {}
        
        try:
            logger.info("Fetching real-time data for all NIFTY 50 stocks")
            
            # Use the provider's optimized method
            market_data = await self.zerodha_provider.fetch_all_nifty50_data()
            
            if market_data:
                logger.info(f"Real-time data fetched for {len(market_data)} NIFTY 50 stocks", 
                          symbols=list(market_data.keys()))
            
            return market_data
            
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
                "ZerodhaMarketDataService", "fetch_all_nifty50_realtime"
            )
            return {}

    
    async def get_market_status(self) -> Dict[str, Any]:
        """Get market status exclusively from Zerodha"""
        status = {
            "timestamp": datetime.now().isoformat(),
            "zerodha_available": self.zerodha_provider is not None
        }
        
        if self.zerodha_provider:
            try:
                zerodha_status = await self.zerodha_provider.get_market_status()
                status.update(zerodha_status)
            except Exception as e:
                status["zerodha_error"] = str(e)
                logger.error("Failed to get market status from Zerodha", error=str(e))
        else:
            status["error"] = "Zerodha provider not available"
        
        return status
    
    async def get_service_info(self) -> Dict[str, Any]:
        """Get service information and statistics"""
        info = {
            "service": "ZerodhaMarketDataService",
            "zerodha_provider_available": self.zerodha_provider is not None,
            "timestamp": datetime.now().isoformat()
        }
        
        if self.zerodha_provider:
            try:
                provider_info = await self.zerodha_provider.get_provider_info()
                info["zerodha_provider_info"] = provider_info
            except Exception as e:
                info["zerodha_provider_error"] = str(e)
        
        return info

# Global Zerodha market data service
zerodha_market_data_service = ZerodhaMarketDataService()
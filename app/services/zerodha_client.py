"""
Zerodha Kite API Integration for the NIFTY 50 Trading System

This module provides comprehensive integration with Zerodha Kite API for
market data, order management, and portfolio operations with proper error handling.
"""

import asyncio
import aiohttp
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from decimal import Decimal
from enum import Enum
from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor, log_trading_event
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity,
    with_retry, RetryConfig, CircuitBreakerConfig, safe_execute_async
)
from app.models.schemas import CandleDataSchema

logger = get_logger(__name__)

# Zerodha API retry configuration
ZERODHA_RETRY_CONFIG = RetryConfig(
    max_attempts=3,
    base_delay=1.0,
    max_delay=10.0,
    exponential_base=2.0
)

class KiteOrderType(Enum):
    """Zerodha Kite order types"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"
    SL_M = "SL-M"

class KiteTransactionType(Enum):
    """Zerodha Kite transaction types"""
    BUY = "BUY"
    SELL = "SELL"

class KiteProductType(Enum):
    """Zerodha Kite product types"""
    MIS = "MIS"    # Intraday
    CNC = "CNC"    # Cash and Carry
    NRML = "NRML"  # Normal (for F&O)

class KiteOrderStatus(Enum):
    """Zerodha Kite order status"""
    COMPLETE = "COMPLETE"
    OPEN = "OPEN"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"

@dataclass
class ZerodhaCredentials:
    """Zerodha API credentials"""
    api_key: str
    api_secret: str
    access_token: str
    user_id: str

@dataclass
class KiteInstrument:
    """Zerodha instrument data"""
    instrument_token: int
    exchange_token: int
    tradingsymbol: str
    name: str
    last_price: float
    expiry: Optional[str] = None
    strike: Optional[float] = None
    tick_size: float = 0.05
    lot_size: int = 1
    instrument_type: str = "EQ"
    segment: str = "NSE"
    exchange: str = "NSE"

class ZerodhaKiteClient:
    """Enhanced Zerodha Kite API client with comprehensive error handling"""
    
    def __init__(self, credentials: ZerodhaCredentials):
        self.credentials = credentials
        self.base_url = "https://api.kite.trade"
        self.session: Optional[aiohttp.ClientSession] = None
        self.error_handler = ErrorHandler(logger, "ZerodhaKiteClient")
        self.instruments_cache: Dict[str, KiteInstrument] = {}
        self.last_instruments_update = None
        self.rate_limiter = asyncio.Semaphore(10)  # Rate limiting
        
        # Complete NIFTY 50 Symbol mapping (50 stocks + NIFTY 50 Index)
        self.nifty50_symbol_mapping = {
            "RELIANCE": "RELIANCE",
            "HDFCBANK": "HDFCBANK",
            "TCS": "TCS",
            "HCLTECH": "HCLTECH",
            "ICICIBANK": "ICICIBANK",
            "SBIN": "SBIN",
            "HINDUNILVR": "HINDUNILVR",
            "INFY": "INFY",
            "BHARTIARTL": "BHARTIARTL",
            "KOTAKBANK": "KOTAKBANK",
            "ITC": "ITC",
            "LT": "LT",
            "AXISBANK": "AXISBANK",
            "BAJFINANCE": "BAJFINANCE",
            "MARUTI": "MARUTI",
            "ASIANPAINT": "ASIANPAINT",
            "ONGC": "ONGC",
            "NESTLEIND": "NESTLEIND",
            "TATASTEEL": "TATASTEEL",
            "ULTRACEMCO": "ULTRACEMCO",
            "M&M": "M&M",
            "TITAN": "TITAN",
            "BAJAJAUTO": "BAJAJ-AUTO",
            "NTPC": "NTPC",
            "POWERGRID": "POWERGRID",
            "CIPLA": "CIPLA",
            "GRASIM": "GRASIM",
            "WIPRO": "WIPRO",
            "DRREDDY": "DRREDDY",
            "COALINDIA": "COALINDIA",
            "HDFCLIFE": "HDFCLIFE",
            "TATAMOTORS": "TATAMOTORS",
            "BRITANNIA": "BRITANNIA",
            "EICHERMOT": "EICHERMOT",
            "SHREECEM": "SHREECEM",
            "BAJAJFINSV": "BAJAJFINSV",
            "ADANIPORTS": "ADANIPORTS",
            "INDUSINDBK": "INDUSINDBK",
            "HEROMOTOCO": "HEROMOTOCO",
            "TECHM": "TECHM",
            "UPL": "UPL",
            "SUNPHARMA": "SUNPHARMA",
            "TATACONSUM": "TATACONSUM",
            "JSWSTEEL": "JSWSTEEL",
            "HINDALCO": "HINDALCO",
            "TATAPOWER": "TATAPOWER",
            "BPCL": "BPCL",
            "DIVISLAB": "DIVISLAB",
            "APOLLOHOSP": "APOLLOHOSP",
            "SBILIFE": "SBILIFE",
            "ADANIENT": "ADANIENT",
            "LTIM": "LTIM",
            "BAJAJ-AUTO": "BAJAJ-AUTO",
            "NIFTY 50": "NIFTY 50"  # NIFTY 50 Index
        }
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create HTTP session with proper headers"""
        if self.session is None or self.session.closed:
            headers = {
                "Authorization": f"token {self.credentials.api_key}:{self.credentials.access_token}",
                "X-Kite-Version": "3",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "NIFTY50-Trading-System/1.0"
            }
            
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(
                headers=headers,
                timeout=timeout
            )
        
        return self.session
    
    async def close(self):
        """Close the HTTP session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def validate_session(self) -> bool:
        """Validate Kite API session"""
        try:
            async with self.rate_limiter:
                session = await self._get_session()
                
                async with session.get(f"{self.base_url}/user/profile") as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.info("Zerodha session validated", user_id=data.get("data", {}).get("user_id"))
                        return True
                    else:
                        logger.error("Zerodha session validation failed", status=response.status)
                        return False
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
                "ZerodhaKiteClient", "validate_session"
            )
            return False
    
    async def get_instruments(self, exchange: str = "NSE") -> Dict[str, KiteInstrument]:
        """Get instruments list with caching"""
        try:
            # Check cache validity (update daily)
            if (self.last_instruments_update and 
                self.instruments_cache and 
                datetime.now() - self.last_instruments_update < timedelta(hours=6)):
                return self.instruments_cache
            
            async with self.rate_limiter:
                session = await self._get_session()
                
                with PerformanceMonitor(logger, "get_instruments") as monitor:
                    async with session.get(f"{self.base_url}/instruments/{exchange}") as response:
                        if response.status == 200:
                            csv_data = await response.text()
                            instruments = self._parse_instruments_csv(csv_data)
                            
                            # Cache the instruments
                            self.instruments_cache = instruments
                            self.last_instruments_update = datetime.now()
                            
                            monitor.add_context(instrument_count=len(instruments))
                            logger.info("Instruments updated", count=len(instruments), exchange=exchange)
                            
                            return instruments
                        else:
                            raise Exception(f"Failed to fetch instruments: {response.status}")
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_instruments"
            )
            return self.instruments_cache  # Return cached data on error
    
    def _parse_instruments_csv(self, csv_data: str) -> Dict[str, KiteInstrument]:
        """Parse instruments CSV data"""
        instruments = {}
        lines = csv_data.strip().split('\n')
        
        if len(lines) < 2:
            logger.warning("Empty or invalid CSV data received from Zerodha")
            return instruments
        
        # Log first few lines for debugging
        logger.info(f"CSV header: {lines[0][:200]}...")
        logger.info(f"Sample data: {lines[1][:200]}..." if len(lines) > 1 else "No data rows")
        
        # Skip header
        total_parsed = 0
        equity_instruments = 0
        nifty50_found = 0
        
        for line_num, line in enumerate(lines[1:], 1):
            parts = line.split(',')
            if len(parts) >= 12:
                try:
                    instrument = KiteInstrument(
                        instrument_token=int(parts[0]),
                        exchange_token=int(parts[1]),
                        tradingsymbol=parts[2],
                        name=parts[3],
                        last_price=float(parts[4]) if parts[4] else 0.0,
                        expiry=parts[5] if parts[5] else None,
                        strike=float(parts[6]) if parts[6] else None,
                        tick_size=float(parts[7]) if parts[7] else 0.05,
                        lot_size=int(parts[8]) if parts[8] else 1,
                        instrument_type=parts[9],
                        segment=parts[10],
                        exchange=parts[11]
                    )
                    
                    total_parsed += 1
                    
                    # Count equity instruments
                    if instrument.instrument_type == "EQ":
                        equity_instruments += 1
                        
                        # Only cache NIFTY 50 stocks for optimized performance
                        if instrument.tradingsymbol in self.nifty50_symbol_mapping.values():
                            instruments[instrument.tradingsymbol] = instrument
                            nifty50_found += 1
                            logger.debug(f"Found NIFTY 50 stock: {instrument.tradingsymbol}")
                    # Also cache NIFTY 50 Index which has segment INDICES
                    elif instrument.segment == "INDICES" and instrument.tradingsymbol == "NIFTY 50":
                        instruments[instrument.tradingsymbol] = instrument
                        nifty50_found += 1
                        logger.debug(f"Found NIFTY 50 Index: {instrument.tradingsymbol}")
                
                except (ValueError, IndexError) as e:
                    if line_num <= 5:  # Only log first few errors
                        logger.warning("Failed to parse instrument", line=line[:100], error=str(e))
                    continue
        
        logger.info(f"Parsed {total_parsed} total instruments, {equity_instruments} equity instruments, {nifty50_found} NIFTY 50 stocks")
        return instruments
    
    async def get_quote(self, symbols: List[str]) -> Dict[str, Dict[str, Any]]:
        """Get real-time quotes for symbols"""
        try:
            # Map symbols to Kite format
            kite_symbols = []
            for symbol in symbols:
                if symbol in self.nifty50_symbol_mapping:
                    kite_symbol = f"NSE:{self.nifty50_symbol_mapping[symbol]}"
                    kite_symbols.append(kite_symbol)
            
            if not kite_symbols:
                return {}
            
            async with self.rate_limiter:
                session = await self._get_session()
                
                # Create query string for multiple symbols
                symbol_params = "&".join([f"i={symbol}" for symbol in kite_symbols])
                url = f"{self.base_url}/quote?{symbol_params}"
                
                with PerformanceMonitor(logger, "get_quote") as monitor:
                    async with session.get(url) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            if data.get("status") == "success":
                                quotes = data.get("data", {})
                                
                                # Convert to our format
                                result = {}
                                for kite_symbol, quote_data in quotes.items():
                                    # Extract symbol name (remove NSE: prefix)
                                    symbol_name = kite_symbol.replace("NSE:", "")
                                    
                                    # Find our symbol name
                                    our_symbol = None
                                    for our_sym, kite_sym in self.nifty50_symbol_mapping.items():
                                        if kite_sym == symbol_name:
                                            our_symbol = our_sym
                                            break
                                    
                                    if our_symbol:
                                        result[our_symbol] = self._format_quote_data(quote_data)
                                
                                monitor.add_context(symbol_count=len(result))
                                return result
                        
                        else:
                            raise Exception(f"Quote request failed: {response.status}")
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_quote",
                {"symbols": symbols}
            )
            return {}
    
    def _format_quote_data(self, quote_data: Dict[str, Any]) -> Dict[str, Any]:
        """Format Kite quote data to OHLC format optimized for candlestick creation"""
        ohlc = quote_data.get("ohlc", {})
        
        # Focus on essential OHLC data for efficient candlestick rendering
        return {
            "symbol": quote_data.get("instrument_token"),
            "timestamp": datetime.now(),
            "open": float(ohlc.get("open", 0)),
            "high": float(ohlc.get("high", 0)),
            "low": float(ohlc.get("low", 0)),
            "close": float(quote_data.get("last_price", 0)),
            "volume": int(quote_data.get("volume", 0)),
            "last_price": float(quote_data.get("last_price", 0)),
            # Remove less critical data for performance
            "change": float(quote_data.get("net_change", 0)),
            "change_percent": float(quote_data.get("net_change", 0) / ohlc.get("close", 1) * 100) if ohlc.get("close") else 0,
            # Add candle-specific data
            "candle_ready": True,
            "data_type": "ohlc"
        }
    
    async def get_historical_data(self, 
                                symbol: str, 
                                from_date: datetime, 
                                to_date: datetime, 
                                interval: str = "minute") -> List[Dict[str, Any]]:
        """Get historical candle data"""
        try:
            # Get instrument token
            instruments = await self.get_instruments()
            kite_symbol = self.nifty50_symbol_mapping.get(symbol)
            
            if not kite_symbol or kite_symbol not in instruments:
                logger.warning("Symbol not found in instruments", symbol=symbol)
                return []
            
            instrument_token = instruments[kite_symbol].instrument_token
            
            async with self.rate_limiter:
                session = await self._get_session()
                
                # Format dates for Zerodha API
                from_date_str = from_date.strftime("%Y-%m-%d %H:%M:%S")
                to_date_str = to_date.strftime("%Y-%m-%d %H:%M:%S")
                
                params = {
                    "from": from_date_str,
                    "to": to_date_str,
                    "interval": interval
                }
                
                with PerformanceMonitor(logger, "get_historical_data") as monitor:
                    # Use the correct Zerodha API endpoint for historical data
                    url = f"{self.base_url}/instruments/historical/{instrument_token}/{interval}"
                    
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            if data.get("status") == "success":
                                candles = data.get("data", {}).get("candles", [])
                                
                                # Format candle data
                                formatted_candles = []
                                for candle in candles:
                                    if len(candle) >= 6:
                                        formatted_candle = {
                                            "symbol": symbol,
                                            "timestamp": datetime.fromisoformat(candle[0].replace("Z", "+00:00")),
                                            "open": float(candle[1]),
                                            "high": float(candle[2]),
                                            "low": float(candle[3]),
                                            "close": float(candle[4]),
                                            "volume": int(candle[5])
                                        }
                                        formatted_candles.append(formatted_candle)
                                
                                monitor.add_context(candle_count=len(formatted_candles))
                                return formatted_candles
                        
                        else:
                            error_text = await response.text()
                            logger.error(f"Historical data request failed: {response.status}", 
                                       status=response.status, 
                                       error_text=error_text)
                            raise Exception(f"Historical data request failed: {response.status}")
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_historical_data",
                {"symbol": symbol, "from_date": from_date, "to_date": to_date}
            )
            return []
    
    async def place_order(self,
                         symbol: str,
                         transaction_type: KiteTransactionType,
                         quantity: int,
                         order_type: KiteOrderType = KiteOrderType.MARKET,
                         product: KiteProductType = KiteProductType.MIS,
                         price: Optional[float] = None,
                         trigger_price: Optional[float] = None,
                         tag: Optional[str] = None) -> Optional[str]:
        """Place an order through Kite API"""
        try:
            # Get instrument details
            instruments = await self.get_instruments()
            kite_symbol = self.nifty50_symbol_mapping.get(symbol)
            
            if not kite_symbol or kite_symbol not in instruments:
                raise ValueError(f"Symbol {symbol} not found in instruments")
            
            # Prepare order data
            order_data = {
                "exchange": "NSE",
                "tradingsymbol": kite_symbol,
                "transaction_type": transaction_type.value,
                "quantity": str(quantity),
                "order_type": order_type.value,
                "product": product.value
            }
            
            # Add price for limit orders
            if order_type in [KiteOrderType.LIMIT, KiteOrderType.SL] and price:
                order_data["price"] = str(price)
            
            # Add trigger price for stop loss orders
            if order_type in [KiteOrderType.SL, KiteOrderType.SL_M] and trigger_price:
                order_data["trigger_price"] = str(trigger_price)
            
            # Add tag for tracking
            if tag:
                order_data["tag"] = tag
            
            async with self.rate_limiter:
                session = await self._get_session()
                
                with PerformanceMonitor(logger, "place_order") as monitor:
                    async with session.post(f"{self.base_url}/orders/regular", data=order_data) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            if data.get("status") == "success":
                                order_id = data.get("data", {}).get("order_id")
                                
                                log_trading_event(
                                    logger, "ORDER_PLACED",
                                    symbol, {
                                        "order_id": order_id,
                                        "transaction_type": transaction_type.value,
                                        "quantity": quantity,
                                        "order_type": order_type.value,
                                        "price": price,
                                        "trigger_price": trigger_price
                                    }
                                )
                                
                                monitor.add_context(order_id=order_id)
                                return order_id
                        
                        else:
                            error_data = await response.json()
                            raise Exception(f"Order placement failed: {error_data}")
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.HIGH,
                "ZerodhaKiteClient", "place_order",
                {
                    "symbol": symbol,
                    "transaction_type": transaction_type.value,
                    "quantity": quantity,
                    "order_type": order_type.value
                }
            )
            return None
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order"""
        try:
            async with self.rate_limiter:
                session = await self._get_session()
                
                async with session.delete(f"{self.base_url}/orders/regular/{order_id}") as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get("status") == "success":
                            log_trading_event(
                                logger, "ORDER_CANCELLED",
                                "UNKNOWN", {"order_id": order_id}
                            )
                            return True
                    
                    return False
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "cancel_order",
                {"order_id": order_id}
            )
            return False
    
    async def get_orders(self) -> List[Dict[str, Any]]:
        """Get all orders for the day"""
        try:
            async with self.rate_limiter:
                session = await self._get_session()
                
                async with session.get(f"{self.base_url}/orders") as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get("status") == "success":
                            return data.get("data", [])
                    
                    return []
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_orders"
            )
            return []
    
    async def get_positions(self) -> Dict[str, List[Dict[str, Any]]]:
        """Get all positions"""
        try:
            async with self.rate_limiter:
                session = await self._get_session()
                
                async with session.get(f"{self.base_url}/portfolio/positions") as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get("status") == "success":
                            return data.get("data", {"net": [], "day": []})
                    
                    return {"net": [], "day": []}
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_positions"
            )
            return {"net": [], "day": []}
    
    async def get_holdings(self) -> List[Dict[str, Any]]:
        """Get portfolio holdings"""
        try:
            async with self.rate_limiter:
                session = await self._get_session()
                
                async with session.get(f"{self.base_url}/portfolio/holdings") as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get("status") == "success":
                            return data.get("data", [])
                    
                    return []
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaKiteClient", "get_holdings"
            )
            return []
    
    def get_connection_status(self) -> Dict[str, Any]:
        """Get connection status information"""
        return {
            "connected": self.session is not None and not self.session.closed,
            "last_instruments_update": self.last_instruments_update.isoformat() if self.last_instruments_update else None,
            "cached_instruments": len(self.instruments_cache),
            "api_key": self.credentials.api_key[:8] + "..." if self.credentials.api_key else None,
            "user_id": self.credentials.user_id
        }

# Global Zerodha client (will be initialized with credentials)
zerodha_client: Optional[ZerodhaKiteClient] = None

def initialize_zerodha_client(credentials: ZerodhaCredentials) -> ZerodhaKiteClient:
    """Initialize global Zerodha client"""
    global zerodha_client
    zerodha_client = ZerodhaKiteClient(credentials)
    return zerodha_client

def get_zerodha_client() -> Optional[ZerodhaKiteClient]:
    """Get the global Zerodha client"""
    return zerodha_client
"""
Zerodha Historical Data Fetcher for backtesting
"""

import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any

from app.services.zerodha_client import get_zerodha_client
from app.models.schemas import CandleDataSchema
from app.core.logging import get_logger

logger = get_logger(__name__)

class ZerodhaHistoricalDataFetcher:
    """Fetches historical 1-minute candle data from Zerodha for backtesting"""
    
    def __init__(self):
        self.zerodha_client = get_zerodha_client()
    
    async def fetch_historical_data(self, symbol: str, start_date: datetime, end_date: datetime) -> List[CandleDataSchema]:
        """
        Fetch historical 1-minute candle data for a given symbol and date range
        
        Args:
            symbol: Stock symbol to fetch data for
            start_date: Start date for historical data
            end_date: End date for historical data
            
        Returns:
            List of CandleDataSchema objects
        """
        try:
            if not self.zerodha_client:
                logger.error("Zerodha client not initialized")
                return []
            
            # Fetch historical data from Zerodha
            raw_candles = await self.zerodha_client.get_historical_data(
                symbol, start_date, end_date, interval="minute"
            )
            
            # Convert to CandleDataSchema objects
            candles = []
            for candle_data in raw_candles:
                candle = CandleDataSchema(
                    symbol=candle_data["symbol"],
                    timestamp=candle_data["timestamp"],
                    open=candle_data["open"],
                    high=candle_data["high"],
                    low=candle_data["low"],
                    close=candle_data["close"],
                    volume=candle_data["volume"]
                )
                candles.append(candle)
            
            logger.info(f"Fetched {len(candles)} candles for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}", error=str(e))
            return []
    
    async def fetch_multiple_symbols_data(self, symbols: List[str], start_date: datetime, end_date: datetime) -> Dict[str, List[CandleDataSchema]]:
        """
        Fetch historical data for multiple symbols concurrently
        
        Args:
            symbols: List of stock symbols to fetch data for
            start_date: Start date for historical data
            end_date: End date for historical data
            
        Returns:
            Dictionary mapping symbols to lists of CandleDataSchema objects
        """
        try:
            # Fetch data for all symbols concurrently
            tasks = [
                self.fetch_historical_data(symbol, start_date, end_date)
                for symbol in symbols
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Build result dictionary
            data_dict = {}
            for symbol, result in zip(symbols, results):
                if isinstance(result, Exception):
                    logger.error(f"Error fetching data for {symbol}", error=str(result))
                    data_dict[symbol] = []
                else:
                    data_dict[symbol] = result
            
            return data_dict
            
        except Exception as e:
            logger.error("Error fetching data for multiple symbols", error=str(e))
            return {}
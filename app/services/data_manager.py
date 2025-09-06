"""
Data Management Service for the NIFTY 50 Trading System

This module handles historical data management, storage pipelines,
data integrity checks, and automated data collection processes.
Data is exclusively sourced from Zerodha Kite API.
"""

import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Set, Any
import pandas as pd
from collections import defaultdict

from app.core.config import settings
from app.core.logging import get_logger
from app.models.schemas import CandleDataSchema
from app.database.operations import db_service
from app.services.market_data import market_data_service

logger = get_logger(__name__)

class DataIntegrityChecker:
    """Handles data integrity validation and gap detection"""
    
    def __init__(self):
        self.expected_interval = timedelta(minutes=1)
    
    async def check_data_gaps(self, symbol: str, start_time: datetime, end_time: datetime) -> List[Dict[str, datetime]]:
        """Check for missing data gaps in the specified time range"""
        try:
            candles = await db_service.get_candles_in_range(symbol, start_time, end_time)
            
            if not candles:
                return [{"start": start_time, "end": end_time}]
            
            gaps = []
            candle_times = [candle.timestamp for candle in candles]
            candle_times.sort()
            
            # Check for gap at the beginning
            if candle_times[0] > start_time:
                gaps.append({"start": start_time, "end": candle_times[0] - self.expected_interval})
            
            # Check for gaps between candles
            for i in range(len(candle_times) - 1):
                current_time = candle_times[i]
                next_time = candle_times[i + 1]
                expected_next = current_time + self.expected_interval
                
                if next_time > expected_next:
                    gaps.append({"start": expected_next, "end": next_time - self.expected_interval})
            
            # Check for gap at the end
            if candle_times[-1] < end_time:
                gaps.append({"start": candle_times[-1] + self.expected_interval, "end": end_time})
            
            return gaps
        
        except Exception as e:
            logger.error(f"Failed to check data gaps for {symbol}", error=str(e))
            return []
    
    async def validate_candle_sequence(self, candles: List[CandleDataSchema]) -> Dict[str, List[str]]:
        """Validate sequence of candles for integrity issues"""
        issues = defaultdict(list)
        
        if len(candles) < 2:
            return dict(issues)
        
        sorted_candles = sorted(candles, key=lambda x: x.timestamp)
        
        for i in range(len(sorted_candles) - 1):
            current = sorted_candles[i]
            next_candle = sorted_candles[i + 1]
            
            # Check time sequence
            time_diff = next_candle.timestamp - current.timestamp
            if time_diff != self.expected_interval:
                issues["time_gaps"].append(f"Gap between {current.timestamp} and {next_candle.timestamp}")
            
            # Check for duplicate timestamps
            if time_diff == timedelta(0):
                issues["duplicates"].append(f"Duplicate timestamp: {current.timestamp}")
            
            # Check for extreme price jumps (>10% between consecutive candles)
            price_change = abs(next_candle.open - current.close) / current.close
            if price_change > 0.10:
                issues["price_jumps"].append(f"Large price jump: {price_change:.2%} at {next_candle.timestamp}")
        
        return dict(issues)
    
    async def detect_outliers(self, candles: List[CandleDataSchema]) -> List[CandleDataSchema]:
        """Detect outlier candles using statistical methods"""
        if len(candles) < 10:
            return []
        
        outliers = []
        
        # Convert to pandas for easier statistical analysis
        df = pd.DataFrame([{
            "timestamp": c.timestamp,
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume
        } for c in candles])
        
        # Calculate rolling statistics
        df["price_change"] = df["close"].pct_change()
        df["volume_change"] = df["volume"].pct_change()
        
        # Detect price outliers (beyond 3 standard deviations)
        price_mean = df["price_change"].mean()
        price_std = df["price_change"].std()
        price_threshold = 3 * price_std
        
        price_outliers = df[abs(df["price_change"] - price_mean) > price_threshold]
        
        # Detect volume outliers
        volume_mean = df["volume"].mean()
        volume_std = df["volume"].std()
        volume_threshold = 3 * volume_std
        
        volume_outliers = df[df["volume"] > volume_mean + volume_threshold]
        
        # Combine outliers
        outlier_indices = set(price_outliers.index) | set(volume_outliers.index)
        
        for idx in outlier_indices:
            if idx < len(candles):
                outliers.append(candles[idx])
        
        return outliers

class HistoricalDataManager:
    """Manages historical data collection and storage"""
    
    def __init__(self):
        self.integrity_checker = DataIntegrityChecker()
        self.collection_tasks = {}
        self.is_collecting = False
    
    async def initialize_historical_data(self, symbols: List[str], days: int = 30) -> Dict[str, int]:
        """Initialize historical data for symbols"""
        results = {}
        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)
        
        logger.info(f"Initializing historical data for {len(symbols)} symbols ({days} days)")
        
        for symbol in symbols:
            try:
                # Check existing data
                existing_candles = await db_service.get_candles_in_range(symbol, start_time, end_time)
                
                if existing_candles:
                    logger.info(f"Found {len(existing_candles)} existing candles for {symbol}")
                    results[symbol] = len(existing_candles)
                    continue
                
                # Fetch historical data
                periods = days * 24 * 60  # Total minutes
                historical_data = await market_data_service.get_historical_data(symbol, periods)
                
                if historical_data:
                    # Store data
                    count = await market_data_service.store_market_data(historical_data)
                    results[symbol] = count
                    logger.info(f"Initialized {count} historical candles for {symbol}")
                else:
                    results[symbol] = 0
                    logger.warning(f"No historical data available for {symbol}")
                
                # Small delay to avoid overwhelming the API
                await asyncio.sleep(0.1)
            
            except Exception as e:
                logger.error(f"Failed to initialize historical data for {symbol}", error=str(e))
                results[symbol] = 0
        
        return results
    
    async def fill_data_gaps(self, symbol: str, max_gap_hours: int = 24) -> int:
        """Fill missing data gaps for a symbol"""
        try:
            # Look for gaps in the last week
            end_time = datetime.now()
            start_time = end_time - timedelta(days=7)
            
            gaps = await self.integrity_checker.check_data_gaps(symbol, start_time, end_time)
            
            if not gaps:
                logger.info(f"No data gaps found for {symbol}")
                return 0
            
            total_filled = 0
            
            for gap in gaps:
                gap_duration = gap["end"] - gap["start"]
                
                # Skip very large gaps (might be weekends/holidays)
                if gap_duration.total_seconds() > max_gap_hours * 3600:
                    logger.info(f"Skipping large gap for {symbol}: {gap_duration}")
                    continue
                
                # Calculate periods needed
                periods = int(gap_duration.total_seconds() / 60)  # Minutes
                
                # Fetch data for the gap
                historical_data = await market_data_service.get_historical_data(symbol, periods)
                
                # Filter data to the gap period
                gap_data = [
                    candle for candle in historical_data
                    if gap["start"] <= candle.timestamp <= gap["end"]
                ]
                
                if gap_data:
                    count = await market_data_service.store_market_data(gap_data)
                    total_filled += count
                    logger.info(f"Filled {count} candles for {symbol} gap: {gap['start']} to {gap['end']}")
            
            return total_filled
        
        except Exception as e:
            logger.error(f"Failed to fill data gaps for {symbol}", error=str(e))
            return 0
    
    async def validate_data_integrity(self, symbol: str, days: int = 7) -> Dict[str, Any]:
        """Validate data integrity for a symbol"""
        try:
            end_time = datetime.now()
            start_time = end_time - timedelta(days=days)
            
            candles = await db_service.get_candles_in_range(symbol, start_time, end_time)
            
            if not candles:
                return {"status": "no_data", "candles_count": 0}
            
            # Convert to schema objects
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
            
            # Check for gaps
            gaps = await self.integrity_checker.check_data_gaps(symbol, start_time, end_time)
            
            # Validate sequence
            sequence_issues = await self.integrity_checker.validate_candle_sequence(candle_schemas)
            
            # Detect outliers
            outliers = await self.integrity_checker.detect_outliers(candle_schemas)
            
            return {
                "status": "validated",
                "candles_count": len(candles),
                "gaps_count": len(gaps),
                "gaps": gaps,
                "sequence_issues": sequence_issues,
                "outliers_count": len(outliers),
                "outliers": [{"timestamp": o.timestamp, "close": o.close} for o in outliers[:5]]  # First 5
            }
        
        except Exception as e:
            logger.error(f"Data integrity validation failed for {symbol}", error=str(e))
            return {"status": "error", "error": str(e)}
    
    async def cleanup_old_data(self, retention_days: int = None) -> Dict[str, int]:
        """Clean up old data based on retention policy"""
        if retention_days is None:
            retention_days = settings.CANDLE_DATA_RETENTION_DAYS
        
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        
        try:
            # This would require a custom database operation
            # For now, we'll log the intention
            logger.info(f"Would clean up candle data older than {cutoff_date}")
            
            # In a real implementation, you'd add a method to db_service
            # deleted_count = await db_service.delete_old_candles(cutoff_date)
            
            return {"deleted_candles": 0}  # Placeholder
        
        except Exception as e:
            logger.error("Failed to cleanup old data", error=str(e))
            return {"deleted_candles": 0}
    
    async def start_continuous_collection(self, symbols: List[str], interval_seconds: int = 60):
        """Start continuous data collection for symbols"""
        if self.is_collecting:
            logger.warning("Data collection already running")
            return
        
        self.is_collecting = True
        logger.info(f"Starting continuous data collection for {len(symbols)} symbols")
        
        try:
            while self.is_collecting:
                start_time = datetime.now()
                
                # Fetch live data for all symbols
                live_data = await market_data_service.fetch_live_data(symbols)
                
                if live_data:
                    # Store the data
                    candle_list = list(live_data.values())
                    await market_data_service.store_market_data(candle_list)
                    
                    logger.info(f"Collected data for {len(live_data)} symbols")
                
                # Calculate sleep time to maintain interval
                elapsed = (datetime.now() - start_time).total_seconds()
                sleep_time = max(0, interval_seconds - elapsed)
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
        
        except Exception as e:
            logger.error("Continuous data collection failed", error=str(e))
        finally:
            self.is_collecting = False
    
    def stop_continuous_collection(self):
        """Stop continuous data collection"""
        self.is_collecting = False
        logger.info("Stopping continuous data collection")
    
    async def get_data_statistics(self, symbols: List[str] = None) -> Dict[str, Any]:
        """Get data statistics for symbols"""
        if symbols is None:
            symbols = settings.nifty50_symbols_list
        
        stats = {
            "total_symbols": len(symbols),
            "symbols_with_data": 0,
            "total_candles": 0,
            "date_range": {"start": None, "end": None},
            "symbol_stats": {}
        }
        
        for symbol in symbols:
            try:
                # Get recent candles to check data availability
                recent_candles = await db_service.get_recent_candles(symbol, limit=1000)
                
                if recent_candles:
                    stats["symbols_with_data"] += 1
                    stats["total_candles"] += len(recent_candles)
                    
                    # Update date range
                    first_candle = recent_candles[0]
                    last_candle = recent_candles[-1]
                    
                    if stats["date_range"]["start"] is None or first_candle.timestamp < stats["date_range"]["start"]:
                        stats["date_range"]["start"] = first_candle.timestamp
                    
                    if stats["date_range"]["end"] is None or last_candle.timestamp > stats["date_range"]["end"]:
                        stats["date_range"]["end"] = last_candle.timestamp
                    
                    stats["symbol_stats"][symbol] = {
                        "candle_count": len(recent_candles),
                        "first_candle": first_candle.timestamp,
                        "last_candle": last_candle.timestamp,
                        "latest_price": float(last_candle.close)
                    }
                else:
                    stats["symbol_stats"][symbol] = {
                        "candle_count": 0,
                        "status": "no_data"
                    }
            
            except Exception as e:
                logger.error(f"Failed to get stats for {symbol}", error=str(e))
                stats["symbol_stats"][symbol] = {
                    "candle_count": 0,
                    "status": "error",
                    "error": str(e)
                }
        
        return stats

class DataPipeline:
    """Orchestrates data collection, validation, and storage"""
    
    def __init__(self):
        self.data_manager = HistoricalDataManager()
        self.pipeline_tasks = {}
    
    async def run_daily_pipeline(self, symbols: List[str]) -> Dict[str, Any]:
        """Run daily data pipeline tasks"""
        logger.info("Starting daily data pipeline")
        
        results = {
            "timestamp": datetime.now(),
            "symbols_processed": 0,
            "gaps_filled": 0,
            "integrity_issues": 0,
            "errors": []
        }
        
        for symbol in symbols:
            try:
                # Fill any data gaps
                gaps_filled = await self.data_manager.fill_data_gaps(symbol)
                results["gaps_filled"] += gaps_filled
                
                # Validate data integrity
                integrity_report = await self.data_manager.validate_data_integrity(symbol)
                
                if integrity_report.get("sequence_issues") or integrity_report.get("outliers_count", 0) > 0:
                    results["integrity_issues"] += 1
                
                results["symbols_processed"] += 1
                
                # Small delay between symbols
                await asyncio.sleep(0.1)
            
            except Exception as e:
                error_msg = f"Pipeline failed for {symbol}: {str(e)}"
                logger.error(error_msg)
                results["errors"].append(error_msg)
        
        # Cleanup old data
        cleanup_result = await self.data_manager.cleanup_old_data()
        results["cleanup"] = cleanup_result
        
        logger.info("Daily data pipeline completed", results=results)
        return results
    
    async def run_initialization_pipeline(self, symbols: List[str], days: int = 30) -> Dict[str, Any]:
        """Run initialization pipeline for new symbols"""
        logger.info(f"Starting initialization pipeline for {len(symbols)} symbols")
        
        # Initialize historical data
        init_results = await self.data_manager.initialize_historical_data(symbols, days)
        
        # Get data statistics
        stats = await self.data_manager.get_data_statistics(symbols)
        
        return {
            "initialization": init_results,
            "statistics": stats,
            "timestamp": datetime.now()
        }

# Global instances
data_manager = HistoricalDataManager()
data_pipeline = DataPipeline()
"""
Backtesting Engine for the NIFTY 50 Trading System
"""

import asyncio
from datetime import datetime, time, timedelta
from typing import List, Dict, Optional, Any
import copy

from app.backtesting.data_fetcher import ZerodhaHistoricalDataFetcher
from app.backtesting.trade_simulator import TradeSimulator
from app.backtesting.metrics import PerformanceMetricsCalculator
from app.backtesting.models import BacktestResult, TradeResult
from app.strategies.consolidation_breakout import ConsolidationBreakoutStrategy
from app.models.schemas import CandleDataSchema
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)

class BacktestingEngine:
    """Main orchestrator that simulates market conditions and manages the backtesting process"""
    
    def __init__(self):
        self.data_fetcher = ZerodhaHistoricalDataFetcher()
        self.trade_simulator = TradeSimulator()
        self.strategy = ConsolidationBreakoutStrategy()
        self.metrics_calculator = PerformanceMetricsCalculator()
        
        # Trading time window (9:18 AM to 10:30 AM)
        self.trading_start_time = settings.trading.trading_start_time_obj
        self.trading_end_time = settings.trading.trading_end_time_obj
    
    async def run_backtest(self, symbol: str, start_date: datetime, end_date: datetime) -> BacktestResult:
        """
        Execute the backtest for a given symbol and date range
        
        Args:
            symbol: Stock symbol to backtest
            start_date: Start date for backtest
            end_date: End date for backtest
            
        Returns:
            BacktestResult with performance metrics
        """
        try:
            logger.info(f"Starting backtest for {symbol}",
                       start_date=start_date.strftime("%Y-%m-%d"),
                       end_date=end_date.strftime("%Y-%m-%d"))
            
            # Reset trade simulator for new backtest
            self.trade_simulator.reset()
            
            # Fetch historical data
            candles = await self.data_fetcher.fetch_historical_data(symbol, start_date, end_date)
            
            if not candles:
                logger.warning(f"No historical data found for {symbol}")
                return BacktestResult(symbol=symbol, start_date=start_date, end_date=end_date)
            
            logger.info(f"Fetched {len(candles)} candles for backtesting")
            
            # Process each candle through the strategy
            for i, candle in enumerate(candles):
                # Check if we're in the active trading window
                if not self._is_trading_time(candle.timestamp.time()):
                    continue
                
                # Process up to 25 candles for ADX calculation
                lookback_window = min(25, i + 1)
                candles_to_process = candles[max(0, i - lookback_window + 1):i + 1]
                
                # Process candle through strategy
                await self.process_candle(symbol, candles_to_process, candle)
                
                # Update open positions with current price
                closed_positions = self.trade_simulator.update_positions(
                    symbol, candle.close, candle.timestamp
                )
                
                # Log progress every 100 candles
                if i % 100 == 0:
                    logger.info(f"Processed {i+1}/{len(candles)} candles for {symbol}")
            
            # Close any remaining open positions at the end
            self._close_remaining_positions(candles[-1] if candles else None)
            
            # Create backtest result
            backtest_result = BacktestResult(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                trades=self.trade_simulator.trade_history,
                initial_capital=self.trade_simulator.initial_capital
            )
            
            # Calculate performance metrics
            backtest_result = self.metrics_calculator.calculate_backtest_metrics(backtest_result)
            
            logger.info(f"Backtest completed for {symbol}",
                       total_trades=backtest_result.total_trades,
                       win_rate=f"{backtest_result.win_rate:.2f}%",
                       total_pnl=f"{backtest_result.total_pnl:.2f}")
            
            return backtest_result
            
        except Exception as e:
            logger.error(f"Error running backtest for {symbol}", error=str(e))
            return BacktestResult(symbol=symbol, start_date=start_date, end_date=end_date)
    
    async def run_multi_symbol_backtest(self, symbols: List[str], start_date: datetime, end_date: datetime) -> Dict[str, BacktestResult]:
        """
        Execute backtest for multiple symbols concurrently
        
        Args:
            symbols: List of stock symbols to backtest
            start_date: Start date for backtest
            end_date: End date for backtest
            
        Returns:
            Dictionary mapping symbols to BacktestResult objects
        """
        try:
            logger.info(f"Starting multi-symbol backtest for {len(symbols)} symbols")
            
            # Fetch data for all symbols
            symbol_data = await self.data_fetcher.fetch_multiple_symbols_data(symbols, start_date, end_date)
            
            # Run backtests concurrently
            tasks = []
            for symbol in symbols:
                if symbol in symbol_data and symbol_data[symbol]:
                    # Create a new engine instance for each symbol to avoid state conflicts
                    engine = BacktestingEngine()
                    task = engine.run_backtest(symbol, start_date, end_date)
                    tasks.append(task)
                else:
                    logger.warning(f"No data available for {symbol}, skipping backtest")
                    tasks.append(None)
            
            # Wait for all backtests to complete
            results = await asyncio.gather(*[t for t in tasks if t is not None], return_exceptions=True)
            
            # Build result dictionary
            backtest_results = {}
            result_index = 0
            for symbol, task in zip(symbols, tasks):
                if task is not None:
                    if isinstance(results[result_index], Exception):
                        logger.error(f"Error in backtest for {symbol}", error=str(results[result_index]))
                        backtest_results[symbol] = BacktestResult(symbol=symbol, start_date=start_date, end_date=end_date)
                    else:
                        backtest_results[symbol] = results[result_index]
                    result_index += 1
                else:
                    backtest_results[symbol] = BacktestResult(symbol=symbol, start_date=start_date, end_date=end_date)
            
            logger.info(f"Multi-symbol backtest completed for {len(backtest_results)} symbols")
            return backtest_results
            
        except Exception as e:
            logger.error("Error running multi-symbol backtest", error=str(e))
            return {}
    
    async def process_candle(self, symbol: str, historical_candles: List[CandleDataSchema], current_candle: CandleDataSchema):
        """
        Process a single candle through the strategy and execute trades
        
        Args:
            symbol: Stock symbol
            historical_candles: List of historical candles for ADX calculation
            current_candle: Current candle to process
        """
        try:
            # Add current candle to historical data
            candles_to_analyze = historical_candles.copy()
            
            # Analyze symbol with strategy
            signal = await self.strategy.analyze_symbol(symbol, candles_to_analyze)
            
            if signal:
                # Check if we already have an open position for this symbol
                existing_position = any(
                    pos.symbol == symbol and pos.status == "OPEN"
                    for pos in self.trade_simulator.open_positions
                )
                
                if not existing_position:
                    # Calculate position size (simple fixed size for now)
                    position_size = 1
                    
                    # Execute trade
                    self.trade_simulator.execute_trade(signal, position_size)
            
        except Exception as e:
            logger.error(f"Error processing candle for {symbol}", error=str(e))
    
    def _is_trading_time(self, candle_time: time) -> bool:
        """
        Check if the candle timestamp is within the active trading window (9:18-10:30 AM)
        
        Args:
            candle_time: Time to check
            
        Returns:
            True if within trading window, False otherwise
        """
        return self.trading_start_time <= candle_time <= self.trading_end_time
    
    def _close_remaining_positions(self, last_candle: Optional[CandleDataSchema]):
        """
        Close any remaining open positions at the end of backtest
        
        Args:
            last_candle: Last candle in the dataset
        """
        if not last_candle:
            return
        
        # Close all remaining positions at market price
        for position in self.trade_simulator.open_positions[:]:
            self.trade_simulator.update_positions(
                position.symbol, last_candle.close, last_candle.timestamp
            )
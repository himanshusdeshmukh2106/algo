"""
Performance Metrics Calculator for backtesting environment
"""

import math
from typing import List
from datetime import datetime

from app.backtesting.models import BacktestResult, TradeResult
from app.core.logging import get_logger

logger = get_logger(__name__)

class PerformanceMetricsCalculator:
    """Calculates various performance metrics based on executed trades"""
    
    @staticmethod
    def calculate_win_rate(trades: List[TradeResult]) -> float:
        """
        Calculate the percentage of winning trades
        
        Args:
            trades: List of executed trades
            
        Returns:
            Win rate as a percentage (0-100)
        """
        if not trades:
            return 0.0
        
        winning_trades = sum(1 for trade in trades if trade.pnl > 0)
        return (winning_trades / len(trades)) * 100
    
    @staticmethod
    def calculate_profit_factor(trades: List[TradeResult]) -> float:
        """
        Calculate profit factor (gross profits / gross losses)
        
        Args:
            trades: List of executed trades
            
        Returns:
            Profit factor (>= 0)
        """
        if not trades:
            return 0.0
        
        gross_profits = sum(trade.pnl for trade in trades if trade.pnl > 0)
        gross_losses = abs(sum(trade.pnl for trade in trades if trade.pnl < 0))
        
        if gross_losses == 0:
            return float('inf') if gross_profits > 0 else 0.0
        
        return gross_profits / gross_losses
    
    @staticmethod
    def calculate_sharpe_ratio(trades: List[TradeResult], risk_free_rate: float = 0.0) -> float:
        """
        Calculate Sharpe ratio of the strategy
        
        Args:
            trades: List of executed trades
            risk_free_rate: Risk-free rate (annualized)
            
        Returns:
            Sharpe ratio
        """
        if not trades:
            return 0.0
        
        # Calculate returns for each trade
        returns = [trade.pnl_percentage / 100 for trade in trades if trade.pnl_percentage != 0]
        
        if len(returns) < 2:
            return 0.0
        
        # Calculate mean return
        mean_return = sum(returns) / len(returns)
        
        # Calculate standard deviation
        variance = sum((r - mean_return) ** 2 for r in returns) / (len(returns) - 1)
        std_dev = math.sqrt(variance)
        
        if std_dev == 0:
            return 0.0
        
        # Calculate Sharpe ratio (annualized assuming 252 trading days)
        sharpe_ratio = (mean_return - risk_free_rate) / std_dev
        return sharpe_ratio * math.sqrt(252)
    
    @staticmethod
    def calculate_max_drawdown(equity_curve: List[float]) -> float:
        """
        Calculate maximum drawdown during the backtest period
        
        Args:
            equity_curve: List of equity values over time
            
        Returns:
            Maximum drawdown as a percentage
        """
        if not equity_curve:
            return 0.0
        
        peak = equity_curve[0]
        max_drawdown = 0.0
        
        for equity in equity_curve:
            if equity > peak:
                peak = equity
            else:
                drawdown = (peak - equity) / peak * 100
                max_drawdown = max(max_drawdown, drawdown)
        
        return max_drawdown
    
    @staticmethod
    def calculate_total_pnl(trades: List[TradeResult]) -> float:
        """
        Calculate total profit/loss
        
        Args:
            trades: List of executed trades
            
        Returns:
            Total PnL
        """
        return sum(trade.pnl for trade in trades)
    
    @staticmethod
    def generate_equity_curve(initial_capital: float, trades: List[TradeResult]) -> List[float]:
        """
        Generate equity curve over the backtest period
        
        Args:
            initial_capital: Starting capital
            trades: List of executed trades
            
        Returns:
            List of equity values over time
        """
        equity_curve = [initial_capital]
        current_equity = initial_capital
        
        for trade in trades:
            current_equity += trade.pnl
            equity_curve.append(current_equity)
        
        return equity_curve
    
    @staticmethod
    def calculate_backtest_metrics(backtest_result: BacktestResult) -> BacktestResult:
        """
        Calculate all performance metrics for a backtest result
        
        Args:
            backtest_result: Backtest result with trades
            
        Returns:
            Updated backtest result with calculated metrics
        """
        try:
            # Calculate basic metrics
            backtest_result.total_trades = len(backtest_result.trades)
            backtest_result.winning_trades = sum(1 for trade in backtest_result.trades if trade.pnl > 0)
            backtest_result.losing_trades = backtest_result.total_trades - backtest_result.winning_trades
            
            # Calculate win rate
            backtest_result.win_rate = PerformanceMetricsCalculator.calculate_win_rate(backtest_result.trades)
            
            # Calculate total PnL
            backtest_result.total_pnl = PerformanceMetricsCalculator.calculate_total_pnl(backtest_result.trades)
            
            # Calculate profit factor
            backtest_result.profit_factor = PerformanceMetricsCalculator.calculate_profit_factor(backtest_result.trades)
            
            # Generate equity curve
            backtest_result.equity_curve = PerformanceMetricsCalculator.generate_equity_curve(
                backtest_result.initial_capital, backtest_result.trades
            )
            
            # Calculate max drawdown
            backtest_result.max_drawdown = PerformanceMetricsCalculator.calculate_max_drawdown(backtest_result.equity_curve)
            
            # Calculate Sharpe ratio
            backtest_result.sharpe_ratio = PerformanceMetricsCalculator.calculate_sharpe_ratio(backtest_result.trades)
            
            # Calculate final capital
            backtest_result.final_capital = backtest_result.initial_capital + backtest_result.total_pnl
            
            return backtest_result
            
        except Exception as e:
            logger.error("Error calculating backtest metrics", error=str(e))
            return backtest_result
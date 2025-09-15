"""
Backtesting Reporter for generating detailed backtesting reports
"""

import json
from datetime import datetime
from typing import Dict, List, Any
import csv
import os

from app.backtesting.models import BacktestResult, TradeResult
from app.core.logging import get_logger

logger = get_logger(__name__)

class BacktestingReporter:
    """Generates backtesting reports and visualizations"""
    
    @staticmethod
    def generate_summary_report(backtest_result: BacktestResult) -> Dict[str, Any]:
        """
        Generate a summary report for a backtest result
        
        Args:
            backtest_result: Backtest result to report on
            
        Returns:
            Dictionary with summary statistics
        """
        try:
            summary = {
                "symbol": backtest_result.symbol,
                "start_date": backtest_result.start_date.isoformat(),
                "end_date": backtest_result.end_date.isoformat(),
                "total_trades": backtest_result.total_trades,
                "winning_trades": backtest_result.winning_trades,
                "losing_trades": backtest_result.losing_trades,
                "win_rate": round(backtest_result.win_rate, 2),
                "total_pnl": round(backtest_result.total_pnl, 2),
                "profit_factor": round(backtest_result.profit_factor, 2) if backtest_result.profit_factor != float('inf') else float('inf'),
                "max_drawdown": round(backtest_result.max_drawdown, 2),
                "sharpe_ratio": round(backtest_result.sharpe_ratio, 2),
                "initial_capital": backtest_result.initial_capital,
                "final_capital": round(backtest_result.final_capital, 2),
                "return_percentage": round(((backtest_result.final_capital - backtest_result.initial_capital) / backtest_result.initial_capital) * 100, 2)
            }
            
            return summary
            
        except Exception as e:
            logger.error("Error generating summary report", error=str(e))
            return {}
    
    @staticmethod
    def generate_detailed_report(backtest_result: BacktestResult) -> Dict[str, Any]:
        """
        Generate a detailed report for a backtest result
        
        Args:
            backtest_result: Backtest result to report on
            
        Returns:
            Dictionary with detailed statistics
        """
        try:
            summary = BacktestingReporter.generate_summary_report(backtest_result)
            
            # Add trade details
            trade_details = []
            for trade in backtest_result.trades:
                trade_details.append({
                    "entry_time": trade.entry_time.isoformat(),
                    "exit_time": trade.exit_time.isoformat(),
                    "entry_price": trade.entry_price,
                    "exit_price": trade.exit_price,
                    "direction": trade.direction.value,
                    "quantity": trade.quantity,
                    "pnl": round(trade.pnl, 2),
                    "pnl_percentage": round(trade.pnl_percentage, 2),
                    "status": trade.status
                })
            
            detailed_report = {
                "summary": summary,
                "trades": trade_details,
                "equity_curve": [round(equity, 2) for equity in backtest_result.equity_curve]
            }
            
            return detailed_report
            
        except Exception as e:
            logger.error("Error generating detailed report", error=str(e))
            return {}
    
    @staticmethod
    def save_report_to_json(report: Dict[str, Any], filename: str) -> bool:
        """
        Save report to JSON file
        
        Args:
            report: Report dictionary to save
            filename: Output filename
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(filename, 'w') as f:
                json.dump(report, f, indent=2)
            logger.info(f"Report saved to {filename}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving report to JSON", error=str(e))
            return False
    
    @staticmethod
    def save_report_to_csv(backtest_result: BacktestResult, filename: str) -> bool:
        """
        Save trade results to CSV file
        
        Args:
            backtest_result: Backtest result to save
            filename: Output filename
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(filename, 'w', newline='') as f:
                fieldnames = [
                    'symbol', 'entry_time', 'exit_time', 'entry_price', 'exit_price',
                    'direction', 'quantity', 'pnl', 'pnl_percentage', 'status'
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                
                writer.writeheader()
                for trade in backtest_result.trades:
                    writer.writerow({
                        'symbol': trade.symbol,
                        'entry_time': trade.entry_time.isoformat(),
                        'exit_time': trade.exit_time.isoformat(),
                        'entry_price': trade.entry_price,
                        'exit_price': trade.exit_price,
                        'direction': trade.direction.value,
                        'quantity': trade.quantity,
                        'pnl': round(trade.pnl, 2),
                        'pnl_percentage': round(trade.pnl_percentage, 2),
                        'status': trade.status
                    })
            
            logger.info(f"Trades saved to {filename}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving trades to CSV", error=str(e))
            return False
    
    @staticmethod
    def generate_multi_symbol_report(backtest_results: Dict[str, BacktestResult], output_dir: str = "reports") -> bool:
        """
        Generate a comprehensive report for multiple symbols
        
        Args:
            backtest_results: Dictionary of backtest results
            output_dir: Output directory for reports
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create output directory if it doesn't exist
            os.makedirs(output_dir, exist_ok=True)
            
            # Generate individual reports
            for symbol, result in backtest_results.items():
                # Generate detailed report
                detailed_report = BacktestingReporter.generate_detailed_report(result)
                
                # Save to JSON
                json_filename = os.path.join(output_dir, f"{symbol}_backtest_report.json")
                BacktestingReporter.save_report_to_json(detailed_report, json_filename)
                
                # Save trades to CSV
                csv_filename = os.path.join(output_dir, f"{symbol}_trades.csv")
                BacktestingReporter.save_report_to_csv(result, csv_filename)
            
            # Generate summary comparison
            summary_data = []
            for symbol, result in backtest_results.items():
                summary = BacktestingReporter.generate_summary_report(result)
                summary_data.append(summary)
            
            # Save summary to CSV
            summary_filename = os.path.join(output_dir, "backtest_summary.csv")
            if summary_data:
                with open(summary_filename, 'w', newline='') as f:
                    fieldnames = summary_data[0].keys()
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(summary_data)
            
            logger.info(f"Multi-symbol report generated in {output_dir}")
            return True
            
        except Exception as e:
            logger.error("Error generating multi-symbol report", error=str(e))
            return False
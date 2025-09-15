# NIFTY 50 Trading System - Backtesting Module

## Overview

The backtesting module provides comprehensive backtesting capabilities for the Consolidation Breakout Strategy implemented in the NIFTY 50 Automated Trading System. It simulates trading conditions by feeding historical stock price data from Zerodha to the strategy, tracking trades, and calculating performance metrics.

## Features

- **Historical Data Fetching**: Retrieves historical 1-minute candle data from Zerodha API
- **Strategy Integration**: Direct integration with the Consolidation Breakout Strategy
- **Trade Simulation**: Simulates trade execution with proper position management
- **Performance Metrics**: Calculates win rate, profit factor, Sharpe ratio, and maximum drawdown
- **Multi-Symbol Support**: Backtest multiple symbols concurrently
- **Detailed Reporting**: Generates comprehensive backtesting reports in JSON and CSV formats
- **Time-Based Filtering**: Processes trades only during the active trading window (9:18-10:30 AM)

## Architecture

The backtesting environment consists of several interconnected components:

1. **ZerodhaHistoricalDataFetcher**: Retrieves historical 1-minute candle data from Zerodha API
2. **BacktestingEngine**: Orchestrates the backtesting process and simulates market conditions
3. **TradeSimulator**: Simulates trade execution and tracks position performance
4. **PerformanceMetricsCalculator**: Calculates various performance metrics
5. **BacktestingReporter**: Generates detailed backtesting reports
6. **ConsolidationBreakoutStrategy**: The core trading strategy implementation

## Installation

The backtesting module is included as part of the main trading system. Ensure you have all dependencies installed:

```bash
pip install -r requirements.txt
```

## Usage

### Command Line Interface

Run backtests using the command-line script:

```bash
# Single symbol backtest
python scripts/backtest_strategy.py \
    --start-date 2023-01-01 \
    --end-date 2023-12-31 \
    --symbols RELIANCE

# Multi-symbol backtest
python scripts/backtest_strategy.py \
    --start-date 2023-01-01 \
    --end-date 2023-12-31 \
    --symbols RELIANCE,TCS,HDFCBANK

# All NIFTY 50 symbols
python scripts/backtest_strategy.py \
    --start-date 2023-01-01 \
    --end-date 2023-12-31 \
    --symbols all
```

### Programmatic Usage

```python
from app.backtesting.engine import BacktestingEngine
from app.backtesting.reporter import BacktestingReporter
from datetime import datetime

# Create backtesting engine
engine = BacktestingEngine()

# Run backtest
start_date = datetime(2023, 1, 1)
end_date = datetime(2023, 12, 31)
result = await engine.run_backtest("RELIANCE", start_date, end_date)

# Generate report
summary = BacktestingReporter.generate_summary_report(result)
print(f"Win Rate: {summary['win_rate']}%")
print(f"Total PnL: {summary['total_pnl']}")
```

## Output

The backtesting engine generates several types of output:

### Summary Statistics
- Total trades executed
- Win rate percentage
- Profit factor (gross profits / gross losses)
- Maximum drawdown
- Sharpe ratio
- Total profit/loss
- Return percentage

### Detailed Reports
- JSON reports with comprehensive statistics
- CSV files with trade-by-trade analysis
- Equity curve data

### Multi-Symbol Reports
- Individual reports for each symbol
- Summary comparison across all symbols
- Performance ranking

## Performance Metrics

The backtesting engine calculates the following performance metrics:

1. **Win Rate**: Percentage of winning trades
2. **Profit Factor**: Ratio of gross profits to gross losses
3. **Sharpe Ratio**: Risk-adjusted return measure
4. **Maximum Drawdown**: Largest peak-to-trough decline
5. **Total Return**: Cumulative strategy performance
6. **Average Trade Duration**: Typical holding period

## Configuration

The backtesting engine uses the same configuration as the main trading system, including:

- Trading time window (9:18 AM - 10:30 AM)
- Risk management parameters
- Strategy parameters (ADX thresholds, risk-reward ratio, etc.)

## Limitations

1. **Data Quality**: Backtest results depend on the quality and accuracy of historical data
2. **Market Conditions**: Past performance doesn't guarantee future results
3. **Execution Assumptions**: Assumes perfect execution at signal prices
4. **Slippage**: Doesn't account for market slippage or transaction costs

## Best Practices

1. **Sufficient Data**: Use at least 6-12 months of historical data for meaningful results
2. **Multiple Symbols**: Test across multiple symbols to validate strategy robustness
3. **Out-of-Sample Testing**: Reserve recent data for out-of-sample validation
4. **Parameter Optimization**: Use.walk-forward optimization for parameter tuning
5. **Risk Management**: Always validate risk management rules are properly implemented

## Example Output

```
Backtest Results for RELIANCE:
Total Trades: 24
Win Rate: 62.50%
Total PnL: ₹4,250.00
Profit Factor: 1.85
Max Drawdown: 8.25%
Sharpe Ratio: 1.42
Return: 4.25%
```

## Troubleshooting

### No Data Available
If you receive "No historical data found" errors:
- Verify Zerodha API credentials are properly configured
- Check the date range is within available historical data
- Ensure the symbol is part of NIFTY 50

### Performance Issues
For large backtests:
- Reduce the date range
- Test with fewer symbols
- Consider running during off-peak hours

## Contributing

To extend the backtesting capabilities:

1. Add new performance metrics in `metrics.py`
2. Implement additional strategy integrations
3. Add new reporting formats
4. Enhance trade simulation with slippage models
5. Add parameter optimization capabilities
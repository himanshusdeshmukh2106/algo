# Backtesting Engine

<cite>
**Referenced Files in This Document**   
- [engine.py](file://app/backtesting/engine.py)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py)
- [metrics.py](file://app/backtesting/metrics.py)
- [models.py](file://app/backtesting/models.py)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py)
- [config.py](file://app/core/config.py)
- [backtest_nifty50_index.py](file://scripts/backtest_nifty50_index.py)
- [reporter.py](file://app/backtesting/reporter.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Architecture Overview](#architecture-overview)
3. [Core Components](#core-components)
4. [Workflow and Event Processing](#workflow-and-event-processing)
5. [Configuration and Customization](#configuration-and-customization)
6. [Integration with Strategy Modules](#integration-with-strategy-modules)
7. [Performance Tracking and Reporting](#performance-tracking-and-reporting)
8. [Common Issues and Troubleshooting](#common-issues-and-troubleshooting)
9. [Performance Optimization](#performance-optimization)
10. [Conclusion](#conclusion)

## Introduction
The Backtesting Engine is a comprehensive system designed to simulate trading strategies using historical market data. It provides a controlled environment for evaluating the performance of trading algorithms without financial risk. The engine orchestrates data ingestion, event processing, trade simulation, and performance analysis through a modular architecture. Built with asynchronous capabilities, it efficiently processes minute-level candle data for multiple symbols simultaneously. The system is specifically configured for the NIFTY 50 trading strategy, focusing on the 9:18 AM to 10:30 AM trading window when consolidation breakout patterns are most effective. By integrating with Zerodha's historical data API, the engine ensures realistic market conditions for accurate strategy evaluation.

## Architecture Overview

```mermaid
graph TD
A[Backtesting Engine] --> B[Data Fetcher]
A --> C[Trade Simulator]
A --> D[Strategy Module]
A --> E[Metrics Calculator]
B --> F[Zerodha API]
C --> G[Position Management]
D --> H[Consolidation Breakout Strategy]
E --> I[Performance Metrics]
A --> J[Configuration]
J --> K[Trading Parameters]
A --> L[Reporter]
style A fill:#4B7BEC,stroke:#333
style B fill:#5CB85C,stroke:#333
style C fill:#5CB85C,stroke:#333
style D fill:#5CB85C,stroke:#333
style E fill:#5CB85C,stroke:#333
style F fill:#F0AD4E,stroke:#333
style G fill:#D9534F,stroke:#333
style H fill:#D9534F,stroke:#333
style I fill:#D9534F,stroke:#333
style J fill:#337AB7,stroke:#333
style K fill:#337AB7,stroke:#333
style L fill:#5CB85C,stroke:#333
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)

## Core Components

The backtesting engine comprises several interconnected components that work together to simulate trading conditions. The `BacktestingEngine` class serves as the orchestrator, coordinating data flow between components. The `ZerodhaHistoricalDataFetcher` retrieves minute-level candle data from Zerodha's API, ensuring realistic market conditions for testing. The `TradeSimulator` manages position tracking, executes trades based on strategy signals, and calculates profit and loss metrics. The `PerformanceMetricsCalculator` computes key performance indicators such as win rate, profit factor, Sharpe ratio, and maximum drawdown. The `ConsolidationBreakoutStrategy` implements the specific trading logic for detecting 3-candle consolidation patterns and generating breakout signals. These components are configured through the `Settings` class, which provides centralized configuration management for trading parameters, time windows, and risk management rules.

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [models.py](file://app/backtesting/models.py#L1-L63)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)
- [config.py](file://app/core/config.py#L1-L444)

## Workflow and Event Processing

```mermaid
sequenceDiagram
participant User
participant Engine
participant DataFetcher
participant Strategy
participant TradeSimulator
participant Metrics
User->>Engine : run_backtest(symbol, start_date, end_date)
Engine->>DataFetcher : fetch_historical_data()
DataFetcher-->>Engine : List[CandleDataSchema]
loop For each candle
Engine->>Engine : _is_trading_time()
alt Within trading window
Engine->>Engine : Process candle
Engine->>Strategy : analyze_symbol()
Strategy-->>Engine : TradingSignal
alt Signal generated
Engine->>TradeSimulator : execute_trade()
end
Engine->>TradeSimulator : update_positions()
end
end
Engine->>TradeSimulator : _close_remaining_positions()
Engine->>Metrics : calculate_backtest_metrics()
Metrics-->>Engine : BacktestResult
Engine-->>User : BacktestResult
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)

The backtesting workflow follows a systematic process for simulating market conditions. When a backtest is initiated through the `run_backtest` method, the engine first resets the trade simulator to ensure a clean state. It then fetches historical 1-minute candle data for the specified symbol and date range using the `ZerodhaHistoricalDataFetcher`. The engine processes each candle sequentially, checking if the timestamp falls within the active trading window (9:18 AM to 10:30 AM) defined in the configuration. For eligible candles, it passes a lookback window of up to 25 candles to the strategy module for analysis. The `ConsolidationBreakoutStrategy` analyzes the candle pattern, checking for 3-candle consolidation with body sizes ≤ 0.05% of the stock price, and validates breakout signals with ADX(14) values between 21-40. When a valid signal is generated, the engine executes the trade through the `TradeSimulator`, which manages position entry, stop loss, and target levels. After processing all candles, the engine closes any remaining open positions and calculates comprehensive performance metrics.

## Configuration and Customization

The backtesting engine supports extensive configuration through the `Settings` class, allowing users to customize various aspects of the backtest. The trading window can be configured by modifying the `TRADING_START_TIME` and `TRADING_END_TIME` parameters in the configuration file, which default to 9:18 AM and 10:30 AM respectively. Users can specify different instruments by providing stock symbols to the backtest function, with the NIFTY 50 index and individual stocks supported through the `NIFTY50_SYMBOLS` configuration parameter. The data source is configured through Zerodha API credentials in the settings, with options to enable or disable the integration. Backtest duration is specified by passing start and end dates to the `run_backtest` method. The engine also supports multi-symbol backtesting through the `run_multi_symbol_backtest` method, allowing concurrent testing of multiple instruments. Configuration parameters for the consolidation breakout strategy, such as body size threshold, ADX range, and risk-reward ratio, can be modified in the settings to adapt the strategy to different market conditions.

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [config.py](file://app/core/config.py#L1-L444)
- [backtest_nifty50_index.py](file://scripts/backtest_nifty50_index.py#L1-L81)

## Integration with Strategy Modules

```mermaid
classDiagram
class BacktestingEngine {
+data_fetcher : ZerodhaHistoricalDataFetcher
+trade_simulator : TradeSimulator
+strategy : ConsolidationBreakoutStrategy
+metrics_calculator : PerformanceMetricsCalculator
+run_backtest(symbol, start_date, end_date) BacktestResult
+run_multi_symbol_backtest(symbols, start_date, end_date) Dict[str, BacktestResult]
+process_candle(symbol, historical_candles, current_candle) None
}
class ConsolidationBreakoutStrategy {
+analyze_symbol(symbol, candles) BreakoutSignal
+_detect_consolidation_pattern(symbol, candles) ConsolidationBox
+_detect_box_breakout(box, candle) BoxBreakoutDirection
+_calculate_adx(candles) float
+_generate_breakout_signal(symbol, box, breakout_candle, direction, adx_value) BreakoutSignal
}
class TradeSimulator {
+execute_trade(signal, quantity) Position
+update_positions(symbol, current_price, timestamp) List[Position]
+_close_position(position, exit_price, exit_time, reason) None
+reset() None
}
BacktestingEngine --> ConsolidationBreakoutStrategy : uses
BacktestingEngine --> TradeSimulator : uses
BacktestingEngine --> ZerodhaHistoricalDataFetcher : uses
BacktestingEngine --> PerformanceMetricsCalculator : uses
ConsolidationBreakoutStrategy --> BacktestingEngine : provides signals
TradeSimulator --> BacktestingEngine : provides position updates
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)

The backtesting engine integrates with strategy modules through a well-defined interface that enables modular strategy development. The engine is initialized with a specific strategy instance, currently the `ConsolidationBreakoutStrategy`, which implements the `analyze_symbol` method to process candle data and generate trading signals. During backtesting, the engine passes relevant historical candles to the strategy's analysis method, which returns a `BreakoutSignal` object containing entry price, stop loss, target, and other trade parameters. The engine then executes the trade through the `TradeSimulator`, which manages position tracking and risk management. This modular design allows for easy replacement or addition of different strategy implementations without modifying the core engine logic. The strategy module has access to comprehensive candle data, including open, high, low, close, and volume information, enabling sophisticated pattern recognition and technical analysis. The integration also supports advanced features like reversal entry detection and swing point analysis for dynamic stop loss management.

## Performance Tracking and Reporting

```mermaid
flowchart TD
A[Backtest Execution] --> B[Trade Simulation]
B --> C[Position Tracking]
C --> D[Trade History]
D --> E[Performance Metrics]
E --> F[Summary Report]
E --> G[Detailed Report]
F --> H[JSON Output]
G --> I[CSV Output]
H --> J[Analysis]
I --> J
style A fill:#4B7BEC,stroke:#333
style B fill:#5CB85C,stroke:#333
style C fill:#5CB85C,stroke:#333
style D fill:#5CB85C,stroke:#333
style E fill:#5CB85C,stroke:#333
style F fill:#D9534F,stroke:#333
style G fill:#D9534F,stroke:#333
style H fill:#F0AD4E,stroke:#333
style I fill:#F0AD4E,stroke:#333
style J fill:#337AB7,stroke:#333
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [reporter.py](file://app/backtesting/reporter.py#L1-L207)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [reporter.py](file://app/backtesting/reporter.py#L1-L207)

The backtesting engine provides comprehensive performance tracking and reporting capabilities through the `PerformanceMetricsCalculator` and `BacktestingReporter` classes. After completing a backtest, the engine calculates key performance metrics including win rate, profit factor, Sharpe ratio, maximum drawdown, and total profit and loss. The `calculate_backtest_metrics` method processes the trade history to generate these statistics, while also creating an equity curve that visualizes capital growth over time. The reporting system can generate both summary and detailed reports in multiple formats. The `generate_summary_report` method provides an overview of performance metrics, while `generate_detailed_report` includes individual trade details and the equity curve. Reports can be exported to JSON and CSV formats using the `save_report_to_json` and `save_report_to_csv` methods, facilitating further analysis in external tools. For multi-symbol backtests, the `generate_multi_symbol_report` method creates comparative analysis across different instruments, enabling portfolio-level performance evaluation.

## Common Issues and Troubleshooting

The backtesting engine may encounter several common issues that affect accuracy and reliability. Data misalignment can occur when candle timestamps from different sources have inconsistent time zones or formatting. This is addressed by ensuring all datetime objects use UTC and converting to the appropriate timezone (IST) during processing. Missing candles in the historical data can create gaps that affect strategy performance, particularly for patterns requiring consecutive candles. The engine handles this by validating data completeness and logging warnings when gaps are detected. Timezone handling is critical for accurate backtesting, as market data must align with Indian Standard Time (IST) for NIFTY 50 trading. The engine uses timezone-aware datetime objects and validates that all timestamps are properly converted. Other common issues include incorrect ADX calculations due to insufficient lookback periods, which is mitigated by requiring a minimum of 28 candles for valid ADX values. Strategy conflicts can arise when multiple signals are generated for the same symbol, which is prevented by checking for existing open positions before executing new trades. Configuration errors, such as invalid trading windows or incorrect API credentials, are validated during initialization to prevent runtime failures.

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)
- [config.py](file://app/core/config.py#L1-L444)

## Performance Optimization

For large-scale backtests involving multiple symbols and extended time periods, several optimization strategies can improve performance. The engine already implements concurrent data fetching through asyncio, allowing multiple symbols to be processed simultaneously. Further optimization can be achieved by implementing data caching to avoid redundant API calls for the same date ranges. Memory usage can be reduced by processing data in chunks rather than loading entire datasets into memory at once. The ADX calculation, which is computationally intensive, can be optimized by using vectorized operations with NumPy and caching intermediate results. For long backtests, consider using lower time frame data (e.g., 5-minute candles instead of 1-minute) to reduce the number of data points processed. The engine can also benefit from parallel execution of independent backtests using multiprocessing. Database indexing on timestamp and symbol fields can accelerate data retrieval for historical analysis. Additionally, optimizing the strategy logic by reducing redundant calculations and using efficient data structures can significantly improve processing speed. These optimizations enable the engine to handle large-scale backtests efficiently while maintaining accuracy and reliability.

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L799)

## Conclusion

The Backtesting Engine provides a robust framework for evaluating trading strategies using historical market data. Its modular architecture separates concerns between data ingestion, strategy execution, trade simulation, and performance analysis, enabling flexible and maintainable code. The engine's integration with Zerodha's API ensures access to high-quality historical data, while its comprehensive metrics and reporting capabilities provide deep insights into strategy performance. The implementation of the consolidation breakout strategy demonstrates the engine's ability to handle complex pattern recognition and risk management requirements. With support for both single and multi-symbol backtesting, the engine can evaluate strategies across different market conditions and instrument types. The extensive configuration options allow users to customize the backtesting environment to match specific trading requirements. By addressing common issues such as data alignment, missing candles, and timezone handling, the engine provides reliable and accurate results. The performance optimization opportunities identified ensure that the system can scale to meet the demands of large-scale backtesting requirements.
# Backtesting Framework

<cite>
**Referenced Files in This Document**   
- [BACKTESTING_README.md](file://BACKTESTING_README.md)
- [engine.py](file://app/backtesting/engine.py)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py)
- [metrics.py](file://app/backtesting/metrics.py)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py)
- [backtest_strategy.py](file://scripts/backtest_strategy.py)
- [backtest_nifty50_index.py](file://scripts/backtest_nifty50_index.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Backtesting Engine Architecture](#backtesting-engine-architecture)
3. [Historical Data Loading](#historical-data-loading)
4. [Event-Driven Simulation](#event-driven-simulation)
5. [Trade Execution Modeling](#trade-execution-modeling)
6. [Performance Metrics Calculation](#performance-metrics-calculation)
7. [Slippage and Commission Modeling](#slippage-and-commission-modeling)
8. [Backtesting Scripts Overview](#backtesting-scripts-overview)
9. [Configuration and Result Interpretation](#configuration-and-result-interpretation)
10. [Backtesting Limitations and Overfitting Prevention](#backtesting-limitations-and-overfitting-prevention)

## Introduction

The backtesting framework provides a comprehensive environment for evaluating trading strategy performance using historical market data. It enables simulation of the Consolidation Breakout Strategy on NIFTY 50 stocks by processing historical 1-minute candle data from Zerodha, executing virtual trades, and calculating key performance metrics. The system supports both single-symbol and multi-symbol backtesting with detailed reporting capabilities.

**Section sources**
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L1-L20)

## Backtesting Engine Architecture

The backtesting system follows a modular architecture with distinct components responsible for data retrieval, strategy execution, trade simulation, and performance evaluation. The core components include the BacktestingEngine, ZerodhaHistoricalDataFetcher, TradeSimulator, PerformanceMetricsCalculator, and BacktestingReporter, which work together to simulate realistic trading conditions.

```mermaid
classDiagram
class BacktestingEngine {
+data_fetcher ZerodhaHistoricalDataFetcher
+trade_simulator TradeSimulator
+strategy ConsolidationBreakoutStrategy
+metrics_calculator PerformanceMetricsCalculator
+run_backtest(symbol, start_date, end_date) BacktestResult
+run_multi_symbol_backtest(symbols, start_date, end_date) Dict[str, BacktestResult]
+process_candle(symbol, historical_candles, current_candle)
}
class ZerodhaHistoricalDataFetcher {
+zerodha_client ZerodhaClient
+fetch_historical_data(symbol, start_date, end_date) List[CandleDataSchema]
+fetch_multiple_symbols_data(symbols, start_date, end_date) Dict[str, List[CandleDataSchema]]
}
class TradeSimulator {
+initial_capital float
+current_capital float
+open_positions List[Position]
+closed_positions List[Position]
+trade_history List[TradeResult]
+execute_trade(signal, quantity) Position
+update_positions(symbol, current_price, timestamp) List[Position]
+reset()
}
class PerformanceMetricsCalculator {
+calculate_win_rate(trades) float
+calculate_profit_factor(trades) float
+calculate_sharpe_ratio(trades, risk_free_rate) float
+calculate_max_drawdown(equity_curve) float
+calculate_total_pnl(trades) float
+generate_equity_curve(initial_capital, trades) List[float]
+calculate_backtest_metrics(backtest_result) BacktestResult
}
class BacktestingReporter {
+generate_summary_report(result) Dict
+generate_detailed_report(result) Dict
+generate_multi_symbol_report(results, output_dir) bool
+save_report_to_json(report, filename)
+save_report_to_csv(result, filename)
}
BacktestingEngine --> ZerodhaHistoricalDataFetcher : "uses"
BacktestingEngine --> TradeSimulator : "uses"
BacktestingEngine --> ConsolidationBreakoutStrategy : "uses"
BacktestingEngine --> PerformanceMetricsCalculator : "uses"
BacktestingReporter --> BacktestingEngine : "consumes results"
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L25-L223)
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L15-L97)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L15-L181)
- [metrics.py](file://app/backtesting/metrics.py#L15-L194)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L25-L40)

## Historical Data Loading

The backtesting system retrieves historical market data through the ZerodhaHistoricalDataFetcher component, which interfaces with the Zerodha API to obtain 1-minute candle data for specified symbols and date ranges. The data fetcher supports both single-symbol and multi-symbol data retrieval with concurrent processing for improved performance.

```mermaid
sequenceDiagram
participant User
participant BacktestingEngine
participant ZerodhaHistoricalDataFetcher
participant ZerodhaClient
participant MarketDataAPI
User->>BacktestingEngine : run_backtest(symbol, start_date, end_date)
BacktestingEngine->>ZerodhaHistoricalDataFetcher : fetch_historical_data(symbol, start_date, end_date)
ZerodhaHistoricalDataFetcher->>ZerodhaClient : get_historical_data(symbol, start_date, end_date, interval="minute")
ZerodhaClient->>MarketDataAPI : API Request
MarketDataAPI-->>ZerodhaClient : Raw Candle Data
ZerodhaClient-->>ZerodhaHistoricalDataFetcher : Raw Candle Data
ZerodhaHistoricalDataFetcher->>ZerodhaHistoricalDataFetcher : Convert to CandleDataSchema
ZerodhaHistoricalDataFetcher-->>BacktestingEngine : List[CandleDataSchema]
BacktestingEngine->>BacktestingEngine : Process candles through strategy
```

**Diagram sources**
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L15-L97)

**Section sources**
- [data_fetcher.py](file://app/backtesting/data_fetcher.py#L1-L97)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L45-L50)

## Event-Driven Simulation

The backtesting engine processes historical data in an event-driven manner, simulating market conditions by feeding each candle to the trading strategy. The simulation respects the active trading window (9:18 AM to 10:30 AM) and processes candles sequentially, allowing the strategy to generate signals based on historical patterns and technical indicators.

```mermaid
flowchart TD
Start([Start Backtest]) --> FetchData["Fetch Historical Data"]
FetchData --> CheckData{"Data Available?"}
CheckData --> |No| ReturnEmpty["Return Empty Result"]
CheckData --> |Yes| ProcessCandles["Process Each Candle"]
ProcessCandles --> IsTradingTime{"Is Trading Time?"}
IsTradingTime --> |No| NextCandle["Process Next Candle"]
IsTradingTime --> |Yes| AnalyzeCandles["Analyze Historical Candles"]
AnalyzeCandles --> GenerateSignal["Generate Trading Signal"]
GenerateSignal --> HasSignal{"Signal Generated?"}
HasSignal --> |No| UpdatePositions["Update Open Positions"]
HasSignal --> |Yes| CheckPosition{"Existing Position?"}
CheckPosition --> |Yes| UpdatePositions
CheckPosition --> |No| ExecuteTrade["Execute Virtual Trade"]
ExecuteTrade --> UpdatePositions
UpdatePositions --> CheckStopTarget["Check Stop Loss/Target"]
CheckStopTarget --> ClosePosition["Close Position if Triggered"]
ClosePosition --> NextCandle
NextCandle --> EndLoop{"All Candles Processed?"}
EndLoop --> |No| ProcessCandles
EndLoop --> |Yes| CloseRemaining["Close Remaining Positions"]
CloseRemaining --> CalculateMetrics["Calculate Performance Metrics"]
CalculateMetrics --> ReturnResult["Return Backtest Result"]
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L50-L223)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L50-L223)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L55-L60)

## Trade Execution Modeling

The TradeSimulator component models virtual trade execution by managing position lifecycle, including entry, monitoring, and exit based on stop-loss and target conditions. It tracks capital allocation, calculates profit and loss, and maintains a complete trade history for performance analysis.

```mermaid
classDiagram
class TradeSimulator {
+initial_capital float
+current_capital float
+open_positions List[Position]
+closed_positions List[Position]
+trade_history List[TradeResult]
+execute_trade(signal, quantity) Position
+update_positions(symbol, current_price, timestamp) List[Position]
+reset()
}
class Position {
+symbol str
+entry_time datetime
+entry_price float
+direction TradeType
+quantity int
+stop_loss float
+target float
+status PositionStatus
+exit_price float
+exit_time datetime
+pnl float
+pnl_percentage float
}
class TradeResult {
+symbol str
+entry_time datetime
+exit_time datetime
+entry_price float
+exit_price float
+direction TradeType
+quantity int
+pnl float
+pnl_percentage float
+status str
}
TradeSimulator --> Position : "manages"
TradeSimulator --> TradeResult : "generates"
Position --> TradeResult : "converts to"
```

**Diagram sources**
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L15-L181)

**Section sources**
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L65-L70)

## Performance Metrics Calculation

The PerformanceMetricsCalculator computes key performance indicators including win rate, profit factor, Sharpe ratio, maximum drawdown, and total return. These metrics provide a comprehensive assessment of strategy performance, risk-adjusted returns, and consistency.

```mermaid
flowchart TD
Start([Calculate Metrics]) --> WinRate["Calculate Win Rate"]
WinRate --> ProfitFactor["Calculate Profit Factor"]
ProfitFactor --> TotalPnL["Calculate Total PnL"]
TotalPnL --> EquityCurve["Generate Equity Curve"]
EquityCurve --> MaxDrawdown["Calculate Maximum Drawdown"]
MaxDrawdown --> SharpeRatio["Calculate Sharpe Ratio"]
SharpeRatio --> FinalCapital["Calculate Final Capital"]
FinalCapital --> ReturnResults["Return Metrics"]
subgraph Input
Trades[Trades List]
InitialCapital[Initial Capital]
end
subgraph Output
WinRatePercent[Win Rate %]
ProfitFactorValue[Profit Factor]
TotalPnLValue[Total PnL]
MaxDrawdownPercent[Max Drawdown %]
SharpeRatioValue[Sharpe Ratio]
ReturnPercent[Return %]
end
Trades --> WinRate
Trades --> ProfitFactor
Trades --> TotalPnL
InitialCapital --> EquityCurve
Trades --> EquityCurve
EquityCurve --> MaxDrawdown
Trades --> SharpeRatio
InitialCapital --> FinalCapital
TotalPnL --> FinalCapital
WinRate --> WinRatePercent
ProfitFactor --> ProfitFactorValue
TotalPnL --> TotalPnLValue
MaxDrawdown --> MaxDrawdownPercent
SharpeRatio --> SharpeRatioValue
FinalCapital --> ReturnPercent
```

**Diagram sources**
- [metrics.py](file://app/backtesting/metrics.py#L15-L194)

**Section sources**
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L75-L85)

## Slippage and Commission Modeling

While the current implementation assumes perfect execution at signal prices, realistic slippage and commission modeling can be incorporated to improve backtest accuracy. The framework provides extensibility points to enhance trade simulation with execution costs and market impact considerations.

**Section sources**
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L150-L155)

## Backtesting Scripts Overview

The scripts directory contains various backtesting scripts for different use cases, including single-symbol testing, multi-symbol analysis, and specialized evaluations of the NIFTY 50 index. These scripts provide command-line interfaces for configuring and executing backtests with customizable parameters.

```mermaid
flowchart TD
MainScript[backtest_strategy.py] --> SingleSymbol["Single Symbol Backtest"]
MainScript --> MultiSymbol["Multi-Symbol Backtest"]
MainScript --> AllNifty50["All NIFTY 50 Symbols"]
Nifty50Script[backtest_nifty50_index.py] --> IndexBacktest["NIFTY 50 Index Backtest"]
DemoScript[demo_backtest.py] --> QuickTest["Quick Demonstration"]
AnalysisScripts[comprehensive_*.py] --> DetailedAnalysis["Detailed Signal Analysis"]
VerificationScripts[test_*.py] --> Validation["Strategy Validation"]
subgraph InputParameters
StartDate[Start Date]
EndDate[End Date]
Symbols[Symbol List]
OutputDir[Output Directory]
end
InputParameters --> MainScript
InputParameters --> Nifty50Script
InputParameters --> DemoScript
MainScript --> Output[JSON/CSV Reports]
Nifty50Script --> Output
DemoScript --> Output
AnalysisScripts --> Output
VerificationScripts --> Output
```

**Diagram sources**
- [backtest_strategy.py](file://scripts/backtest_strategy.py#L1-L125)
- [backtest_nifty50_index.py](file://scripts/backtest_nifty50_index.py#L1-L81)

**Section sources**
- [backtest_strategy.py](file://scripts/backtest_strategy.py#L1-L125)
- [backtest_nifty50_index.py](file://scripts/backtest_nifty50_index.py#L1-L81)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L90-L100)

## Configuration and Result Interpretation

The backtesting system uses configuration parameters from the main trading system, including trading time windows, risk management rules, and strategy parameters. Results are interpreted through comprehensive reports that include summary statistics, detailed trade analysis, and equity curve visualization.

```mermaid
erDiagram
BACKTEST_RESULT {
string symbol PK
datetime start_date
datetime end_date
int total_trades
int winning_trades
int losing_trades
float win_rate
float total_pnl
float profit_factor
float max_drawdown
float sharpe_ratio
float initial_capital
float final_capital
float return_percentage
}
TRADE_RESULT {
uuid id PK
string symbol FK
datetime entry_time
datetime exit_time
float entry_price
float exit_price
string direction
int quantity
float pnl
float pnl_percentage
string status
}
POSITION {
uuid id PK
string symbol FK
datetime entry_time
datetime exit_time
float entry_price
float exit_price
string direction
int quantity
float stop_loss
float target
string status
float pnl
float pnl_percentage
}
EQUITY_CURVE {
uuid id PK
string symbol FK
datetime timestamp
float equity_value
}
BACKTEST_RESULT ||--o{ TRADE_RESULT : "contains"
BACKTEST_RESULT ||--o{ POSITION : "manages"
BACKTEST_RESULT ||--o{ EQUITY_CURVE : "generates"
```

**Diagram sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [trade_simulator.py](file://app/backtesting/trade_simulator.py#L1-L181)

**Section sources**
- [engine.py](file://app/backtesting/engine.py#L1-L223)
- [metrics.py](file://app/backtesting/metrics.py#L1-L194)
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L105-L120)

## Backtesting Limitations and Overfitting Prevention

The backtesting framework has several limitations that must be considered when interpreting results, including data quality dependencies, execution assumptions, and market condition variations. To prevent overfitting, best practices such as out-of-sample testing, parameter optimization, and multi-symbol validation are recommended.

**Section sources**
- [BACKTESTING_README.md](file://BACKTESTING_README.md#L125-L145)
# Extending Trading Strategies

<cite>
**Referenced Files in This Document**   
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py)
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [config.py](file://app/core/config.py)
- [schemas.py](file://app/models/schemas.py)
- [logging.py](file://app/core/logging.py)
- [risk_manager.py](file://app/services/risk_manager.py)
- [main.py](file://app/main.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Strategy Interface Contract](#strategy-interface-contract)
3. [Strategy Registration and Lifecycle Management](#strategy-registration-and-lifecycle-management)
4. [Defining Entry and Exit Logic](#defining-entry-and-exit-logic)
5. [Configuring Strategy Parameters with Pydantic Models](#configuring-strategy-parameters-with-pydantic-models)
6. [Integrating with Risk Management Services](#integrating-with-risk-management-services)
7. [Backtest Compatibility and State Management](#backtest-compatibility-and-state-management)
8. [Handling Market Data Updates](#handling-market-data-updates)
9. [Debugging and Real-World Validation](#debugging-and-real-world-validation)
10. [Conclusion](#conclusion)

## Introduction
This document provides comprehensive guidance for implementing new trading strategies within the NIFTY 50 Trading System. It details the strategy interface contract that all strategies must adhere to, using the consolidation_breakout.py and ema_trap_strategy.py as reference implementations. The document covers the complete lifecycle of strategy development, from defining entry/exit logic to registration with the strategy manager for execution scheduling. It also addresses integration with risk management services, backtest compatibility, state management, market data handling, and debugging best practices. The system is designed to support multiple concurrent strategies with robust error handling, performance monitoring, and real-time execution capabilities.

## Strategy Interface Contract
All trading strategies in the system must implement a standardized interface contract to ensure consistency and interoperability. This contract defines the required methods, data structures, and behavioral patterns that strategies must follow. The primary entry point is the `analyze_symbol` method, which receives market data and returns trading signals. Strategies must inherit from a common base class and implement specific methods for signal generation, validation, and lifecycle management. The contract ensures that all strategies can be uniformly processed by the strategy manager and integrated with the system's risk management, logging, and monitoring infrastructure. The interface also mandates the use of specific data models for signals and positions, ensuring consistency across different strategy implementations.

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L15-L100)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L15-L80)

## Strategy Registration and Lifecycle Management
New trading strategies are registered with the system through the strategy_manager.py service, which orchestrates strategy execution and signal generation. The registration process involves instantiating the strategy class and adding it to the active_strategies dictionary in the StrategyManager. This dictionary maps strategy names to their respective instances, allowing the system to route market data to the appropriate strategy for analysis. The strategy manager handles the complete lifecycle of each strategy, including initialization, execution, and shutdown. During initialization, strategies set up their parameters and logging capabilities. During execution, the strategy manager feeds real-time candle data to each active strategy and collects generated signals. The lifecycle management ensures that strategies are properly started and stopped, with appropriate error handling and resource cleanup.

```mermaid
classDiagram
class StrategyManager {
+is_active : bool
+active_strategies : Dict[str, Strategy]
+generated_signals : List[Signal]
+start_strategy_execution()
+stop_strategy_execution()
+process_candle_data(symbol, candle)
+get_strategy_status()
}
class Strategy {
<<interface>>
+analyze_symbol(symbol, candles)
+get_active_boxes()
+get_reversal_monitoring_status()
}
class ConsolidationBreakoutStrategy {
+analyze_symbol(symbol, candles)
+_detect_consolidation_pattern()
+_generate_breakout_signal()
}
class EMATrapStrategy {
+analyze_symbol(symbol, candles)
+_detect_ema_trap()
+_generate_trap_signal()
}
StrategyManager --> Strategy : "manages"
Strategy <|.. ConsolidationBreakoutStrategy
Strategy <|.. EMATrapStrategy
```

**Diagram sources **
- [strategy_manager.py](file://app/services/strategy_manager.py#L10-L50)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L15-L45)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L15-L45)

## Defining Entry and Exit Logic
The entry and exit logic for trading strategies is implemented through specific methods that analyze market data and generate trading signals. In the consolidation_breakout.py strategy, the `_detect_consolidation_pattern` method identifies 3-candle consolidation patterns by checking if each candle's body size is ≤ 0.05% of the stock price. The `_detect_box_breakout` method then detects when a candle closes above or below the consolidation box levels, triggering a breakout signal. In the ema_trap_strategy.py, the `_detect_ema_trap` method identifies price breaks from the 21-period EMA followed by trap confirmation in the opposite direction. Both strategies use ADX filtering to validate trend strength, with the consolidation strategy requiring ADX between 21-28 and the EMA trap strategy requiring ADX ≥ 25. The exit logic is implemented through trailing stop loss mechanisms that move the stop loss to breakeven at the 1:2 target and to the 1:2 price at the 1:3 target.

```mermaid
sequenceDiagram
participant MarketData as "Market Data Service"
participant StrategyManager as "Strategy Manager"
participant Strategy as "Trading Strategy"
participant Signal as "Trading Signal"
MarketData->>StrategyManager : New Candle Data
StrategyManager->>Strategy : analyze_symbol()
Strategy->>Strategy : _detect_pattern()
Strategy->>Strategy : _validate_indicators()
Strategy->>Strategy : _generate_signal()
Strategy-->>StrategyManager : BreakoutSignal/TrapSignal
StrategyManager->>StrategyManager : _validate_signal()
StrategyManager-->>MarketData : Generated Signal
```

**Diagram sources **
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L200-L300)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L300-L400)
- [strategy_manager.py](file://app/services/strategy_manager.py#L100-L150)

## Configuring Strategy Parameters with Pydantic Models
Strategy parameters are configured using Pydantic models defined in the config.py file, which provides comprehensive configuration management with validation and environment variable support. The TradingSettings class defines trading-specific configuration settings such as body size thresholds, ADX periods, risk-reward ratios, and trading time windows. These settings are validated and converted to appropriate types, ensuring consistency across the system. Strategies access these configuration parameters through the global settings instance, which loads values from environment variables, .env files, or defaults. The Pydantic models also include custom validators to ensure that configuration values meet specific requirements, such as valid log levels and environment names. This approach provides a centralized and type-safe way to manage strategy parameters, making it easy to modify settings without changing code.

```mermaid
classDiagram
class Settings {
+DATABASE_URL : str
+ZERODHA_API_KEY : str
+TRADING_ENABLED : bool
+LOG_LEVEL : str
+ENVIRONMENT : str
+validate_log_level()
+validate_environment()
+get_database_config()
}
class TradingSettings {
+TRADING_START_TIME : str
+TRADING_END_TIME : str
+CONSOLIDATION_BODY_SIZE_THRESHOLD : float
+ADX_PERIOD : int
+ADX_BREAKOUT_MIN : float
+ADX_BREAKOUT_MAX : float
+RISK_REWARD_RATIO : float
}
class ConfigManager {
+settings : Settings
+_validate_settings()
+reload_settings()
+get_trading_config()
}
Settings --> TradingSettings : "contains"
ConfigManager --> Settings : "manages"
```

**Diagram sources **
- [config.py](file://app/core/config.py#L50-L150)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L50-L100)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L50-L100)

## Integrating with Risk Management Services
Trading strategies integrate with the risk management system through the risk_manager.py service, which provides comprehensive risk management including position sizing, exposure limits, daily loss limits, and real-time risk monitoring. Strategies validate new trades against risk parameters using the `validate_new_trade` method, which checks if a trade is approved based on current risk metrics. The PositionSizer class calculates optimal position sizes based on risk parameters, while the RiskMonitor class calculates current risk metrics such as daily loss utilization and position utilization. The RiskManager service determines if trading should be halted based on risk levels and whether new positions can be opened. This integration ensures that all trades adhere to the system's risk management policies, preventing excessive risk exposure and protecting capital.

```mermaid
classDiagram
class RiskManager {
+position_sizer : PositionSizer
+risk_monitor : RiskMonitor
+validate_new_trade()
+calculate_risk_metrics()
+should_halt_trading()
+get_risk_summary()
}
class PositionSizer {
+calculate_position_size()
+validate_position_size()
}
class RiskMonitor {
+calculate_current_risk()
+_determine_risk_level()
+should_halt_trading()
+can_open_new_position()
}
class RiskMetrics {
+daily_pnl : float
+daily_loss_utilization : float
+position_utilization : float
+current_drawdown : float
+risk_level : RiskLevel
+timestamp : datetime
}
RiskManager --> PositionSizer : "uses"
RiskManager --> RiskMonitor : "uses"
RiskMonitor --> RiskMetrics : "creates"
```

**Diagram sources **
- [risk_manager.py](file://app/services/risk_manager.py#L10-L50)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L700-L750)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L800-L850)

## Backtest Compatibility and State Management
The system supports backtesting through the backtesting module, which provides tools for simulating trading strategies on historical data. Strategies are designed to be compatible with backtesting by using the same signal generation logic for both live trading and historical simulation. The state management system ensures that strategies maintain consistent state across different execution contexts, with proper initialization and cleanup of state variables. The consolidation_breakout.py strategy maintains active consolidation boxes and generated signals in dictionaries, while the ema_trap_strategy.py maintains signal history and reversal monitoring state. This state management allows strategies to track their progress and make informed decisions based on historical patterns. The backtesting framework also provides tools for analyzing strategy performance, including metrics calculation and trade simulation.

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L150-L200)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L150-L200)
- [strategy_manager.py](file://app/services/strategy_manager.py#L50-L100)

## Handling Market Data Updates
Market data updates are handled through the strategy manager's process_candle_data method, which receives new candle data and routes it to active trading strategies for analysis. The system uses a deque with a maximum length of 50 to store candle history for each symbol, ensuring that strategies have access to sufficient historical data for indicator calculations. The process_candle_data method performs several checks before processing data, including validating that sufficient candles are available, checking the trading time window, and enforcing signal cooldown periods. Each strategy implements its own analyze_symbol method to process the candle data and generate trading signals. The system also includes mechanisms for handling data gaps and ensuring data integrity, with the data_manager.py service responsible for initializing historical data and filling any missing gaps.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L100-L200)
- [data_manager.py](file://app/services/data_manager.py#L10-L50)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L300-L350)

## Debugging and Real-World Validation
The system provides comprehensive debugging capabilities through the logging framework and the test_strategy_live.py script for real-world validation. The logging.py module implements structured JSON logging with multiple output handlers, including console, file, and specialized log files for trading and performance data. Strategies use the get_logger function to obtain a logger instance and log important events, such as signal generation and pattern detection. The test_strategy_live.py script allows developers to validate strategies in real-world conditions by running them on live market data and observing their behavior. The system also includes error handling and recovery mechanisms, with the ErrorHandler class providing centralized error handling with context tracking. Performance monitoring is implemented through the PerformanceMonitor class, which automatically logs performance metrics for critical operations.

```mermaid
flowchart TD
Start([Start Debugging]) --> ConfigureLogging["Configure Logging System"]
ConfigureLogging --> InitializeStrategy["Initialize Strategy"]
InitializeStrategy --> ProcessData["Process Market Data"]
ProcessData --> GenerateSignal["Generate Trading Signal"]
GenerateSignal --> ValidateSignal["Validate Signal"]
ValidateSignal --> LogEvent["Log Event with Context"]
LogEvent --> CheckPerformance["Check Performance Metrics"]
CheckPerformance --> HandleError["Handle Errors"]
HandleError --> End([End Debugging])
subgraph "Logging System"
ConfigureLogging --> ConsoleHandler["Console Handler"]
ConfigureLogging --> FileHandler["File Handler"]
ConfigureLogging --> TradingHandler["Trading Handler"]
ConfigureLogging --> PerformanceHandler["Performance Handler"]
end
subgraph "Error Handling"
HandleError --> ErrorHandler["ErrorHandler Class"]
ErrorHandler --> LogException["log_exception()"]
ErrorHandler --> HandleErrorMethod["handle_error()"]
end
subgraph "Performance Monitoring"
CheckPerformance --> PerformanceMonitor["PerformanceMonitor Class"]
PerformanceMonitor --> LogPerformance["log_performance()"]
end
```

**Diagram sources **
- [logging.py](file://app/core/logging.py#L10-L50)
- [test_strategy_live.py](file://tests/test_strategy_live.py#L1-L20)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L50-L100)

## Conclusion
This document has provided a comprehensive guide for implementing new trading strategies in the NIFTY 50 Trading System. It has covered the strategy interface contract, registration and lifecycle management, entry/exit logic, parameter configuration, risk management integration, backtest compatibility, market data handling, and debugging best practices. By following these guidelines, developers can create robust and reliable trading strategies that integrate seamlessly with the system's infrastructure. The reference implementations in consolidation_breakout.py and ema_trap_strategy.py demonstrate how to apply these principles in practice, providing a solid foundation for developing new strategies. The system's modular design and comprehensive tooling make it easy to extend and maintain trading strategies, ensuring long-term success in the dynamic world of algorithmic trading.
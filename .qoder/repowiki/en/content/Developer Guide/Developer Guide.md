# Developer Guide

<cite>
**Referenced Files in This Document**   
- [indicators.py](file://app/services/indicators.py)
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py)
- [main.py](file://app/main.py)
- [routes.py](file://app/api/routes.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Adding New Trading Strategies](#adding-new-trading-strategies)
7. [Implementing Custom Indicators](#implementing-custom-indicators)
8. [API Endpoints and WebSocket Events](#api-endpoints-and-websocket-events)
9. [Asynchronous Programming Best Practices](#asynchronous-programming-best-practices)
10. [Debugging and Testing](#debugging-and-testing)
11. [Contribution Guidelines](#contribution-guidelines)
12. [Performance Optimization](#performance-optimization)

## Introduction
This Developer Guide provides comprehensive documentation for extending and modifying the NIFTY 50 Automated Trading System. The system implements two primary trading strategies: the Consolidation Breakout Strategy and the EMA Trap Strategy, both utilizing ADX (Average Directional Index) as a key trend strength indicator. The application is built on FastAPI with a modular architecture that separates concerns across services, strategies, and API endpoints. This guide covers the essential aspects of the system including strategy implementation, indicator calculation, API design, asynchronous programming patterns, debugging techniques, and performance optimization strategies.

## Project Structure
The project follows a modular structure with clear separation of concerns. The core application resides in the `app` directory with subdirectories for API endpoints, backtesting, core utilities, database operations, models, services, strategies, and WebSocket functionality. The `scripts` directory contains various backtesting and analysis scripts, while the `tests` directory includes unit and integration tests. Configuration is managed through the core config module, and logging is implemented consistently across components.

```mermaid
graph TD
subgraph "Core Application"
A[app]
A --> B[api]
A --> C[backtesting]
A --> D[core]
A --> E[database]
A --> F[models]
A --> G[services]
A --> H[strategies]
A --> I[websocket]
A --> J[main.py]
end
subgraph "API Layer"
B --> K[endpoints]
B --> L[error_handlers.py]
B --> M[routes.py]
end
subgraph "Services Layer"
G --> N[candle_aggregator.py]
G --> O[data_manager.py]
G --> P[indicator_manager.py]
G --> Q[indicators.py]
G --> R[market_data.py]
G --> S[pattern_detection.py]
G --> T[pattern_lifecycle.py]
G --> U[risk_manager.py]
G --> V[signal_generator.py]
G --> W[strategy_manager.py]
G --> X[system_monitor.py]
G --> Y[trade_manager.py]
end
subgraph "Strategies"
H --> Z[consolidation_breakout.py]
H --> AA[ema_trap_strategy.py]
end
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L338)
- [routes.py](file://app/api/routes.py#L1-L54)

**Section sources**
- [main.py](file://app/main.py#L1-L338)
- [routes.py](file://app/api/routes.py#L1-L54)

## Core Components
The trading system consists of several core components that work together to analyze market data, generate trading signals, and manage system operations. The Strategy Manager coordinates the execution of trading strategies and signal generation. The Indicator Service calculates technical indicators such as ADX, RSI, and Bollinger Bands. The system includes two primary trading strategies: the Consolidation Breakout Strategy and the EMA Trap Strategy. The API layer exposes endpoints for system control and data retrieval, while the WebSocket infrastructure enables real-time broadcasting of trading signals and system events.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)
- [indicators.py](file://app/services/indicators.py#L1-L440)

## Architecture Overview
The NIFTY 50 Automated Trading System follows a layered architecture with clear separation between components. At the core is the Strategy Manager which orchestrates trading strategy execution and signal generation. The system processes real-time candle data from the market data pipeline, feeds it to active trading strategies, collects and validates trading signals, and manages strategy performance tracking. The Indicator Service provides technical indicator calculations that inform trading decisions. The API layer exposes REST endpoints for system control and monitoring, while WebSocket connections enable real-time communication of trading signals and system events to clients.

```mermaid
graph TD
subgraph "Frontend"
UI[User Interface]
WS[WebSocket Client]
end
subgraph "API Layer"
API[FastAPI Application]
HTTP[HTTP Endpoints]
WS_Server[WebSocket Server]
end
subgraph "Business Logic"
SM[Strategy Manager]
IS[Indicator Service]
TM[Trade Manager]
RM[Risk Manager]
end
subgraph "Data Layer"
DB[(Database)]
MD[Market Data Service]
end
UI --> HTTP
WS --> WS_Server
HTTP --> API
WS_Server --> API
API --> SM
API --> IS
SM --> IS
SM --> TM
SM --> RM
IS --> DB
SM --> DB
TM --> DB
RM --> DB
MD --> SM
MD --> IS
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L338)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

## Detailed Component Analysis

### Strategy Manager Analysis
The Strategy Manager is responsible for coordinating the execution of trading strategies and managing the signal generation process. It receives real-time candle data, maintains candle history for each symbol, and processes this data through active trading strategies. The manager enforces trading time windows, signal cooldown periods, and daily signal limits to prevent over-trading. It also validates generated signals against risk-reward criteria and ADX requirements before accepting them.

```mermaid
classDiagram
class StrategyManager {
+is_active : bool
+processed_symbols : Dict[str, datetime]
+symbol_candle_history : Dict[str, deque]
+active_strategies : Dict[str, Strategy]
+generated_signals : List[Signal]
+strategy_statistics : Dict
+min_candles_required : int
+max_signals_per_symbol : int
+signal_cooldown_minutes : int
+start_strategy_execution() : Coroutine
+stop_strategy_execution() : None
+process_candle_data(symbol : str, candle : CandleDataSchema) : List[Signal]
+_is_trading_time_active() : bool
+_check_signal_cooldown(symbol : str) : bool
+_validate_breakout_signal(signal : BreakoutSignal) : bool
+_validate_trap_signal(signal : TrapSignal) : bool
+_update_strategy_statistics() : Coroutine
+get_strategy_status() : Dict[str, Any]
+get_recent_signals(limit : int) : List[Any]
+get_symbol_signals(symbol : str) : List[Any]
}
StrategyManager --> IndicatorService : "uses"
StrategyManager --> ConsolidationBreakoutStrategy : "uses"
StrategyManager --> EMATrapStrategy : "uses"
StrategyManager --> DatabaseService : "uses"
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

### Indicator Service Analysis
The Indicator Service provides technical indicator calculations that inform trading decisions. It implements mathematical formulas for ADX, RSI, Bollinger Bands, and moving averages. The service includes caching mechanisms to avoid redundant calculations and database storage to persist indicator values. The ADX calculation follows Wilder's smoothing method and is used to filter trading signals based on trend strength. The service also provides interpretation methods that categorize ADX values into weak, moderate, strong, and very strong trend categories.

```mermaid
classDiagram
class TechnicalIndicators {
+calculate_true_range(high : np.ndarray, low : np.ndarray, close : np.ndarray) : np.ndarray
+calculate_directional_movement(high : np.ndarray, low : np.ndarray) : Tuple[np.ndarray, np.ndarray]
+wilder_smoothing(data : np.ndarray, period : int) : np.ndarray
+calculate_adx(candles : List[CandleDataSchema], period : int) : Optional[float]
+calculate_sma(values : List[float], period : int) : Optional[float]
+calculate_ema(values : List[float], period : int) : Optional[float]
+calculate_rsi(candles : List[CandleDataSchema], period : int) : Optional[float]
+calculate_bollinger_bands(candles : List[CandleDataSchema], period : int, std_dev : float) : Optional[Dict[str, float]]
}
class IndicatorService {
-calculator : TechnicalIndicators
-cache : Dict
-cache_ttl : int
+calculate_and_store_adx(symbol : str, period : int) : Optional[float]
+get_latest_adx(symbol : str, period : int) : Optional[float]
+calculate_multiple_indicators(symbol : str) : Dict[str, Optional[float]]
+update_indicators_for_symbols(symbols : List[str]) : Dict[str, Dict[str, Optional[float]]]
+is_adx_in_breakout_range(adx_value : float) : bool
+is_adx_in_reversal_range(adx_value : float) : bool
+is_adx_too_strong(adx_value : float) : bool
+get_adx_interpretation(adx_value : float) : Dict[str, Any]
+get_indicator_history(symbol : str, indicator_type : str, period : int, days : int) : List[Dict[str, Any]]
}
IndicatorService --> TechnicalIndicators : "contains"
IndicatorService --> DatabaseService : "uses"
```

**Diagram sources**
- [indicators.py](file://app/services/indicators.py#L1-L440)

**Section sources**
- [indicators.py](file://app/services/indicators.py#L1-L440)

### Consolidation Breakout Strategy Analysis
The Consolidation Breakout Strategy detects 3-candle consolidation patterns and generates trading signals when price breaks out of the consolidation box. The strategy requires each candle's body size to be ≤ 0.05% of the stock price and uses the highest and lowest points (including wicks) to form the consolidation box. It validates ADX(14) between 21-40 for valid breakout signals and implements a 1:2 risk-reward ratio with stop loss outside the box. The strategy also includes a reversal monitoring system that looks for price to break back into the box after an initial breakout.

```mermaid
classDiagram
class BoxBreakoutDirection {
<<enumeration>>
UPWARD
DOWNWARD
NONE
}
class ReversalEntryType {
<<enumeration>>
BREAKOUT
REVERSAL
}
class TargetState {
<<enumeration>>
INITIAL
BREAKEVEN
EXTENDED
}
class SwingPoint {
+index : int
+timestamp : datetime
+price : float
+is_high : bool
+candle : CandleDataSchema
}
class ReversalMonitoring {
+symbol : str
+consolidation_box : ConsolidationBox
+initial_breakout_direction : BoxBreakoutDirection
+initial_breakout_candle : CandleDataSchema
+initial_adx : float
+start_monitoring_time : datetime
+candles_monitored : int
+max_monitoring_candles : int
+reversal_attempts : int
+max_reversal_attempts : int
+is_active : bool
}
class ConsolidationBox {
+symbol : str
+start_time : datetime
+end_time : datetime
+resistance_level : float
+support_level : float
+candle_count : int
+avg_body_percent : float
+candles : List[CandleDataSchema]
+is_valid : bool
+box_height : float
+__post_init__() : None
}
class BreakoutSignal {
+symbol : str
+direction : BoxBreakoutDirection
+entry_price : float
+stop_loss : float
+target : float
+consolidation_box : ConsolidationBox
+adx_value : float
+breakout_candle : CandleDataSchema
+risk_reward_ratio : float
+confidence : SignalStrength
+trade_type : TradeType
+entry_type : ReversalEntryType
+swing_reference : Optional[SwingPoint]
+target_state : TargetState
+initial_stop_loss : float
+initial_target : float
+breakeven_price : float
+extended_target : float
}
class ConsolidationBreakoutStrategy {
-strategy_name : str
-active_boxes : Dict[str, ConsolidationBox]
-generated_signals : List[BreakoutSignal]
-signal_history : Dict[str, List[BreakoutSignal]]
-reversal_monitoring : Dict[str, ReversalMonitoring]
-body_size_threshold : float
-consolidation_candles : int
-adx_period : int
-adx_min : int
-adx_max : int
-risk_reward_ratio : float
-adx_reversal_threshold : int
-box_break_in_threshold : float
-swing_lookback_candles : int
-swing_detection_period : int
-reversal_monitoring_candles : int
-max_reversal_attempts : int
-trading_start_time : time
-strategy_end_time : time
-stop_loss_buffer : float
+analyze_symbol(symbol : str, candles : List[CandleDataSchema]) : Optional[BreakoutSignal]
+_store_signal(symbol : str, signal : BreakoutSignal) : None
+_detect_consolidation_pattern(symbol : str, candles : List[CandleDataSchema]) : Optional[ConsolidationBox]
+_detect_box_breakout(box : ConsolidationBox, candle : CandleDataSchema) : BoxBreakoutDirection
+_calculate_adx(candles : List[CandleDataSchema]) : float
+_is_adx_valid(adx_value : float) : bool
+_generate_breakout_signal(symbol : str, box : ConsolidationBox, breakout_candle : CandleDataSchema, direction : BoxBreakoutDirection, adx_value : float, entry_type : ReversalEntryType, swing_point : Optional[SwingPoint]) : Optional[BreakoutSignal]
+_determine_signal_confidence(adx_value : float, box : ConsolidationBox, entry_type : ReversalEntryType) : SignalStrength
+_start_reversal_monitoring(symbol : str, consolidation_box : ConsolidationBox, breakout_direction : BoxBreakoutDirection, breakout_candle : CandleDataSchema, adx_value : float) : None
+_check_reversal_entry(symbol : str, candles : List[CandleDataSchema]) : Optional[BreakoutSignal]
+_is_reversal_break_in(box : ConsolidationBox, candle : CandleDataSchema, original_breakout : BoxBreakoutDirection) : bool
+_generate_reversal_signal(symbol : str, monitoring : ReversalMonitoring, reversal_candle : CandleDataSchema, candles : List[CandleDataSchema]) : Optional[BreakoutSignal]
+get_active_boxes() : Dict[str, ConsolidationBox]
+get_reversal_monitoring_status() : Dict[str, Dict[str, Any]]
+get_strategy_statistics() : Dict[str, Any]
}
ConsolidationBreakoutStrategy --> BreakoutSignal : "creates"
ConsolidationBreakoutStrategy --> ConsolidationBox : "creates"
ConsolidationBreakoutStrategy --> ReversalMonitoring : "creates"
ConsolidationBreakoutStrategy --> IndicatorService : "uses"
ConsolidationBreakoutStrategy --> DatabaseService : "uses"
```

**Diagram sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L1083)

**Section sources**
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L1083)

### EMA Trap Strategy Analysis
The EMA Trap Strategy implements a time-based trading approach with specific entry slots at 9:15-9:30 AM and 10:00-11:00 AM. The strategy identifies price breaks from the 21-period EMA followed by trap confirmation in the opposite direction. It requires ADX ≥ 25 for trend strength validation and implements a trailing stop loss mechanism that moves to breakeven at the 1:2 target and to the 1:2 price at the 1:3 target. The strategy excludes Mondays from trading and includes context safety checks using ATR (Average True Range) and EMA cleanliness filters.

```mermaid
classDiagram
class TrapDirection {
<<enumeration>>
UPWARD
DOWNWARD
NONE
}
class EntryType {
<<enumeration>>
DIRECT
NONE
}
class TrapSignal {
+symbol : str
+direction : TrapDirection
+entry_price : float
+stop_loss : float
+target : float
+ema_value : float
+adx_value : float
+trap_candle : CandleDataSchema
+average_true_range : float
+signal_true_range : float
+risk_reward_ratio : float
+confidence : SignalStrength
+trade_type : TradeType
+entry_type : EntryType
+initial_stop_loss : float
+initial_target : float
+breakeven_price : float
+target_1_3 : float
+target_1_4 : float
+trailing_stop_levels : list
+current_stop_loss : float
}
class EMATrapStrategy {
-strategy_name : str
-generated_signals : List[TrapSignal]
-signal_history : Dict[str, List[TrapSignal]]
-body_size_threshold : float
-min_body_size : float
-ema_period : int
-adx_period : int
-adx_min : int
-adx_max : float
-risk_reward_ratio : float
-risk_reward_1_3 : float
-risk_reward_1_4 : float
-entry_slot_1_start : time
-entry_slot_1_end : time
-entry_slot_2_start : time
-entry_slot_2_end : time
-stop_loss_buffer : float
+analyze_symbol(symbol : str, candles : List[CandleDataSchema], bypass_monday_check : bool) : Optional[TrapSignal]
+_is_context_safe(all_candles : List[CandleDataSchema], signal_direction : TrapDirection) : Tuple[bool, float, float]
+_check_ema_cleanliness(all_candles : List[CandleDataSchema]) : bool
+_calculate_atr(candles : List[CandleDataSchema], period : int) : Optional[float]
+_calculate_average_volume(candles : List[CandleDataSchema], period : int) : Optional[float]
+_is_volume_valid(current_candle : CandleDataSchema, candles : List[CandleDataSchema]) : bool
+_is_in_entry_window(current_time : time) : bool
+_calculate_ema(candles : List[CandleDataSchema]) : Optional[float]
+_calculate_adx(candles : List[CandleDataSchema]) : Optional[float]
+_is_adx_valid(adx_value : float) : bool
+_detect_ema_trap(candles : List[CandleDataSchema], ema_value : float) : TrapDirection
+_is_definitive_candle(candle : CandleDataSchema) : bool
+_generate_trap_signal(symbol : str, trap_candle : CandleDataSchema, trap_direction : TrapDirection, ema_value : float, adx_value : float, average_true_range : float, signal_true_range : float, all_candles : List[CandleDataSchema], entry_index : int) : Optional[TrapSignal]
+_calculate_stop_loss_price(trade_type : TradeType, entry_price : float, all_candles : List[CandleDataSchema], entry_index : int, average_true_range : float) : float
+_determine_signal_confidence(adx_value : float) : SignalStrength
+get_strategy_statistics() : Dict[str, Any]
}
EMATrapStrategy --> TrapSignal : "creates"
EMATrapStrategy --> IndicatorService : "uses"
EMATrapStrategy --> DatabaseService : "uses"
```

**Diagram sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L1-L1099)

**Section sources**
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L1-L1099)

## Adding New Trading Strategies
To add a new trading strategy to the system, you need to create a new strategy module in the `app/strategies` directory and register it with the Strategy Manager. The strategy should implement a consistent interface that allows the Strategy Manager to call its analysis methods and retrieve generated signals. The strategy should also provide methods for retrieving statistics and active trading positions.

### Strategy Interface Requirements
New trading strategies must implement the following interface to be compatible with the Strategy Manager:

1. **analyze_symbol method**: This method takes a symbol and a list of candle data as input and returns a trading signal if conditions are met.
2. **get_strategy_statistics method**: This method returns performance statistics for the strategy.
3. **get_active_positions method**: This method returns information about currently active trading positions.
4. **Configuration parameters**: The strategy should define its parameters (time windows, indicator thresholds, risk-reward ratios) as class attributes.

### Registration with Strategy Manager
To register a new strategy with the Strategy Manager, you need to:

1. Import the strategy module in `strategy_manager.py`
2. Add the strategy to the `active_strategies` dictionary in the StrategyManager class
3. Update the `process_candle_data` method to include the new strategy in the analysis pipeline
4. Ensure the strategy's signal types are properly handled in the validation methods

The Strategy Manager uses a dictionary to maintain references to active strategies, allowing for dynamic strategy management and easy extension of the system with new trading approaches.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L1083)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L1-L1099)

## Implementing Custom Indicators
The system provides a robust framework for implementing custom technical indicators in the `indicators.py` module. The Indicator Service acts as a facade that coordinates indicator calculations, caching, and storage. To implement a new indicator, you should extend the `TechnicalIndicators` class and add your calculation method following the existing patterns.

### Indicator Implementation Guidelines
When implementing a new technical indicator, follow these guidelines:

1. **Mathematical Accuracy**: Ensure your indicator calculation follows the standard mathematical formula for the indicator.
2. **Error Handling**: Implement proper error handling to manage edge cases such as insufficient data or division by zero.
3. **Performance Optimization**: Use vectorized operations with NumPy where possible to improve calculation speed.
4. **Validation**: Include validation checks to ensure input data meets requirements for the calculation.
5. **Documentation**: Provide clear documentation of the indicator's purpose, parameters, and interpretation.

### Integration with Existing Strategies
To integrate a custom indicator with existing strategies:

1. Add a method to the `IndicatorService` class to expose your indicator calculation
2. Update the `calculate_multiple_indicators` method to include your indicator
3. Modify the strategy's analysis logic to incorporate the new indicator in its decision-making process
4. Update signal validation rules if the new indicator affects signal quality assessment

The Indicator Service already implements caching and database storage, so your custom indicator will automatically benefit from these performance optimizations.

**Section sources**
- [indicators.py](file://app/services/indicators.py#L1-L440)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

## API Endpoints and WebSocket Events
The system exposes a comprehensive set of API endpoints through FastAPI for system control, data retrieval, and monitoring. The API is organized into several routers based on functionality, including strategies, trades, system status, control commands, and Zerodha integration.

### REST API Endpoints
The main API endpoints are defined in `routes.py` and organized into the following categories:

1. **Strategies API**: Endpoints for retrieving strategy status, statistics, and generated signals
2. **Trades API**: Endpoints for managing trade execution and retrieving trade history
3. **System API**: Endpoints for system monitoring and health checks
4. **Control API**: Endpoints for starting and stopping strategy execution
5. **Zerodha API**: Endpoints for Zerodha integration and trading operations

The `/health` endpoint provides a comprehensive system health check that verifies the status of all components and returns detailed metrics.

### WebSocket Events
The system implements WebSocket communication for real-time updates:

1. **Main WebSocket endpoint** (`/ws`): Broadcasts trading signals, system events, and market data updates
2. **WebSocket info endpoint** (`/ws/info`): Provides connection information and system status updates

The WebSocket infrastructure uses a broadcaster pattern implemented in `websocket/broadcaster.py` to efficiently distribute messages to all connected clients.

```mermaid
sequenceDiagram
participant Client
participant API
participant StrategyManager
participant IndicatorService
participant WebSocket
Client->>API : GET /api/v1/strategies/status
API->>StrategyManager : get_strategy_status()
StrategyManager->>IndicatorService : get_latest_adx()
IndicatorService-->>StrategyManager : ADX value
StrategyManager-->>API : Strategy status
API-->>Client : JSON response with strategy status
Client->>WebSocket : Connect to /ws
WebSocket->>Client : Connection established
StrategyManager->>WebSocket : Broadcast signal
WebSocket->>Client : Trading signal notification
Client->>API : POST /api/v1/control/start
API->>StrategyManager : start_strategy_execution()
StrategyManager-->>API : Execution started
API-->>Client : Success response
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L338)
- [routes.py](file://app/api/routes.py#L1-L54)

**Section sources**
- [main.py](file://app/main.py#L1-L338)
- [routes.py](file://app/api/routes.py#L1-L54)

## Asynchronous Programming Best Practices
The trading system is built on FastAPI, which is inherently asynchronous, requiring careful consideration of async programming patterns to ensure optimal performance and reliability.

### Async/Await Patterns
Follow these best practices when writing asynchronous code:

1. **Use async/await consistently**: When calling an async function, always use await to properly handle the coroutine
2. **Avoid blocking operations**: Never use time.sleep() or other blocking calls in async functions; use asyncio.sleep() instead
3. **Proper error handling**: Use try/except blocks within async functions to handle exceptions properly
4. **Resource management**: Use async context managers for proper cleanup of resources

### Concurrency Considerations
The system handles multiple concurrent operations, including:

1. **Parallel strategy execution**: Multiple strategies can analyze different symbols simultaneously
2. **Database operations**: Database queries are performed asynchronously to avoid blocking the event loop
3. **External API calls**: Integration with Zerodha and other external services uses async HTTP clients

The Strategy Manager uses asyncio.gather() to execute multiple startup and shutdown tasks concurrently, improving system initialization and shutdown times.

**Section sources**
- [main.py](file://app/main.py#L1-L338)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

## Debugging and Testing
The system provides several tools and techniques for debugging and testing trading strategies and system components.

### Debugging Techniques
Use the following approaches for debugging:

1. **Enhanced logging**: The system uses structured logging with different severity levels (DEBUG, INFO, WARNING, ERROR) to track system behavior
2. **Backtesting scripts**: The `scripts` directory contains various backtesting scripts that allow you to test strategies with historical data
3. **Signal analysis**: Use the comprehensive signal analysis scripts to examine trading signal quality and performance
4. **Real-time monitoring**: The WebSocket interface allows you to monitor trading signals and system events in real-time

### Testing Framework
The system includes a comprehensive testing framework with:

1. **Unit tests**: Test individual components and functions in isolation
2. **Integration tests**: Test the interaction between components
3. **Backtesting validation**: Verify strategy performance against historical data
4. **Edge case testing**: Test system behavior under extreme market conditions

The test scripts in the `tests` directory provide examples of how to test various components of the system.

**Section sources**
- [main.py](file://app/main.py#L1-L338)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)
- [indicators.py](file://app/services/indicators.py#L1-L440)

## Contribution Guidelines
To contribute to the development of the trading system, follow these guidelines:

### Code Style Requirements
Adhere to the following coding standards:

1. **PEP 8 compliance**: Follow Python's official style guide for code formatting
2. **Type hints**: Use type annotations for all function parameters and return values
3. **Docstrings**: Provide comprehensive docstrings for all modules, classes, and functions
4. **Meaningful names**: Use descriptive variable and function names that clearly indicate their purpose

### Pull Request Workflow
Follow this workflow when submitting changes:

1. **Create a feature branch**: Branch from the main branch for your changes
2. **Implement changes**: Make your modifications following the code style requirements
3. **Write tests**: Add appropriate tests for new functionality
4. **Run existing tests**: Ensure existing tests pass with your changes
5. **Submit pull request**: Create a pull request with a clear description of your changes
6. **Address feedback**: Respond to code review comments and make requested changes
7. **Merge**: Once approved, merge your changes into the main branch

### Documentation Updates
When adding new features or modifying existing ones, update the documentation accordingly:

1. **Update this Developer Guide**: Add sections for new components or modify existing sections to reflect changes
2. **Update inline comments**: Ensure code comments accurately reflect the current implementation
3. **Update docstrings**: Keep function and class docstrings up to date

**Section sources**
- [main.py](file://app/main.py#L1-L338)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

## Performance Optimization
The trading system implements several performance optimization techniques to ensure efficient operation under real-time market conditions.

### Memory Management
The system uses the following memory management strategies:

1. **Caching**: The Indicator Service caches recent indicator calculations to avoid redundant computations
2. **Limited history**: The Strategy Manager maintains a limited history of candle data for each symbol using deques with maximum lengths
3. **Efficient data structures**: Use of NumPy arrays for mathematical calculations and pandas DataFrames for data analysis

### Algorithm Optimization
Key algorithm optimizations include:

1. **Vectorized operations**: Use of NumPy for vectorized mathematical operations instead of Python loops
2. **Early termination**: Algorithms include early termination conditions to avoid unnecessary calculations
3. **Batch processing**: Related operations are batched to minimize overhead

### System Performance
The system monitors its own performance through the system monitor service, which tracks:

1. **Processing latency**: Time taken to process candle data and generate signals
2. **Memory usage**: Current memory consumption and trends
3. **CPU utilization**: CPU usage patterns and peaks
4. **Error rates**: Frequency and types of errors encountered

These metrics are exposed through the health check endpoint and can be used to identify performance bottlenecks.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)
- [indicators.py](file://app/services/indicators.py#L1-L440)
- [main.py](file://app/main.py#L1-L338)
# Strategy Manager

<cite>
**Referenced Files in This Document**   
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py)
- [broadcaster.py](file://app/websocket/broadcaster.py)
- [zerodha_integration.py](file://app/services/zerodha_integration.py)
- [candle_aggregator.py](file://app/services/candle_aggregator.py)
- [strategy.py](file://app/api/endpoints/strategy.py)
- [strategies.py](file://app/api/endpoints/strategies.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Core Architecture](#core-architecture)
3. [Strategy Lifecycle Management](#strategy-lifecycle-management)
4. [Signal Generation and Validation](#signal-generation-and-validation)
5. [Integration with Market Data and Zerodha](#integration-with-market-data-and-zerodha)
6. [WebSocket Broadcasting and Real-time Updates](#websocket-broadcasting-and-real-time-updates)
7. [Error Handling and State Management](#error-handling-and-state-management)
8. [Performance Considerations](#performance-considerations)
9. [API Endpoints and Monitoring](#api-endpoints-and-monitoring)
10. [Conclusion](#conclusion)

## Introduction

The Strategy Manager component serves as the central orchestrator for trading strategy execution in the NIFTY 50 Trading System. It coordinates the lifecycle of multiple trading strategies, processes real-time market data, generates validated trading signals, and interfaces with risk management and execution systems. The component is designed to handle concurrent strategy execution while maintaining strict validation criteria for signal quality and risk parameters.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)

## Core Architecture

The Strategy Manager implements a centralized service pattern that manages multiple active trading strategies through a unified interface. The architecture follows a modular design with clear separation of concerns between strategy execution, signal validation, and system coordination.

```mermaid
classDiagram
class StrategyManager {
+is_active : bool
+processed_symbols : Dict[str, datetime]
+symbol_candle_history : Dict[str, deque]
+active_strategies : Dict[str, Strategy]
+generated_signals : List[Signal]
+strategy_statistics : Dict[str, Any]
+min_candles_required : int
+max_signals_per_symbol : int
+signal_cooldown_minutes : int
+start_strategy_execution() void
+stop_strategy_execution() void
+process_candle_data(symbol : str, candle : CandleDataSchema) List[Any]
+get_strategy_status() Dict[str, Any]
+get_recent_signals(limit : int) List[Any]
+get_symbol_signals(symbol : str) List[Any]
}
class Strategy {
<<interface>>
+analyze_symbol(symbol : str, candles : List[CandleDataSchema]) Optional[Signal]
+get_strategy_statistics() Dict[str, Any]
}
class ConsolidationBreakoutStrategy {
+analyze_symbol(symbol : str, candles : List[CandleDataSchema]) Optional[BreakoutSignal]
+get_strategy_statistics() Dict[str, Any]
}
class EMATrapStrategy {
+analyze_symbol(symbol : str, candles : List[CandleDataSchema]) Optional[TrapSignal]
+get_strategy_statistics() Dict[str, Any]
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
}
class ConsolidationBox {
+symbol : str
+start_time : datetime
+end_time : datetime
+resistance_level : float
+support_level : float
+candle_count : int
+avg_body_percent : float
}
StrategyManager --> Strategy : "uses"
StrategyManager --> BreakoutSignal : "generates"
StrategyManager --> TrapSignal : "generates"
StrategyManager --> ConsolidationBox : "manages"
Strategy "1" -- "many" StrategyManager : "contains"
BreakoutSignal "1" -- "many" StrategyManager : "stores"
TrapSignal "1" -- "many" StrategyManager : "stores"
ConsolidationBox "1" -- "many" StrategyManager : "tracks"
ConsolidationBreakoutStrategy ..|> Strategy
EMATrapStrategy ..|> Strategy
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L1-L1083)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L1-L1099)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)

## Strategy Lifecycle Management

The Strategy Manager provides comprehensive control over the lifecycle of trading strategies through explicit start and stop operations. The lifecycle management ensures proper initialization, execution, and termination of strategy operations while maintaining system stability.

### Initialization and Startup

The Strategy Manager initializes with predefined parameters for strategy execution, including minimum candle requirements, maximum signals per symbol, and signal cooldown periods. During startup, it establishes connections with active trading strategies and prepares the execution environment.

```mermaid
sequenceDiagram
participant API as "API Endpoint"
participant SM as "StrategyManager"
participant CB as "ConsolidationBreakout"
participant ET as "EMATrap"
API->>SM : POST /api/v1/strategies/start
SM->>SM : Validate current state
alt Already active
SM-->>API : Return warning
else Not active
SM->>SM : Set is_active = True
SM->>SM : Initialize strategy statistics
SM->>CB : Initialize strategy state
SM->>ET : Initialize strategy state
SM-->>API : Return success
end
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L100-L125)
- [strategies.py](file://app/api/endpoints/strategies.py#L25-L45)

### Strategy Execution Control

The Strategy Manager provides explicit methods for starting and stopping strategy execution, ensuring proper state management and resource cleanup.

```python
[SPEC SYMBOL](file://app/services/strategy_manager.py#L100-L125)
[SPEC SYMBOL](file://app/services/strategy_manager.py#L127-L140)
```

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L100-L140)

## Signal Generation and Validation

The Strategy Manager coordinates signal generation across multiple trading strategies and applies rigorous validation to ensure signal quality and risk compliance.

### Signal Processing Workflow

The signal generation process follows a structured workflow that ensures data integrity, timing compliance, and signal quality.

```mermaid
flowchart TD
Start([Start process_candle_data]) --> ValidateActive{"is_active?"}
ValidateActive --> |No| ReturnEmpty["Return []"]
ValidateActive --> |Yes| AddToHistory["Add candle to symbol_candle_history"]
AddToHistory --> CheckDataCount{"len(candle_history) >= min_candles_required?"}
CheckDataCount --> |No| ReturnEmpty
CheckDataCount --> |Yes| CheckTradingTime{"_is_trading_time_active()?"}
CheckTradingTime --> |No| ReturnEmpty
CheckTradingTime --> |Yes| CheckCooldown{"_check_signal_cooldown(symbol)?"}
CheckCooldown --> |No| ReturnEmpty
CheckCooldown --> |Yes| ProcessConsolidation["Process consolidation_breakout_strategy"]
ProcessConsolidation --> ValidateBreakout{"_validate_breakout_signal(signal)?"}
ValidateBreakout --> |Yes| StoreBreakout["Store signal in generated_signals"]
ValidateBreakout --> |No| SkipBreakout["Skip signal"]
StoreBreakout --> ProcessEMA["Process ema_trap_strategy"]
ProcessEMA --> ValidateTrap{"_validate_trap_signal(signal)?"}
ValidateTrap --> |Yes| StoreTrap["Store signal in generated_signals"]
ValidateTrap --> |No| SkipTrap["Skip signal"]
StoreTrap --> ReturnSignals["Return generated_signals"]
SkipTrap --> ReturnSignals
SkipBreakout --> ProcessEMA
ReturnEmpty --> End([End])
ReturnSignals --> End
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L142-L280)

### Signal Validation Criteria

The Strategy Manager applies strict validation criteria to ensure that generated signals meet quality and risk requirements before being accepted.

```python
[SPEC SYMBOL](file://app/services/strategy_manager.py#L282-L358)
[SPEC SYMBOL](file://app/services/strategy_manager.py#L360-L408)
```

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L282-L408)

## Integration with Market Data and Zerodha

The Strategy Manager integrates with market data systems and the Zerodha trading platform to enable real-time strategy execution and trade management.

### Market Data Integration

The Strategy Manager receives real-time market data through the candle aggregator service, which processes tick data into 1-minute OHLCV candles for strategy analysis.

```mermaid
sequenceDiagram
participant MD as "Market Data"
participant CA as "CandleAggregator"
participant SM as "StrategyManager"
participant CB as "ConsolidationBreakout"
participant ET as "EMATrap"
MD->>CA : Tick data
CA->>CA : Aggregate into 1-min candle
CA->>SM : _handle_completed_candle(candle)
SM->>SM : Convert to CandleDataSchema
SM->>SM : process_candle_data(symbol, candle_schema)
SM->>CB : analyze_symbol(symbol, candle_history)
SM->>ET : analyze_symbol(symbol, candle_history)
CB-->>SM : BreakoutSignal (optional)
ET-->>SM : TrapSignal (optional)
SM->>SM : Validate and store signals
```

**Diagram sources**
- [candle_aggregator.py](file://app/services/candle_aggregator.py#L240-L280)
- [strategy_manager.py](file://app/services/strategy_manager.py#L142-L280)

### Zerodha Integration

The Strategy Manager interfaces with the Zerodha trading platform through a comprehensive integration service that manages API connections, market data, and order execution.

```mermaid
classDiagram
class ZerodhaIntegrationService {
+initialized : bool
+initialization_time : datetime
+client : ZerodhaKiteClient
+market_data_service : ZerodhaMarketDataService
+order_manager : ZerodhaOrderManager
+initialize() bool
+get_integration_status() Dict[str, Any]
+health_check() Dict[str, Any]
}
class ZerodhaKiteClient {
+validate_session() bool
+get_connection_status() Dict[str, Any]
}
class ZerodhaMarketDataService {
+initialize_zerodha_provider(client) void
+fetch_live_data(symbols) Dict[str, Any]
+get_market_status() Dict[str, Any]
}
class ZerodhaOrderManager {
+initialize_zerodha_order_manager(client) ZerodhaOrderManager
+get_order_statistics() Dict[str, Any]
}
StrategyManager --> ZerodhaIntegrationService : "uses for trading"
ZerodhaIntegrationService --> ZerodhaKiteClient : "manages"
ZerodhaIntegrationService --> ZerodhaMarketDataService : "manages"
ZerodhaIntegrationService --> ZerodhaOrderManager : "manages"
```

**Diagram sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L370)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)

**Section sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L370)

## WebSocket Broadcasting and Real-time Updates

The Strategy Manager integrates with the WebSocket broadcasting system to provide real-time updates on trading signals and strategy status to connected clients.

### Real-time Broadcasting Architecture

The broadcasting system enables real-time communication between the Strategy Manager and frontend clients, ensuring timely delivery of trading signals and system events.

```mermaid
classDiagram
class RealTimeBroadcaster {
+is_broadcasting : bool
+broadcast_tasks : Dict[str, asyncio.Task]
+latest_candles : Dict[str, Any]
+broadcast_intervals : Dict[str, int]
+start_broadcasting() void
+stop_broadcasting() void
+broadcast_signal_alert(signal_data) void
+broadcast_candle_update(candle) void
+_tick_processing_loop() void
+_system_status_loop() void
+_statistics_loop() void
}
class WebSocketManager {
+connections : Dict[str, WebSocket]
+broadcast(message, subscription_filter) void
+subscribe(websocket, subscription_type) void
+unsubscribe(websocket) void
}
class CandleAggregatorService {
+candle_builders : Dict[str, CandleBuilder]
+completed_candles : deque
+subscribers : List[callable]
+process_tick_data(tick_data) Optional[CandleData]
+_handle_completed_candle(candle) void
}
StrategyManager --> RealTimeBroadcaster : "generates signals"
RealTimeBroadcaster --> WebSocketManager : "sends messages"
CandleAggregatorService --> RealTimeBroadcaster : "sends candles"
RealTimeBroadcaster --> StrategyManager : "provides market data"
WebSocketManager --> Frontend : "real-time updates"
```

**Diagram sources**
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L433)
- [candle_aggregator.py](file://app/services/candle_aggregator.py#L1-L328)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)

### Signal Broadcasting Workflow

When a valid trading signal is generated, the Strategy Manager triggers a broadcasting sequence that delivers the signal to subscribed clients.

```mermaid
sequenceDiagram
participant SM as "StrategyManager"
participant RB as "RealTimeBroadcaster"
participant WM as "WebSocketManager"
participant Client as "Frontend Client"
SM->>SM : Generate valid trading signal
SM->>RB : broadcast_signal_alert(signal_data)
RB->>RB : Create message object
RB->>WM : broadcast(message, subscription_filter=Signals)
WM->>WM : Filter connected clients
WM->>Client : Send signal message
Client->>Client : Update UI with new signal
```

**Diagram sources**
- [broadcaster.py](file://app/websocket/broadcaster.py#L150-L170)
- [strategy_manager.py](file://app/services/strategy_manager.py#L240-L280)

**Section sources**
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L433)

## Error Handling and State Management

The Strategy Manager implements robust error handling and state management to ensure system reliability and prevent state desynchronization.

### Error Handling Strategy

The component uses a comprehensive error handling approach that includes validation, exception handling, and graceful degradation.

```python
[SPEC SYMBOL](file://app/services/strategy_manager.py#L100-L125)
[SPEC SYMBOL](file://app/services/strategy_manager.py#L127-L140)
[SPEC SYMBOL](file://app/services/strategy_manager.py#L142-L280)
```

### Race Condition Prevention

The Strategy Manager addresses potential race conditions during concurrent execution through careful state management and validation.

```mermaid
flowchart TD
A([Concurrent Signal Generation]) --> B{"Same symbol?"}
B --> |No| C[Process independently]
B --> |Yes| D{"Within cooldown period?"}
D --> |Yes| E[Reject new signal]
D --> |No| F[Process new signal]
F --> G[Update last_signal_time]
C --> H[Return signals]
E --> H
G --> H
H --> I([End])
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L225-L240)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L225-L240)

## Performance Considerations

The Strategy Manager is designed with performance optimization in mind, focusing on minimizing latency between signal detection and execution.

### Latency Optimization

The component implements several strategies to reduce processing latency and ensure timely signal generation.

```mermaid
flowchart LR
A[Tick Data Arrival] --> B[Candle Aggregation]
B --> C{1-Minute Boundary?}
C --> |No| D[Continue Aggregation]
C --> |Yes| E[Candle Completion]
E --> F[Strategy Processing]
F --> G{Valid Signal?}
G --> |Yes| H[Signal Validation]
H --> I[Signal Broadcasting]
I --> J[Execution System]
G --> |No| K[Discard]
D --> A
K --> A
J --> L[Trade Execution]
```

**Diagram sources**
- [candle_aggregator.py](file://app/services/candle_aggregator.py#L240-L280)
- [strategy_manager.py](file://app/services/strategy_manager.py#L142-L280)

### Processing Efficiency

The Strategy Manager optimizes processing efficiency through several mechanisms:

1. **Candle History Management**: Uses deque with maxlen to automatically manage candle history size
2. **Early Validation**: Performs quick validation checks before expensive processing
3. **Asynchronous Processing**: Uses async/await pattern for non-blocking operations
4. **Batch Processing**: Processes multiple symbols efficiently

```python
[SPEC SYMBOL](file://app/services/strategy_manager.py#L40-L45)
[SPEC SYMBOL](file://app/services/strategy_manager.py#L200-L220)
```

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L40-L45)

## API Endpoints and Monitoring

The Strategy Manager exposes a comprehensive set of API endpoints for monitoring and control, enabling external systems and users to interact with the strategy execution system.

### REST API Endpoints

The component provides several REST API endpoints for strategy management and monitoring.

```mermaid
classDiagram
class StrategyAPI {
+GET /api/v1/strategies/status
+POST /api/v1/strategies/start
+POST /api/v1/strategies/stop
+GET /api/v1/strategies/signals
+GET /api/v1/strategies/signals/{symbol}
+GET /api/v1/strategies/reversal-monitoring
+GET /api/v1/strategies/reversal-monitoring/{symbol}
+GET /api/v1/strategies/consolidation-boxes
+GET /api/v1/strategies/consolidation-boxes/{symbol}
+GET /api/v1/strategies/statistics
+GET /api/v1/strategies/performance
}
class StrategyManager {
+get_strategy_status() Dict[str, Any]
+start_strategy_execution() void
+stop_strategy_execution() void
+get_recent_signals(limit) List[Any]
+get_symbol_signals(symbol) List[Any]
+get_reversal_monitoring_status() Dict[str, Dict[str, Any]]
+get_active_consolidation_boxes() Dict[str, ConsolidationBox]
}
StrategyAPI --> StrategyManager : "calls methods"
```

**Diagram sources**
- [strategies.py](file://app/api/endpoints/strategies.py#L1-L414)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)

### Monitoring and Statistics

The Strategy Manager provides detailed monitoring capabilities through its status and statistics endpoints.

```python
[SPEC SYMBOL](file://app/services/strategy_manager.py#L410-L455)
[SPEC SYMBOL](file://app/api/endpoints/strategies.py#L350-L413)
```

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L410-L455)
- [strategies.py](file://app/api/endpoints/strategies.py#L350-L413)

## Conclusion

The Strategy Manager component serves as the central nervous system of the NIFTY 50 Trading System, orchestrating the execution of multiple trading strategies with precision and reliability. Its architecture balances flexibility with robustness, allowing for the integration of diverse trading strategies while maintaining strict control over signal quality and risk parameters. The component's integration with market data systems, Zerodha trading platform, and WebSocket broadcasting enables real-time decision making and execution. Through comprehensive error handling, state management, and performance optimization, the Strategy Manager ensures reliable operation in the fast-paced environment of algorithmic trading.
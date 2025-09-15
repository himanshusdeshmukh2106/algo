# Component Interactions

<cite>
**Referenced Files in This Document**   
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [risk_manager.py](file://app/services/risk_manager.py)
- [trade_manager.py](file://app/services/trade_manager.py)
- [broadcaster.py](file://app/websocket/broadcaster.py)
- [manager.py](file://app/websocket/manager.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Core Component Overview](#core-component-overview)
3. [Strategy Manager Coordination](#strategy-manager-coordination)
4. [Event-Driven Communication](#event-driven-communication)
5. [Signal Generation to Trade Execution Flow](#signal-generation-to-trade-execution-flow)
6. [Service Initialization and Singleton Patterns](#service-initialization-and-singleton-patterns)
7. [Thread-Safe Considerations in Async Context](#thread-safe-considerations-in-async-context)
8. [Common Issues and Solutions](#common-issues-and-solutions)
9. [Conclusion](#conclusion)

## Introduction
This document details the component interaction patterns within the trading system, focusing on how the strategy_manager coordinates with market_data, risk_manager, and trade_manager during signal generation and execution. It explains the event-driven communication via WebSocket broadcaster for real-time status updates, using sequence diagrams to illustrate the flow from pattern detection to trade execution. The document includes concrete examples from code showing service initialization and inter-service method calls, explains the use of singleton patterns in service managers, and addresses thread-safe considerations in async context. Common issues such as race conditions and message ordering are also addressed with solutions implemented in the codebase.

## Core Component Overview
The trading system consists of several core components that work together to detect patterns, generate signals, manage risk, execute trades, and broadcast real-time updates. These components include the strategy_manager, risk_manager, trade_manager, and WebSocket broadcaster. Each component plays a specific role in the trading pipeline, from receiving market data to executing trades and providing real-time feedback to the frontend.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L50)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L50)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L50)
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L50)

## Strategy Manager Coordination
The strategy_manager is responsible for coordinating between the market_data, risk_manager, and trade_manager components. It receives real-time candle data from the market data pipeline, feeds this data to active trading strategies, collects and validates trading signals, manages strategy performance tracking, and coordinates with the trade execution systems.

The strategy_manager initializes with default parameters such as the minimum number of candles required for analysis, maximum signals per symbol per day, and signal cooldown minutes. It maintains a history of candle data for each symbol and processes new candle data through active trading strategies like consolidation_breakout and ema_trap.

```mermaid
sequenceDiagram
participant MarketData as Market Data Service
participant StrategyManager as Strategy Manager
participant RiskManager as Risk Manager
participant TradeManager as Trade Manager
MarketData->>StrategyManager : New Candle Data
StrategyManager->>StrategyManager : Process Candle Data
StrategyManager->>StrategyManager : Check Trading Time Window
StrategyManager->>StrategyManager : Check Signal Cooldown
StrategyManager->>StrategyManager : Analyze with Strategies
alt Valid Signal Generated
StrategyManager->>RiskManager : Validate Trade Parameters
RiskManager-->>StrategyManager : Validation Result
alt Approved
StrategyManager->>TradeManager : Execute Signal
TradeManager-->>StrategyManager : Trade ID
StrategyManager->>StrategyManager : Log Signal Generation
end
end
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L39-L72)
- [risk_manager.py](file://app/services/risk_manager.py#L150-L200)
- [trade_manager.py](file://app/services/trade_manager.py#L150-L200)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L100)

## Event-Driven Communication
The system uses WebSocket broadcaster for real-time status updates to the frontend. The broadcaster subscribes to various events such as completed candles, trading signals, trade updates, pattern updates, system events, and risk alerts. When an event occurs, the broadcaster formats the message and sends it to all connected clients who have subscribed to that type of event.

The WebSocket manager handles client connections, maintains subscriptions, and ensures message delivery even during temporary disconnections by queuing messages for reconnected clients. It also performs health monitoring of connections, detecting and cleaning up stale connections based on heartbeat messages.

```mermaid
sequenceDiagram
participant Frontend as Frontend Client
participant WebSocketManager as WebSocket Manager
participant Broadcaster as RealTimeBroadcaster
Frontend->>WebSocketManager : Connect
WebSocketManager-->>Frontend : Connection Status
Frontend->>WebSocketManager : Subscribe to Signals
WebSocketManager->>Frontend : Subscription Confirm
Broadcaster->>WebSocketManager : Broadcast Signal Alert
WebSocketManager->>Frontend : Signal Alert Message
Frontend->>WebSocketManager : Heartbeat
WebSocketManager->>Frontend : Pong
```

**Diagram sources**
- [broadcaster.py](file://app/websocket/broadcaster.py#L100-L150)
- [manager.py](file://app/websocket/manager.py#L100-L150)

**Section sources**
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L100)
- [manager.py](file://app/websocket/manager.py#L1-L100)

## Signal Generation to Trade Execution Flow
The flow from pattern detection to trade execution involves several steps coordinated by the strategy_manager. When new candle data arrives, the strategy_manager processes it through active trading strategies. If a valid signal is generated, it is validated against risk parameters before being passed to the trade_manager for execution.

The process begins with the receipt of new candle data, which triggers analysis by the active strategies. If a signal is generated, it undergoes validation for price validity, risk-reward ratio, and ADX values. Once validated, the signal is passed to the risk_manager for further validation against position sizing and daily loss limits. If approved, the signal is executed by the trade_manager, which creates a trade record and begins monitoring the position.

```mermaid
sequenceDiagram
participant MarketData as Market Data
participant StrategyManager as Strategy Manager
participant RiskManager as Risk Manager
participant TradeManager as Trade Manager
participant Database as Database
MarketData->>StrategyManager : New Candle Data
StrategyManager->>StrategyManager : Analyze with Strategies
alt Signal Generated
StrategyManager->>StrategyManager : Validate Signal Parameters
alt Valid
StrategyManager->>RiskManager : Validate Trade Risk
RiskManager-->>StrategyManager : Approval Status
alt Approved
StrategyManager->>TradeManager : Execute Signal
TradeManager->>Database : Save Trade Record
Database-->>TradeManager : Saved Trade
TradeManager-->>StrategyManager : Trade ID
StrategyManager->>StrategyManager : Update Statistics
end
end
end
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L150-L200)
- [risk_manager.py](file://app/services/risk_manager.py#L200-L250)
- [trade_manager.py](file://app/services/trade_manager.py#L200-L250)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L100-L200)
- [risk_manager.py](file://app/services/risk_manager.py#L100-L200)
- [trade_manager.py](file://app/services/trade_manager.py#L100-L200)

## Service Initialization and Singleton Patterns
The system uses singleton patterns for service managers to ensure that there is only one instance of each service throughout the application. This is achieved by creating a global instance of each service at the module level, which can be imported and used by other components.

The strategy_manager, risk_manager, trade_manager, and real_time_broadcaster are all implemented as singleton instances. This pattern ensures that all components interact with the same instance of each service, maintaining consistent state across the application. The singleton pattern also simplifies dependency management, as components can import the global instance without needing to pass it through multiple layers of the application.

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
+__init__() : void
+start_strategy_execution() : Coroutine
+stop_strategy_execution() : void
+process_candle_data(symbol : str, candle : CandleDataSchema) : List[Any]
+_is_trading_time_active() : bool
+_check_signal_cooldown(symbol : str) : bool
+_validate_breakout_signal(signal : BreakoutSignal) : Coroutine[bool]
+_validate_trap_signal(signal : TrapSignal) : Coroutine[bool]
+_update_strategy_statistics() : Coroutine
+get_strategy_status() : Coroutine[Dict[str, Any]]
+get_recent_signals(limit : int) : List[Any]
+get_symbol_signals(symbol : str) : List[Any]
+get_active_consolidation_boxes() : Dict[str, ConsolidationBox]
+get_reversal_monitoring_status() : Dict[str, Dict[str, Any]]
}
class RiskManager {
+position_sizer : PositionSizer
+risk_monitor : RiskMonitor
+current_risk_metrics : Optional[RiskMetrics]
+risk_alerts : List[Dict[str, Any]]
+monitoring_active : bool
+emergency_stop_active : bool
+__init__() : void
+validate_new_trade(symbol : str, entry_price : float, stop_loss : float, quantity : int) : Coroutine[Dict[str, Any]]
+calculate_risk_metrics() : Coroutine[RiskMetrics]
+_check_risk_alerts() : Coroutine
+should_halt_trading() : bool
+get_risk_alerts() : List[Dict[str, Any]]
+calculate_optimal_position_size(entry_price : float, stop_loss : float) : int
+get_risk_summary() : Coroutine[Dict[str, Any]]
}
class TradeManager {
+active_positions : Dict[str, Position]
+trade_executor : TradeExecutor
+monitoring_active : bool
+monitoring_task : Optional[asyncio.Task]
+_lock : asyncio.Lock
+__init__() : void
+execute_signal(signal : TradingSignalSchema) : Coroutine[Optional[str]]
+close_trade(trade_id : str, exit_price : float, exit_reason : ExitReason) : Coroutine[bool]
+move_to_breakeven(trade_id : str) : Coroutine[bool]
+start_monitoring() : Coroutine
+stop_monitoring() : void
+_monitoring_loop() : Coroutine
+_update_positions() : Coroutine
+_check_exit_conditions() : Coroutine
+_should_trigger_stop_loss(trade : TradeSchema, current_price : float) : bool
+_should_trigger_target(trade : TradeSchema, current_price : float) : bool
+position_monitoring_active() : bool
+get_active_positions() : Dict[str, Position]
+get_position(trade_id : str) : Optional[Position]
+get_trade_statistics() : Coroutine[Dict[str, Any]]
}
class RealTimeBroadcaster {
+is_broadcasting : bool
+broadcast_tasks : Dict[str, asyncio.Task]
+latest_candles : Dict[str, Any]
+broadcast_intervals : Dict[str, int]
+__init__() : void
+start_broadcasting() : Coroutine
+stop_broadcasting() : void
+_on_candle_completed(candle) : Coroutine
+broadcast_candle_update(candle) : Coroutine
+broadcast_signal_alert(signal_data : Dict[str, Any]) : Coroutine
+broadcast_trade_update(trade_data : Dict[str, Any]) : Coroutine
+broadcast_pattern_update(pattern_data : Dict[str, Any]) : Coroutine
+broadcast_system_event(event_type : str, message : str, details : Optional[Dict[str, Any]]) : Coroutine
+broadcast_risk_alert(alert_data : Dict[str, Any]) : Coroutine
+_tick_processing_loop() : Coroutine
+_system_status_loop() : Coroutine
+_statistics_loop() : Coroutine
+broadcast_portfolio_update() : Coroutine
+get_broadcast_status() : Dict[str, Any]
+get_recent_candles(symbol : str, count : int) : List[Dict[str, Any]]
+get_latest_candle(symbol : str) : Optional[Dict[str, Any]]
}
StrategyManager : strategy_manager
RiskManager : risk_manager
TradeManager : trade_manager
RealTimeBroadcaster : real_time_broadcaster
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L39-L72)
- [risk_manager.py](file://app/services/risk_manager.py#L100-L120)
- [trade_manager.py](file://app/services/trade_manager.py#L100-L120)
- [broadcaster.py](file://app/websocket/broadcaster.py#L100-L120)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L50)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L50)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L50)
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L50)

## Thread-Safe Considerations in Async Context
The system addresses thread-safety concerns in its asynchronous context through the use of asyncio.Lock for critical sections and proper state management. The trade_manager uses an asyncio.Lock to protect position updates, preventing race conditions when multiple coroutines attempt to modify the same position simultaneously.

The WebSocket manager maintains a dictionary of connections and uses async-safe operations to add, remove, and iterate over connections. It also handles disconnections gracefully by catching WebSocketDisconnect exceptions and cleaning up connection state. The broadcaster uses asyncio tasks for different broadcast loops, ensuring that each loop runs independently without blocking others.

Error handling is implemented throughout the system using try-except blocks and error recovery managers that can handle different categories and severities of errors. This ensures that transient errors do not crash the system and that appropriate recovery actions can be taken.

**Section sources**
- [trade_manager.py](file://app/services/trade_manager.py#L100-L120)
- [manager.py](file://app/websocket/manager.py#L100-L120)
- [broadcaster.py](file://app/websocket/broadcaster.py#L100-L120)

## Common Issues and Solutions
The system addresses several common issues in distributed, real-time trading systems:

### Race Conditions
Race conditions are prevented through the use of asyncio.Lock in the trade_manager for position updates. This ensures that only one coroutine can modify a position at a time, preventing inconsistent state.

### Message Ordering
Message ordering is maintained through the use of sequential processing in the broadcaster's loops. Each broadcast loop processes messages in the order they are received, and the WebSocket manager ensures that messages are sent to clients in the order they are queued.

### Connection Reliability
Connection reliability is improved through heartbeat monitoring and message queuing. The WebSocket manager detects stale connections based on heartbeat messages and cleans them up. For reconnected clients, queued messages are sent to ensure they receive missed updates.

### Error Recovery
Error recovery is implemented through retry mechanisms with exponential backoff and jitter. The system uses retry configurations for trade execution and other critical operations, with configurable parameters for maximum attempts, base delay, and maximum delay.

### Resource Management
Resource management is handled through proper cleanup of tasks and connections. The broadcaster and WebSocket manager both have methods to stop their monitoring loops and clean up resources when no longer needed.

**Section sources**
- [trade_manager.py](file://app/services/trade_manager.py#L100-L150)
- [manager.py](file://app/websocket/manager.py#L100-L150)
- [broadcaster.py](file://app/websocket/broadcaster.py#L100-L150)

## Conclusion
The trading system demonstrates a well-architected approach to component interaction, with clear separation of concerns and well-defined interfaces between components. The strategy_manager effectively coordinates between market_data, risk_manager, and trade_manager, ensuring that signals are properly validated before execution. The event-driven communication via WebSocket broadcaster provides real-time updates to the frontend, enhancing the user experience.

The use of singleton patterns for service managers ensures consistent state across the application, while thread-safe considerations in the async context prevent race conditions and ensure reliable operation. The system addresses common issues such as race conditions, message ordering, and connection reliability with robust solutions implemented in the codebase.

Overall, the component interaction patterns in this trading system provide a solid foundation for reliable, real-time trading operations with proper risk management and user feedback.
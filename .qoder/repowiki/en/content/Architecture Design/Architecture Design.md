# Architecture Design

<cite>
**Referenced Files in This Document**   
- [config.py](file://app/core/config.py)
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [market_data.py](file://app/services/market_data.py)
- [risk_manager.py](file://app/services/risk_manager.py)
- [trade_manager.py](file://app/services/trade_manager.py)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py)
- [broadcaster.py](file://app/websocket/broadcaster.py)
- [api-gateway/src/routes.py](file://algo-architecture/api-gateway/src/routes.py)
- [market-data-service/src/market_data.py](file://algo-architecture/market-data-service/src/market_data.py)
- [risk-management-service/src/risk_manager.py](file://algo-architecture/risk-management-service/src/risk_manager.py)
- [trading-service/src/trade_manager.py](file://algo-architecture/trading-service/src/trade_manager.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Project Structure](#project-structure)
3. [Core Components](#core-components)
4. [Architecture Overview](#architecture-overview)
5. [Detailed Component Analysis](#detailed-component-analysis)
6. [Dependency Analysis](#dependency-analysis)
7. [Performance Considerations](#performance-considerations)
8. [Troubleshooting Guide](#troubleshooting-guide)
9. [Conclusion](#conclusion)

## Introduction
The NIFTY 50 Trading System is a sophisticated algorithmic trading platform designed for real-time market analysis, pattern detection, and automated trade execution. This document provides comprehensive architectural documentation for the system's layered design, component interactions, and microservices-inspired structure. The system follows an MVC-like pattern with clear separation between API layer, business services, trading strategies, and data access components. It leverages dependency injection for configuration management, singleton patterns for service managers, and event-driven architecture for real-time updates via WebSocket broadcasting.

## Project Structure

```mermaid
graph TB
subgraph "Main Application"
A[app]
A --> B[api]
A --> C[core]
A --> D[database]
A --> E[models]
A --> F[services]
A --> G[strategies]
A --> H[websocket]
A --> I[main.py]
end
subgraph "Microservices Architecture"
J[algo-architecture]
J --> K[api-gateway]
J --> L[market-data-service]
J --> M[risk-management-service]
J --> N[trading-service]
J --> O[shared]
J --> P[frontend]
end
subgraph "Supporting Components"
Q[scripts]
R[tests]
S[reports]
T[static]
end
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L50)
- [api-gateway/src/routes.py](file://algo-architecture/api-gateway/src/routes.py#L1-L20)

**Section sources**
- [main.py](file://app/main.py#L1-L100)
- [routes.py](file://algo-architecture/api-gateway/src/routes.py#L1-L50)

## Core Components

The system's core components are organized into a layered architecture with distinct responsibilities. The API layer handles client requests and WebSocket connections, while the services layer contains business logic for market data processing, risk management, and trade execution. Strategy implementations are isolated in dedicated modules, allowing for easy extension and modification. Data access is abstracted through repository patterns, and configuration is centrally managed.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L50)
- [market_data.py](file://app/services/market_data.py#L1-L30)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L30)

## Architecture Overview

```mermaid
graph TD
Client[Client Application] --> API[API Gateway]
API --> WebSocket[WebSocket Server]
API --> Auth[Authentication Service]
subgraph "Core Services"
SM[Strategy Manager]
MD[Market Data Service]
RM[Risk Manager]
TM[Trade Manager]
end
API --> SM
SM --> MD
SM --> RM
RM --> TM
SM --> TM
subgraph "External Systems"
Zerodha[Zerodha API]
DB[(Database)]
Cache[(Redis Cache)]
end
MD --> Zerodha
SM --> DB
RM --> DB
TM --> DB
Cache < --> SM
Cache < --> MD
WebSocket < --> SM
WebSocket < --> RM
WebSocket < --> TM
style SM fill:#f9f,stroke:#333
style MD fill:#f9f,stroke:#333
style RM fill:#f9f,stroke:#333
style TM fill:#f9f,stroke:#333
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L20)
- [market_data.py](file://app/services/market_data.py#L1-L20)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L20)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L20)

## Detailed Component Analysis

### Strategy Manager Analysis
The Strategy Manager orchestrates trading strategy execution by receiving real-time candle data, processing it through active strategies, and generating validated trading signals. It implements a singleton pattern to ensure a single instance manages all strategy operations.

```mermaid
classDiagram
class StrategyManager {
+bool is_active
+Dict[str, datetime] processed_symbols
+Dict[str, deque] symbol_candle_history
+Dict[str, Strategy] active_strategies
+List[Signal] generated_signals
+Dict strategy_statistics
+int min_candles_required
+int max_signals_per_symbol
+int signal_cooldown_minutes
+start_strategy_execution() bool
+stop_strategy_execution() void
+process_candle_data(symbol, candle) List[Signal]
+_is_trading_time_active() bool
+_check_signal_cooldown(symbol) bool
+_validate_breakout_signal(signal) bool
+_validate_trap_signal(signal) bool
+_update_strategy_statistics() void
+get_strategy_status() Dict
+get_recent_signals(limit) List[Signal]
+get_symbol_signals(symbol) List[Signal]
}
class BreakoutSignal {
+str symbol
+float entry_price
+float stop_loss
+float target
+BoxBreakoutDirection direction
+SignalStrength confidence
+float adx_value
+float risk_reward_ratio
+CandleDataSchema breakout_candle
}
class TrapSignal {
+str symbol
+float entry_price
+float stop_loss
+float target
+TrapDirection direction
+SignalStrength confidence
+float adx_value
+float risk_reward_ratio
+CandleDataSchema trap_candle
}
StrategyManager --> BreakoutSignal : "generates"
StrategyManager --> TrapSignal : "generates"
StrategyManager --> ConsolidationBreakoutStrategy : "uses"
StrategyManager --> EmaTrapStrategy : "uses"
```

**Diagram sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L15-L456)
- [consolidation_breakout.py](file://app/strategies/consolidation_breakout.py#L5-L20)
- [ema_trap_strategy.py](file://app/strategies/ema_trap_strategy.py#L5-L20)

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

### Market Data Service Analysis
The Market Data Service provides real-time and historical market data exclusively through the Zerodha Kite API. It includes data validation, caching, and storage capabilities to ensure data integrity and performance.

```mermaid
sequenceDiagram
participant Client as "Client App"
participant API as "API Gateway"
participant MD as "MarketDataService"
participant Zerodha as "Zerodha API"
participant DB as "Database"
participant Cache as "Redis Cache"
Client->>API : GET /market-data?symbol=RELIANCE
API->>MD : fetch_live_data(RELIANCE)
MD->>Cache : get_cached_data(RELIANCE)
Cache-->>MD : null (cache miss)
MD->>Zerodha : fetch_live_data(RELIANCE)
Zerodha-->>MD : raw market data
MD->>MD : _validate_candle_data()
MD->>MD : _update_cache(RELIANCE)
MD->>DB : store_market_data()
MD-->>API : validated CandleDataSchema
API-->>Client : market data response
Note over Client,DB : Real-time market data flow with validation and persistence
```

**Diagram sources**
- [market_data.py](file://app/services/market_data.py#L1-L122)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L20)

**Section sources**
- [market_data.py](file://app/services/market_data.py#L1-L122)

### Risk Management Analysis
The risk management component enforces trading limits and validates position sizing according to configured risk parameters. It operates as a singleton service that can be accessed across different components.

```mermaid
flowchart TD
Start([Signal Received]) --> ValidateRisk["Validate Risk Parameters"]
ValidateRisk --> CheckDailyLoss{"Daily Loss Limit<br>Exceeded?"}
CheckDailyLoss --> |Yes| RejectSignal["Reject Signal"]
CheckDailyLoss --> |No| CheckPositionSize{"Position Size<br>Valid?"}
CheckPositionSize --> |No| CalculatePosition["Calculate Position Size"]
CheckPositionSize --> |Yes| UseExistingSize["Use Signal Position"]
CalculatePosition --> ApplyRiskRules["Apply Risk Rules"]
ApplyRiskRules --> SetPositionSize["Set Position Size"]
UseExistingSize --> SetPositionSize
SetPositionSize --> CheckMaxPosition{"Exceeds Max<br>Position Size?"}
CheckMaxPosition --> |Yes| CapPosition["Cap at Max Size"]
CheckMaxPosition --> |No| FinalSize["Final Position Size"]
CapPosition --> FinalSize
FinalSize --> ApproveSignal["Approve Signal"]
RejectSignal --> End([Signal Rejected])
ApproveSignal --> End([Signal Approved])
```

**Diagram sources**
- [risk_manager.py](file://app/services/risk_manager.py#L1-L20)
- [trading-service/src/risk_manager.py](file://algo-architecture/trading-service/src/risk_manager.py#L1-L20)

**Section sources**
- [risk_manager.py](file://app/services/risk_manager.py#L1-L100)

## Dependency Analysis

```mermaid
graph TD
config[config.py] --> strategy_manager[StrategyManager]
config[config.py] --> market_data[MarketDataService]
config[config.py] --> risk_manager[RiskManager]
config[config.py] --> trade_manager[TradeManager]
strategy_manager --> market_data
strategy_manager --> risk_manager
strategy_manager --> trade_manager
market_data --> zerodha[Zerodha Integration]
risk_manager --> database[Database]
trade_manager --> zerodha
websocket[broadcaster.py] --> strategy_manager
websocket --> risk_manager
websocket --> trade_manager
api[API Endpoints] --> strategy_manager
api --> market_data
api --> risk_manager
api --> trade_manager
style config fill:#bbf,stroke:#333
style strategy_manager fill:#f9f,stroke:#333
style market_data fill:#f9f,stroke:#333
style risk_manager fill:#f9f,stroke:#333
style trade_manager fill:#f9f,stroke:#333
style websocket fill:#f96,stroke:#333
style api fill:#6f9,stroke:#333
```

**Diagram sources**
- [config.py](file://app/core/config.py#L1-L445)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L20)
- [market_data.py](file://app/services/market_data.py#L1-L20)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L20)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L20)
- [broadcaster.py](file://app/websocket/broadcaster.py#L1-L20)

**Section sources**
- [config.py](file://app/core/config.py#L1-L445)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L456)

## Performance Considerations
The system is designed with performance and scalability in mind. The asynchronous architecture allows for concurrent processing of market data from multiple symbols. Caching mechanisms reduce redundant API calls to Zerodha, while database connection pooling optimizes data persistence operations. The strategy manager implements cooldown periods and daily limits to prevent over-trading. WebSocket broadcasting is optimized with message queuing to handle multiple clients efficiently. The microservices-inspired architecture enables independent scaling of components based on resource requirements.

## Troubleshooting Guide
Common issues in the system typically relate to configuration, connectivity, or data validation. The configuration system validates settings and logs appropriate warnings or errors during startup. Connection issues with Zerodha API are handled with retry mechanisms and proper error logging. Data validation checks ensure candle data integrity by verifying price relationships and detecting stale or extreme movements. Monitoring endpoints provide system health status, and comprehensive logging captures critical events throughout the trading pipeline.

**Section sources**
- [config.py](file://app/core/config.py#L1-L445)
- [error_handling.py](file://app/core/error_handling.py#L1-L20)
- [system_monitor.py](file://app/services/system_monitor.py#L1-L20)

## Conclusion
The NIFTY 50 Trading System features a robust, layered architecture with clear separation of concerns. The MVC-like structure effectively decouples the API layer from business services and data access components. Dependency injection through the configuration system provides flexible management of application settings, while singleton patterns ensure consistent state across service managers. The event-driven nature of WebSocket broadcasting enables real-time updates to clients. The microservices-inspired design with api-gateway, market-data-service, and risk-management-service components allows for scalable and maintainable architecture. The data flow from Zerodha API through pattern detection to trade execution is well-defined and validated at each stage. The system demonstrates strong consideration for scalability, fault tolerance, and state management in its asynchronous design.
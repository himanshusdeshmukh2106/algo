# High-Level Architecture

<cite>
**Referenced Files in This Document**   
- [main.py](file://app/main.py)
- [config.py](file://app/core/config.py)
- [logging.py](file://app/core/logging.py)
- [error_handling.py](file://app/core/error_handling.py)
- [connection.py](file://app/database/connection.py)
- [zerodha_integration.py](file://app/services/zerodha_integration.py)
- [zerodha_client.py](file://app/services/zerodha_client.py)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py)
- [zerodha_order_manager.py](file://app/services/zerodha_order_manager.py)
- [system_monitor.py](file://app/services/system_monitor.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Layered Architecture](#layered-architecture)
3. [Application Entry Point](#application-entry-point)
4. [Configuration Management](#configuration-management)
5. [Logging and Error Handling](#logging-and-error-handling)
6. [Database Layer](#database-layer)
7. [Zerodha Integration](#zerodha-integration)
8. [System Context and External Integrations](#system-context-and-external-integrations)
9. [Asynchronous Event Loop Design](#asynchronous-event-loop-design)
10. [Deployment Topology](#deployment-topology)

## Introduction

The NIFTY 50 Automated Trading System is a comprehensive real-time trading platform designed for algorithmic trading on the NIFTY 50 index stocks. The system follows a layered architecture pattern with distinct separation of concerns between API, services, strategies, and data access layers. Built on FastAPI, the system leverages asynchronous Python to handle real-time market data processing, trading signal generation, and order execution with high performance and reliability.

The architecture is designed to support both paper trading and live trading modes, with comprehensive error handling, monitoring, and recovery mechanisms. The system integrates with Zerodha's Kite API for market data and order execution, while maintaining a PostgreSQL database for persistent storage of trading signals, historical data, and system events.

This document provides a high-level overview of the system architecture, focusing on the interaction between core components, the initialization process, and the overall system design that enables real-time trading performance.

## Layered Architecture

The system follows a clean layered architecture with four primary layers: API, services, strategies, and data access. Each layer has well-defined responsibilities and interfaces, ensuring separation of concerns and maintainability.

The API layer handles HTTP requests and WebSocket connections, serving as the entry point for all external interactions. The services layer contains business logic components that coordinate operations across the system. The strategies layer implements trading algorithms and signal generation logic. The data access layer manages database operations and external API integrations.

```mermaid
graph TD
subgraph "API Layer"
A[FastAPI Application]
B[API Routes]
C[WebSocket Endpoints]
end
subgraph "Services Layer"
D[Market Data Service]
E[Trade Manager]
F[Signal Generator]
G[Risk Manager]
H[System Monitor]
end
subgraph "Strategies Layer"
I[Consolidation Breakout Strategy]
J[EMA Trap Strategy]
end
subgraph "Data Access Layer"
K[Database Manager]
L[Zerodha Client]
M[Market Data Provider]
end
A --> B
A --> C
B --> D
C --> D
D --> L
D --> M
E --> L
E --> M
F --> D
F --> I
F --> J
G --> E
H --> K
H --> D
K --> PostgreSQL[(PostgreSQL)]
L --> Zerodha[(Zerodha API)]
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L337)
- [services](file://app/services#L1-L100)
- [strategies](file://app/strategies#L1-L50)
- [database](file://app/database#L1-L50)

## Application Entry Point

The `main.py` file serves as the application entry point, responsible for initializing the FastAPI application, configuring dependencies, and setting up the overall system. The application is created with a lifespan context manager that handles startup and shutdown events, ensuring proper initialization and cleanup of resources.

During startup, the system initializes the database connection, starts system health monitoring, begins real-time broadcasting, and initializes the Zerodha integration. Each initialization step is wrapped in error handling to ensure that failures in one component don't prevent the entire system from starting, while still logging critical issues.

```mermaid
sequenceDiagram
participant Main as main.py
participant FastAPI as FastAPI
participant DB as DatabaseManager
participant Monitor as SystemHealthMonitor
participant Broadcaster as RealTimeBroadcaster
participant Zerodha as ZerodhaIntegration
Main->>FastAPI : Create application with lifespan
FastAPI->>Main : Call lifespan startup
Main->>DB : Initialize database
Main->>Monitor : Start monitoring
Main->>Broadcaster : Start broadcasting
Main->>Zerodha : Initialize integration
Main->>FastAPI : Yield (application runs)
FastAPI->>Main : Call lifespan shutdown
Main->>Monitor : Stop monitoring
Main->>Broadcaster : Stop broadcasting
Main->>DB : Close connections
Main->>Zerodha : Cleanup integration
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L337)

**Section sources**
- [main.py](file://app/main.py#L1-L337)

## Configuration Management

The system uses a comprehensive configuration management system based on Pydantic Settings, providing type validation, environment variable integration, and configuration versioning. The configuration is organized into logical sections including database, Zerodha API, trading, application, security, WebSocket, monitoring, and data retention settings.

The configuration system includes validation methods for critical settings such as log levels, environment types, and database URLs. It also provides computed properties that transform raw configuration values into more usable formats, such as converting time strings to time objects and comma-separated strings to lists.

```mermaid
classDiagram
class Settings {
+str DATABASE_URL
+str ZERODHA_API_KEY
+bool TRADING_ENABLED
+str APP_HOST
+int APP_PORT
+bool DEBUG
+str LOG_LEVEL
+str ENVIRONMENT
+str CORS_ORIGINS
+str NIFTY50_SYMBOLS
+TradingSettings trading
+validate_log_level(v) str
+validate_environment(v) str
+validate_database_url(v) str
+cors_origins_list() List[str]
+nifty50_symbols_list() List[str]
+database_url_sync() str
+zerodha_credentials_configured() bool
+zerodha_config() Dict[str, Any]
+is_production() bool
}
class TradingSettings {
+str TRADING_START_TIME
+str TRADING_END_TIME
+str MARKET_CLOSE_TIME
+float CONSOLIDATION_BODY_SIZE_THRESHOLD
+int CONSOLIDATION_CANDLE_COUNT
+int ADX_PERIOD
+float ADX_BREAKOUT_MIN
+float ADX_BREAKOUT_MAX
+float ADX_REVERSAL_MAX
+float RISK_REWARD_RATIO
+float BREAKEVEN_THRESHOLD
+float MAX_DAILY_LOSS
+float MAX_POSITION_SIZE
+float DEFAULT_POSITION_SIZE
+str POSITION_SIZE_METHOD
+float RISK_PER_TRADE_PERCENT
+trading_start_time_obj() time
+trading_end_time_obj() time
+market_close_time_obj() time
}
class ConfigManager {
-Settings _settings
-bool _validated
+settings() Settings
+_validate_settings() void
+reload_settings() Settings
+get_trading_config() Dict[str, Any]
}
Settings --> TradingSettings : "contains"
ConfigManager --> Settings : "manages"
```

**Diagram sources**
- [config.py](file://app/core/config.py#L1-L444)

**Section sources**
- [config.py](file://app/core/config.py#L1-L444)

## Logging and Error Handling

The system implements a sophisticated logging and error handling framework designed for high-frequency trading environments. The logging system uses structlog for structured JSON logging with multiple output handlers for different log types, including application, error, trading, and performance logs.

Error handling is centralized through the ErrorRecoveryManager, which categorizes errors by type and severity, implements recovery strategies, and maintains error statistics. The system uses circuit breaker patterns for fault tolerance and retry mechanisms with exponential backoff for transient failures.

```mermaid
classDiagram
class ErrorSeverity {
+LOW
+MEDIUM
+HIGH
+CRITICAL
}
class ErrorCategory {
+MARKET_DATA
+DATABASE
+TRADING
+NETWORK
+VALIDATION
+SYSTEM
+EXTERNAL_API
+WEBSOCKET
}
class ErrorDetails {
+str error_id
+ErrorCategory category
+ErrorSeverity severity
+str message
+str exception_type
+str stack_trace
+datetime timestamp
+str component
+str operation
+Dict[str, Any] context
+bool recovery_attempted
+bool recovery_successful
}
class RetryConfig {
+int max_attempts
+float base_delay
+float max_delay
+float exponential_base
+bool jitter
}
class CircuitBreakerConfig {
+int failure_threshold
+int recovery_timeout
+type expected_exception
}
class CircuitBreakerState {
+CLOSED
+OPEN
+HALF_OPEN
}
class CircuitBreaker {
+CircuitBreakerConfig config
+CircuitBreakerState state
+int failure_count
+datetime last_failure_time
+datetime next_attempt_time
+call(func, *args, **kwargs) Any
+_on_success() void
+_on_failure() void
}
class ErrorRecoveryManager {
+Dict[ErrorCategory, List[Callable]] recovery_strategies
+List[ErrorDetails] error_history
+Dict[str, CircuitBreaker] circuit_breakers
+ErrorHandler error_handler
+register_recovery_strategy(category, strategy) void
+handle_error(exception, category, severity, component, operation, context) ErrorDetails
+get_circuit_breaker(name, config) CircuitBreaker
+get_error_statistics(hours) Dict[str, Any]
+_cleanup_error_history(max_errors) void
}
class ErrorHandler {
+structlog.stdlib.BoundLogger logger
+str component
+int error_count
+datetime last_error_time
+handle_error(exception, operation, context, reraise) void
+get_error_stats() Dict[str, Any]
}
class PerformanceMonitor {
+structlog.stdlib.BoundLogger logger
+str operation
+datetime start_time
+Dict[str, Any] context
+__enter__() PerformanceMonitor
+__exit__(exc_type, exc_val, exc_tb) void
+add_context(**kwargs) void
}
ErrorRecoveryManager --> ErrorDetails : "stores"
ErrorRecoveryManager --> CircuitBreaker : "uses"
ErrorRecoveryManager --> ErrorHandler : "uses"
ErrorRecoveryManager --> ErrorCategory : "uses"
ErrorRecoveryManager --> ErrorSeverity : "uses"
CircuitBreaker --> CircuitBreakerConfig : "uses"
CircuitBreaker --> CircuitBreakerState : "uses"
PerformanceMonitor --> ErrorHandler : "uses"
```

**Diagram sources**
- [error_handling.py](file://app/core/error_handling.py#L1-L456)
- [logging.py](file://app/core/logging.py#L1-L406)

**Section sources**
- [error_handling.py](file://app/core/error_handling.py#L1-L456)
- [logging.py](file://app/core/logging.py#L1-L406)

## Database Layer

The database layer provides robust PostgreSQL connectivity with connection pooling, retry logic, and proper error handling. The DatabaseManager class manages the SQLAlchemy async engine, session factory, and asyncpg connection pool, ensuring efficient database operations and proper resource management.

The system uses SQLAlchemy's async capabilities to handle database operations without blocking the event loop, which is critical for maintaining real-time performance. Connection pooling is configured with appropriate settings for production use, including connection recycling and command timeouts.

```mermaid
classDiagram
class DatabaseManager {
-AsyncEngine engine
-async_sessionmaker session_factory
-Pool pool
-bool _initialized
-Lock _lock
+initialize() void
+refresh_connection() void
+close() void
+get_session() AsyncSession
+get_connection() Connection
+execute_raw_query(query, *args) Any
+execute_raw_command(command, *args) Any
+test_connection() bool
}
class Base {
<<abstract>>
}
DatabaseManager --> Base : "uses"
DatabaseManager --> AsyncEngine : "manages"
DatabaseManager --> async_sessionmaker : "uses"
DatabaseManager --> Pool : "manages"
```

**Diagram sources**
- [connection.py](file://app/database/connection.py#L1-L162)

**Section sources**
- [connection.py](file://app/database/connection.py#L1-L162)

## Zerodha Integration

The system integrates with Zerodha's Kite API through a comprehensive integration layer that handles market data, order management, and portfolio operations. The integration is structured as a service-oriented architecture with separate components for the API client, market data provider, and order manager, coordinated by a central integration service.

The ZerodhaIntegrationService initializes and manages all Zerodha-related components, providing health checks, status monitoring, and cleanup functionality. The system supports both paper trading and live trading modes, with appropriate safeguards to prevent accidental live trading.

```mermaid
classDiagram
class ZerodhaIntegrationService {
-ErrorHandler error_handler
-bool initialized
-datetime initialization_time
-ZerodhaKiteClient client
-ZerodhaMarketDataService market_data_service
-ZerodhaOrderManager order_manager
+initialize() bool
+get_integration_status() Dict[str, Any]
+health_check() Dict[str, Any]
+test_market_data(symbols) Dict[str, Any]
+test_order_management() Dict[str, Any]
+sync_all_data() Dict[str, Any]
+cleanup() void
}
class ZerodhaKiteClient {
-ZerodhaCredentials credentials
-ClientSession session
-ErrorHandler error_handler
-Dict[str, KiteInstrument] instruments_cache
-datetime last_instruments_update
-Semaphore rate_limiter
+validate_session() bool
+get_instruments(exchange) Dict[str, KiteInstrument]
+get_quote(symbols) Dict[str, Dict[str, Any]]
+get_historical_data(symbol, from_date, to_date, interval) List[Dict[str, Any]]
+place_order(symbol, transaction_type, quantity, order_type, product, price, trigger_price, tag) str
+cancel_order(order_id) bool
+get_orders() List[Dict[str, Any]]
+get_positions() Dict[str, List[Dict[str, Any]]]
+get_holdings() List[Dict[str, Any]]
+get_connection_status() Dict[str, Any]
}
class ZerodhaMarketDataProvider {
-ZerodhaKiteClient zerodha_client
-ErrorHandler error_handler
-Set[str] valid_symbols_cache
-Set[str] invalid_symbols_cache
+validate_connection() bool
+fetch_live_data(symbols) Dict[str, Dict[str, Any]]
+fetch_historical_data(symbol, periods) List[Dict[str, Any]]
+_validate_symbols(symbols) List[str]
+_calculate_body_size_percent(candle_data) float
+get_market_status() Dict[str, Any]
+get_provider_info() Dict[str, Any]
}
class ZerodhaOrderManager {
-ZerodhaKiteClient zerodha_client
-ErrorHandler error_handler
-Dict[str, ZerodhaOrder] active_orders
-Dict[str, ZerodhaOrder] completed_orders
-Dict[str, str] order_trade_mapping
-int daily_order_count
-int daily_order_limit
-Semaphore order_rate_limiter
-datetime last_order_sync
-timedelta order_sync_interval
+place_order_from_signal(signal, trade_id) OrderResponse
+place_order(order_request) OrderResponse
+place_stop_loss_order(symbol, quantity, trigger_price, transaction_type, trade_id) OrderResponse
+place_target_order(symbol, quantity, price, transaction_type, trade_id) OrderResponse
+cancel_order(order_id) bool
+cancel_orders_for_trade(trade_id) Dict[str, bool]
+sync_orders() Dict[str, Any]
+_validate_order_request(order_request) str
+_calculate_position_size(signal) int
+get_order_status(order_id) ZerodhaOrder
+get_orders_for_trade(trade_id) List[ZerodhaOrder]
+get_order_statistics() Dict[str, Any]
+cleanup_old_orders(days) void
}
ZerodhaIntegrationService --> ZerodhaKiteClient : "uses"
ZerodhaIntegrationService --> ZerodhaMarketDataService : "uses"
ZerodhaIntegrationService --> ZerodhaOrderManager : "uses"
ZerodhaMarketDataService --> ZerodhaMarketDataProvider : "uses"
ZerodhaMarketDataProvider --> ZerodhaKiteClient : "uses"
ZerodhaOrderManager --> ZerodhaKiteClient : "uses"
```

**Diagram sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L369)
- [zerodha_client.py](file://app/services/zerodha_client.py#L1-L650)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L449)
- [zerodha_order_manager.py](file://app/services/zerodha_order_manager.py#L1-L552)

**Section sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L369)
- [zerodha_client.py](file://app/services/zerodha_client.py#L1-L650)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L449)
- [zerodha_order_manager.py](file://app/services/zerodha_order_manager.py#L1-L552)

## System Context and External Integrations

The system interacts with several external services and systems, with the most critical being the Zerodha API for market data and order execution. The system context diagram illustrates the relationships between the trading system and its external dependencies, including the database, market data provider, and user interfaces.

The system is designed to be resilient to external service failures through comprehensive error handling, retry mechanisms, and circuit breakers. When Zerodha API is unavailable, the system can continue operating in a limited capacity, serving cached data and preventing trading operations until connectivity is restored.

```mermaid
graph TD
subgraph "External Systems"
Zerodha[(Zerodha API)]
PostgreSQL[(PostgreSQL)]
Users[(Users)]
end
subgraph "NIFTY 50 Trading System"
API[API Layer]
Services[Services Layer]
Strategies[Strategies Layer]
Data[Data Access Layer]
end
Users --> API
API --> Services
Services --> Strategies
Services --> Data
Data --> PostgreSQL
Data --> Zerodha
Zerodha --> Data
PostgreSQL --> Data
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L337)
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L369)
- [connection.py](file://app/database/connection.py#L1-L162)

## Asynchronous Event Loop Design

The system is built on an asynchronous event loop design using Python's asyncio framework, which is essential for handling the high-frequency nature of real-time trading. The event loop allows the system to handle multiple concurrent operations—including market data updates, trading signal processing, order execution, and WebSocket broadcasting—without blocking.

The FastAPI application runs on Uvicorn, an ASGI server that supports asynchronous request handling. This enables the system to process thousands of requests per second while maintaining low latency, which is critical for algorithmic trading where milliseconds can impact profitability.

The event loop design also enables efficient resource utilization, as the system can handle many concurrent connections with a relatively small number of threads. This is particularly important for the WebSocket connections used to push real-time market data and trading signals to clients.

```mermaid
flowchart TD
Start([Event Loop Start]) --> AcceptConnections["Accept WebSocket/HTTP Connections"]
AcceptConnections --> WaitForEvents["Wait for Events"]
WaitForEvents --> EventReceived{"Event Received?"}
EventReceived --> |Yes| ProcessEvent["Process Event"]
ProcessEvent --> CheckType{"Event Type"}
CheckType --> |Market Data| HandleMarketData["Handle Market Data Update"]
HandleMarketData --> GenerateSignals["Generate Trading Signals"]
GenerateSignals --> ExecuteTrades["Execute Trades"]
ExecuteTrades --> UpdateUI["Update UI via WebSocket"]
CheckType --> |User Request| HandleUserRequest["Handle User Request"]
HandleUserRequest --> ProcessRequest["Process Request Logic"]
ProcessRequest --> SendResponse["Send Response"]
CheckType --> |Timer| HandleTimer["Handle Timer Event"]
HandleTimer --> CheckHealth["Check System Health"]
CheckHealth --> UpdateMetrics["Update Metrics"]
SendResponse --> WaitForEvents
UpdateUI --> WaitForEvents
UpdateMetrics --> WaitForEvents
EventReceived --> |No| WaitForEvents
```

**Diagram sources**
- [main.py](file://app/main.py#L1-L337)
- [websocket](file://app/websocket#L1-L50)
- [services](file://app/services#L1-L100)

## Deployment Topology

The system is designed for deployment in a production environment with considerations for process isolation, scalability, and high availability. The deployment topology typically consists of multiple processes or containers running different components of the system, allowing for independent scaling and fault isolation.

The main application process runs the FastAPI server with API and WebSocket endpoints, while background processes handle specific tasks like market data polling, order synchronization, and system monitoring. This separation ensures that resource-intensive operations don't impact the responsiveness of the API endpoints.

Process isolation is achieved through containerization (typically Docker) with each component running in its own container. This provides security benefits by limiting the impact of potential vulnerabilities and allows for independent scaling of components based on their resource requirements.

The system is designed to be deployed in environments ranging from development laptops to production cloud infrastructure, with configuration settings that adapt to the environment type (development, staging, production).

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L1-L50)
- [main.py](file://app/main.py#L1-L337)
- [config.py](file://app/core/config.py#L1-L444)
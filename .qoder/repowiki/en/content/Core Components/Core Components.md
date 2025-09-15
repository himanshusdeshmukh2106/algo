# Core Components

<cite>
**Referenced Files in This Document**   
- [strategy_manager.py](file://app/services/strategy_manager.py)
- [zerodha_integration.py](file://app/services/zerodha_integration.py)
- [risk_manager.py](file://app/services/risk_manager.py)
- [trade_manager.py](file://app/services/trade_manager.py)
- [market_data.py](file://app/services/market_data.py)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py)
- [config.py](file://app/core/config.py)
- [schemas.py](file://app/models/schemas.py)
</cite>

## Table of Contents
1. [Strategy Manager](#strategy-manager)
2. [Zerodha Integration](#zerodha-integration)
3. [Risk Manager](#risk-manager)
4. [Trade Manager](#trade-manager)
5. [Market Data](#market-data)
6. [Component Interaction](#component-interaction)
7. [Design Decisions](#design-decisions)
8. [Performance Considerations](#performance-considerations)

## Strategy Manager

The Strategy Manager serves as the central coordination point for trading strategy execution within the NIFTY 50 Trading System. It orchestrates the signal generation process by receiving real-time candle data, distributing it to active trading strategies, validating generated signals, and managing strategy performance tracking.

The `StrategyManager` class maintains candle history for each symbol in a deque with a maximum length of 50 candles, ensuring efficient memory usage while providing sufficient historical context for technical analysis. It coordinates two primary trading strategies: consolidation_breakout and ema_trap, both of which are registered in the `active_strategies` dictionary during initialization.

Signal generation is governed by several critical parameters that prevent over-trading and ensure signal quality. The system requires a minimum of 25 candles before analysis begins, limits each symbol to three signals per day, and enforces a 15-minute cooldown period between signals for the same symbol. These constraints are implemented in the `_check_signal_cooldown` method, which examines the `generated_signals` list to enforce these trading rules.

The manager validates signals from both strategies through dedicated validation methods (`_validate_breakout_signal` and `_validate_trap_signal`) that check price validity, risk-reward ratios, and ADX value ranges. For breakout signals, the ADX must be between 21-28, while EMA trap signals require ADX values between 20-36. These validation steps ensure that only high-quality signals meeting the system's criteria are processed further.

The trading time window is strictly enforced through the `_is_trading_time_active` method, which defines different active periods for each strategy. The consolidation breakout strategy operates from 9:18 AM to 10:30 AM, while the EMA trap strategy has two active slots: 9:15-9:30 AM and 10:00-11:00 AM. This time-based filtering ensures that signals are only generated during optimal market conditions.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [config.py](file://app/core/config.py#L1-L445)

## Zerodha Integration

The Zerodha Integration Service provides a comprehensive interface to the Zerodha Kite API, coordinating all broker-related functionality including market data retrieval, order management, and account operations. The `ZerodhaIntegrationService` class serves as a facade that initializes and manages three key components: the API client, market data service, and order manager.

Initialization of the integration service begins with credential validation, ensuring that the API key, API secret, access token, and user ID are properly configured in the system settings. Upon successful validation, the service establishes a connection to the Zerodha API and initializes the `ZerodhaKiteClient`, which handles all HTTP communication with the broker's endpoints.

The integration service implements comprehensive health monitoring through its `health_check` method, which evaluates the status of all components and returns an overall health assessment. The health check examines initialization status, client session validity, market data availability, and order management functionality, categorizing the system state as healthy, degraded, or unhealthy based on the number of detected issues.

For market data operations, the service integrates with `ZerodhaMarketDataService`, which provides methods to fetch both live and historical data. The `fetch_live_data` method retrieves real-time quotes for specified symbols, while `fetch_historical_data` obtains candle data for technical analysis. Both methods include retry logic with exponential backoff to handle transient API failures.

Order management functionality is coordinated through the `ZerodhaOrderManager`, which handles order placement, cancellation, and status synchronization. The integration service provides testing capabilities through methods like `test_order_management`, which validates order parameters without actually placing trades, making it particularly useful in paper trading mode.

The service implements proper resource cleanup in its `cleanup` method, which closes the API client connection and removes stale order records, ensuring that system resources are properly released when the integration is no longer needed.

**Section sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L370)
- [zerodha_client.py](file://app/services/zerodha_client.py#L1-L651)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L450)
- [zerodha_order_manager.py](file://app/services/zerodha_order_manager.py#L1-L553)

## Risk Manager

The Risk Manager implements a multi-layered approach to risk management, encompassing position sizing, exposure limits, daily loss thresholds, and real-time risk monitoring. The system is structured around three primary classes: `RiskManager`, `PositionSizer`, and `RiskMonitor`, each responsible for specific aspects of risk control.

The `PositionSizer` class calculates appropriate position sizes based on the account's risk parameters. It uses a risk-per-trade percentage (configurable via settings) to determine the appropriate capital allocation for each trade. The `calculate_position_size` method computes the number of shares or units to trade by dividing the allowable risk amount (account balance × risk percentage) by the risk per share (entry price - stop loss).

The `RiskMonitor` continuously evaluates the system's risk profile by calculating key metrics such as daily P&L utilization, position utilization, and current drawdown. It categorizes risk levels as LOW, MEDIUM, HIGH, or CRITICAL based on predefined thresholds (25%, 50%, 75%, and 90% of limits respectively). The monitor determines whether trading should be halted based on two primary conditions: reaching the maximum daily loss limit or entering the CRITICAL risk level.

The main `RiskManager` class coordinates these components and provides a validation interface for new trades through its `validate_new_trade` method. This method performs comprehensive checks including position size validation, risk-reward ratio assessment, and overall risk level evaluation. It returns a detailed validation result that includes approval status, reasons for rejection, current risk metrics, and recommended position size if the requested size exceeds limits.

The system also implements risk alerts through the `_check_risk_alerts` method, which generates notifications when key thresholds are approached. These include daily loss warnings at 80% utilization, position limit warnings at 80% utilization, and risk level alerts when the system enters HIGH or CRITICAL states.

**Section sources**
- [risk_manager.py](file://app/services/risk_manager.py#L1-L342)
- [config.py](file://app/core/config.py#L1-L445)

## Trade Manager

The Trade Manager handles the complete lifecycle of trades from execution through monitoring to closure. The system is centered around the `TradeManager` class, which maintains active positions and coordinates trade execution, monitoring, and exit conditions.

The `TradeExecutor` class is responsible for executing trades based on validated signals. It creates `TradeSchema` objects with all necessary parameters including entry price, stop loss, target, and quantity, then persists these trades to the database. The executor ensures that no duplicate positions are opened for the same symbol by checking existing positions before execution.

Active position monitoring is implemented through a continuous background task (`_monitoring_loop`) that runs every 10 seconds. This loop updates position prices with current market data and checks for exit conditions. The monitoring system automatically moves stop losses to breakeven when the position reaches a configurable profit threshold (default 50% of the target), locking in gains while allowing for further upside.

Exit conditions are evaluated in the `_check_exit_conditions` method, which checks for three primary scenarios: stop loss triggers, target hits, and breakeven opportunities. When a stop loss or target is hit, the system automatically closes the trade by calling the `close_trade` method, which updates the trade status, records the exit price and time, and calculates the final P&L.

The trade manager implements comprehensive error handling through integration with the system's error recovery manager. All critical operations are wrapped in try-catch blocks that delegate to the error recovery system, ensuring that transient failures do not disrupt the overall trading process.

Trade statistics are available through the `get_trade_statistics` method, which combines database-stored metrics with real-time position data to provide a comprehensive view of trading performance, including active positions, unrealized P&L, and monitoring status.

**Section sources**
- [trade_manager.py](file://app/services/trade_manager.py#L1-L402)
- [schemas.py](file://app/models/schemas.py#L1-L493)

## Market Data

The Market Data system provides real-time and historical price information exclusively through the Zerodha Kite API. The architecture consists of two primary components: `ZerodhaMarketDataProvider` and `ZerodhaMarketDataService`, with the latter serving as the main interface for other system components.

The `ZerodhaMarketDataProvider` implements the `MarketDataProvider` interface and handles direct communication with the Zerodha API. It includes symbol validation through the `_validate_symbols` method, which checks requested symbols against the complete NIFTY 50 list and maintains caches of valid and invalid symbols for efficiency. The provider also calculates the body size percentage for each candle, which is used by the consolidation detection algorithm to identify low-volatility periods.

The `ZerodhaMarketDataService` acts as a coordinator that initializes the provider and exposes its functionality through a clean interface. It implements connection validation before each data request, ensuring that only authenticated sessions can retrieve market data. The service provides methods to fetch live data for multiple symbols simultaneously and historical data for individual symbols with configurable period counts.

A key feature of the market data system is its comprehensive error handling and retry mechanism. Both data retrieval methods use the `with_retry` decorator with a configurable retry strategy (3 attempts with exponential backoff) to handle transient API failures. Performance monitoring is integrated through the `PerformanceMonitor` context manager, which tracks execution time and adds contextual information about request parameters.

The system also provides market status information through the `get_market_status` method, which determines whether the Indian stock market is currently open based on the current time and weekday. This information is crucial for determining when to accept new trading signals and execute orders.

**Section sources**
- [market_data.py](file://app/services/market_data.py#L1-L122)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L450)
- [zerodha_client.py](file://app/services/zerodha_client.py#L1-L651)

## Component Interaction

The core components of the trading system collaborate through a well-defined sequence of operations for signal generation and trade execution. This interaction follows a pipeline pattern where market data flows through strategy analysis, risk validation, and trade execution stages.

```mermaid
sequenceDiagram
participant MarketData as ZerodhaMarketDataService
participant Strategy as StrategyManager
participant Risk as RiskManager
participant Trade as TradeManager
participant Database as Database
MarketData->>Strategy : fetch_live_data(symbols)
Strategy->>Strategy : process_candle_data(symbol, candle)
Strategy->>Strategy : analyze_symbol(symbol, history)
Strategy->>Strategy : generate_signal()
Strategy->>Risk : validate_new_trade(signal)
Risk->>Risk : calculate_risk_metrics()
Risk->>Risk : check_limits()
Risk-->>Strategy : validation_result
Strategy->>Trade : execute_signal(signal)
Trade->>Trade : execute_trade_from_signal()
Trade->>Database : save_trade()
Trade->>Trade : create_position()
Trade->>Trade : start_monitoring()
loop Every 10 seconds
Trade->>MarketData : fetch_live_data(position_symbols)
MarketData-->>Trade : current_prices
Trade->>Trade : update_positions()
Trade->>Trade : check_exit_conditions()
alt Stop Loss or Target Hit
Trade->>Trade : close_trade()
Trade->>Database : update_trade()
end
end
```

**Diagram sources**
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L450)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L342)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L402)

The sequence begins when the `ZerodhaMarketDataService` retrieves live market data for all NIFTY 50 stocks. This data is processed by the `StrategyManager`, which maintains candle history and distributes it to active trading strategies. When a strategy generates a signal, the `StrategyManager` validates it against quality criteria before passing it to the `RiskManager` for risk assessment.

The `RiskManager` evaluates the proposed trade against current risk metrics, including daily loss utilization and position limits. If the trade is approved, the `StrategyManager` forwards the signal to the `TradeManager` for execution. The `TradeManager` creates a trade record, persists it to the database, and establishes a monitoring position.

Once a trade is active, the `TradeManager` enters a monitoring loop that periodically updates position values with current market data and checks for exit conditions. When a stop loss or target is hit, the system automatically closes the trade and updates its status in the database.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L450)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L342)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L402)

## Design Decisions

The trading system incorporates several critical design decisions that enhance reliability, performance, and maintainability. These decisions span architectural patterns, error handling strategies, and state management approaches.

Asynchronous processing is implemented throughout the system using Python's asyncio framework. All core operations, including market data retrieval, strategy analysis, and trade execution, are implemented as coroutines that can run concurrently without blocking the main execution thread. This design allows the system to handle multiple symbols and trading signals simultaneously while maintaining responsiveness.

Error handling follows a comprehensive strategy that combines retry mechanisms, circuit breakers, and error recovery patterns. The `with_retry` decorator implements exponential backoff for transient failures, while the `error_recovery_manager` provides centralized error handling with categorization by severity and type. Critical operations are wrapped in try-catch blocks that delegate to the error recovery system, ensuring that isolated failures do not cascade through the entire trading pipeline.

State synchronization is carefully managed to prevent race conditions in a concurrent environment. The `TradeManager` uses an asyncio.Lock to protect position updates, ensuring that multiple coroutines cannot modify the same position simultaneously. The system maintains state in both memory (for real-time access) and the database (for persistence), with clear synchronization points to keep these representations consistent.

The component architecture follows a modular design with clear separation of concerns. Each service has a well-defined responsibility and exposes a clean interface to other components. Dependency injection is used to connect components, with the `ZerodhaIntegrationService` initializing and coordinating the various Zerodha-related services.

Configuration management is centralized through the `Settings` class, which loads parameters from environment variables, validates them, and provides type-safe access throughout the system. This approach allows for environment-specific configuration without code changes and ensures that critical parameters like API keys and trading limits are properly validated before use.

**Section sources**
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L1-L370)
- [risk_manager.py](file://app/services/risk_manager.py#L1-L342)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L402)
- [config.py](file://app/core/config.py#L1-L445)

## Performance Considerations

The system incorporates several performance optimizations to minimize latency and efficiently manage resources. These optimizations address data retrieval, processing efficiency, and resource utilization.

Latency optimization is achieved through several mechanisms. Market data retrieval uses batch operations to fetch quotes for all NIFTY 50 stocks in a single API call, reducing HTTP overhead. The system implements symbol validation caching in the `ZerodhaMarketDataProvider`, which maintains sets of valid and invalid symbols to avoid repeated API calls for instrument validation.

Resource management is carefully implemented to prevent memory leaks and excessive database load. The `StrategyManager` uses deques with fixed maximum lengths to store candle history, automatically discarding old data when the limit is reached. The `ZerodhaOrderManager` implements cleanup functionality to remove old completed orders from memory after a configurable retention period.

Database operations are optimized through batch processing and connection pooling. The system uses an asynchronous database driver (asyncpg) with a configurable pool size to handle concurrent database operations efficiently. Trade and market data storage is implemented with bulk operations where possible to minimize round trips to the database.

The monitoring system is designed to balance responsiveness with resource usage. The `TradeManager` monitoring loop runs every 10 seconds, providing timely updates without overwhelming the market data API with frequent requests. Position updates are batched by symbol, fetching data for all active positions in a single call rather than making individual requests for each position.

Caching is strategically implemented at multiple levels. The `ZerodhaKiteClient` caches instrument data for six hours, reducing the need to download the complete instrument list repeatedly. The market data provider maintains symbol validation caches to quickly filter valid symbols without API calls. These caching strategies significantly reduce API usage and improve response times.

**Section sources**
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py#L1-L450)
- [strategy_manager.py](file://app/services/strategy_manager.py#L1-L455)
- [trade_manager.py](file://app/services/trade_manager.py#L1-L402)
- [zerodha_client.py](file://app/services/zerodha_client.py#L1-L651)
- [config.py](file://app/core/config.py#L1-L445)
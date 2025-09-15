# Configuration Guide

<cite>
**Referenced Files in This Document**   
- [config.py](file://app/core/config.py)
- [zerodha_client.py](file://app/services/zerodha_client.py)
- [zerodha_integration.py](file://app/services/zerodha_integration.py)
- [zerodha_market_data.py](file://app/services/zerodha_market_data.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Environment Variables](#environment-variables)
3. [Configuration Hierarchy and Validation](#configuration-hierarchy-and-validation)
4. [Strategy-Specific Parameters](#strategy-specific-parameters)
5. [Zerodha API Authentication Setup](#zerodha-api-authentication-setup)
6. [Best Practices for Configuration Management](#best-practices-for-configuration-management)
7. [Troubleshooting Common Configuration Errors](#troubleshooting-common-configuration-errors)
8. [Conclusion](#conclusion)

## Introduction
This document provides comprehensive guidance on configuring the NIFTY 50 Trading System. It covers all aspects of system configuration including environment variables, validation mechanisms, strategy parameters, and integration with the Zerodha Kite API. The configuration system is built using Pydantic for robust type checking and validation, ensuring that the trading system operates with correct and secure settings.

**Section sources**
- [config.py](file://app/core/config.py#L1-L50)

## Environment Variables
The system uses a comprehensive set of environment variables organized into logical categories for database connectivity, Zerodha API integration, trading operations, security, and performance tuning.

### Database Configuration
The following environment variables control database connectivity:

- **DATABASE_URL**: Full PostgreSQL connection string (default: `postgresql+asyncpg://localhost:5432/nifty_trading`)
- **DATABASE_HOST**: Database server hostname (default: `localhost`)
- **DATABASE_PORT**: Database server port (default: `5432`)
- **DATABASE_NAME**: Name of the database (default: `nifty_trading`)
- **DATABASE_USER**: Database username (default: `postgres`)
- **DATABASE_PASSWORD**: Database password (no default)
- **DATABASE_POOL_SIZE**: Connection pool size (default: `10`)
- **DATABASE_MAX_OVERFLOW**: Maximum overflow connections (default: `20`)
- **DATABASE_POOL_TIMEOUT**: Pool acquisition timeout in seconds (default: `30`)

### Zerodha API Configuration
These variables enable integration with the Zerodha Kite API:

- **ZERODHA_API_KEY**: Your Zerodha developer API key (no default)
- **ZERODHA_API_SECRET**: Your Zerodha developer API secret (no default)
- **ZERODHA_ACCESS_TOKEN**: Access token obtained through OAuth flow (no default)
- **ZERODHA_USER_ID**: Your Zerodha user ID (no default)
- **ZERODHA_ENABLED**: Boolean flag to enable/disable Zerodha integration (default: `True`)
- **ZERODHA_PAPER_TRADING**: Enable paper trading mode (default: `True`)
- **ZERODHA_RATE_LIMIT**: Maximum requests per minute (default: `100`)
- **ZERODHA_TIMEOUT**: Request timeout in seconds (default: `30`)
- **ZERODHA_RETRY_ATTEMPTS**: Number of retry attempts for failed requests (default: `3`)

### Trading Configuration
Variables that control trading behavior:

- **TRADING_ENABLED**: Enable actual trading (default: `False`)
- **PAPER_TRADING**: Enable paper trading mode (default: `True`)
- **AUTO_TRADING**: Enable automatic trade execution (default: `False`)

### Application Configuration
General application settings:

- **APP_HOST**: Host address for the application server (default: `0.0.0.0`)
- **APP_PORT**: Port number for the application server (default: `8000`)
- **DEBUG**: Debug mode flag (default: `True`)
- **LOG_LEVEL**: Logging level (default: `INFO`, valid: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`)
- **ENVIRONMENT**: Environment type (default: `development`, valid: `development`, `staging`, `production`)

### Security Configuration
Security-related settings:

- **SECRET_KEY**: Secret key for application security (default: `your-secret-key-change-in-production`)
- **JWT_SECRET**: Secret key for JWT token signing (default: `your-jwt-secret-change-in-production`)
- **JWT_EXPIRATION_HOURS**: JWT token expiration time in hours (default: `24`)
- **API_KEY_HEADER**: HTTP header name for API key (default: `X-API-Key`)
- **CORS_ORIGINS**: Comma-separated list of allowed CORS origins (default: `http://localhost:3000,http://localhost:8080`)
- **ALLOWED_HOSTS**: Comma-separated list of allowed hosts (default: `localhost,127.0.0.1`)

### WebSocket Configuration
WebSocket settings:

- **WS_MAX_CONNECTIONS**: Maximum number of WebSocket connections (default: `100`)
- **WS_HEARTBEAT_INTERVAL**: Heartbeat interval in seconds (default: `30`)
- **WS_MESSAGE_QUEUE_SIZE**: Message queue size per connection (default: `1000`)
- **WS_RECONNECT_ATTEMPTS**: Maximum reconnection attempts (default: `5`)

### Monitoring and Alerting
Monitoring configuration:

- **ENABLE_METRICS**: Enable metrics collection (default: `True`)
- **METRICS_PORT**: Port for metrics endpoint (default: `9090`)
- **ALERT_EMAIL**: Email address for alerts (no default)
- **ALERT_WEBHOOK_URL**: Webhook URL for alerts (no default)
- **HEALTH_CHECK_INTERVAL**: Health check interval in seconds (default: `60`)

### Data Retention
Data retention policies:

- **CANDLE_DATA_RETENTION_DAYS**: Days to retain candle data (default: `365`)
- **TRADE_DATA_RETENTION_DAYS**: Days to retain trade data (default: `1095`)
- **LOG_RETENTION_DAYS**: Days to retain logs (default: `90`)

### Performance Configuration
Performance tuning parameters:

- **MAX_CONCURRENT_REQUESTS**: Maximum concurrent requests (default: `100`)
- **REQUEST_TIMEOUT**: Request timeout in seconds (default: `30`)
- **CACHE_TTL**: Cache time-to-live in seconds (default: `300`)
- **BATCH_SIZE**: Batch size for bulk operations (default: `1000`)

### NIFTY 50 Configuration
Stock symbol configuration:

- **NIFTY50_SYMBOLS**: Comma-separated list of all 50 NIFTY stocks (complete list of 50 stocks provided in default)

**Section sources**
- [config.py](file://app/core/config.py#L100-L400)

## Configuration Hierarchy and Validation
The configuration system implements a robust hierarchy and validation mechanism using Pydantic's BaseSettings class.

### Configuration Hierarchy
Settings are loaded in the following priority order:
1. Environment variables (highest priority)
2. .env file (for development environments)
3. Default values defined in config.py (lowest priority)

This hierarchy allows for environment-specific configuration while providing sensible defaults. The system automatically loads settings from a .env file when present, making local development easier without requiring manual environment variable setup.

```mermaid
flowchart TD
A["Configuration Load Process"] --> B["Check Environment Variables"]
B --> C{"Found?"}
C --> |Yes| D["Use Environment Value"]
C --> |No| E["Check .env File"]
E --> F{"Found?"}
F --> |Yes| G["Use .env Value"]
F --> |No| H["Use Default Value"]
D --> I["Final Configuration"]
G --> I
H --> I
```

**Diagram sources**
- [config.py](file://app/core/config.py#L1-L50)

### Validation Mechanisms
The system implements comprehensive validation through Pydantic validators and custom validation methods.

#### Field Validators
The following fields have specific validation rules:

- **LOG_LEVEL**: Must be one of: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`
- **ENVIRONMENT**: Must be one of: `development`, `staging`, `production`
- **DATABASE_URL**: Must start with `postgresql://` or `postgresql+asyncpg://`

#### Required Settings Validation
The `validate_required_settings()` method performs comprehensive validation of critical settings:

- In production environment:
  - SECRET_KEY must not be the default value
  - JWT_SECRET must not be the default value
  - DATABASE_PASSWORD must be configured

- When trading is enabled:
  - All Zerodha credentials (API key, API secret, access token, user ID) must be configured

```mermaid
flowchart TD
A["Configuration Validation"] --> B["Validate Field Types"]
B --> C["Apply Field Validators"]
C --> D["Execute validate_required_settings()"]
D --> E{"Errors Found?"}
E --> |Yes| F["Log Errors"]
F --> G{"Production Environment?"}
G --> |Yes| H["Raise ValueError"]
G --> |No| I["Log Warnings Only"]
E --> |No| J["Configuration Valid"]
```

**Diagram sources**
- [config.py](file://app/core/config.py#L350-L400)

### Configuration Manager
The ConfigManager class provides a singleton pattern for configuration access with lazy loading and validation:

- **Lazy Loading**: Settings are only loaded when first accessed
- **Validation**: Settings are validated on first access
- **Reloading**: Settings can be reloaded from environment
- **Migration**: Configuration version migration support

**Section sources**
- [config.py](file://app/core/config.py#L400-L445)

## Strategy-Specific Parameters
The system includes detailed configuration for trading strategies, particularly the consolidation breakout and EMA trap strategies.

### Trading Window Configuration
- **TRADING_START_TIME**: Market start time for trading (default: `09:18`)
- **TRADING_END_TIME**: Last entry time for new trades (default: `10:30`)
- **MARKET_CLOSE_TIME**: Market close time (default: `15:30`)

### Consolidation Breakout Strategy
Parameters for detecting consolidation patterns:

- **CONSOLIDATION_BODY_SIZE_THRESHOLD**: Maximum body size as percentage of total range to qualify as consolidation (default: `0.05` or 0.05%)
- **CONSOLIDATION_CANDLE_COUNT**: Number of consecutive candles required for consolidation pattern (default: `3`)

### EMA Trap Strategy
Parameters for the EMA-based trading strategy:

- **ADX_PERIOD**: Period for ADX indicator calculation (default: `14`)
- **ADX_BREAKOUT_MIN**: Minimum ADX value for breakout confirmation (default: `21.0`)
- **ADX_BREAKOUT_MAX**: Maximum ADX value for breakout confirmation (default: `28.0`)
- **ADX_REVERSAL_MAX**: Maximum ADX value for reversal pattern (default: `21.0`)

### Risk Management
Comprehensive risk controls:

- **RISK_REWARD_RATIO**: Target risk-reward ratio (default: `2.0` or 1:2)
- **BREAKEVEN_THRESHOLD**: Percentage of target profit at which to move to breakeven (default: `0.5` or 50%)
- **MAX_DAILY_LOSS**: Maximum daily loss limit in currency units (default: `5000.0`)
- **MAX_POSITION_SIZE**: Maximum position size in currency units (default: `50000.0`)

### Position Sizing
Position sizing methodology:

- **DEFAULT_POSITION_SIZE**: Default position size in currency units (default: `10000.0`)
- **POSITION_SIZE_METHOD**: Position sizing method (default: `FIXED`, options: `FIXED`, `PERCENTAGE`, `VOLATILITY`)
- **RISK_PER_TRADE_PERCENT**: Risk per trade as percentage of capital (default: `1.0`)

```mermaid
classDiagram
class TradingSettings {
+TRADING_START_TIME : str
+TRADING_END_TIME : str
+MARKET_CLOSE_TIME : str
+CONSOLIDATION_BODY_SIZE_THRESHOLD : float
+CONSOLIDATION_CANDLE_COUNT : int
+ADX_PERIOD : int
+ADX_BREAKOUT_MIN : float
+ADX_BREAKOUT_MAX : float
+ADX_REVERSAL_MAX : float
+RISK_REWARD_RATIO : float
+BREAKEVEN_THRESHOLD : float
+MAX_DAILY_LOSS : float
+MAX_POSITION_SIZE : float
+DEFAULT_POSITION_SIZE : float
+POSITION_SIZE_METHOD : str
+RISK_PER_TRADE_PERCENT : float
+trading_start_time_obj() time
+trading_end_time_obj() time
+market_close_time_obj() time
}
class Settings {
+trading : TradingSettings
+validate_required_settings() List[str]
+get_trading_config() Dict[str, Any]
}
Settings --> TradingSettings : "contains"
```

**Diagram sources**
- [config.py](file://app/core/config.py#L50-L100)

**Section sources**
- [config.py](file://app/core/config.py#L50-L100)

## Zerodha API Authentication Setup
The system integrates with Zerodha Kite API for market data and order execution.

### OAuth Flow Implementation
The authentication process follows Zerodha's OAuth 2.0 flow:

1. User is redirected to Zerodha's login page
2. User authenticates with their Zerodha credentials
3. Zerodha redirects back with a request token
4. System exchanges request token for access token using API secret
5. Access token is stored securely in configuration

### Zerodha Integration Service
The ZerodhaIntegrationService orchestrates all Zerodha-related functionality:

```mermaid
sequenceDiagram
participant App as Application
participant ZIS as ZerodhaIntegrationService
participant ZC as ZerodhaKiteClient
participant ZMD as ZerodhaMarketDataService
participant ZOM as ZerodhaOrderManager
participant ZerodhaAPI as Zerodha Kite API
App->>ZIS : initialize()
ZIS->>config : Read Zerodha credentials
ZIS->>ZC : Initialize with credentials
ZC->>ZerodhaAPI : validate_session()
ZerodhaAPI-->>ZC : Session validation response
ZC-->>ZIS : Session status
ZIS->>ZMD : Initialize with Zerodha client
ZIS->>ZOM : Initialize with Zerodha client
ZIS->>ZC : get_instruments()
ZerodhaAPI-->>ZC : Instruments list
ZC-->>ZIS : Instruments
ZIS-->>App : Initialization result
```

**Diagram sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L50-L100)
- [zerodha_client.py](file://app/services/zerodha_client.py#L50-L100)

### Initialization Process
The initialization sequence ensures all components are properly configured:

1. Check if Zerodha is enabled in settings
2. Validate that all required credentials are configured
3. Create ZerodhaCredentials object from settings
4. Initialize ZerodhaKiteClient with credentials
5. Validate the API session
6. Initialize market data service with the client
7. Initialize order manager with the client
8. Fetch instruments list to verify connectivity

### Health Checking
The system provides comprehensive health checking through `perform_zerodha_health_check()`:

- Checks initialization status
- Validates client session
- Tests market data availability
- Verifies order management functionality
- Returns overall health status (`healthy`, `degraded`, or `unhealthy`)

**Section sources**
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L50-L200)
- [zerodha_client.py](file://app/services/zerodha_client.py#L50-L100)

## Best Practices for Configuration Management
Implement these best practices to ensure secure and reliable configuration management.

### Securing Sensitive Credentials
- Never commit .env files to version control
- Use environment variables in production instead of .env files
- Rotate API keys and secrets periodically
- Store production secrets in secure secret management systems
- Use strong, randomly generated values for SECRET_KEY and JWT_SECRET

### Managing Configuration Across Environments
Use different configuration approaches for different environments:

**Development**
- Use .env file with dummy or test credentials
- Enable DEBUG mode
- Use local database
- Enable paper trading

**Staging**
- Use environment variables
- Disable DEBUG mode
- Use staging database
- Test with real market data but paper trading only

**Production**
- Use environment variables from secure secret management
- Disable DEBUG mode
- Use production database with proper credentials
- Enable real trading only after thorough testing

### Configuration Integrity Validation
Validate configuration before system startup:

1. Call `settings.validate_required_settings()` during startup
2. Check for any returned errors
3. In production, fail startup if validation fails
4. In development, log warnings but allow startup
5. Implement pre-startup health checks

```mermaid
flowchart TD
A["System Startup"] --> B["Load Configuration"]
B --> C["Validate Configuration"]
C --> D{"Errors Found?"}
D --> |Yes| E{"Production?"}
E --> |Yes| F["Fail Startup"]
E --> |No| G["Log Warnings"]
G --> H["Continue Startup"]
D --> |No| H
H --> I["Initialize Services"]
```

**Diagram sources**
- [config.py](file://app/core/config.py#L350-L400)

### Configuration Versioning
The system supports configuration versioning through the CONFIG_VERSION setting:

- Increment version when adding new required settings
- Implement migration logic in the migrate_config() method
- Check version on startup and apply migrations if needed
- Document all configuration changes between versions

**Section sources**
- [config.py](file://app/core/config.py#L300-L350)

## Troubleshooting Common Configuration Errors
Address these common configuration issues and their solutions.

### Missing or Invalid Zerodha Credentials
**Symptoms**: Zerodha integration fails to initialize, market data unavailable, order placement fails.

**Causes**:
- ZERODHA_API_KEY not set or set to placeholder value
- ZERODHA_API_SECRET not set or set to placeholder value
- ZERODHA_ACCESS_TOKEN not set or expired
- ZERODHA_USER_ID not set

**Solutions**:
- Obtain API key and secret from Zerodha developer portal
- Complete OAuth flow to obtain access token
- Verify user ID matches your Zerodha account
- Restart application after updating credentials

### Database Connection Issues
**Symptoms**: Application fails to start, database operations timeout.

**Causes**:
- Incorrect DATABASE_URL format
- Database server not running
- Network connectivity issues
- Incorrect credentials

**Solutions**:
- Verify DATABASE_URL starts with `postgresql://` or `postgresql+asyncpg://`
- Ensure database server is running
- Check network connectivity to database server
- Verify username and password are correct
- Test connection with database client

### Incorrect Environment Specification
**Symptoms**: Unexpected behavior, security warnings, development features in production.

**Causes**:
- ENVIRONMENT set to `development` in production
- LOG_LEVEL set too verbose for production
- DEBUG mode enabled in production

**Solutions**:
- Set ENVIRONMENT to `production` in production
- Set LOG_LEVEL to `INFO` or higher in production
- Disable DEBUG mode in production
- Use separate .env files for different environments

### Trading Configuration Errors
**Symptoms**: Trading not working, unexpected trading behavior.

**Causes**:
- TRADING_ENABLED set to `False`
- PAPER_TRADING mode not properly configured
- AUTO_TRADING not enabled when needed
- Trading time windows incorrectly set

**Solutions**:
- Set TRADING_ENABLED to `True` to enable trading
- Verify PAPER_TRADING setting matches intended mode
- Set AUTO_TRADING to `True` for automatic execution
- Adjust TRADING_START_TIME and TRADING_END_TIME as needed

### Security Configuration Warnings
**Symptoms**: Security warnings in logs, potential security vulnerabilities.

**Causes**:
- Using default SECRET_KEY
- Using default JWT_SECRET
- Missing DATABASE_PASSWORD in production
- Insecure CORS origins

**Solutions**:
- Generate strong random SECRET_KEY for production
- Generate strong random JWT_SECRET for production
- Set DATABASE_PASSWORD in production
- Restrict CORS_ORIGINS to trusted domains only

**Section sources**
- [config.py](file://app/core/config.py#L350-L400)
- [zerodha_integration.py](file://app/services/zerodha_integration.py#L200-L300)

## Conclusion
The configuration system for the NIFTY 50 Trading System provides a robust, secure, and flexible foundation for managing all aspects of the application. By leveraging Pydantic's validation capabilities, the system ensures that settings are correct and complete before operation. The hierarchical configuration approach allows for environment-specific settings while maintaining sensible defaults. The integration with Zerodha Kite API enables real-time market data and order execution capabilities. Following the best practices outlined in this guide will ensure a secure and reliable trading system configuration.
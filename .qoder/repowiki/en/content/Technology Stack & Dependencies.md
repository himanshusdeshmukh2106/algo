# Technology Stack & Dependencies

<cite>
**Referenced Files in This Document**   
- [requirements.txt](file://requirements.txt)
- [setup.py](file://setup.py)
- [app/core/config.py](file://app/core/config.py)
- [app/main.py](file://app/main.py)
- [app/database/connection.py](file://app/database/connection.py)
- [app/api/endpoints/zerodha.py](file://app/api/endpoints/zerodha.py)
- [app/services/system_monitor.py](file://app/services/system_monitor.py)
- [app/websocket/broadcaster.py](file://app/websocket/broadcaster.py)
- [app/api/error_handlers.py](file://app/api/error_handlers.py)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Core Technology Stack](#core-technology-stack)
3. [External Dependencies](#external-dependencies)
4. [Python Environment & Installation](#python-environment--installation)
5. [Configuration Management](#configuration-management)
6. [Dependency Version Constraints](#dependency-version-constraints)
7. [Virtual Environment Setup](#virtual-environment-setup)
8. [Compatibility & Performance Considerations](#compatibility--performance-considerations)
9. [Troubleshooting Common Issues](#troubleshooting-common-issues)
10. [Conclusion](#conclusion)

## Introduction
The NIFTY 50 Algorithmic Trading System leverages a modern Python-based technology stack designed for high-performance, reliability, and real-time decision-making. This document details the core technologies and external dependencies that power the system, focusing on FastAPI for REST endpoints, SQLAlchemy with asyncpg for database operations, Pydantic for data validation, TA-Lib for technical analysis, aiohttp for Zerodha API integration, psutil for system monitoring, and websockets for real-time client communication. The architecture emphasizes asynchronous processing, robust error handling, and production-ready deployment practices.

## Core Technology Stack

### FastAPI for REST Endpoints and Asynchronous Handling
FastAPI serves as the primary web framework for building RESTful APIs in the trading system. It enables high-performance asynchronous request handling through its integration with Starlette and Pydantic. The system uses FastAPI's dependency injection system for database sessions, authentication, and configuration management. Middleware components handle CORS, request logging, and error recovery. The framework's automatic OpenAPI documentation generation provides interactive API documentation accessible at `/docs`.

```mermaid
sequenceDiagram
participant Client
participant FastAPI
participant Service
participant Database
Client->>FastAPI : HTTP Request
FastAPI->>FastAPI : Validate with Pydantic
FastAPI->>Service : Call business logic
Service->>Database : Async database query
Database-->>Service : Return data
Service-->>FastAPI : Process result
FastAPI-->>Client : JSON Response
```

**Diagram sources**
- [app/main.py](file://app/main.py#L221-L261)
- [app/api/routes.py](file://app/api/routes.py)

**Section sources**
- [app/main.py](file://app/main.py#L297-L337)
- [app/api/error_handlers.py](file://app/api/error_handlers.py#L111-L151)

### SQLAlchemy with asyncpg for PostgreSQL Database Operations
The system uses SQLAlchemy 2.0 with asyncpg as the async driver for PostgreSQL database interactions. This combination enables non-blocking database operations essential for high-frequency trading applications. The `DatabaseManager` class manages connection pooling with configurable pool size (10-15), overflow (20-30), and connection recycling (every hour). Raw asyncpg connections are used for performance-critical queries, while SQLAlchemy ORM handles complex data models and relationships.

```mermaid
classDiagram
class DatabaseManager {
+engine : AsyncEngine
+session_factory : async_sessionmaker
+pool : asyncpg.Pool
-initialize() bool
+get_session() AsyncSession
+get_connection() asyncpg.Connection
+execute_raw_query() List[Record]
}
class Base {
<<abstract>>
}
DatabaseManager --> Base : "inherits"
```

**Diagram sources**
- [app/database/connection.py](file://app/database/connection.py#L38-L69)
- [app/database/connection.py](file://app/database/connection.py#L104-L139)

**Section sources**
- [app/database/connection.py](file://app/database/connection.py#L0-L41)
- [app/database/connection.py](file://app/database/connection.py#L67-L107)

### Pydantic for Data Validation and Settings Management
Pydantic 2.5.0 provides robust data validation and settings management through `BaseSettings`. The system's configuration is managed via environment variables with type validation, default values, and custom validation logic. Sensitive settings like `SECRET_KEY` and `JWT_SECRET` include production validation to prevent insecure defaults. The configuration system supports nested settings through the `TradingSettings` model, enabling structured access to trading parameters.

```mermaid
classDiagram
class Settings {
+DATABASE_URL : str
+ZERODHA_API_KEY : str
+APP_PORT : int
+DEBUG : bool
+get_database_config() Dict
+get_api_config() Dict
+validate_required_settings() List[str]
}
class TradingSettings {
+TRADING_START_TIME : str
+ADX_PERIOD : int
+RISK_REWARD_RATIO : float
+trading_start_time_obj() time
}
Settings --> TradingSettings : "contains"
```

**Diagram sources**
- [app/core/config.py](file://app/core/config.py#L444-L444)
- [app/core/config.py](file://app/core/config.py#L374-L380)

**Section sources**
- [app/core/config.py](file://app/core/config.py#L0-L444)
- [app/core/config.py](file://app/core/config.py#L287-L321)

### TA-Lib for Technical Indicator Calculations
TA-Lib 0.6.7 provides optimized C-based implementations of technical indicators used in trading strategies. The system leverages TA-Lib for calculating ADX (Average Directional Index), moving averages, and other indicators critical for pattern detection. The library's performance is essential for processing large volumes of market data in real-time. Integration occurs through the `indicator_manager.py` service, which abstracts TA-Lib calls and handles data formatting.

**Section sources**
- [requirements.txt](file://requirements.txt#L15-L16)
- [app/services/indicator_manager.py](file://app/services/indicator_manager.py)

### aiohttp for Zerodha API Integration
The system uses aiohttp 3.9.1 for asynchronous HTTP communication with the Zerodha Kite API. This enables non-blocking market data retrieval and order execution. The integration handles OAuth 2.0 authentication flow, token management, rate limiting (100 requests/minute), and retry logic for transient failures. The `zerodha_client.py` service encapsulates API interactions, providing a clean interface for market data and trading operations.

```mermaid
sequenceDiagram
participant Frontend
participant Backend
participant Zerodha
participant Database
Frontend->>Backend : GET /api/v1/zerodha/login-url
Backend->>Zerodha : Redirect to auth endpoint
Zerodha->>Frontend : Authentication form
User->>Zerodha : Enter credentials
Zerodha->>Backend : Redirect with request_token
Backend->>Zerodha : POST /session/token
Zerodha->>Backend : Return access_token
Backend->>Database : Store credentials
Backend->>Frontend : Success response
```

**Diagram sources**
- [app/api/endpoints/zerodha.py](file://app/api/endpoints/zerodha.py#L73-L113)
- [app/api/endpoints/zerodha.py](file://app/api/endpoints/zerodha.py#L627-L667)

**Section sources**
- [app/api/endpoints/zerodha.py](file://app/api/endpoints/zerodha.py#L110-L145)
- [app/api/endpoints/zerodha.py](file://app/api/endpoints/zerodha.py#L211-L250)

### psutil for System Monitoring
psutil 5.9.0 enables comprehensive system monitoring for CPU, memory, disk usage, and process health. The `system_monitor.py` service collects metrics at regular intervals and evaluates system health against configurable thresholds. CPU usage above 90%, memory usage above 95%, or disk usage above 95% trigger critical alerts. This monitoring is crucial for maintaining system stability during high-load trading periods.

```mermaid
flowchart TD
Start([System Monitor Start]) --> CollectMetrics["Collect CPU, Memory, Disk Metrics"]
CollectMetrics --> CheckCPU{"CPU > 90%?"}
CheckCPU --> |Yes| CriticalCPU["Log Critical Alert"]
CheckCPU --> |No| CheckMemory{"Memory > 95%?"}
CheckMemory --> |Yes| CriticalMemory["Log Critical Alert"]
CheckMemory --> |No| CheckDisk{"Disk > 95%?"}
CheckDisk --> |Yes| CriticalDisk["Log Critical Alert"]
CheckDisk --> |No| Healthy["System Healthy"]
CriticalCPU --> End([Log Event])
CriticalMemory --> End
CriticalDisk --> End
Healthy --> End
```

**Diagram sources**
- [app/services/system_monitor.py](file://app/services/system_monitor.py#L296-L331)
- [app/services/system_monitor.py](file://app/services/system_monitor.py#L425-L465)

**Section sources**
- [app/services/system_monitor.py](file://app/services/system_monitor.py#L298-L332)
- [app/services/system_monitor.py](file://app/services/system_monitor.py#L427-L464)

### websockets for Real-Time Client Updates
The system implements real-time communication using the websockets library for bidirectional client-server messaging. WebSocket connections enable live updates of trading signals, position status, and system health without polling. The `websocket/broadcaster.py` service manages connection lifecycle, message queuing, and error recovery. Clients connect to `/ws` endpoint and receive JSON messages containing market data updates and trading events.

**Section sources**
- [requirements.txt](file://requirements.txt#L13-L14)
- [app/websocket/broadcaster.py](file://app/websocket/broadcaster.py)

## External Dependencies
The system relies on several external services and APIs:
- **Zerodha Kite API**: Primary data source and order execution platform
- **PostgreSQL**: Relational database for storing market data, trades, and configurations
- **Nginx**: Reverse proxy and SSL termination in production
- **Let's Encrypt**: SSL certificate management

## Python Environment & Installation
The system requires Python 3.8 or higher. The `setup.py` script automates the installation process, including virtual environment creation, dependency installation, and database setup. The installation process validates system requirements, creates a virtual environment, installs dependencies from `requirements.txt`, sets up environment configuration, and initializes the database schema.

```mermaid
flowchart TD
Start([Setup Script Start]) --> CheckPython["Check Python >= 3.8"]
CheckPython --> CheckPostgreSQL["Check PostgreSQL Available"]
CheckPostgreSQL --> CreateVenv["Create Virtual Environment"]
CreateVenv --> InstallDeps["Install Dependencies"]
InstallDeps --> SetupEnv["Create .env File"]
SetupEnv --> SetupDB["Create Database"]
SetupDB --> InitSchema["Initialize Database Schema"]
InitSchema --> RunTests["Run Basic Tests"]
RunTests --> Complete["Setup Complete"]
```

**Diagram sources**
- [setup.py](file://setup.py#L0-L265)

**Section sources**
- [setup.py](file://setup.py#L0-L265)
- [requirements.txt](file://requirements.txt#L0-L51)

## Configuration Management
Configuration is managed through environment variables loaded via Pydantic's `BaseSettings`. The system supports development, staging, and production environments with different security requirements. Critical settings include database credentials, Zerodha API keys, trading parameters, and security secrets. The configuration system includes validation for production deployments, ensuring sensitive defaults are changed before going live.

**Section sources**
- [app/core/config.py](file://app/core/config.py#L444-L444)
- [README.md](file://README.md#L167-L230)

## Dependency Version Constraints
The `requirements.txt` file specifies exact versions for all dependencies to ensure reproducible builds:

| Package | Version | Purpose |
|--------|--------|---------|
| fastapi | 0.104.1 | Web framework |
| uvicorn[standard] | 0.24.0 | ASGI server |
| sqlalchemy[asyncio] | 2.0.23 | ORM and database |
| asyncpg | 0.29.0 | Async PostgreSQL driver |
| pydantic | 2.5.0 | Data validation |
| pydantic-settings | 2.1.0 | Configuration |
| TA-Lib | 0.6.7 | Technical indicators |
| websockets | 12.0 | Real-time communication |
| aiohttp | 3.9.1 | Async HTTP client |
| kiteconnect | 4.2.0 | Zerodha API |
| psutil | 5.9.0 | System monitoring |

**Section sources**
- [requirements.txt](file://requirements.txt#L0-L51)

## Virtual Environment Setup
The recommended setup uses a Python virtual environment to isolate dependencies. The `setup.py` script automates this process, but manual setup can be performed:

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

The virtual environment prevents conflicts between project dependencies and system-wide packages, ensuring consistent behavior across development and production environments.

**Section sources**
- [setup.py](file://setup.py#L0-L265)
- [requirements.txt](file://requirements.txt#L0-L51)

## Compatibility & Performance Considerations
The technology stack is optimized for high-performance algorithmic trading:
- **Async Architecture**: All I/O operations are non-blocking
- **Connection Pooling**: Database connections are reused efficiently
- **C Extensions**: TA-Lib and asyncpg use C for performance-critical code
- **Memory Efficiency**: Data processing uses generators and streaming
- **Rate Limiting**: External API calls respect rate limits
- **Error Recovery**: Comprehensive retry logic for transient failures

The system is designed to handle high-frequency market data updates while maintaining low latency for trading decisions.

**Section sources**
- [app/database/connection.py](file://app/database/connection.py#L38-L69)
- [app/services/system_monitor.py](file://app/services/system_monitor.py#L296-L331)

## Troubleshooting Common Issues
Common dependency-related issues and solutions:

**Database Connection Issues**
- Ensure PostgreSQL is running and accessible
- Verify database credentials in `.env` file
- Check database URL format (must start with `postgresql+asyncpg://`)

**Zerodha API Authentication**
- Verify API key and secret are configured
- Ensure redirect URL matches Zerodha app configuration
- Check network connectivity to Zerodha servers

**Dependency Conflicts**
- Always use virtual environment
- Clear pip cache if installation fails
- Update dependencies incrementally

**Performance Bottlenecks**
- Monitor CPU and memory usage
- Check database connection pool settings
- Optimize TA-Lib calculations for large datasets

**Section sources**
- [setup.py](file://setup.py#L0-L265)
- [app/core/config.py](file://app/core/config.py#L0-L444)

## Conclusion
The NIFTY 50 Algorithmic Trading System employs a robust, modern technology stack optimized for performance, reliability, and real-time decision-making. The combination of FastAPI, SQLAlchemy with asyncpg, Pydantic, TA-Lib, aiohttp, psutil, and websockets creates a powerful foundation for algorithmic trading. The careful management of dependencies, configuration, and system resources ensures stable operation in production environments. This technology stack enables the system to process market data efficiently, execute trading strategies with low latency, and maintain system health through comprehensive monitoring.
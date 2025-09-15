# System Overview

<cite>
**Referenced Files in This Document**   
- [README.md](file://README.md)
- [main.py](file://app/main.py)
</cite>

## Table of Contents
1. [System Overview](#system-overview)
2. [System Architecture](#system-architecture)
3. [Core Components](#core-components)
4. [Data Flow and Integration](#data-flow-and-integration)
5. [System Goals and Design Philosophy](#system-goals-and-design-philosophy)
6. [Key Capabilities](#key-capabilities)
7. [High-Level System Diagram](#high-level-system-diagram)

## System Overview

The NIFTY 50 Algorithmic Trading System is a full-stack automated trading platform designed to implement sophisticated trading strategies on all 50 stocks in the NIFTY index. The system combines consolidation breakout and reversal entry strategies to identify high-probability trading opportunities with precise risk management. Built with Python and FastAPI, the platform processes real-time 1-minute candle data, detects trading patterns, generates signals, and executes trades through Zerodha's Kite Connect API.

The system serves both technical and non-technical users by providing a comprehensive web dashboard for monitoring and control, while offering developers a robust API and modular architecture for customization and extension. The primary goal is to automate the trading process with professional-grade infrastructure, combining trend-following (breakout) and mean-reversion (reversal) approaches to capture profits in different market conditions.

**Section sources**
- [README.md](file://README.md#L1-L628)

## System Architecture

The system follows a layered architecture with clear separation of concerns, consisting of presentation, business logic, and data access layers. The FastAPI backend serves as the central orchestrator, coordinating between the frontend dashboard, trading strategies, risk management, and external broker integration. The architecture is designed for reliability, with comprehensive error handling, health monitoring, and graceful degradation when components fail.

The system initializes through a lifespan context manager in the main application, which ensures proper startup and shutdown sequences for all components. During startup, the system establishes database connections, starts health monitoring, initializes real-time broadcasting, and connects to Zerodha's API if credentials are configured. This structured initialization ensures that all components are ready before the system begins processing market data and generating trading signals.

**Section sources**
- [main.py](file://app/main.py#L1-L337)
- [README.md](file://README.md#L100-L150)

## Core Components

The system comprises several core components that work together to deliver automated trading functionality. The Strategy Engine detects consolidation patterns in market data and generates trading signals based on predefined rules. The Market Data Pipeline handles real-time data from Zerodha, aggregating 1-minute candles and calculating technical indicators like ADX. The Service Layer orchestrates trading activities, manages positions, and enforces risk controls. The API Layer exposes REST endpoints and WebSocket connections for system control and real-time updates.

Each component is designed with error recovery in mind, using a centralized error recovery manager to handle exceptions and maintain system stability. The Risk Management component continuously monitors position sizes, daily losses, and drawdowns, automatically halting trading when predefined limits are reached. The System Monitor tracks the health of all components, providing real-time status updates through the dashboard and API endpoints.

**Section sources**
- [README.md](file://README.md#L150-L250)
- [main.py](file://app/main.py#L100-L200)

## Data Flow and Integration

Data flows through the system in a well-defined pipeline from market data ingestion to trade execution and monitoring. Market data is received from Zerodha's WebSocket API and processed by the market data service, which aggregates 1-minute candles and calculates indicators. This processed data is then analyzed by the pattern detection service, which identifies consolidation patterns meeting specific criteria (body size ≤ 0.05% of stock price across three consecutive candles).

When a valid pattern is detected, the system determines whether to enter a breakout trade (if ADX ≥ 21) or monitor for a reversal entry (if ADX < 21). Trading signals are validated against risk parameters before execution, with position sizing calculated based on account limits and stop-loss levels. Executed trades are tracked in the database and broadcast to the frontend dashboard via WebSocket connections, enabling real-time monitoring of active positions and performance metrics.

**Section sources**
- [README.md](file://README.md#L250-L350)
- [main.py](file://app/main.py#L200-L300)

## System Goals and Design Philosophy

The system is designed with several key goals in mind: reliability, transparency, and risk control. The architecture prioritizes system stability through comprehensive error handling, health monitoring, and graceful degradation. All components are designed to fail safely, with circuit breakers that halt trading when risk limits are exceeded or system components fail.

The design philosophy emphasizes modularity and maintainability, with clearly separated components that can be independently tested and updated. The system provides extensive logging and monitoring capabilities, enabling both real-time oversight and post-trade analysis. Security is prioritized through environment variable management, input validation, and secure API access controls. The system also supports both live trading and paper trading modes, allowing users to test strategies without financial risk.

**Section sources**
- [README.md](file://README.md#L350-L450)

## Key Capabilities

The platform offers several key capabilities that distinguish it from basic trading systems. Real-time pattern detection identifies consolidation boxes across all NIFTY 50 stocks with 1-minute precision, enabling timely entry on breakout or reversal signals. The dynamic target management system automatically moves stop-loss to breakeven when price moves favorably, then extends the target to achieve a 1:2 risk-reward ratio, maximizing profit potential while protecting capital.

The WebSocket-based real-time updates provide instant notifications of price movements, trading signals, and system events to the frontend dashboard. The backtesting framework allows users to evaluate strategy performance on historical data before deploying to live markets. The risk management system enforces position sizing limits, daily loss caps, and maximum open position constraints, preventing overexposure and catastrophic losses. The comprehensive API enables programmatic control of all system functions, from strategy execution to trade management.

**Section sources**
- [README.md](file://README.md#L450-L550)

## High-Level System Diagram

```mermaid
graph TB
subgraph "Frontend"
A[Web Dashboard]
B[WebSocket Client]
end
subgraph "Backend"
C[FastAPI Server]
D[Strategy Engine]
E[Risk Management]
F[Trade Execution]
G[Market Data]
H[Database]
end
subgraph "External"
I[Zerodha API]
end
A --> B --> C
C --> D --> G
D --> E
E --> F
F --> I
G --> I
C --> H
D --> H
E --> H
F --> H
I --> G
G --> D
style A fill:#4CAF50,stroke:#388E3C
style C fill:#2196F3,stroke:#1976D2
style I fill:#F44336,stroke:#D32F2F
```

**Diagram sources**
- [README.md](file://README.md#L100-L150)
- [main.py](file://app/main.py#L1-L337)

**Section sources**
- [README.md](file://README.md#L100-L150)
- [main.py](file://app/main.py#L1-L337)
# Requirements Document

## Introduction

This document outlines the requirements for an automated trading system that implements the "NIFTY 1-minute breakout and reversal strategy". The system consists of a FastAPI backend that handles strategy logic, data processing, and trade management, paired with a real-time web frontend for visualization and monitoring. The system operates on 1-minute candles for all stocks in the NIFTY 50 index and executes trades based on consolidation patterns, breakouts, and ADX indicator signals. The system uses PostgreSQL database for data persistence and credential management.

## Requirements

### Requirement 1

**User Story:** As a trader, I want the system to automatically monitor all NIFTY 50 stocks' 1-minute candles and detect consolidation patterns, so that I can identify potential trading opportunities across the entire index without manual chart analysis.

#### Acceptance Criteria

1. WHEN the system starts monitoring at 09:18 AM THEN it SHALL continuously fetch 1-minute OHLCV data for all 50 stocks in NIFTY 50 index
2. WHEN 3 consecutive candles have body sizes ≤ 0.05% for any stock THEN the system SHALL identify this as a consolidation pattern
3. WHEN a consolidation pattern is detected THEN the system SHALL form a price box including the wicks of these 3 candles for that specific stock
4. WHEN the price box is formed THEN the system SHALL store the high and low boundaries in PostgreSQL database for breakout detection

### Requirement 2

**User Story:** As a trader, I want the system to calculate ADX indicator values in real-time, so that I can determine the appropriate trading strategy based on trend strength.

#### Acceptance Criteria

1. WHEN new 1-minute candle data is received THEN the system SHALL calculate ADX(14) indicator value
2. WHEN ADX is calculated THEN the system SHALL store the value for strategy decision making
3. WHEN ADX value is between 21 and 28 THEN the system SHALL flag conditions for breakout entry
4. WHEN ADX value is less than 21 THEN the system SHALL flag conditions for reversal entry
5. WHEN ADX value is greater than 28 THEN the system SHALL ignore breakout signals for the day

### Requirement 3

**User Story:** As a trader, I want the system to automatically execute breakout trades when conditions are met, so that I can capture momentum moves without manual intervention.

#### Acceptance Criteria

1. WHEN price breaks above the box high AND ADX is between 21-28 AND time is before 10:30 AM THEN the system SHALL enter a long breakout trade for that stock
2. WHEN price breaks below the box low AND ADX is between 21-28 AND time is before 10:30 AM THEN the system SHALL enter a short breakout trade for that stock
3. WHEN a breakout trade is entered THEN the system SHALL set stop-loss at the opposite box boundary
4. WHEN a breakout trade is entered THEN the system SHALL set target at 2x the risk distance
5. WHEN a breakout trade is entered THEN the system SHALL store trade details in PostgreSQL database

### Requirement 4

**User Story:** As a trader, I want the system to execute reversal trades when breakout conditions fail, so that I can profit from false breakouts and mean reversion.

#### Acceptance Criteria

1. WHEN price breaks out of the box AND ADX is less than 21 THEN the system SHALL wait for price to return inside the box
2. WHEN price returns inside the box after failed breakout THEN the system SHALL enter a reversal trade in opposite direction
3. WHEN a reversal trade is entered THEN the system SHALL set stop-loss at the breakout level
4. WHEN a reversal trade is entered THEN the system SHALL set target at the opposite box boundary
5. WHEN reversal conditions are met AND time is before 10:30 AM THEN the system SHALL execute the reversal trade

### Requirement 5

**User Story:** As a trader, I want the system to manage open trades with proper risk management, so that I can protect capital and maximize profits systematically.

#### Acceptance Criteria

1. WHEN a trade moves 50% toward target on closing basis THEN the system SHALL move stop-loss to breakeven
2. WHEN stop-loss is hit THEN the system SHALL close the position and record the loss
3. WHEN target is reached THEN the system SHALL close the position and record the profit
4. WHEN market closes THEN the system SHALL close any open positions at market price
5. WHEN trade is closed THEN the system SHALL calculate and store PnL results

### Requirement 6

**User Story:** As a trader, I want a FastAPI backend that provides REST endpoints and WebSocket connections, so that I can interact with the trading system programmatically and receive real-time updates.

#### Acceptance Criteria

1. WHEN the backend starts THEN it SHALL provide REST endpoints for strategy status, trade history, and manual controls
2. WHEN a client connects THEN the system SHALL establish WebSocket connection for real-time updates
3. WHEN new market data arrives THEN the system SHALL broadcast price updates via WebSocket
4. WHEN trade signals are generated THEN the system SHALL broadcast signal alerts via WebSocket
5. WHEN trades are executed or closed THEN the system SHALL broadcast trade updates via WebSocket
6. WHEN API requests are made THEN the system SHALL validate authentication and return appropriate responses

### Requirement 7

**User Story:** As a trader, I want a responsive web frontend that displays live charts and trade information, so that I can monitor the trading system's performance in real-time.

#### Acceptance Criteria

1. WHEN the frontend loads THEN it SHALL display a stock selector and live 1-minute candlestick chart for selected NIFTY 50 stocks
2. WHEN consolidation boxes are formed THEN the frontend SHALL highlight the box area on the chart
3. WHEN ADX values are calculated THEN the frontend SHALL display current ADX value with visual indicators
4. WHEN trades are active THEN the frontend SHALL show entry price, stop-loss, target, and current PnL
5. WHEN WebSocket updates are received THEN the frontend SHALL update all displays without page reload
6. WHEN viewed on mobile devices THEN the frontend SHALL maintain usability and readability

### Requirement 8

**User Story:** As a trader, I want comprehensive logging and error handling throughout the system, so that I can troubleshoot issues and maintain system reliability.

#### Acceptance Criteria

1. WHEN errors occur in data fetching THEN the system SHALL log detailed error information and attempt recovery
2. WHEN API connections fail THEN the system SHALL implement retry logic with exponential backoff
3. WHEN invalid data is received THEN the system SHALL validate and sanitize inputs before processing
4. WHEN system events occur THEN the system SHALL log timestamps, actions, and results for audit trail
5. WHEN configuration errors exist THEN the system SHALL provide clear error messages and fail gracefully

### Requirement 9

**User Story:** As a trader, I want secure configuration management for API keys and sensitive data, so that my trading credentials remain protected.

#### Acceptance Criteria

1. WHEN the system starts THEN it SHALL load API keys, database credentials, and sensitive config from environment variables
2. WHEN API keys or database credentials are used THEN they SHALL never be logged or exposed in responses
3. WHEN configuration files are created THEN they SHALL exclude sensitive information from version control
4. WHEN the system handles authentication THEN it SHALL use secure methods for API and database access
5. WHEN deployment occurs THEN sensitive configuration SHALL be managed through secure deployment practices
6. WHEN database connections are established THEN they SHALL use encrypted connections and proper authentication

### Requirement 10

**User Story:** As a trader, I want the system to use PostgreSQL database for persistent data storage, so that I can maintain historical data, trade records, and system state across restarts.

#### Acceptance Criteria

1. WHEN the system starts THEN it SHALL connect to PostgreSQL database using credentials from environment variables
2. WHEN market data is received THEN the system SHALL store OHLCV data in PostgreSQL with proper indexing
3. WHEN trades are executed THEN the system SHALL persist trade details, timestamps, and PnL in database
4. WHEN consolidation patterns are detected THEN the system SHALL store box boundaries and metadata in database
5. WHEN ADX values are calculated THEN the system SHALL store indicator values with timestamps for historical analysis
6. WHEN database operations fail THEN the system SHALL implement proper error handling and connection retry logic

### Requirement 11

**User Story:** As a trader, I want clear documentation and deployment instructions, so that I can set up and run the system on my local machine or server.

#### Acceptance Criteria

1. WHEN documentation is provided THEN it SHALL include step-by-step local setup instructions
2. WHEN deployment guide is created THEN it SHALL cover Linux server deployment procedures
3. WHEN code is delivered THEN it SHALL include comprehensive comments explaining strategy logic
4. WHEN configuration examples are provided THEN they SHALL demonstrate proper environment setup
5. WHEN troubleshooting section exists THEN it SHALL address common setup and runtime issues
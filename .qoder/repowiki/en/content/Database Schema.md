# Database Schema

<cite>
**Referenced Files in This Document**   
- [schema.sql](file://app/database/schema.sql)
- [database.py](file://app/models/database.py)
- [schemas.py](file://app/models/schemas.py)
- [migrations.py](file://app/database/migrations.py)
- [connection.py](file://app/database/connection.py)
- [DEPLOYMENT.md](file://DEPLOYMENT.md)
</cite>

## Table of Contents
1. [Introduction](#introduction)
2. [Database Tables](#database-tables)
3. [ORM Mapping](#orm-mapping)
4. [Pydantic Schemas](#pydantic-schemas)
5. [Entity Relationship Diagram](#entity-relationship-diagram)
6. [Data Lifecycle](#data-lifecycle)
7. [Migration Strategy](#migration-strategy)
8. [Performance Considerations](#performance-considerations)
9. [Data Retention and Backup](#data-retention-and-backup)
10. [Conclusion](#conclusion)

## Introduction
The NIFTY 50 Trading System utilizes a PostgreSQL database to store market data, trading signals, executed trades, technical indicators, and system events. The database schema is designed to support high-frequency trading operations with efficient data retrieval, proper normalization, and comprehensive audit trails. This document details the complete persistence layer architecture, including table definitions, object-relational mapping, API schemas, migration procedures, and operational considerations.

## Database Tables
The database schema consists of six core tables that capture the complete trading workflow from market data ingestion to trade execution and system monitoring.

### Candles Table
Stores 1-minute candle data for market analysis.

**Field Definitions:**
- `id`: SERIAL PRIMARY KEY - Unique identifier
- `symbol`: VARCHAR(20) NOT NULL - Stock symbol
- `timestamp`: TIMESTAMP NOT NULL - Candle timestamp
- `open`: DECIMAL(10,2) NOT NULL - Opening price
- `high`: DECIMAL(10,2) NOT NULL - Highest price
- `low`: DECIMAL(10,2) NOT NULL - Lowest price
- `close`: DECIMAL(10,2) NOT NULL - Closing price
- `volume`: BIGINT NOT NULL - Trading volume
- `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Record creation time

**Constraints:**
- UNIQUE constraint on (symbol, timestamp)
- Primary key on id

**Indexes:**
- idx_candles_symbol_timestamp on (symbol, timestamp)
- idx_candles_symbol_created_at on (symbol, created_at)
- idx_candles_timestamp on (timestamp)

### Consolidation Boxes Table
Stores detected consolidation pattern boxes used for breakout trading.

**Field Definitions:**
- `id`: SERIAL PRIMARY KEY - Unique identifier
- `symbol`: VARCHAR(20) NOT NULL - Stock symbol
- `start_time`: TIMESTAMP NOT NULL - Pattern start time
- `end_time`: TIMESTAMP NOT NULL - Pattern end time
- `high`: DECIMAL(10,2) NOT NULL - Highest price in pattern
- `low`: DECIMAL(10,2) NOT NULL - Lowest price in pattern
- `is_active`: BOOLEAN DEFAULT TRUE - Active status flag
- `candle_count`: INTEGER DEFAULT 3 - Number of candles in pattern
- `avg_body_size_percent`: DECIMAL(8,4) - Average candle body size percentage
- `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Record creation time

**Indexes:**
- idx_consolidation_boxes_symbol on symbol
- idx_consolidation_boxes_active on (symbol, is_active)
- idx_consolidation_boxes_time on (start_time, end_time)

### Trades Table
Stores executed trading positions with complete lifecycle tracking.

**Field Definitions:**
- `id`: UUID PRIMARY KEY DEFAULT uuid_generate_v4() - Unique trade identifier
- `symbol`: VARCHAR(20) NOT NULL - Traded symbol
- `trade_type`: VARCHAR(20) NOT NULL - Trade direction and strategy
- `entry_price`: DECIMAL(10,2) NOT NULL - Entry price
- `entry_time`: TIMESTAMP NOT NULL - Entry timestamp
- `stop_loss`: DECIMAL(10,2) NOT NULL - Stop loss price
- `target`: DECIMAL(10,2) NOT NULL - Target price
- `quantity`: INTEGER NOT NULL - Number of shares
- `status`: VARCHAR(20) NOT NULL DEFAULT 'OPEN' - Current status
- `exit_price`: DECIMAL(10,2) - Exit price (nullable)
- `exit_time`: TIMESTAMP - Exit timestamp (nullable)
- `pnl`: DECIMAL(10,2) - Profit and loss amount
- `exit_reason`: VARCHAR(50) - Reason for trade closure
- `consolidation_box_id`: INTEGER REFERENCES consolidation_boxes(id) - Associated pattern
- `adx_value`: DECIMAL(8,4) - ADX indicator value at entry
- `breakeven_moved`: BOOLEAN DEFAULT FALSE - Breakeven stop status
- `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Creation time
- `updated_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Last update time

**Indexes:**
- idx_trades_symbol on symbol
- idx_trades_status on status
- idx_trades_entry_time on entry_time
- idx_trades_symbol_status on (symbol, status)

### Indicators Table
Stores calculated technical indicator values for trading decisions.

**Field Definitions:**
- `id`: SERIAL PRIMARY KEY - Unique identifier
- `symbol`: VARCHAR(20) NOT NULL - Associated symbol
- `indicator_type`: VARCHAR(20) NOT NULL - Indicator name (ADX, RSI, etc.)
- `value`: DECIMAL(10,4) NOT NULL - Calculated value
- `timestamp`: TIMESTAMP NOT NULL - Time of calculation
- `period`: INTEGER DEFAULT 14 - Calculation period
- `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Creation time

**Constraints:**
- UNIQUE constraint on (symbol, indicator_type, timestamp, period)

**Indexes:**
- idx_indicators_symbol_type on (symbol, indicator_type)
- idx_indicators_timestamp on timestamp
- idx_indicators_symbol_type_timestamp on (symbol, indicator_type, timestamp)

### Trading Signals Table
Stores generated trading signals before execution.

**Field Definitions:**
- `id`: SERIAL PRIMARY KEY - Unique identifier
- `symbol`: VARCHAR(20) NOT NULL - Target symbol
- `signal_type`: VARCHAR(30) NOT NULL - Signal strategy and direction
- `timestamp`: TIMESTAMP NOT NULL - Signal generation time
- `entry_price`: DECIMAL(10,2) NOT NULL - Recommended entry price
- `stop_loss`: DECIMAL(10,2) NOT NULL - Recommended stop loss
- `target`: DECIMAL(10,2) NOT NULL - Recommended target
- `adx_value`: DECIMAL(8,4) NOT NULL - ADX strength at signal time
- `consolidation_box_id`: INTEGER REFERENCES consolidation_boxes(id) - Source pattern
- `is_executed`: BOOLEAN DEFAULT FALSE - Execution status
- `trade_id`: UUID REFERENCES trades(id) - Associated trade (nullable)
- `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Creation time

**Indexes:**
- idx_trading_signals_symbol on symbol
- idx_trading_signals_timestamp on timestamp
- idx_trading_signals_executed on is_executed

### System Events Table
Stores system-level events, logs, and alerts.

**Field Definitions:**
- `id`: SERIAL PRIMARY KEY - Unique identifier
- `event_type`: VARCHAR(50) NOT NULL - Event category
- `message`: TEXT - Descriptive message
- `details`: JSONB - Structured event data
- `severity`: VARCHAR(20) DEFAULT 'INFO' - Log level
- `timestamp`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP - Event time

**Indexes:**
- idx_system_events_type on event_type
- idx_system_events_timestamp on timestamp
- idx_system_events_severity on severity

**Section sources**
- [schema.sql](file://app/database/schema.sql#L1-L182)

## ORM Mapping
The SQLAlchemy ORM models provide Python class representations of the database tables with proper relationships, constraints, and business logic.

### CandleData Model
Maps to the candles table with OHLCV data and calculated properties.

**Key Features:**
- `__tablename__ = "candles"`
- Primary key: id (Integer)
- Indexed fields: symbol, timestamp, created_at
- Property: body_size_percent calculates candle body as percentage of opening price

### ConsolidationBox Model
Maps to the consolidation_boxes table with pattern detection data.

**Key Features:**
- `__tablename__ = "consolidation_boxes"`
- Primary key: id (Integer)
- Indexed fields: symbol, is_active
- Relationships: trades (one-to-many), signals (one-to-many)
- Properties: box_height, box_midpoint for pattern analysis

### Trade Model
Maps to the trades table with complete trade lifecycle management.

**Key Features:**
- `__tablename__ = "trades"`
- Primary key: id (UUID)
- Foreign key: consolidation_box_id references ConsolidationBox
- Indexed fields: symbol, status, entry_time
- Properties: is_long, is_short, risk_amount, reward_amount
- Method: calculate_unrealized_pnl computes current profit/loss
- Trigger: update_updated_at_column automatically updates updated_at on modification

### Indicator Model
Maps to the indicators table with technical analysis data.

**Key Features:**
- `__tablename__ = "indicators"`
- Primary key: id (Integer)
- Indexed fields: symbol, indicator_type, timestamp
- Unique constraint: (symbol, indicator_type, timestamp, period)

### TradingSignal Model
Maps to the trading_signals table with signal generation data.

**Key Features:**
- `__tablename__ = "trading_signals"`
- Primary key: id (Integer)
- Foreign keys: consolidation_box_id, trade_id
- Indexed fields: symbol, timestamp, is_executed
- Relationship: consolidation_box (many-to-one)
- Properties: is_long, is_short, risk_amount, reward_amount, risk_reward_ratio

### SystemEvent Model
Maps to the system_events table with operational logging.

**Key Features:**
- `__tablename__ = "system_events"`
- Primary key: id (Integer)
- Indexed fields: event_type, severity, timestamp
- Field: details uses JSONB type for structured logging

**Section sources**
- [database.py](file://app/models/database.py#L0-L196)

## Pydantic Schemas
The Pydantic schemas define data validation, serialization, and API contract for the application.

### Base Schemas
Define core data structures with validation rules and examples.

**CandleDataSchema:**
- Validates OHLCV data with positive price constraints
- Properties: body_size_percent, is_bullish, is_bearish
- Example data provided for API documentation

**ConsolidationBoxSchema:**
- Validates pattern time range and price boundaries
- Properties: box_height, box_midpoint
- Default candle_count of 3 with minimum constraint

**TradingSignalSchema:**
- Enum: SignalType defines valid signal types
- Model validator ensures proper price levels based on signal direction
- Properties: is_long, is_short, risk_amount, reward_amount, risk_reward_ratio
- Validation ensures long trades have stop_loss < entry < target

**TradeSchema:**
- Enum: TradeStatus defines OPEN, CLOSED, CANCELLED states
- Model validator ensures exit_price and exit_time for closed trades
- Properties: is_long, is_short, risk_amount, reward_amount
- Method: calculate_unrealized_pnl computes current position value

**IndicatorSchema:**
- Generic schema for technical indicators
- Supports various indicator types with period parameter

**SystemEventSchema:**
- Schema for system logging with severity levels
- Details field supports arbitrary structured data

### API Request/Response Schemas
Define API contracts with proper validation.

**TradeCreateRequest:**
- Required fields: symbol, trade_type, entry_price, stop_loss, target, quantity
- Optional: consolidation_box_id, adx_value
- Validation ensures positive prices and quantities

**TradeUpdateRequest:**
- Optional fields for trade modification
- Supports partial updates to trade records

**TradingStatisticsResponse:**
- Aggregated trade performance metrics
- Includes win_rate, total_pnl, avg_pnl, max_profit, max_loss

**SystemStatusResponse:**
- Real-time system health monitoring
- Includes active_trades, monitored_symbols, uptime

**WebSocketMessage:**
- Base schema for real-time communication
- Type-specific subclasses: PriceUpdateMessage, SignalMessage, TradeUpdateMessage

**Section sources**
- [schemas.py](file://app/models/schemas.py#L0-L492)

## Entity Relationship Diagram
```mermaid
erDiagram
CANDLES {
integer id PK
string symbol
timestamp timestamp
decimal open
decimal high
decimal low
decimal close
bigint volume
timestamp created_at
}
CONSOLIDATION_BOXES {
integer id PK
string symbol
timestamp start_time
timestamp end_time
decimal high
decimal low
boolean is_active
integer candle_count
decimal avg_body_size_percent
timestamp created_at
}
TRADES {
uuid id PK
string symbol
string trade_type
decimal entry_price
timestamp entry_time
decimal stop_loss
decimal target
integer quantity
string status
decimal exit_price
timestamp exit_time
decimal pnl
string exit_reason
integer consolidation_box_id FK
decimal adx_value
boolean breakeven_moved
timestamp created_at
timestamp updated_at
}
INDICATORS {
integer id PK
string symbol
string indicator_type
decimal value
timestamp timestamp
integer period
timestamp created_at
}
TRADING_SIGNALS {
integer id PK
string symbol
string signal_type
timestamp timestamp
decimal entry_price
decimal stop_loss
decimal target
decimal adx_value
integer consolidation_box_id FK
boolean is_executed
uuid trade_id FK
timestamp created_at
}
SYSTEM_EVENTS {
integer id PK
string event_type
text message
jsonb details
string severity
timestamp timestamp
}
CONSOLIDATION_BOXES ||--o{ TRADES : "contains"
CONSOLIDATION_BOXES ||--o{ TRADING_SIGNALS : "generates"
TRADING_SIGNALS }o--|| TRADES : "executes"
```

**Diagram sources**
- [schema.sql](file://app/database/schema.sql#L1-L182)
- [database.py](file://app/models/database.py#L0-L196)

## Data Lifecycle
The data flows through a complete lifecycle from ingestion to archival.

### Data Ingestion
Market data is ingested through the market data service which:
1. Fetches real-time price data from exchange APIs
2. Aggregates tick data into 1-minute candles
3. Validates and normalizes OHLCV values
4. Inserts into the candles table via database operations

### Signal Generation
The pattern detection and signal generation process:
1. Analyzes candle data for consolidation patterns
2. Creates records in consolidation_boxes table
3. Generates trading signals based on pattern breaks
4. Inserts signals into trading_signals table
5. Publishes signals via WebSocket for real-time notification

### Trade Execution
When signals are executed:
1. Trading service creates trade records in trades table
2. Updates signal record with trade_id and is_executed=True
3. Publishes trade execution event
4. Updates position tracking and risk management systems

### Analysis and Monitoring
Ongoing processes maintain system integrity:
1. Active trades view provides real-time P&L calculations
2. Daily trading stats view aggregates performance metrics
3. System events table logs all critical operations
4. Monitoring services track system health and performance

### Data Archival
Historical data management:
1. Candles older than 90 days may be archived to cold storage
2. Closed trades and executed signals retained for compliance
3. System events rotated based on severity and age
4. Regular cleanup of temporary and intermediate data

**Section sources**
- [schema.sql](file://app/database/schema.sql#L1-L182)
- [database.py](file://app/models/database.py#L0-L196)
- [schemas.py](file://app/models/schemas.py#L0-L492)

## Migration Strategy
The database migration system ensures schema consistency and version control.

### Migration Process
The DatabaseMigrator class handles schema management:

**Key Methods:**
- `create_database_if_not_exists()`: Creates database if missing
- `run_schema_migration()`: Executes schema.sql to create/modify tables
- `verify_schema()`: Validates all required tables exist
- `initialize_database()`: Complete initialization workflow
- `reset_database()`: Drops and recreates all tables (development only)

### Versioning Approach
The system uses a declarative approach rather than incremental versioning:
- Single schema.sql file contains complete current schema
- Migration applies the entire schema with IF NOT EXISTS clauses
- Schema changes are made by modifying schema.sql
- Versioning managed through Git rather than database version table

### Rollback Procedures
Due to the declarative approach, rollbacks require:
1. Revert schema.sql to previous version in Git
2. Execute reset_database() to drop all objects
3. Run initialize_database() with previous schema
4. Restore data from backup if necessary

### Initialization Workflow
The complete database setup process:
1. Create database if it doesn't exist
2. Initialize connection manager
3. Execute schema migration from schema.sql
4. Verify all required tables exist
5. Log initialization completion with table counts

**Section sources**
- [migrations.py](file://app/database/migrations.py#L0-L200)

## Performance Considerations
The database design incorporates several performance optimizations.

### Indexing Strategies
Comprehensive indexing on all query-heavy fields:

**Primary Indexes:**
- candles: (symbol, timestamp) for time-series queries
- trades: (symbol, status) for active trade retrieval
- trading_signals: (symbol, is_executed) for pending signals
- indicators: (symbol, indicator_type, timestamp) for technical analysis

**Secondary Indexes:**
- Timestamp-based indexes for date-range queries
- Individual column indexes for filtering
- Composite indexes aligned with query patterns

### Query Optimization
Several features enhance query performance:

**Database Views:**
- active_trades_view: Real-time P&L calculation with current prices
- daily_trading_stats: Pre-aggregated performance metrics

**Efficient Data Types:**
- UUID for trade IDs to prevent enumeration
- DECIMAL with appropriate precision for financial data
- JSONB for flexible system event details
- Proper sizing of VARCHAR fields

**Query Patterns:**
- Use of LATERAL joins for correlated subqueries
- Efficient timestamp filtering with proper indexing
- Batch operations for bulk data processing

### Connection Pooling
Robust connection management through DatabaseManager:

**Configuration:**
- SQLAlchemy async engine with pool_size=15, max_overflow=30
- asyncpg connection pool for raw queries
- pool_recycle=3600 to prevent stale connections
- command_timeout=60 to prevent hanging queries

**Connection Management:**
- Thread-safe initialization with asyncio.Lock
- Automatic reconnection on failure
- Context managers for proper resource cleanup
- Health checking with test_connection()

```mermaid
graph TD
A[Application] --> B[DatabaseManager]
B --> C[SQLAlchemy Engine]
B --> D[asyncpg Pool]
C --> E[Connection Pool]
D --> E
E --> F[PostgreSQL Database]
G[FastAPI Routes] --> H[get_db_session]
H --> B
I[Raw Queries] --> J[get_connection]
J --> B
```

**Diagram sources**
- [connection.py](file://app/database/connection.py#L0-L162)

**Section sources**
- [connection.py](file://app/database/connection.py#L0-L162)
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L137-L141)

## Data Retention and Backup
Comprehensive data protection and retention policies.

### Data Retention Policies
Different retention periods based on data type:

**Market Data:**
- 1-minute candles: 90 days online, then archived
- Aggregated candles: 1 year online
- Raw tick data: 30 days, then discarded

**Trading Data:**
- Active trades: Permanent while active
- Closed trades: 7 years for compliance
- Trading signals: 1 year after execution

**System Data:**
- System events: 1 year by default
- Error logs: 90 days
- Debug logs: 30 days
- Audit trails: 7 years

### Backup Procedures
Automated backup strategy with multiple layers:

**Database Backup:**
- Daily full backups at 2 AM via cron job
- Compressed SQL dumps with gzip
- Retention: 30 days of backups
- Offsite replication for disaster recovery

**Application Backup:**
- Daily application code and configuration backup
- Excludes temporary files and virtual environments
- Retention: 7 days of backups

**Backup Scripts:**
- Automated bash scripts for database and application
- Scheduled via crontab
- Automatic cleanup of old backups
- Email notifications on completion/failure

### Disaster Recovery
Comprehensive recovery procedures:

**System Failure Recovery:**
1. Restore from latest system backup
2. Reinstall dependencies
3. Restore application code
4. Restore database from latest backup
5. Restart all services

**Data Corruption Recovery:**
1. Stop application services
2. Backup current database state
3. Drop and recreate database
4. Restore from latest good backup
5. Validate data integrity
6. Restart application

**Section sources**
- [DEPLOYMENT.md](file://DEPLOYMENT.md#L419-L679)

## Conclusion
The NIFTY 50 Trading System's persistence layer is designed for high-performance algorithmic trading with a focus on data integrity, query efficiency, and operational reliability. The schema effectively models the complete trading workflow from market data ingestion through signal generation to trade execution and performance analysis. The combination of PostgreSQL features, SQLAlchemy ORM, and Pydantic validation provides a robust foundation for the trading system. Comprehensive migration, backup, and disaster recovery procedures ensure data safety and system availability. The indexing strategy and connection pooling are optimized for the high-frequency trading environment, while the data retention policies balance performance with regulatory requirements.
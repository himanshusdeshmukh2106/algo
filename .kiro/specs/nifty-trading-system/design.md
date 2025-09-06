# Design Document

## Overview

The NIFTY 50 Automated Trading System is a comprehensive solution that monitors all 50 stocks in the NIFTY index for breakout and reversal trading opportunities. The system consists of a FastAPI backend with PostgreSQL database integration, real-time WebSocket communication, and a responsive web frontend. The architecture supports concurrent monitoring of multiple stocks, persistent data storage, and real-time trade execution based on the specified strategy logic.

## Architecture

### High-Level Architecture

```mermaid
graph TB
    A[Market Data Provider] --> B[FastAPI Backend]
    B --> C[PostgreSQL Database]
    B --> D[WebSocket Server]
    D --> E[Web Frontend]
    B --> F[Strategy Engine]
    F --> G[Trade Manager]
    G --> H[Risk Manager]
    
    subgraph "Backend Services"
        B
        F
        G
        H
    end
    
    subgraph "Data Layer"
        C
    end
    
    subgraph "Client Layer"
        E
    end
```

### Component Architecture

The system follows a modular architecture with clear separation of concerns:

1. **Data Ingestion Layer** - Handles market data fetching and validation
2. **Strategy Engine** - Implements consolidation detection and signal generation
3. **Trade Management Layer** - Manages position lifecycle and risk controls
4. **API Layer** - Provides REST endpoints and WebSocket communication
5. **Database Layer** - Handles data persistence and retrieval
6. **Frontend Layer** - Provides user interface and real-time visualization

## Components and Interfaces

### Backend Components

#### 1. Market Data Service
```python
class MarketDataService:
    async def fetch_live_data(self, symbols: List[str]) -> Dict[str, CandleData]
    async def get_historical_data(self, symbol: str, periods: int) -> List[CandleData]
    async def validate_data(self, data: CandleData) -> bool
```

**Responsibilities:**
- Fetch 1-minute OHLCV data for all NIFTY 50 stocks
- Validate data integrity and handle missing data
- Implement retry logic for API failures
- Cache recent data for performance

#### 2. Strategy Engine
```python
class StrategyEngine:
    async def detect_consolidation(self, symbol: str, candles: List[CandleData]) -> Optional[ConsolidationBox]
    async def calculate_adx(self, symbol: str, periods: int = 14) -> float
    async def generate_signals(self, symbol: str) -> List[TradingSignal]
    async def is_trading_time(self) -> bool
```

**Responsibilities:**
- Monitor 3-candle consolidation patterns (body size ≤ 0.05%)
- Calculate ADX(14) indicator for trend strength
- Generate breakout and reversal signals
- Enforce trading time restrictions (09:18 AM - 10:30 AM)

#### 3. Trade Manager
```python
class TradeManager:
    async def execute_trade(self, signal: TradingSignal) -> Trade
    async def update_positions(self) -> None
    async def check_exit_conditions(self, trade: Trade) -> Optional[ExitReason]
    async def close_position(self, trade: Trade, reason: ExitReason) -> TradeResult
```

**Responsibilities:**
- Execute breakout and reversal trades
- Manage stop-loss and target levels
- Implement breakeven logic (50% favorable movement)
- Handle position sizing and risk limits

#### 4. Database Service
```python
class DatabaseService:
    async def store_candle_data(self, data: List[CandleData]) -> None
    async def save_trade(self, trade: Trade) -> None
    async def get_trade_history(self, symbol: str = None) -> List[Trade]
    async def store_consolidation_box(self, box: ConsolidationBox) -> None
```

**Responsibilities:**
- Persist market data with proper indexing
- Store trade records and PnL calculations
- Maintain consolidation box history
- Provide data retrieval for analysis

#### 5. WebSocket Manager
```python
class WebSocketManager:
    async def broadcast_price_update(self, symbol: str, price: float) -> None
    async def broadcast_signal(self, signal: TradingSignal) -> None
    async def broadcast_trade_update(self, trade: Trade) -> None
    async def handle_client_connection(self, websocket: WebSocket) -> None
```

**Responsibilities:**
- Manage WebSocket connections
- Broadcast real-time updates to clients
- Handle client subscriptions and filtering
- Maintain connection health and reconnection

### Frontend Components

#### 1. Chart Component
- Lightweight Charts library integration
- Real-time candlestick display
- Consolidation box visualization
- Signal markers and annotations

#### 2. Stock Selector
- Dropdown/search for NIFTY 50 stocks
- Multi-stock monitoring capability
- Favorites and watchlist management

#### 3. Trade Dashboard
- Active positions display
- PnL tracking and calculations
- Trade history and statistics
- Risk metrics and exposure

#### 4. Control Panel
- Start/stop trading bot
- Manual trade execution
- Strategy parameter adjustments
- System status indicators

## Data Models

### Core Data Models

#### CandleData
```python
@dataclass
class CandleData:
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    
    @property
    def body_size_percent(self) -> float:
        return abs(self.close - self.open) / self.open * 100
```

#### ConsolidationBox
```python
@dataclass
class ConsolidationBox:
    symbol: str
    start_time: datetime
    end_time: datetime
    high: float
    low: float
    candles: List[CandleData]
    is_active: bool = True
```

#### TradingSignal
```python
@dataclass
class TradingSignal:
    symbol: str
    signal_type: SignalType  # BREAKOUT_LONG, BREAKOUT_SHORT, REVERSAL_LONG, REVERSAL_SHORT
    timestamp: datetime
    entry_price: float
    stop_loss: float
    target: float
    adx_value: float
    consolidation_box: ConsolidationBox
```

#### Trade
```python
@dataclass
class Trade:
    id: str
    symbol: str
    trade_type: TradeType
    entry_price: float
    entry_time: datetime
    stop_loss: float
    target: float
    quantity: int
    status: TradeStatus  # OPEN, CLOSED, CANCELLED
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    pnl: Optional[float] = None
    exit_reason: Optional[ExitReason] = None
```

### Database Schema

#### Tables Structure

**candles**
```sql
CREATE TABLE candles (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    open DECIMAL(10,2) NOT NULL,
    high DECIMAL(10,2) NOT NULL,
    low DECIMAL(10,2) NOT NULL,
    close DECIMAL(10,2) NOT NULL,
    volume BIGINT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, timestamp)
);

CREATE INDEX idx_candles_symbol_timestamp ON candles(symbol, timestamp);
```

**consolidation_boxes**
```sql
CREATE TABLE consolidation_boxes (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    high DECIMAL(10,2) NOT NULL,
    low DECIMAL(10,2) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**trades**
```sql
CREATE TABLE trades (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol VARCHAR(20) NOT NULL,
    trade_type VARCHAR(20) NOT NULL,
    entry_price DECIMAL(10,2) NOT NULL,
    entry_time TIMESTAMP NOT NULL,
    stop_loss DECIMAL(10,2) NOT NULL,
    target DECIMAL(10,2) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    exit_price DECIMAL(10,2),
    exit_time TIMESTAMP,
    pnl DECIMAL(10,2),
    exit_reason VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**indicators**
```sql
CREATE TABLE indicators (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    indicator_type VARCHAR(20) NOT NULL,
    value DECIMAL(10,4) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, indicator_type, timestamp)
);
```

## Error Handling

### Error Categories and Strategies

#### 1. Data Provider Errors
- **Connection failures**: Exponential backoff retry (max 5 attempts)
- **Invalid data**: Data validation and sanitization
- **Rate limiting**: Request throttling and queue management
- **API errors**: Graceful degradation and fallback mechanisms

#### 2. Database Errors
- **Connection loss**: Connection pooling with automatic reconnection
- **Query failures**: Transaction rollback and retry logic
- **Constraint violations**: Data validation before insertion
- **Performance issues**: Query optimization and indexing

#### 3. Trading Logic Errors
- **Invalid signals**: Signal validation and filtering
- **Position sizing errors**: Risk limit enforcement
- **Execution failures**: Order status tracking and reconciliation
- **Market closure**: Automatic position closure and cleanup

#### 4. WebSocket Errors
- **Connection drops**: Automatic reconnection with exponential backoff
- **Message delivery failures**: Message queuing and retry
- **Client disconnections**: Connection state management
- **Broadcast errors**: Individual client error isolation

### Error Recovery Mechanisms

```python
class ErrorHandler:
    async def handle_data_error(self, error: Exception, symbol: str) -> None:
        # Log error, attempt recovery, notify clients
        
    async def handle_trade_error(self, error: Exception, trade: Trade) -> None:
        # Cancel trade, update status, calculate losses
        
    async def handle_database_error(self, error: Exception) -> None:
        # Reconnect, retry operation, cache data if needed
```

## Testing Strategy

### Unit Testing
- **Strategy Logic**: Test consolidation detection, ADX calculation, signal generation
- **Data Models**: Validate data structures and business logic
- **Database Operations**: Test CRUD operations and data integrity
- **API Endpoints**: Test request/response handling and validation

### Integration Testing
- **Database Integration**: Test data persistence and retrieval workflows
- **WebSocket Communication**: Test real-time message broadcasting
- **Market Data Integration**: Test data fetching and processing pipeline
- **End-to-End Trading**: Test complete trade lifecycle

### Performance Testing
- **Concurrent Stock Monitoring**: Test system performance with all 50 stocks
- **Database Load**: Test database performance under high data volume
- **WebSocket Scalability**: Test multiple client connections
- **Memory Usage**: Monitor memory consumption during extended operation

### Mock Testing
- **Market Data Simulation**: Create realistic market data for testing
- **Trade Execution Simulation**: Mock trade execution without real orders
- **Error Scenario Testing**: Simulate various error conditions
- **Time-based Testing**: Test trading time restrictions and market hours

## Security Considerations

### Environment Configuration
- All sensitive credentials stored in environment variables
- Database connection strings encrypted
- API keys rotated regularly
- Configuration validation on startup

### Database Security
- Encrypted connections (SSL/TLS)
- Parameterized queries to prevent SQL injection
- Connection pooling with authentication
- Regular security updates and patches

### API Security
- Input validation and sanitization
- Rate limiting and request throttling
- CORS configuration for frontend access
- Authentication tokens for sensitive operations

### Data Protection
- PII data handling compliance
- Trade data encryption at rest
- Secure logging practices (no sensitive data in logs)
- Regular security audits and monitoring
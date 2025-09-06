-- NIFTY 50 Trading System Database Schema
-- PostgreSQL database schema for storing market data, trades, and indicators

-- Enable UUID extension for trade IDs
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Table for storing 1-minute candle data
CREATE TABLE IF NOT EXISTS candles (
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

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_candles_symbol_timestamp ON candles(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_candles_symbol_created_at ON candles(symbol, created_at);
CREATE INDEX IF NOT EXISTS idx_candles_timestamp ON candles(timestamp);

-- Table for storing consolidation box patterns
CREATE TABLE IF NOT EXISTS consolidation_boxes (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    high DECIMAL(10,2) NOT NULL,
    low DECIMAL(10,2) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    candle_count INTEGER DEFAULT 3,
    avg_body_size_percent DECIMAL(8,4),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for consolidation boxes
CREATE INDEX IF NOT EXISTS idx_consolidation_boxes_symbol ON consolidation_boxes(symbol);
CREATE INDEX IF NOT EXISTS idx_consolidation_boxes_active ON consolidation_boxes(symbol, is_active);
CREATE INDEX IF NOT EXISTS idx_consolidation_boxes_time ON consolidation_boxes(start_time, end_time);

-- Table for storing trades
CREATE TABLE IF NOT EXISTS trades (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    symbol VARCHAR(20) NOT NULL,
    trade_type VARCHAR(20) NOT NULL, -- BREAKOUT_LONG, BREAKOUT_SHORT, REVERSAL_LONG, REVERSAL_SHORT
    entry_price DECIMAL(10,2) NOT NULL,
    entry_time TIMESTAMP NOT NULL,
    stop_loss DECIMAL(10,2) NOT NULL,
    target DECIMAL(10,2) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN', -- OPEN, CLOSED, CANCELLED
    exit_price DECIMAL(10,2),
    exit_time TIMESTAMP,
    pnl DECIMAL(10,2),
    exit_reason VARCHAR(50), -- TARGET_HIT, STOP_LOSS, MARKET_CLOSE, MANUAL_CLOSE
    consolidation_box_id INTEGER REFERENCES consolidation_boxes(id),
    adx_value DECIMAL(8,4),
    breakeven_moved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for trades
CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades(symbol);
CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status);
CREATE INDEX IF NOT EXISTS idx_trades_entry_time ON trades(entry_time);
CREATE INDEX IF NOT EXISTS idx_trades_symbol_status ON trades(symbol, status);

-- Table for storing technical indicators
CREATE TABLE IF NOT EXISTS indicators (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    indicator_type VARCHAR(20) NOT NULL, -- ADX, RSI, etc.
    value DECIMAL(10,4) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    period INTEGER DEFAULT 14,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(symbol, indicator_type, timestamp, period)
);

-- Indexes for indicators
CREATE INDEX IF NOT EXISTS idx_indicators_symbol_type ON indicators(symbol, indicator_type);
CREATE INDEX IF NOT EXISTS idx_indicators_timestamp ON indicators(timestamp);
CREATE INDEX IF NOT EXISTS idx_indicators_symbol_type_timestamp ON indicators(symbol, indicator_type, timestamp);

-- Table for storing trading signals
CREATE TABLE IF NOT EXISTS trading_signals (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    signal_type VARCHAR(30) NOT NULL, -- BREAKOUT_LONG, BREAKOUT_SHORT, REVERSAL_LONG, REVERSAL_SHORT
    timestamp TIMESTAMP NOT NULL,
    entry_price DECIMAL(10,2) NOT NULL,
    stop_loss DECIMAL(10,2) NOT NULL,
    target DECIMAL(10,2) NOT NULL,
    adx_value DECIMAL(8,4) NOT NULL,
    consolidation_box_id INTEGER REFERENCES consolidation_boxes(id),
    is_executed BOOLEAN DEFAULT FALSE,
    trade_id UUID REFERENCES trades(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for trading signals
CREATE INDEX IF NOT EXISTS idx_trading_signals_symbol ON trading_signals(symbol);
CREATE INDEX IF NOT EXISTS idx_trading_signals_timestamp ON trading_signals(timestamp);
CREATE INDEX IF NOT EXISTS idx_trading_signals_executed ON trading_signals(is_executed);

-- Table for system events and logs
CREATE TABLE IF NOT EXISTS system_events (
    id SERIAL PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL, -- SYSTEM_START, SYSTEM_STOP, ERROR, TRADE_EXECUTED, etc.
    message TEXT,
    details JSONB,
    severity VARCHAR(20) DEFAULT 'INFO', -- DEBUG, INFO, WARNING, ERROR, CRITICAL
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for system events
CREATE INDEX IF NOT EXISTS idx_system_events_type ON system_events(event_type);
CREATE INDEX IF NOT EXISTS idx_system_events_timestamp ON system_events(timestamp);
CREATE INDEX IF NOT EXISTS idx_system_events_severity ON system_events(severity);

-- Function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger to automatically update updated_at for trades
CREATE TRIGGER update_trades_updated_at 
    BEFORE UPDATE ON trades 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- View for active trades with calculated PnL
CREATE OR REPLACE VIEW active_trades_view AS
SELECT 
    t.*,
    c.close as current_price,
    CASE 
        WHEN t.trade_type LIKE '%LONG' THEN 
            (c.close - t.entry_price) * t.quantity
        WHEN t.trade_type LIKE '%SHORT' THEN 
            (t.entry_price - c.close) * t.quantity
        ELSE 0
    END as unrealized_pnl
FROM trades t
LEFT JOIN LATERAL (
    SELECT close 
    FROM candles 
    WHERE symbol = t.symbol 
    ORDER BY timestamp DESC 
    LIMIT 1
) c ON true
WHERE t.status = 'OPEN';

-- View for daily trading statistics
CREATE OR REPLACE VIEW daily_trading_stats AS
SELECT 
    DATE(entry_time) as trading_date,
    symbol,
    COUNT(*) as total_trades,
    COUNT(CASE WHEN pnl > 0 THEN 1 END) as winning_trades,
    COUNT(CASE WHEN pnl < 0 THEN 1 END) as losing_trades,
    SUM(pnl) as total_pnl,
    AVG(pnl) as avg_pnl,
    MAX(pnl) as max_profit,
    MIN(pnl) as max_loss
FROM trades 
WHERE status = 'CLOSED' 
GROUP BY DATE(entry_time), symbol
ORDER BY trading_date DESC, symbol;

-- Insert initial system event
INSERT INTO system_events (event_type, message, severity) 
VALUES ('SCHEMA_CREATED', 'Database schema initialized successfully', 'INFO')
ON CONFLICT DO NOTHING;
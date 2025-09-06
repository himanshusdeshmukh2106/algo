-- ===============================================================================
-- NIFTY 50 ALGORITHMIC TRADING SYSTEM - DATABASE SCHEMA
-- ===============================================================================
-- This file contains the complete database schema for the trading system
-- including both core trading tables and RL extension tables

-- ===============================================================================
-- CORE TRADING SYSTEM TABLES (already exist, for reference)
-- ===============================================================================

-- Note: Core tables like candles, trades, signals, etc. are already created
-- This schema focuses on the RL extension tables

-- ===============================================================================
-- REINFORCEMENT LEARNING TABLES
-- ===============================================================================

-- RL Models Registry
CREATE TABLE IF NOT EXISTS rl_models (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) UNIQUE NOT NULL,
    version VARCHAR(20) NOT NULL,
    algorithm VARCHAR(20) NOT NULL DEFAULT 'PPO',
    
    -- Model metadata
    symbol VARCHAR(20),  -- NULL means multi-symbol model
    training_start_time TIMESTAMP,
    training_end_time TIMESTAMP,
    total_timesteps INTEGER,
    
    -- Model performance metrics
    mean_reward FLOAT,
    std_reward FLOAT,
    mean_episode_length FLOAT,
    success_rate FLOAT,
    sharpe_ratio FLOAT,
    max_drawdown FLOAT,
    
    -- Model storage
    model_path TEXT NOT NULL,
    metadata JSONB,
    
    -- Status and validation
    status VARCHAR(20) DEFAULT 'training',  -- training, validating, active, archived
    is_active BOOLEAN DEFAULT FALSE,
    validation_score FLOAT,
    validation_episodes INTEGER,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deployed_at TIMESTAMP,
    
    -- Constraints
    CONSTRAINT rl_models_status_check CHECK (status IN ('training', 'validating', 'active', 'archived', 'failed')),
    CONSTRAINT rl_models_one_active_per_symbol CHECK (
        (symbol IS NULL AND is_active = FALSE) OR 
        (symbol IS NOT NULL)
    )
);

-- Training Sessions
CREATE TABLE IF NOT EXISTS rl_training_sessions (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(50) UNIQUE NOT NULL,
    model_id VARCHAR(50) REFERENCES rl_models(model_id),
    
    -- Training configuration
    symbol VARCHAR(20),
    algorithm VARCHAR(20) NOT NULL DEFAULT 'PPO',
    hyperparameters JSONB,
    
    -- Training progress
    current_timestep INTEGER DEFAULT 0,
    total_timesteps INTEGER,
    current_episode INTEGER DEFAULT 0,
    
    -- Performance tracking
    best_mean_reward FLOAT,
    latest_mean_reward FLOAT,
    evaluation_frequency INTEGER,
    last_evaluation_timestep INTEGER,
    
    -- Training status
    status VARCHAR(20) DEFAULT 'running',  -- running, paused, completed, failed
    error_message TEXT,
    
    -- Timestamps
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT training_sessions_status_check CHECK (status IN ('running', 'paused', 'completed', 'failed'))
);

-- Simplified RL Observations (for analysis)
CREATE TABLE IF NOT EXISTS simple_rl_observations (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    
    -- Strategy features (5 features)
    pattern_detected BOOLEAN,
    pattern_confidence FLOAT,
    signal_type_encoded INTEGER,  -- 0=NONE, 1=BREAKOUT_LONG, 2=BREAKOUT_SHORT, etc.
    signal_strength FLOAT,
    adx_normalized FLOAT,
    
    -- Market features (3 features)
    rsi_normalized FLOAT,
    volume_ratio_normalized FLOAT,
    price_normalized FLOAT,
    
    -- Portfolio features (3 features)
    position_normalized FLOAT,
    pnl_normalized FLOAT,
    capital_normalized FLOAT,
    
    -- Metadata
    feature_version VARCHAR(10) DEFAULT 'v1.0',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for simple_rl_observations
CREATE INDEX IF NOT EXISTS idx_simple_obs_symbol_time ON simple_rl_observations(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_simple_obs_timestamp ON simple_rl_observations(timestamp);

-- RL Decisions Tracking
CREATE TABLE IF NOT EXISTS simple_rl_decisions (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    
    -- Decision details
    ai_decision INTEGER NOT NULL,  -- 0=HOLD, 1=BUY, 2=SELL
    model_confidence FLOAT,
    strategy_signal VARCHAR(20),
    strategy_confidence FLOAT,
    
    -- Context
    current_price FLOAT,
    position_before FLOAT,
    position_after FLOAT,
    
    -- Outcome tracking
    executed BOOLEAN DEFAULT FALSE,
    execution_price FLOAT,
    outcome_tracked BOOLEAN DEFAULT FALSE,
    pnl_1min FLOAT,
    pnl_5min FLOAT,
    pnl_15min FLOAT,
    
    -- Model information
    model_id VARCHAR(50),
    model_version VARCHAR(20),
    
    -- Metadata
    reasoning TEXT,
    feature_vector JSONB,
    decision_time_ms INTEGER,  -- Decision calculation time
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for simple_rl_decisions
CREATE INDEX IF NOT EXISTS idx_rl_decisions_symbol_time ON simple_rl_decisions(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_rl_decisions_model ON simple_rl_decisions(model_id);
CREATE INDEX IF NOT EXISTS idx_rl_decisions_execution ON simple_rl_decisions(executed);

-- Feature Store (for ML pipeline)
CREATE TABLE IF NOT EXISTS feature_store (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    
    -- Feature vector storage
    feature_vector FLOAT[],  -- Array of feature values
    feature_names TEXT[],    -- Array of feature names
    feature_version VARCHAR(10),
    
    -- Normalization info
    normalization_applied BOOLEAN DEFAULT TRUE,
    normalization_params JSONB,
    
    -- Quality metrics
    completeness_score FLOAT,  -- % of features with valid values
    quality_score FLOAT,       -- Overall quality assessment
    
    -- Processing metadata
    processing_time_ms INTEGER,
    pipeline_version VARCHAR(10),
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for feature_store
CREATE INDEX IF NOT EXISTS idx_feature_store_symbol_time ON feature_store(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_feature_store_version ON feature_store(feature_version);

-- RL Performance Metrics
CREATE TABLE IF NOT EXISTS rl_performance_metrics (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) NOT NULL,
    symbol VARCHAR(20),
    evaluation_date DATE,
    
    -- Performance metrics
    total_trades INTEGER,
    winning_trades INTEGER,
    losing_trades INTEGER,
    win_rate FLOAT,
    
    -- Financial metrics
    total_pnl FLOAT,
    avg_trade_pnl FLOAT,
    max_profit FLOAT,
    max_loss FLOAT,
    sharpe_ratio FLOAT,
    sortino_ratio FLOAT,
    max_drawdown FLOAT,
    
    -- Strategy alignment metrics
    strategy_agreement_rate FLOAT,  -- How often AI agrees with strategy
    strategy_improvement_rate FLOAT, -- How much AI improves over strategy alone
    signal_utilization_rate FLOAT,   -- % of strategy signals where AI acted
    
    -- Risk metrics
    var_95 FLOAT,  -- Value at Risk 95%
    expected_shortfall FLOAT,
    volatility FLOAT,
    
    -- Efficiency metrics
    trade_frequency FLOAT,  -- Trades per day
    avg_holding_period FLOAT,  -- Average position holding time
    turnover_rate FLOAT,
    
    -- Model metrics
    prediction_accuracy FLOAT,
    prediction_confidence_avg FLOAT,
    decision_time_avg_ms FLOAT,
    
    -- Evaluation period
    evaluation_start_date DATE,
    evaluation_end_date DATE,
    evaluation_episodes INTEGER,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for rl_performance_metrics
CREATE INDEX IF NOT EXISTS idx_performance_model_date ON rl_performance_metrics(model_id, evaluation_date);
CREATE INDEX IF NOT EXISTS idx_performance_symbol_date ON rl_performance_metrics(symbol, evaluation_date);

-- ===============================================================================
-- VIEWS FOR ANALYSIS
-- ===============================================================================

-- Model Performance Summary View
CREATE OR REPLACE VIEW rl_model_performance_view AS
SELECT 
    m.model_id,
    m.version,
    m.symbol,
    m.status,
    m.is_active,
    m.mean_reward,
    m.sharpe_ratio,
    m.max_drawdown,
    m.validation_score,
    m.created_at,
    m.deployed_at,
    
    -- Latest performance metrics
    p.total_trades,
    p.win_rate,
    p.total_pnl,
    p.strategy_agreement_rate,
    p.prediction_accuracy,
    
    -- Training info
    t.current_timestep,
    t.total_timesteps,
    CASE 
        WHEN t.total_timesteps > 0 THEN (t.current_timestep::FLOAT / t.total_timesteps * 100)
        ELSE 0 
    END as training_progress_pct
    
FROM rl_models m
LEFT JOIN rl_performance_metrics p ON m.model_id = p.model_id 
    AND p.evaluation_date = (
        SELECT MAX(evaluation_date) 
        FROM rl_performance_metrics 
        WHERE model_id = m.model_id
    )
LEFT JOIN rl_training_sessions t ON m.model_id = t.model_id 
    AND t.status = 'running'
ORDER BY m.created_at DESC;

-- Recent RL Decisions View
CREATE OR REPLACE VIEW recent_rl_decisions_view AS
SELECT 
    d.symbol,
    d.timestamp,
    CASE d.ai_decision 
        WHEN 0 THEN 'HOLD'
        WHEN 1 THEN 'BUY' 
        WHEN 2 THEN 'SELL'
        ELSE 'UNKNOWN'
    END as ai_decision_text,
    d.model_confidence,
    d.strategy_signal,
    d.strategy_confidence,
    d.current_price,
    d.executed,
    d.execution_price,
    d.pnl_5min,
    d.model_id,
    d.model_version,
    d.reasoning,
    d.created_at
FROM simple_rl_decisions d
WHERE d.timestamp >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY d.timestamp DESC;

-- ===============================================================================
-- INDEXES FOR PERFORMANCE
-- ===============================================================================

-- Additional indexes for complex queries
CREATE INDEX IF NOT EXISTS idx_rl_models_active ON rl_models(is_active, symbol) WHERE is_active = TRUE;
CREATE INDEX IF NOT EXISTS idx_rl_models_status_symbol ON rl_models(status, symbol);
CREATE INDEX IF NOT EXISTS idx_training_sessions_status ON rl_training_sessions(status);
CREATE INDEX IF NOT EXISTS idx_performance_metrics_composite ON rl_performance_metrics(model_id, symbol, evaluation_date);

-- ===============================================================================
-- FUNCTIONS FOR MAINTENANCE
-- ===============================================================================

-- Function to update model timestamps
CREATE OR REPLACE FUNCTION update_rl_model_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for rl_models
CREATE TRIGGER trigger_rl_models_updated_at
    BEFORE UPDATE ON rl_models
    FOR EACH ROW
    EXECUTE FUNCTION update_rl_model_timestamp();

-- Function to ensure only one active model per symbol
CREATE OR REPLACE FUNCTION ensure_single_active_model()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.is_active = TRUE THEN
        -- Deactivate other models for the same symbol
        UPDATE rl_models 
        SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP
        WHERE symbol = NEW.symbol 
        AND model_id != NEW.model_id 
        AND is_active = TRUE;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for model activation
CREATE TRIGGER trigger_single_active_model
    BEFORE UPDATE ON rl_models
    FOR EACH ROW
    WHEN (NEW.is_active = TRUE)
    EXECUTE FUNCTION ensure_single_active_model();

-- ===============================================================================
-- INITIAL DATA
-- ===============================================================================

-- Create default entries if needed
INSERT INTO rl_models (model_id, version, algorithm, symbol, status, model_path, metadata)
VALUES 
    ('default_ppo_v1', '1.0.0', 'PPO', NULL, 'archived', './models/default_ppo_v1.zip', '{"description": "Default PPO model for initialization"}')
ON CONFLICT (model_id) DO NOTHING;

-- ===============================================================================
-- SCHEMA VERSION TRACKING
-- ===============================================================================

-- Table to track schema version
CREATE TABLE IF NOT EXISTS schema_version (
    id SERIAL PRIMARY KEY,
    version VARCHAR(20) NOT NULL,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    description TEXT
);

-- Insert current schema version
INSERT INTO schema_version (version, description)
VALUES ('1.0.0', 'Initial RL schema with simplified feature storage and performance tracking')
ON CONFLICT DO NOTHING;

-- ===============================================================================
-- END OF SCHEMA
-- ===============================================================================
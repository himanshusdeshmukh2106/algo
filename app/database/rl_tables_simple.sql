-- Simple RL Tables Creation (Basic Tables Only)

-- RL Models Registry
CREATE TABLE IF NOT EXISTS rl_models (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) UNIQUE NOT NULL,
    version VARCHAR(20) NOT NULL,
    algorithm VARCHAR(20) NOT NULL DEFAULT 'PPO',
    symbol VARCHAR(20),
    training_start_time TIMESTAMP,
    training_end_time TIMESTAMP,
    total_timesteps INTEGER,
    mean_reward FLOAT,
    std_reward FLOAT,
    mean_episode_length FLOAT,
    success_rate FLOAT,
    sharpe_ratio FLOAT,
    max_drawdown FLOAT,
    model_path TEXT NOT NULL,
    metadata JSONB,
    status VARCHAR(20) DEFAULT 'training',
    is_active BOOLEAN DEFAULT FALSE,
    validation_score FLOAT,
    validation_episodes INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    deployed_at TIMESTAMP,
    CONSTRAINT rl_models_status_check CHECK (status IN ('training', 'validating', 'active', 'archived', 'failed'))
);

-- Training Sessions
CREATE TABLE IF NOT EXISTS rl_training_sessions (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(50) UNIQUE NOT NULL,
    model_id VARCHAR(50),
    symbol VARCHAR(20),
    algorithm VARCHAR(20) NOT NULL DEFAULT 'PPO',
    hyperparameters JSONB,
    current_timestep INTEGER DEFAULT 0,
    total_timesteps INTEGER,
    current_episode INTEGER DEFAULT 0,
    best_mean_reward FLOAT,
    latest_mean_reward FLOAT,
    evaluation_frequency INTEGER,
    last_evaluation_timestep INTEGER,
    status VARCHAR(20) DEFAULT 'running',
    error_message TEXT,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT training_sessions_status_check CHECK (status IN ('running', 'paused', 'completed', 'failed'))
);

-- RL Observations
CREATE TABLE IF NOT EXISTS simple_rl_observations (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    pattern_detected BOOLEAN,
    pattern_confidence FLOAT,
    signal_type_encoded INTEGER,
    signal_strength FLOAT,
    adx_normalized FLOAT,
    rsi_normalized FLOAT,
    volume_ratio_normalized FLOAT,
    price_normalized FLOAT,
    position_normalized FLOAT,
    pnl_normalized FLOAT,
    capital_normalized FLOAT,
    feature_version VARCHAR(10) DEFAULT 'v1.0',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- RL Decisions
CREATE TABLE IF NOT EXISTS simple_rl_decisions (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    ai_decision INTEGER NOT NULL,
    model_confidence FLOAT,
    strategy_signal VARCHAR(20),
    strategy_confidence FLOAT,
    current_price FLOAT,
    position_before FLOAT,
    position_after FLOAT,
    executed BOOLEAN DEFAULT FALSE,
    execution_price FLOAT,
    outcome_tracked BOOLEAN DEFAULT FALSE,
    pnl_1min FLOAT,
    pnl_5min FLOAT,
    pnl_15min FLOAT,
    model_id VARCHAR(50),
    model_version VARCHAR(20),
    reasoning TEXT,
    feature_vector JSONB,
    decision_time_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Feature Store
CREATE TABLE IF NOT EXISTS feature_store (
    id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    feature_vector FLOAT[],
    feature_names TEXT[],
    feature_version VARCHAR(10),
    normalization_applied BOOLEAN DEFAULT TRUE,
    normalization_params JSONB,
    completeness_score FLOAT,
    quality_score FLOAT,
    processing_time_ms INTEGER,
    pipeline_version VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance Metrics
CREATE TABLE IF NOT EXISTS rl_performance_metrics (
    id SERIAL PRIMARY KEY,
    model_id VARCHAR(50) NOT NULL,
    symbol VARCHAR(20),
    evaluation_date DATE,
    total_trades INTEGER,
    winning_trades INTEGER,
    losing_trades INTEGER,
    win_rate FLOAT,
    total_pnl FLOAT,
    avg_trade_pnl FLOAT,
    max_profit FLOAT,
    max_loss FLOAT,
    sharpe_ratio FLOAT,
    sortino_ratio FLOAT,
    max_drawdown FLOAT,
    strategy_agreement_rate FLOAT,
    strategy_improvement_rate FLOAT,
    signal_utilization_rate FLOAT,
    var_95 FLOAT,
    expected_shortfall FLOAT,
    volatility FLOAT,
    trade_frequency FLOAT,
    avg_holding_period FLOAT,
    turnover_rate FLOAT,
    prediction_accuracy FLOAT,
    prediction_confidence_avg FLOAT,
    decision_time_avg_ms FLOAT,
    evaluation_start_date DATE,
    evaluation_end_date DATE,
    evaluation_episodes INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
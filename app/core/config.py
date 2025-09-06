"""
Enhanced Configuration Management for the NIFTY 50 Trading System

This module provides comprehensive configuration management with validation,
environment variable support, and trading-specific settings.
"""

from typing import List, Optional, Dict, Any
from pydantic import field_validator, Field
from pydantic_settings import BaseSettings
import os
from pathlib import Path
from datetime import time

class TradingSettings(BaseSettings):
    """Trading-specific configuration settings"""
    
    # Trading Window Configuration
    TRADING_START_TIME: str = "09:18"  # Market start time
    TRADING_END_TIME: str = "10:30"    # Last entry time
    MARKET_CLOSE_TIME: str = "15:30"   # Market close time
    
    # Strategy Parameters
    CONSOLIDATION_BODY_SIZE_THRESHOLD: float = 0.05  # 0.05% body size threshold
    CONSOLIDATION_CANDLE_COUNT: int = 3              # Number of candles for consolidation
    ADX_PERIOD: int = 14                             # ADX calculation period
    ADX_BREAKOUT_MIN: float = 21.0                   # Minimum ADX for breakout
    ADX_BREAKOUT_MAX: float = 28.0                   # Maximum ADX for breakout
    ADX_REVERSAL_MAX: float = 21.0                   # Maximum ADX for reversal
    
    # Risk Management
    RISK_REWARD_RATIO: float = 2.0                   # Target:Risk ratio (1:2)
    BREAKEVEN_THRESHOLD: float = 0.5                 # Move to breakeven at 50% target
    MAX_DAILY_LOSS: float = 5000.0                   # Maximum daily loss limit
    MAX_POSITION_SIZE: float = 50000.0               # Maximum position size
    
    # Position Sizing
    DEFAULT_POSITION_SIZE: float = 10000.0           # Default position size
    POSITION_SIZE_METHOD: str = "FIXED"              # FIXED, PERCENTAGE, VOLATILITY
    RISK_PER_TRADE_PERCENT: float = 1.0              # Risk per trade as % of capital
    
    @property
    def trading_start_time_obj(self) -> time:
        """Get trading start time as time object"""
        hour, minute = map(int, self.TRADING_START_TIME.split(":"))
        return time(hour, minute)
    
    @property
    def trading_end_time_obj(self) -> time:
        """Get trading end time as time object"""
        hour, minute = map(int, self.TRADING_END_TIME.split(":"))
        return time(hour, minute)
    
    @property
    def market_close_time_obj(self) -> time:
        """Get market close time as time object"""
        hour, minute = map(int, self.MARKET_CLOSE_TIME.split(":"))
        return time(hour, minute)

class RLSettings(BaseSettings):
    """Reinforcement Learning configuration settings"""
    
    # RL System Configuration
    RL_ENABLED: bool = False                         # Enable RL system
    RL_MODE: str = "HISTORICAL"                      # HISTORICAL, PAPER, LIVE
    RL_DECISION_MAKER: bool = False                  # AI makes final trading decisions
    
    # Model Storage
    MODEL_STORAGE_PATH: str = "./models"             # Path to store RL models
    MODEL_REGISTRY_TABLE: str = "rl_models"          # Database table for model registry
    TENSORBOARD_LOG_DIR: str = "./tensorboard_logs"  # TensorBoard logs directory
    
    # PPO Agent Configuration (matches design doc)
    PPO_LEARNING_RATE: float = 3e-4                 # Learning rate
    PPO_BATCH_SIZE: int = 64                         # Batch size
    PPO_N_STEPS: int = 2048                          # Steps per rollout
    PPO_GAMMA: float = 0.99                          # Discount factor
    PPO_GAE_LAMBDA: float = 0.95                     # GAE lambda
    PPO_CLIP_RANGE: float = 0.2                      # Clip range
    PPO_VF_COEF: float = 0.5                         # Value function coefficient
    PPO_ENT_COEF: float = 0.01                       # Entropy coefficient
    PPO_NET_ARCH: str = "256,128,64"                 # Network architecture (comma-separated)
    
    # Training Configuration
    TRAINING_TOTAL_TIMESTEPS: int = 100000           # Total training timesteps
    TRAINING_EVAL_FREQ: int = 5000                   # Evaluation frequency
    TRAINING_SAVE_FREQ: int = 10000                  # Model save frequency
    TRAINING_LOG_FREQ: int = 1000                    # Logging frequency
    
    # Environment Configuration
    ENV_INITIAL_BALANCE: float = 100000.0            # Initial portfolio balance
    ENV_MAX_POSITION_SIZE: float = 0.1               # Maximum position size (% of portfolio)
    ENV_TRANSACTION_COST: float = 0.001              # Transaction cost (0.1%)
    ENV_MAX_STEPS_PER_EPISODE: int = 1000            # Maximum steps per episode
    
    # Reward Configuration
    REWARD_SCALE: float = 1.0                        # Overall reward scaling
    STRATEGY_ALIGNMENT_WEIGHT: float = 0.2           # Strategy alignment reward weight
    RISK_ADJUSTMENT_WEIGHT: float = 0.1              # Risk adjustment reward weight
    TRANSACTION_EFFICIENCY_WEIGHT: float = 0.1       # Transaction efficiency reward weight
    
    # Feature Engineering
    RSI_PERIOD: int = 14                             # RSI calculation period
    VOLUME_LOOKBACK_DAYS: int = 20                   # Volume average lookback period
    FEATURE_CACHE_TTL: int = 30                      # Feature cache TTL (seconds)
    FEATURE_VALIDATION_ENABLED: bool = True          # Enable feature validation
    
    # Performance Monitoring
    PERFORMANCE_TRACKING_ENABLED: bool = True        # Enable performance tracking
    DECISION_TRACKING_ENABLED: bool = True           # Track AI decisions
    STRATEGY_ALIGNMENT_TRACKING: bool = True         # Track strategy alignment
    PERFORMANCE_UPDATE_INTERVAL: int = 3600          # Performance update interval (seconds)
    
    # Model Management
    MODEL_AUTO_BACKUP: bool = True                   # Auto backup models
    MODEL_MAX_VERSIONS: int = 10                     # Maximum model versions to keep
    MODEL_VALIDATION_REQUIRED: bool = True           # Require model validation before deployment
    MODEL_EVALUATION_EPISODES: int = 10              # Episodes for model evaluation
    
    # Safety Features
    CIRCUIT_BREAKER_ENABLED: bool = True             # Enable circuit breaker
    MAX_DAILY_LOSS_PERCENT: float = 5.0              # Maximum daily loss (% of portfolio)
    MAX_CONSECUTIVE_LOSSES: int = 5                   # Maximum consecutive losses
    EMERGENCY_STOP_LOSS_PERCENT: float = 10.0        # Emergency stop loss (% of portfolio)
    
    # Integration Settings
    STRATEGY_INTELLIGENCE_ENABLED: bool = True       # Use existing strategy as features
    MARKET_PROCESSORS_ENABLED: bool = True           # Use RSI and volume processors
    REAL_TIME_PREDICTIONS: bool = False              # Enable real-time RL predictions
    PREDICTION_CONFIDENCE_THRESHOLD: float = 0.7     # Minimum confidence for action execution
    
    @property
    def ppo_net_arch_list(self) -> List[int]:
        """Get PPO network architecture as list of integers"""
        return [int(x.strip()) for x in self.PPO_NET_ARCH.split(",")]
    
    @property
    def model_storage_path_full(self) -> str:
        """Get full model storage path"""
        from pathlib import Path
        return str(Path(self.MODEL_STORAGE_PATH).resolve())
    
    @property
    def tensorboard_log_dir_full(self) -> str:
        """Get full tensorboard log directory path"""
        from pathlib import Path
        return str(Path(self.TENSORBOARD_LOG_DIR).resolve())

class Settings(BaseSettings):
    """
    Main application settings with comprehensive configuration.
    
    This class contains all the configuration settings for the NIFTY 50 Trading System,
    organized into logical sections for easy management and access.
    
    Key Features:
    - Environment variable integration
    - Type validation and conversion
    - Custom validation rules
    - Environment-specific configuration
    - Derived configuration properties
    - Configuration validation
    - Nested configuration sections
    
    The settings are loaded from:
    1. Environment variables
    2. .env file (for development)
    3. Default values (as fallback)
    
    Usage:
    >>> from app.core.config import settings
    >>> print(settings.DATABASE_URL)
    postgresql+asyncpg://localhost:5432/nifty_trading
    """
    
    # Database Configuration
    DATABASE_URL: str = "postgresql+asyncpg://localhost:5432/nifty_trading"
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 5432
    DATABASE_NAME: str = "nifty_trading"
    DATABASE_USER: str = "postgres"
    DATABASE_PASSWORD: str = ""
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_TIMEOUT: int = 30
    
    # Zerodha Kite API Configuration (Exclusive Data Source)
    ZERODHA_API_KEY: str = ""
    ZERODHA_API_SECRET: str = ""
    ZERODHA_ACCESS_TOKEN: str = ""
    ZERODHA_USER_ID: str = ""
    ZERODHA_ENABLED: bool = True
    ZERODHA_PAPER_TRADING: bool = True
    ZERODHA_RATE_LIMIT: int = 100  # Requests per minute
    ZERODHA_TIMEOUT: int = 30
    ZERODHA_RETRY_ATTEMPTS: int = 3
    
    # Trading Configuration
    TRADING_ENABLED: bool = False
    PAPER_TRADING: bool = True  # Enable paper trading mode
    AUTO_TRADING: bool = False  # Enable automatic trade execution
    
    # Configuration Version
    CONFIG_VERSION: int = 1  # Current configuration version
    
    # Application Configuration
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"  # development, staging, production
    
    # Security Configuration
    SECRET_KEY: str = "your-secret-key-change-in-production"
    JWT_SECRET: str = "your-jwt-secret-change-in-production"
    JWT_EXPIRATION_HOURS: int = 24
    API_KEY_HEADER: str = "X-API-Key"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8080"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1"
    
    # WebSocket Configuration
    WS_MAX_CONNECTIONS: int = 100
    WS_HEARTBEAT_INTERVAL: int = 30
    WS_MESSAGE_QUEUE_SIZE: int = 1000
    WS_RECONNECT_ATTEMPTS: int = 5
    
    # Monitoring and Alerting
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9090
    ALERT_EMAIL: Optional[str] = None
    ALERT_WEBHOOK_URL: Optional[str] = None
    HEALTH_CHECK_INTERVAL: int = 60  # seconds
    
    # Data Retention
    CANDLE_DATA_RETENTION_DAYS: int = 365
    TRADE_DATA_RETENTION_DAYS: int = 1095  # 3 years
    LOG_RETENTION_DAYS: int = 90
    
    # Performance Configuration
    MAX_CONCURRENT_REQUESTS: int = 100
    REQUEST_TIMEOUT: int = 30
    CACHE_TTL: int = 300  # 5 minutes
    BATCH_SIZE: int = 1000
    
    # NIFTY 50 Stock Symbols (Complete 50 stocks as of 2025)
    NIFTY50_SYMBOLS: str = Field(
        default="RELIANCE,HDFCBANK,TCS,HCLTECH,ICICIBANK,SBIN,HINDUNILVR,INFY,BHARTIARTL,KOTAKBANK,ITC,LT,AXISBANK,BAJFINANCE,MARUTI,ASIANPAINT,ONGC,NESTLEIND,TATASTEEL,ULTRACEMCO,M&M,TITAN,BAJAJAUTO,NTPC,POWERGRID,CIPLA,GRASIM,WIPRO,DRREDDY,COALINDIA,HDFCLIFE,TATAMOTORS,BRITANNIA,EICHERMOT,SHREECEM,BAJAJFINSV,ADANIPORTS,INDUSINDBK,HEROMOTOCO,TECHM,UPL,SUNPHARMA,TATACONSUM,JSWSTEEL,HINDALCO,TATAPOWER,BPCL,DIVISLAB,APOLLOHOSP,SBILIFE",
        description="Comma-separated list of complete NIFTY 50 stock symbols (50 stocks)"
    )
    
    # Trading Settings
    trading: TradingSettings = TradingSettings()
    
    # Reinforcement Learning Settings
    rl: RLSettings = RLSettings()
    
    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v):
        """Validate log level"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v.upper()
    
    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v):
        """Validate environment"""
        valid_envs = ["development", "staging", "production"]
        if v.lower() not in valid_envs:
            raise ValueError(f"Environment must be one of: {valid_envs}")
        return v.lower()
    
    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v):
        """Validate database URL format"""
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("Database URL must be a PostgreSQL connection string")
        return v
    
    @field_validator("ZERODHA_API_KEY", "ZERODHA_API_SECRET", "ZERODHA_ACCESS_TOKEN", "ZERODHA_USER_ID", mode="before")
    @classmethod
    def validate_zerodha_credentials(cls, v, info):
        """Validate Zerodha credentials are set when required"""
        # Only validate in production or when trading is enabled
        # Skip validation during development
        return v
    
    @property
    def cors_origins_list(self) -> List[str]:
        """Get CORS origins as a list"""
        if isinstance(self.CORS_ORIGINS, str):
            return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
        return self.CORS_ORIGINS
    
    @property
    def allowed_hosts_list(self) -> List[str]:
        """Get allowed hosts as a list"""
        if isinstance(self.ALLOWED_HOSTS, str):
            return [host.strip() for host in self.ALLOWED_HOSTS.split(",")]
        return self.ALLOWED_HOSTS
    
    @property
    def nifty50_symbols_list(self) -> List[str]:
        """Get NIFTY 50 symbols as a list"""
        return [symbol.strip().upper() for symbol in self.NIFTY50_SYMBOLS.split(",")]
    
    @property
    def database_url_sync(self) -> str:
        """Get synchronous database URL for migrations"""
        return self.DATABASE_URL.replace("+asyncpg", "")
    
    @property
    def zerodha_credentials_configured(self) -> bool:
        """Check if Zerodha credentials are configured"""
        return bool(
            self.ZERODHA_API_KEY and 
            self.ZERODHA_API_SECRET and 
            self.ZERODHA_ACCESS_TOKEN and 
            self.ZERODHA_USER_ID
        )
    
    @property
    def zerodha_config(self) -> Dict[str, Any]:
        """Get Zerodha configuration dictionary"""
        return {
            "api_key": self.ZERODHA_API_KEY,
            "api_secret": self.ZERODHA_API_SECRET,
            "access_token": self.ZERODHA_ACCESS_TOKEN,
            "user_id": self.ZERODHA_USER_ID,
            "enabled": self.ZERODHA_ENABLED,
            "paper_trading": self.ZERODHA_PAPER_TRADING,
            "rate_limit": self.ZERODHA_RATE_LIMIT,
            "timeout": self.ZERODHA_TIMEOUT,
            "retry_attempts": self.ZERODHA_RETRY_ATTEMPTS
        }
    
    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self.ENVIRONMENT == "production"
    
    @property
    def model_storage_path(self) -> str:
        """Get model storage path for RL models"""
        return self.rl.model_storage_path_full

    def migrate_config(self) -> None:
        """Migrate configuration to current version if needed"""
        current_version = 1  # Current version of the configuration
        
        # Add migration logic here if needed for future versions
        # Example:
        # if self.CONFIG_VERSION < 2:
        #     # Migration logic from version 1 to 2
        #     self.NEW_SETTING = self.OLD_SETTING
        #     self.CONFIG_VERSION = 2
        # 
        # if self.CONFIG_VERSION < 3:
        #     # Migration logic from version 2 to 3
        #     self.NEW_SETTING_2 = self.OLD_SETTING_2
        #     self.CONFIG_VERSION = 3
        
        # If no migrations needed, just ensure current version
        if self.CONFIG_VERSION != current_version:
            self.CONFIG_VERSION = current_version
            logger.warning("Configuration version updated", 
                          old_version=self.CONFIG_VERSION, 
                          new_version=current_version)
    
    @property
    def is_development(self) -> bool:
        """Check if running in development"""
        return self.ENVIRONMENT == "development"
    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration dictionary"""
        return {
            "url": self.DATABASE_URL,
            "pool_size": self.DATABASE_POOL_SIZE,
            "max_overflow": self.DATABASE_MAX_OVERFLOW,
            "pool_timeout": self.DATABASE_POOL_TIMEOUT,
            "echo": self.DEBUG and self.is_development
        }
    
    def get_api_config(self) -> Dict[str, Any]:
        """Get API configuration dictionary"""
        return {
            "host": self.APP_HOST,
            "port": self.APP_PORT,
            "debug": self.DEBUG,
            "reload": self.is_development,
            "log_level": self.LOG_LEVEL.lower()
        }
    
    def validate_required_settings(self) -> List[str]:
        """Validate that required settings are configured with detailed error messages"""
        errors = []
        
        # Validate security settings in production
        if self.is_production:
            # Validate secret key
            if self.SECRET_KEY == "your-secret-key-change-in-production":
                errors.append(
                    "SECRET_KEY must be changed in production. "
                    "Use a strong, randomly generated secret key for production deployments."
                )
            
            # Validate JWT secret
            if self.JWT_SECRET == "your-jwt-secret-change-in-production":
                errors.append(
                    "JWT_SECRET must be changed in production. "
                    "Use a strong, randomly generated secret for JWT signing."
                )
            
            # Validate database password
            if not self.DATABASE_PASSWORD:
                errors.append(
                    "DATABASE_PASSWORD is required in production. "
                    "Production databases must be protected with strong authentication."
                )
        
        # Validate Zerodha credentials when trading is enabled
        if self.TRADING_ENABLED:
            # Validate API key
            if not self.ZERODHA_API_KEY or self.ZERODHA_API_KEY == "your_zerodha_api_key_here":
                errors.append(
                    "ZERODHA_API_KEY must be configured when trading is enabled. "
                    "Get your API key from Zerodha developer portal."
                )
            
            # Validate API secret
            if not self.ZERODHA_API_SECRET or self.ZERODHA_API_SECRET == "your_zerodha_api_secret_here":
                errors.append(
                    "ZERODHA_API_SECRET must be configured when trading is enabled. "
                    "Keep your API secret secure and rotate periodically."
                )
            
            # Validate access token
            if not self.ZERODHA_ACCESS_TOKEN or self.ZERODHA_ACCESS_TOKEN == "your_zerodha_access_token_here":
                errors.append(
                    "ZERODHA_ACCESS_TOKEN must be configured when trading is enabled. "
                    "Generate a new access token through Zerodha authentication flow."
                )
            
            # Validate user ID
            if not self.ZERODHA_USER_ID or self.ZERODHA_USER_ID == "your_zerodha_user_id_here":
                errors.append(
                    "ZERODHA_USER_ID must be configured when trading is enabled. "
                    "This is your unique identifier with Zerodha."
                )
        
        return errors
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "validate_assignment": True,
        "extra": "ignore"
    }

class ConfigManager:
    """Configuration manager with validation and environment handling"""
    
    def __init__(self):
        self._settings = None
        self._validated = False
    
    @property
    def settings(self) -> Settings:
        """Get settings instance with lazy loading"""
        if self._settings is None:
            self._settings = Settings()
            self._settings.migrate_config()  # Handle any configuration migrations
            self._validate_settings()
        return self._settings
    
    def _validate_settings(self):
        """Validate settings and log warnings"""
        if self._validated:
            return
        
        errors = self.settings.validate_required_settings()
        if errors:
            from app.core.logging import get_logger
            logger = get_logger(__name__)
            
            for error in errors:
                logger.error("Configuration error", error=error)
            
            if self.settings.is_production:
                raise ValueError(f"Configuration errors in production: {errors}")
            else:
                logger.warning("Configuration warnings (development mode)", errors=errors)
        
        self._validated = True
    
    def reload_settings(self):
        """Reload settings from environment"""
        self._settings = None
        self._validated = False
        return self.settings
    
    def get_trading_config(self) -> Dict[str, Any]:
        """Get trading configuration as dictionary"""
        return {
            "enabled": self.settings.TRADING_ENABLED,
            "paper_trading": self.settings.PAPER_TRADING,
            "auto_trading": self.settings.AUTO_TRADING,
            "symbols": self.settings.nifty50_symbols_list,
            "strategy": {
                "consolidation_threshold": self.settings.trading.CONSOLIDATION_BODY_SIZE_THRESHOLD,
                "consolidation_candles": self.settings.trading.CONSOLIDATION_CANDLE_COUNT,
                "adx_period": self.settings.trading.ADX_PERIOD,
                "adx_breakout_range": [
                    self.settings.trading.ADX_BREAKOUT_MIN,
                    self.settings.trading.ADX_BREAKOUT_MAX
                ],
                "adx_reversal_max": self.settings.trading.ADX_REVERSAL_MAX,
                "risk_reward_ratio": self.settings.trading.RISK_REWARD_RATIO,
                "breakeven_threshold": self.settings.trading.BREAKEVEN_THRESHOLD
            },
            "risk_management": {
                "max_daily_loss": self.settings.trading.MAX_DAILY_LOSS,
                "max_position_size": self.settings.trading.MAX_POSITION_SIZE,
                "default_position_size": self.settings.trading.DEFAULT_POSITION_SIZE,
                "risk_per_trade_percent": self.settings.trading.RISK_PER_TRADE_PERCENT
            },
            "trading_hours": {
                "start": self.settings.trading.TRADING_START_TIME,
                "end": self.settings.trading.TRADING_END_TIME,
                "market_close": self.settings.trading.MARKET_CLOSE_TIME
            }
        }

# Global configuration manager
config_manager = ConfigManager()

# Global settings instance (backward compatibility)
settings = config_manager.settings
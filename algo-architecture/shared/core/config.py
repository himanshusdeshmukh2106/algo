"""
Enhanced Configuration Management for the NIFTY 50 Trading System

This module provides comprehensive configuration management with validation,
environment variable support, and trading-specific settings.
"""

from typing import List, Optional, Dict, Any
from pydantic import validator, Field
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

class Settings(BaseSettings):
    """Main application settings with comprehensive configuration"""
    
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
    
    # Market Data API Configuration
    MARKET_DATA_API_KEY: str = ""
    MARKET_DATA_BASE_URL: str = "https://api.example.com/v1"
    MARKET_DATA_TIMEOUT: int = 30
    MARKET_DATA_RETRY_ATTEMPTS: int = 3
    MARKET_DATA_RETRY_DELAY: int = 1
    MARKET_DATA_RATE_LIMIT: int = 100  # Requests per minute
    
    # Zerodha Kite API Configuration
    ZERODHA_API_KEY: str = ""
    ZERODHA_API_SECRET: str = ""
    ZERODHA_ACCESS_TOKEN: str = ""
    ZERODHA_USER_ID: str = ""
    ZERODHA_ENABLED: bool = False
    ZERODHA_PAPER_TRADING: bool = True
    ZERODHA_RATE_LIMIT: int = 100  # Requests per minute
    ZERODHA_TIMEOUT: int = 30
    ZERODHA_RETRY_ATTEMPTS: int = 3
    
    # Trading Configuration
    TRADING_ENABLED: bool = False
    PAPER_TRADING: bool = True  # Enable paper trading mode
    AUTO_TRADING: bool = False  # Enable automatic trade execution
    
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
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8080"]
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1"]
    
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
    
    # NIFTY 50 Stock Symbols (Current 46 stocks as of 2025)
    NIFTY50_SYMBOLS: str = Field(
        default="RELIANCE,HDFCBANK,TCS,HCLTECH,ICICIBANK,SBIN,HINDUNILVR,INFY,BHARTIARTL,KOTAKBANK,ITC,LT,AXISBANK,BAJFINANCE,MARUTI,ASIANPAINT,ONGC,NESTLEIND,TATASTEEL,ULTRACEMCO,M&M,TITAN,BAJAJAUTO,NTPC,POWERGRID,CIPLA,GRASIM,WIPRO,DRREDDY,COALINDIA,HDFCLIFE,TATAMOTORS,BRITANNIA,EICHERMOT,SHREECEM,BAJAJFINSV,ADANIPORTS,INDUSINDBK,HEROMOTOCO,TECHM,UPL,SUNPHARMA,TATACONSUM,JSWSTEEL,HINDALCO,TATAPOWER",
        description="Comma-separated list of current NIFTY 50 stock symbols"
    )
    
    # Trading Settings
    trading: TradingSettings = TradingSettings()
    
    @validator("CORS_ORIGINS", pre=True)
    def parse_cors_origins(cls, v):
        """Parse CORS origins from string or list"""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v
    
    @validator("ALLOWED_HOSTS", pre=True)
    def parse_allowed_hosts(cls, v):
        """Parse allowed hosts from string or list"""
        if isinstance(v, str):
            return [host.strip() for host in v.split(",")]
        return v
    
    @validator("LOG_LEVEL")
    def validate_log_level(cls, v):
        """Validate log level"""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v.upper()
    
    @validator("ENVIRONMENT")
    def validate_environment(cls, v):
        """Validate environment"""
        valid_envs = ["development", "staging", "production"]
        if v.lower() not in valid_envs:
            raise ValueError(f"Environment must be one of: {valid_envs}")
        return v.lower()
    
    @validator("DATABASE_URL")
    def validate_database_url(cls, v):
        """Validate database URL format"""
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("Database URL must be a PostgreSQL connection string")
        return v
    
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
        """Validate that required settings are configured"""
        errors = []
        
        if self.TRADING_ENABLED and not self.MARKET_DATA_API_KEY:
            errors.append("MARKET_DATA_API_KEY is required when trading is enabled")
        
        if self.is_production and self.SECRET_KEY == "your-secret-key-change-in-production":
            errors.append("SECRET_KEY must be changed in production")
        
        if self.is_production and self.JWT_SECRET == "your-jwt-secret-change-in-production":
            errors.append("JWT_SECRET must be changed in production")
        
        if not self.DATABASE_PASSWORD and self.is_production:
            errors.append("DATABASE_PASSWORD is required in production")
        
        return errors
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        validate_assignment = True
        
        # Allow nested models
        fields = {
            "trading": {
                "env_prefix": "TRADING_"
            }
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
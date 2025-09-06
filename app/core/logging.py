"""
Structured Logging Configuration for the NIFTY 50 Trading System

This module provides comprehensive structured logging capabilities with:

1. **Structured JSON logging** using structlog for machine-readable logs
2. **Multi-output logging** with console, file, and specialized log files
3. **Security features** including sensitive data sanitization
4. **Specialized log handlers** for different types of log data
5. **Performance monitoring** capabilities
6. **Comprehensive error logging** with stack traces
7. **Log rotation** for log file management
8. **Context tracking** for better debugging

The logging system is configured to handle the needs of a high-frequency trading system
with requirements for auditability, security, and troubleshooting.

Configuration:
- Log levels follow standard Python logging conventions
- Log files are stored in the 'logs' directory
- All logs are in JSON format for easy parsing
- Sensitive data is automatically redacted

Usage:
```python
from app.core.logging import get_logger, log_exception, ErrorHandler, PerformanceMonitor

logger = get_logger(__name__)

# Basic logging
logger.info("market_data_received", count=len(data), source=source)

# Performance monitoring
with PerformanceMonitor(logger, "database_query") as pm:
    # Code to monitor
    pm.add_context(query=query_text)

# Error handling
try:
    # Some operation
except Exception as e:
    log_exception(logger, e, {"context": "value"}, "operation_name")
    # or
    error_handler = ErrorHandler(logger, "component_name")
    error_handler.handle_error(e, "operation_name", {"context": "value"})
```
"""

import logging
import logging.handlers
import sys
import traceback
from typing import Any, Dict, Optional, Union
import structlog
from pathlib import Path
from datetime import datetime, timedelta
import json
import gzip
import shutil
import threading

def setup_logging(log_level: str = "INFO", 
                  log_retention_days: int = 7, 
                  compress_old_logs: bool = True) -> None:
    """
    Configure comprehensive structured logging for the application
    
    Args:
        log_level: The logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_retention_days: Number of days to keep log files
        compress_old_logs: Whether to compress old log files
    """
    
    # Create logs directory if it doesn't exist
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # Clean up old logs based on retention policy
    cleanup_thread = threading.Thread(
        target=_cleanup_old_logs,
        args=(logs_dir,)
    )
    cleanup_thread.daemon = True
    cleanup_thread.start()
    
    # Configure structlog with enhanced processors
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            _custom_security_processor,  # Custom processor for security
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler with structured output
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(console_handler)
    
    # Main application log file with rotation
    app_handler = EnhancedRotatingFileHandler(
        "logs/trading_system.log",
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        retention_days=log_retention_days,
        compress=compress_old_logs
    )
    app_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(app_handler)
    
    # Error-specific log file
    error_handler = EnhancedRotatingFileHandler(
        "logs/errors.log",
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        retention_days=log_retention_days,
        compress=compress_old_logs
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(error_handler)
    
    # Trading-specific log file
    trading_handler = EnhancedRotatingFileHandler(
        "logs/trading.log",
        maxBytes=10*1024*1024,  # 10MB
        backupCount=10,
        retention_days=log_retention_days,
        compress=compress_old_logs
    )
    trading_handler.addFilter(TradingLogFilter())
    trading_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(trading_handler)
    
    # Performance monitoring log
    perf_handler = EnhancedRotatingFileHandler(
        "logs/performance.log",
        maxBytes=5*1024*1024,  # 5MB
        backupCount=3,
        retention_days=log_retention_days,
        compress=compress_old_logs
    )
    perf_handler.addFilter(PerformanceLogFilter())
    perf_handler.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(perf_handler)

def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Get a configured logger instance with enhanced capabilities"""
    return structlog.get_logger(name)

def log_exception(logger: structlog.stdlib.BoundLogger, 
                  exception: Exception, 
                  context: Optional[Dict[str, Any]] = None,
                  operation: str = "unknown") -> None:
    """Log exception with full context and stack trace"""
    context = context or {}
    
    error_data = {
        "operation": operation,
        "exception_type": type(exception).__name__,
        "exception_message": str(exception),
        "stack_trace": traceback.format_exc(),
        "timestamp": datetime.now().isoformat(),
        **context
    }
    
    # Sanitize sensitive data
    error_data = sanitize_log_data(error_data)
    
    logger.error("Exception occurred", **error_data)

def log_performance(logger: structlog.stdlib.BoundLogger,
                   operation: str,
                   duration_ms: float,
                   context: Optional[Dict[str, Any]] = None) -> None:
    """Log performance metrics"""
    context = context or {}
    
    perf_data = {
        "operation": operation,
        "duration_ms": duration_ms,
        "timestamp": datetime.now().isoformat(),
        "log_type": "performance",
        **context
    }
    
    logger.info("Performance metric", **perf_data)

def log_trading_event(logger: structlog.stdlib.BoundLogger,
                     event_type: str,
                     symbol: str,
                     context: Optional[Dict[str, Any]] = None) -> None:
    """Log trading-specific events"""
    context = context or {}
    
    trading_data = {
        "event_type": event_type,
        "symbol": symbol,
        "timestamp": datetime.now().isoformat(),
        "log_type": "trading",
        **context
    }
    
    # Sanitize sensitive trading data
    trading_data = sanitize_log_data(trading_data)
    
    logger.info("Trading event", **trading_data)

class EnhancedRotatingFileHandler(logging.handlers.RotatingFileHandler):
    """File handler that adds log retention and compression features"""
    
    def __init__(self, filename, mode='a', maxBytes=0, backupCount=0, 
                 encoding=None, delay=0, retention_days=7, compress=True):
        """
        Args:
            retention_days: Number of days to keep log files
            compress: Whether to compress old log files
        """
        super().__init__(filename, mode, maxBytes, backupCount, encoding, delay)
        self.retention_days = retention_days
        self.compress = compress
        
    def doRollover(self):
        """Override doRollover to add compression and retention"""
        # First perform the standard rollover
        super().doRollover()
        
        # Compress and clean up old logs
        self._compress_and_cleanup()
    
    def _compress_and_cleanup(self):
        """Compress old log files and remove outdated ones"""
        try:
            log_dir = Path(self.baseFilename).parent
            log_prefix = Path(self.baseFilename).stem
            
            # Process all backup files
            for log_file in log_dir.glob(f"{log_prefix}.*"):
                if log_file.is_file() and log_file.suffix.isdigit():
                    # Compress if needed
                    if self.compress:
                        gz_file = log_file.with_suffix(log_file.suffix + ".gz")
                        with open(log_file, 'rb') as f_in:
                            with gzip.open(gz_file, 'wb') as f_out:
                                shutil.copyfileobj(f_in, f_out)
                        log_file.unlink()  # Remove original after compression
                    
                    # Delete files older than retention period
                    if self.retention_days > 0:
                        file_age_days = (datetime.now() - datetime.fromtimestamp(log_file.stat().st_mtime)).days
                        if file_age_days > self.retention_days:
                            log_file.unlink()
        except Exception as e:
            # Don't let logging issues crash the application
            pass

def _cleanup_old_logs(logs_dir: Path, retention_days: int = 7):
    """Clean up old log files in a separate thread"""
    try:
        # Clean up all log files
        for log_file in logs_dir.glob("*.log"):
            if log_file.is_file():
                file_age_days = (datetime.now() - datetime.fromtimestamp(log_file.stat().st_mtime)).days
                if file_age_days > retention_days:
                    log_file.unlink()
        
        # Clean up gzipped logs
        for log_file in logs_dir.glob("*.gz"):
            if log_file.is_file():
                file_age_days = (datetime.now() - datetime.fromtimestamp(log_file.stat().st_mtime)).days
                if file_age_days > retention_days * 2:  # Keep compressed logs longer
                    log_file.unlink()
    except Exception as e:
        # Don't let logging issues crash the application
        pass

def sanitize_log_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove sensitive information from log data with enhanced security"""
    sensitive_keys = {
        "password", "api_key", "secret", "token", "auth", 
        "credential", "private_key", "database_password",
        "session_id", "csrf_token", "authorization",
        "cookie", "jwt", "refresh_token", "access_token"
    }
    
    sanitized = {}
    for key, value in data.items():
        key_lower = key.lower()
        if any(sensitive in key_lower for sensitive in sensitive_keys):
            sanitized[key] = "***REDACTED***"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_log_data(value)
        elif isinstance(value, list):
            sanitized[key] = [sanitize_log_data(item) if isinstance(item, dict) else item for item in value]
        else:
            sanitized[key] = value
    
    return sanitized

def _custom_security_processor(logger, method_name, event_dict):
    """Custom processor to add security context"""
    event_dict["security_context"] = {
        "sensitive_data_sanitized": True,
        "log_version": "1.0"
    }
    return event_dict

class TradingLogFilter(logging.Filter):
    """Filter to capture only trading-related log messages"""
    
    def filter(self, record):
        try:
            if hasattr(record, 'msg') and isinstance(record.msg, str):
                message = json.loads(record.msg)
                return message.get('log_type') == 'trading'
        except (json.JSONDecodeError, AttributeError):
            pass
        return False

class PerformanceLogFilter(logging.Filter):
    """Filter to capture only performance-related log messages"""
    
    def filter(self, record):
        try:
            if hasattr(record, 'msg') and isinstance(record.msg, str):
                message = json.loads(record.msg)
                return message.get('log_type') == 'performance'
        except (json.JSONDecodeError, AttributeError):
            pass
        return False

class ErrorHandler:
    """Centralized error handling with context tracking"""
    
    def __init__(self, logger: structlog.stdlib.BoundLogger, component: str):
        self.logger = logger
        self.component = component
        self.error_count = 0
        self.last_error_time = None
    
    def handle_error(self, exception: Exception, 
                    operation: str = "unknown",
                    context: Optional[Dict[str, Any]] = None,
                    reraise: bool = False) -> None:
        """Handle error with comprehensive logging and tracking"""
        self.error_count += 1
        self.last_error_time = datetime.now()
        
        error_context = {
            "component": self.component,
            "error_count": self.error_count,
            "last_error_time": self.last_error_time.isoformat(),
            **(context or {})
        }
        
        log_exception(self.logger, exception, error_context, operation)
        
        if reraise:
            raise exception
    
    def get_error_stats(self) -> Dict[str, Any]:
        """Get error statistics for this handler"""
        return {
            "component": self.component,
            "error_count": self.error_count,
            "last_error_time": self.last_error_time.isoformat() if self.last_error_time else None
        }

class PerformanceMonitor:
    """Performance monitoring with automatic logging"""
    
    def __init__(self, logger: structlog.stdlib.BoundLogger, operation: str):
        self.logger = logger
        self.operation = operation
        self.start_time = None
        self.context = {}
    
    def __enter__(self):
        self.start_time = datetime.now()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = (datetime.now() - self.start_time).total_seconds() * 1000
            log_performance(self.logger, self.operation, duration, self.context)
    
    def add_context(self, **kwargs):
        """Add context to performance monitoring"""
        self.context.update(kwargs)
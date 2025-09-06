"""
Comprehensive error handling for the NIFTY 50 Trading System

This module provides centralized error handling, recovery mechanisms,
and error reporting functionality.
"""

import asyncio
import traceback
from typing import Any, Dict, List, Optional, Callable, Union
from enum import Enum
from datetime import datetime, timedelta
from dataclasses import dataclass
import json

from app.core.logging import get_logger, log_exception, ErrorHandler

logger = get_logger(__name__)

class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class ErrorCategory(Enum):
    """Error categories for classification"""
    MARKET_DATA = "market_data"
    DATABASE = "database"
    TRADING = "trading"
    NETWORK = "network"
    VALIDATION = "validation"
    SYSTEM = "system"
    EXTERNAL_API = "external_api"
    WEBSOCKET = "websocket"

@dataclass
class ErrorDetails:
    """Detailed error information"""
    error_id: str
    category: ErrorCategory
    severity: ErrorSeverity
    message: str
    exception_type: str
    stack_trace: str
    timestamp: datetime
    component: str
    operation: str
    context: Dict[str, Any]
    recovery_attempted: bool = False
    recovery_successful: bool = False

class RetryConfig:
    """Configuration for retry mechanisms"""
    
    def __init__(self, 
                 max_attempts: int = 3,
                 base_delay: float = 1.0,
                 max_delay: float = 60.0,
                 exponential_base: float = 2.0,
                 jitter: bool = True):
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter

class CircuitBreakerConfig:
    """Configuration for circuit breaker pattern"""
    
    def __init__(self,
                 failure_threshold: int = 5,
                 recovery_timeout: int = 60,
                 expected_exception: type = Exception):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

class CircuitBreakerState(Enum):
    """Circuit breaker states"""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance"""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.last_failure_time = None
        self.next_attempt_time = None
    
    async def call(self, func: Callable, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        if self.state == CircuitBreakerState.OPEN:
            if datetime.now() < self.next_attempt_time:
                raise Exception("Circuit breaker is OPEN")
            else:
                self.state = CircuitBreakerState.HALF_OPEN
        
        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            self._on_success()
            return result
        except self.config.expected_exception as e:
            self._on_failure()
            raise e
    
    def _on_success(self):
        """Handle successful execution"""
        self.failure_count = 0
        self.state = CircuitBreakerState.CLOSED
    
    def _on_failure(self):
        """Handle failed execution"""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitBreakerState.OPEN
            self.next_attempt_time = datetime.now() + timedelta(seconds=self.config.recovery_timeout)

class ErrorRecoveryManager:
    """Manages error recovery strategies"""
    
    def __init__(self):
        self.recovery_strategies: Dict[ErrorCategory, List[Callable]] = {}
        self.error_history: List[ErrorDetails] = []
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.error_handler = ErrorHandler(logger, "ErrorRecoveryManager")
    
    def register_recovery_strategy(self, category: ErrorCategory, strategy: Callable):
        """Register a recovery strategy for an error category"""
        if category not in self.recovery_strategies:
            self.recovery_strategies[category] = []
        self.recovery_strategies[category].append(strategy)
    
    async def handle_error(self, 
                          exception: Exception,
                          category: ErrorCategory,
                          severity: ErrorSeverity,
                          component: str,
                          operation: str,
                          context: Optional[Dict[str, Any]] = None) -> ErrorDetails:
        """Handle error with recovery attempts"""
        
        error_id = f"{component}_{operation}_{datetime.now().timestamp()}"
        context = context or {}
        
        error_details = ErrorDetails(
            error_id=error_id,
            category=category,
            severity=severity,
            message=str(exception),
            exception_type=type(exception).__name__,
            stack_trace=traceback.format_exc(),
            timestamp=datetime.now(),
            component=component,
            operation=operation,
            context=context
        )
        
        # Log the error
        log_exception(logger, exception, {
            "error_id": error_id,
            "category": category.value,
            "severity": severity.value,
            "component": component,
            "operation": operation,
            **context
        }, operation)
        
        # Store error in history
        self.error_history.append(error_details)
        
        # Attempt recovery if strategies are available
        if category in self.recovery_strategies and severity != ErrorSeverity.CRITICAL:
            error_details.recovery_attempted = True
            
            for strategy in self.recovery_strategies[category]:
                try:
                    await strategy(error_details) if asyncio.iscoroutinefunction(strategy) else strategy(error_details)
                    error_details.recovery_successful = True
                    logger.info("Error recovery successful", 
                              error_id=error_id, 
                              strategy=strategy.__name__)
                    break
                except Exception as recovery_error:
                    logger.error("Error recovery failed", 
                               error_id=error_id,
                               strategy=strategy.__name__,
                               recovery_error=str(recovery_error))
        
        # Clean up old error history
        self._cleanup_error_history()
        
        return error_details
    
    def get_circuit_breaker(self, name: str, config: CircuitBreakerConfig) -> CircuitBreaker:
        """Get or create a circuit breaker"""
        if name not in self.circuit_breakers:
            self.circuit_breakers[name] = CircuitBreaker(config)
        return self.circuit_breakers[name]
    
    def get_error_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """Get error statistics for the specified time period"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        recent_errors = [e for e in self.error_history if e.timestamp > cutoff_time]
        
        stats = {
            "total_errors": len(recent_errors),
            "by_category": {},
            "by_severity": {},
            "by_component": {},
            "recovery_rate": 0.0
        }
        
        for error in recent_errors:
            # Count by category
            category = error.category.value
            stats["by_category"][category] = stats["by_category"].get(category, 0) + 1
            
            # Count by severity
            severity = error.severity.value
            stats["by_severity"][severity] = stats["by_severity"].get(severity, 0) + 1
            
            # Count by component
            component = error.component
            stats["by_component"][component] = stats["by_component"].get(component, 0) + 1
        
        # Calculate recovery rate
        attempted_recoveries = [e for e in recent_errors if e.recovery_attempted]
        if attempted_recoveries:
            successful_recoveries = [e for e in attempted_recoveries if e.recovery_successful]
            stats["recovery_rate"] = len(successful_recoveries) / len(attempted_recoveries) * 100
        
        return stats
    
    def _cleanup_error_history(self, max_errors: int = 1000):
        """Clean up old error history entries"""
        if len(self.error_history) > max_errors:
            # Keep only the most recent errors
            self.error_history = self.error_history[-max_errors:]

# Global error recovery manager
error_recovery_manager = ErrorRecoveryManager()

async def with_retry(func: Callable,
                    retry_config: RetryConfig,
                    *args, **kwargs) -> Any:
    """Execute function with retry logic"""
    
    import random
    
    last_exception = None
    
    for attempt in range(retry_config.max_attempts):
        try:
            if asyncio.iscoroutinefunction(func):
                return await func(*args, **kwargs)
            else:
                return func(*args, **kwargs)
        
        except Exception as e:
            last_exception = e
            
            if attempt == retry_config.max_attempts - 1:
                # Last attempt failed
                break
            
            # Calculate delay with exponential backoff
            delay = min(
                retry_config.base_delay * (retry_config.exponential_base ** attempt),
                retry_config.max_delay
            )
            
            # Add jitter to prevent thundering herd
            if retry_config.jitter:
                delay *= (0.5 + random.random() * 0.5)
            
            logger.warning(f"Attempt {attempt + 1} failed, retrying in {delay:.2f}s",
                          exception=str(e),
                          attempt=attempt + 1,
                          max_attempts=retry_config.max_attempts)
            
            await asyncio.sleep(delay)
    
    # All attempts failed
    raise last_exception

def safe_execute(func: Callable,
                default_return: Any = None,
                log_errors: bool = True,
                component: str = "unknown") -> Any:
    """Safely execute a function with error handling"""
    try:
        return func()
    except Exception as e:
        if log_errors:
            error_handler = ErrorHandler(logger, component)
            error_handler.handle_error(e, func.__name__)
        return default_return

async def safe_execute_async(func: Callable,
                           default_return: Any = None,
                           log_errors: bool = True,
                           component: str = "unknown") -> Any:
    """Safely execute an async function with error handling"""
    try:
        return await func()
    except Exception as e:
        if log_errors:
            error_handler = ErrorHandler(logger, component)
            error_handler.handle_error(e, func.__name__)
        return default_return

# Add error recovery for trading operations
class TradingOperationRecovery:
    """Recovery strategies for trading operations"""
    
    def __init__(self):
        self.recovery_attempts = {}
        self.max_recovery_attempts = 3
        self.recovery_delay = 5  # seconds
    
    async def recover_position(self, error_details: ErrorDetails) -> bool:
        """Recovery strategy for position-related errors"""
        from app.services.trade_manager import trade_manager
        
        request_id = error_details.error_id
        logger.info("Attempting position recovery",
                  error_id=request_id,
                  component=error_details.component)
        
        try:
            # Get position status
            position_status = await trade_manager.get_position_status(
                error_details.context.get("symbol")
            )
            
            # Attempt recovery based on error type
            if "position limit" in error_details.message.lower():
                await trade_manager.close_position(
                    error_details.context.get("symbol")
                )
                logger.info("Position limit error recovery successful",
                          error_id=request_id)
                return True
            
            logger.warning("Position recovery not implemented for this error type",
                      error_type=error_details.exception_type)
            return False
            
        except Exception as recovery_error:
            logger.error("Position recovery failed",
                      error_id=request_id,
                      recovery_error=str(recovery_error))
            return False
    
    async def recover_order(self, error_details: ErrorDetails) -> bool:
        """Recovery strategy for order-related errors"""
        from app.services.zerodha_integration import zerodha_integration
        
        request_id = error_details.error_id
        logger.info("Attempting order recovery",
                  error_id=request_id,
                  component=error_details.component)
        
        try:
            # Get order details from error context
            order_id = error_details.context.get("order_id")
            
            # Attempt recovery based on error type
            if "order timeout" in error_details.message.lower():
                # Cancel timed out order
                success = await zerodha_integration.cancel_order(order_id)
                if success:
                    logger.info("Order timeout recovery successful",
                              error_id=request_id,
                              order_id=order_id)
                    return True
            
            logger.warning("Order recovery not implemented for this error type",
                      error_type=error_details.exception_type)
            return False
            
        except Exception as recovery_error:
            logger.error("Order recovery failed",
                      error_id=request_id,
                      recovery_error=str(recovery_error))
            return False
    
    async def recover_portfolio(self, error_details: ErrorDetails) -> bool:
        """Recovery strategy for portfolio-related errors"""
        from app.services.portfolio_manager import portfolio_manager
        
        request_id = error_details.error_id
        logger.info("Attempting portfolio recovery",
                  error_id=request_id,
                  component=error_details.component)
        
        try:
            # Get portfolio details from error context
            portfolio_id = error_details.context.get("portfolio_id")
            
            # Attempt recovery based on error type
            if "portfolio sync" in error_details.message.lower():
                # Resync portfolio
                success = await portfolio_manager.sync_with_broker()
                if success:
                    logger.info("Portfolio sync recovery successful",
                              error_id=request_id)
                    return True
            
            logger.warning("Portfolio recovery not implemented for this error type",
                      error_type=error_details.exception_type)
            return False
            
        except Exception as recovery_error:
            logger.error("Portfolio recovery failed",
                      error_id=request_id,
                      recovery_error=str(recovery_error))
            return False

# Create recovery strategy instances
trading_recovery = TradingOperationRecovery()

# Register default recovery strategies
async def database_recovery_strategy(error_details: ErrorDetails):
    """Recovery strategy for database errors"""
    # Implement database connection recovery
    from app.database.connection import database_manager
    await database_manager.refresh_connection()

async def market_data_recovery_strategy(error_details: ErrorDetails):
    """Recovery strategy for market data errors"""
    # Implement market data service recovery
    logger.info("Attempting market data service recovery", error_id=error_details.error_id)
    await asyncio.sleep(5)  # Wait before retry

async def websocket_recovery_strategy(error_details: ErrorDetails):
    """Recovery strategy for WebSocket errors"""
    # Implement WebSocket reconnection
    logger.info("Attempting WebSocket recovery", error_id=error_details.error_id)

# Register recovery strategies
error_recovery_manager.register_recovery_strategy(ErrorCategory.DATABASE, database_recovery_strategy)
error_recovery_manager.register_recovery_strategy(ErrorCategory.MARKET_DATA, market_data_recovery_strategy)
error_recovery_manager.register_recovery_strategy(ErrorCategory.WEBSOCKET, websocket_recovery_strategy)

# Register trading operation recovery strategies
error_recovery_manager.register_recovery_strategy(ErrorCategory.TRADING, trading_recovery.recover_position)
error_recovery_manager.register_recovery_strategy(ErrorCategory.TRADING, trading_recovery.recover_order)
error_recovery_manager.register_recovery_strategy(ErrorCategory.TRADING, trading_recovery.recover_portfolio)
"""
FastAPI error handlers for the NIFTY 50 Trading System

This module provides comprehensive error handling for API endpoints
with proper logging, recovery, and user-friendly error responses.
"""

import traceback
import time
from datetime import datetime
from typing import Dict, Any, Optional

from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.core.config import settings
from app.core.logging import get_logger, ErrorHandler
from app.core.error_handling import error_recovery_manager, ErrorCategory, ErrorSeverity

logger = get_logger(__name__)

class APIErrorHandler:
    """Middleware for handling API errors and adding request tracking"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        """ASGI middleware implementation"""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        # Generate request ID for tracking
        import uuid
        request_id = str(uuid.uuid4())[:8]
        
        # Add request ID to scope for exception handlers
        if "state" not in scope:
            scope["state"] = {}
        scope["state"]["request_id"] = request_id
        
        # Add request ID header to response
        async def send_with_request_id(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)
        
        await self.app(scope, receive, send_with_request_id)

class ValidationErrorHandler:
    """Specialized validation error handler"""
    
    @staticmethod
    def format_validation_error(error_details: list) -> Dict[str, Any]:
        """Format validation errors for user-friendly display"""
        
        formatted_errors = []
        
        for error in error_details:
            field_path = " -> ".join(str(loc) for loc in error.get("loc", []))
            
            formatted_error = {
                "field": field_path,
                "message": error.get("msg", "Validation error"),
                "type": error.get("type", "unknown"),
                "input": error.get("input")
            }
            
            formatted_errors.append(formatted_error)
        
        return {
            "error": {
                "type": "validation_error",
                "code": 422,
                "message": "Request validation failed",
                "details": formatted_errors,
                "timestamp": datetime.now().isoformat()
            }
        }

def create_error_response(error_type: str, 
                         message: str, 
                         status_code: int = 400,
                         details: Optional[Dict[str, Any]] = None,
                         request_id: Optional[str] = None) -> JSONResponse:
    """Create a standardized error response"""
    
    error_data = {
        "error": {
            "type": error_type,
            "code": status_code,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
    }
    
    if details:
        error_data["error"]["details"] = details
    
    if request_id:
        error_data["error"]["request_id"] = request_id
    
    headers = {"X-Request-ID": request_id} if request_id else {}
    
    return JSONResponse(
        status_code=status_code,
        content=error_data,
        headers=headers
    )

# Exception handlers for specific exceptions

async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    return create_error_response(
        error_type="http_error",
        message=exc.detail,
        status_code=exc.status_code,
        request_id=request_id
    )

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    formatted_errors = []
    for error in exc.errors():
        field_path = " -> ".join(str(loc) for loc in error.get("loc", []))
        formatted_errors.append({
            "field": field_path,
            "message": error.get("msg", "Validation error"),
            "type": error.get("type", "unknown")
        })
    
    return create_error_response(
        error_type="validation_error",
        message="Request validation failed",
        status_code=422,
        details={"errors": formatted_errors},
        request_id=request_id
    )

async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    # Log the error
    await error_recovery_manager.handle_error(
        exc, ErrorCategory.SYSTEM, ErrorSeverity.HIGH,
        "GeneralExceptionHandler", "general_exception_handler",
        {"request_id": request_id, "path": request.url.path}
    )
    
    # Determine appropriate status code and message
    if isinstance(exc, (ConnectionError, TimeoutError)):
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        error_type = "service_unavailable"
        user_message = "Service temporarily unavailable. Please try again later."
    elif isinstance(exc, ValueError):
        status_code = status.HTTP_400_BAD_REQUEST
        error_type = "validation_error"
        user_message = "Invalid request data provided."
    elif isinstance(exc, PermissionError):
        status_code = status.HTTP_403_FORBIDDEN
        error_type = "permission_error"
        user_message = "Access denied."
    else:
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        error_type = "internal_error"
        user_message = "An internal error occurred. Please try again later."
    
    # Add debug information if in development mode
    debug_info = None
    if settings.DEBUG:
        debug_info = {
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "stack_trace": traceback.format_exc()
        }
    
    return create_error_response(
        error_type=error_type,
        message=user_message,
        status_code=status_code,
        details=debug_info,
        request_id=request_id
    )

async def database_exception_handler(request: Request, exc: Exception):
    """Handle database-related exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    await error_recovery_manager.handle_error(
        exc, ErrorCategory.DATABASE, ErrorSeverity.HIGH,
        "DatabaseExceptionHandler", "database_exception_handler",
        {"request_id": request_id, "path": request.url.path}
    )
    
    return create_error_response(
        error_type="database_error",
        message="Database operation failed. Please try again later.",
        status_code=503,
        request_id=request_id
    )

async def market_data_exception_handler(request: Request, exc: Exception):
    """Handle market data related exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    await error_recovery_manager.handle_error(
        exc, ErrorCategory.MARKET_DATA, ErrorSeverity.MEDIUM,
        "MarketDataExceptionHandler", "market_data_exception_handler",
        {"request_id": request_id, "path": request.url.path}
    )
    
    return create_error_response(
        error_type="market_data_error",
        message="Market data service temporarily unavailable.",
        status_code=503,
        request_id=request_id
    )

async def trading_exception_handler(request: Request, exc: Exception):
    """Handle trading operation exceptions"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    await error_recovery_manager.handle_error(
        exc, ErrorCategory.TRADING, ErrorSeverity.HIGH,
        "TradingExceptionHandler", "trading_exception_handler",
        {"request_id": request_id, "path": request.url.path}
    )
    
    return create_error_response(
        error_type="trading_error",
        message="Trading operation failed. Please check your request and try again.",
        status_code=400,
        request_id=request_id
    )
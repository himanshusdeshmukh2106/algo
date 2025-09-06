"""
API Error Handling Middleware for the NIFTY 50 Trading System

This module provides comprehensive error handling middleware for FastAPI
with proper logging, error responses, and recovery mechanisms.
"""

import traceback
from datetime import datetime
from typing import Dict, Any, Optional
import json

from fastapi import Request, Response, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.middleware.base import BaseHTTPMiddleware
from starlette.middleware.base import RequestResponseEndpoint

from app.core.logging import get_logger, log_exception, ErrorHandler
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity
)
from app.core.config import settings

logger = get_logger(__name__)

class APIErrorHandler(BaseHTTPMiddleware):
    """Comprehensive API error handling middleware"""
    
    def __init__(self, app):
        super().__init__(app)
        self.error_handler = ErrorHandler(logger, "APIErrorHandler")
        self.request_count = 0
        self.error_count = 0
    
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        """Process request with comprehensive error handling"""
        
        self.request_count += 1
        request_id = f"req_{self.request_count}_{datetime.now().timestamp()}"
        
        # Add request ID to headers for tracking
        request.state.request_id = request_id
        
        start_time = datetime.now()
        
        try:
            # Log incoming request
            await self._log_request(request, request_id)
            
            # Process the request
            response = await call_next(request)
            
            # Log successful response
            await self._log_response(request, response, request_id, start_time)
            
            return response
        
        except HTTPException as http_exc:
            # Handle HTTP exceptions (expected errors)
            return await self._handle_http_exception(request, http_exc, request_id, start_time)
        
        except Exception as exc:
            # Handle unexpected errors
            self.error_count += 1
            return await self._handle_unexpected_error(request, exc, request_id, start_time)
    
    async def _log_request(self, request: Request, request_id: str):
        """Log incoming request details"""
        try:
            client_ip = request.client.host if request.client else "unknown"
            user_agent = request.headers.get("user-agent", "unknown")
            
            request_data = {
                "request_id": request_id,
                "method": request.method,
                "url": str(request.url),
                "path": request.url.path,
                "client_ip": client_ip,
                "user_agent": user_agent,
                "content_length": request.headers.get("content-length", 0),
                "log_type": "api_request"
            }
            
            # Log query parameters (sanitized)
            if request.query_params:
                request_data["query_params"] = dict(request.query_params)
            
            logger.info("API request received", **request_data)
        
        except Exception as e:
            self.error_handler.handle_error(e, "_log_request")
    
    async def _log_response(self, request: Request, response: Response, 
                           request_id: str, start_time: datetime):
        """Log response details"""
        try:
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            response_data = {
                "request_id": request_id,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "log_type": "api_response"
            }
            
            # Determine log level based on status code
            if response.status_code < 400:
                logger.info("API response sent", **response_data)
            elif response.status_code < 500:
                logger.warning("API client error", **response_data)
            else:
                logger.error("API server error", **response_data)
        
        except Exception as e:
            self.error_handler.handle_error(e, "_log_response")
    
    async def _handle_http_exception(self, request: Request, http_exc: HTTPException, 
                                   request_id: str, start_time: datetime) -> JSONResponse:
        """Handle HTTP exceptions with proper logging and response"""
        
        try:
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            error_data = {
                "request_id": request_id,
                "path": request.url.path,
                "method": request.method,
                "status_code": http_exc.status_code,
                "duration_ms": duration_ms,
                "error_message": http_exc.detail
            }
            
            # Determine error category and severity
            if http_exc.status_code == 400:
                category = ErrorCategory.VALIDATION
                severity = ErrorSeverity.LOW
            elif http_exc.status_code == 401 or http_exc.status_code == 403:
                category = ErrorCategory.SYSTEM
                severity = ErrorSeverity.MEDIUM
            elif http_exc.status_code == 404:
                category = ErrorCategory.VALIDATION
                severity = ErrorSeverity.LOW
            elif http_exc.status_code == 429:
                category = ErrorCategory.NETWORK
                severity = ErrorSeverity.MEDIUM
            else:
                category = ErrorCategory.SYSTEM
                severity = ErrorSeverity.MEDIUM
            
            # Log the error
            await error_recovery_manager.handle_error(
                http_exc, category, severity,
                "APIErrorHandler", "_handle_http_exception",
                error_data
            )
            
            # Create error response
            error_response = {
                "error": {
                    "type": "http_exception",
                    "code": http_exc.status_code,
                    "message": http_exc.detail,
                    "request_id": request_id,
                    "timestamp": datetime.now().isoformat()
                }
            }
            
            # Add additional context for development
            if settings.DEBUG:
                error_response["error"]["path"] = request.url.path
                error_response["error"]["method"] = request.method
            
            return JSONResponse(
                status_code=http_exc.status_code,
                content=error_response,
                headers={"X-Request-ID": request_id}
            )
        
        except Exception as e:
            self.error_handler.handle_error(e, "_handle_http_exception")
            return await self._create_fallback_error_response(request_id, 500)
    
    async def _handle_unexpected_error(self, request: Request, exc: Exception, 
                                     request_id: str, start_time: datetime) -> JSONResponse:
        """Handle unexpected errors with comprehensive logging"""
        
        try:
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            error_context = {
                "request_id": request_id,
                "path": request.url.path,
                "method": request.method,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
                "user_agent": request.headers.get("user-agent", "unknown")
            }
            
            # Log the unexpected error
            await error_recovery_manager.handle_error(\n                exc, ErrorCategory.SYSTEM, ErrorSeverity.HIGH,\n                \"APIErrorHandler\", \"_handle_unexpected_error\",\n                error_context\n            )\n            \n            # Determine appropriate status code\n            if isinstance(exc, (ConnectionError, TimeoutError)):\n                status_code = status.HTTP_503_SERVICE_UNAVAILABLE\n                error_type = \"service_unavailable\"\n                user_message = \"Service temporarily unavailable. Please try again later.\"\n            elif isinstance(exc, ValueError):\n                status_code = status.HTTP_400_BAD_REQUEST\n                error_type = \"validation_error\"\n                user_message = \"Invalid request data provided.\"\n            elif isinstance(exc, PermissionError):\n                status_code = status.HTTP_403_FORBIDDEN\n                error_type = \"permission_error\"\n                user_message = \"Access denied.\"\n            else:\n                status_code = status.HTTP_500_INTERNAL_SERVER_ERROR\n                error_type = \"internal_error\"\n                user_message = \"An internal error occurred. Please try again later.\"\n            \n            # Create error response\n            error_response = {\n                \"error\": {\n                    \"type\": error_type,\n                    \"code\": status_code,\n                    \"message\": user_message,\n                    \"request_id\": request_id,\n                    \"timestamp\": datetime.now().isoformat()\n                }\n            }\n            \n            # Add technical details for development/debugging\n            if settings.DEBUG:\n                error_response[\"error\"][\"debug\"] = {\n                    \"exception_type\": type(exc).__name__,\n                    \"exception_message\": str(exc),\n                    \"path\": request.url.path,\n                    \"method\": request.method,\n                    \"stack_trace\": traceback.format_exc()\n                }\n            \n            return JSONResponse(\n                status_code=status_code,\n                content=error_response,\n                headers={\"X-Request-ID\": request_id}\n            )\n        \n        except Exception as fallback_error:\n            self.error_handler.handle_error(fallback_error, \"_handle_unexpected_error_fallback\")\n            return await self._create_fallback_error_response(request_id, 500)\n    \n    async def _create_fallback_error_response(self, request_id: str, \n                                            status_code: int = 500) -> JSONResponse:\n        \"\"\"Create a minimal fallback error response\"\"\"\n        return JSONResponse(\n            status_code=status_code,\n            content={\n                \"error\": {\n                    \"type\": \"fallback_error\",\n                    \"code\": status_code,\n                    \"message\": \"An error occurred while processing your request.\",\n                    \"request_id\": request_id,\n                    \"timestamp\": datetime.now().isoformat()\n                }\n            },\n            headers={\"X-Request-ID\": request_id}\n        )\n    \n    def get_error_statistics(self) -> Dict[str, Any]:\n        \"\"\"Get error handling statistics\"\"\"\n        return {\n            \"total_requests\": self.request_count,\n            \"total_errors\": self.error_count,\n            \"error_rate\": (self.error_count / self.request_count * 100) if self.request_count > 0 else 0.0,\n            \"uptime\": datetime.now().isoformat()\n        }\n\nclass ValidationErrorHandler:\n    \"\"\"Specialized validation error handler\"\"\"\n    \n    @staticmethod\n    def format_validation_error(error_details: list) -> Dict[str, Any]:\n        \"\"\"Format validation errors for user-friendly display\"\"\"\n        \n        formatted_errors = []\n        \n        for error in error_details:\n            field_path = \" -> \".join(str(loc) for loc in error.get(\"loc\", []))\n            \n            formatted_error = {\n                \"field\": field_path,\n                \"message\": error.get(\"msg\", \"Validation error\"),\n                \"type\": error.get(\"type\", \"unknown\"),\n                \"input\": error.get(\"input\")\n            }\n            \n            formatted_errors.append(formatted_error)\n        \n        return {\n            \"error\": {\n                \"type\": \"validation_error\",\n                \"code\": 422,\n                \"message\": \"Request validation failed\",\n                \"details\": formatted_errors,\n                \"timestamp\": datetime.now().isoformat()\n            }\n        }\n\ndef create_error_response(error_type: str, \n                         message: str, \n                         status_code: int = 400,\n                         details: Optional[Dict[str, Any]] = None,\n                         request_id: Optional[str] = None) -> JSONResponse:\n    \"\"\"Create a standardized error response\"\"\"\n    \n    error_data = {\n        \"error\": {\n            \"type\": error_type,\n            \"code\": status_code,\n            \"message\": message,\n            \"timestamp\": datetime.now().isoformat()\n        }\n    }\n    \n    if details:\n        error_data[\"error\"][\"details\"] = details\n    \n    if request_id:\n        error_data[\"error\"][\"request_id\"] = request_id\n    \n    headers = {\"X-Request-ID\": request_id} if request_id else {}\n    \n    return JSONResponse(\n        status_code=status_code,\n        content=error_data,\n        headers=headers\n    )\n\n# Exception handlers for specific exceptions\n\nasync def database_exception_handler(request: Request, exc: Exception):\n    \"\"\"Handle database-related exceptions\"\"\"\n    request_id = getattr(request.state, \"request_id\", \"unknown\")\n    \n    await error_recovery_manager.handle_error(\n        exc, ErrorCategory.DATABASE, ErrorSeverity.HIGH,\n        \"DatabaseExceptionHandler\", \"database_exception_handler\",\n        {\"request_id\": request_id, \"path\": request.url.path}\n    )\n    \n    return create_error_response(\n        error_type=\"database_error\",\n        message=\"Database operation failed. Please try again later.\",\n        status_code=503,\n        request_id=request_id\n    )\n\nasync def market_data_exception_handler(request: Request, exc: Exception):\n    \"\"\"Handle market data related exceptions\"\"\"\n    request_id = getattr(request.state, \"request_id\", \"unknown\")\n    \n    await error_recovery_manager.handle_error(\n        exc, ErrorCategory.MARKET_DATA, ErrorSeverity.MEDIUM,\n        \"MarketDataExceptionHandler\", \"market_data_exception_handler\",\n        {\"request_id\": request_id, \"path\": request.url.path}\n    )\n    \n    return create_error_response(\n        error_type=\"market_data_error\",\n        message=\"Market data service temporarily unavailable.\",\n        status_code=503,\n        request_id=request_id\n    )\n\nasync def trading_exception_handler(request: Request, exc: Exception):\n    \"\"\"Handle trading operation exceptions\"\"\"\n    request_id = getattr(request.state, \"request_id\", \"unknown\")\n    \n    await error_recovery_manager.handle_error(\n        exc, ErrorCategory.TRADING, ErrorSeverity.HIGH,\n        \"TradingExceptionHandler\", \"trading_exception_handler\",\n        {\"request_id\": request_id, \"path\": request.url.path}\n    )\n    \n    return create_error_response(\n        error_type=\"trading_error\",\n        message=\"Trading operation failed. Please check your request and try again.\",\n        status_code=400,\n        request_id=request_id\n    )\n"
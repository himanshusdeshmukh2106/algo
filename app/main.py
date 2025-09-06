"""
NIFTY 50 Automated Trading System - Main Application Entry Point

This module initializes the FastAPI application with comprehensive error handling,
monitoring, and all necessary components for the automated trading system.
"""

from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.exception_handlers import (
    request_validation_exception_handler,
    http_exception_handler as default_http_exception_handler
)
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import uvicorn
import asyncio
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.error_handling import error_recovery_manager, ErrorCategory, ErrorSeverity
from app.api.routes import api_router
from app.api.error_handlers import (
    APIErrorHandler, ValidationErrorHandler,
    database_exception_handler, market_data_exception_handler,
    trading_exception_handler, create_error_response
)
from app.websocket.endpoints import websocket_endpoint, websocket_info_endpoint
from app.websocket.broadcaster import real_time_broadcaster
from app.database.connection import database_manager
from app.services.system_monitor import system_health_monitor
from app.services.zerodha_integration import zerodha_integration

# Setup comprehensive logging
setup_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events"""
    # Startup
    logger.info("Starting NIFTY 50 Trading System with enhanced error handling")
    
    startup_tasks = []
    
    # Initialize database
    async def init_database():
        try:
            await database_manager.initialize()
            logger.info("Database initialized successfully")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.DATABASE, ErrorSeverity.CRITICAL,
                "Startup", "init_database"
            )
            raise RuntimeError("Critical: Database initialization failed") from e
    
    startup_tasks.append(init_database())
    
    # Start system health monitoring
    async def start_health_monitoring():
        try:
            await system_health_monitor.start_monitoring()
            logger.info("System health monitoring started")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.SYSTEM, ErrorSeverity.HIGH,
                "Startup", "start_health_monitoring"
            )
            logger.warning("System health monitoring failed to start")
    
    startup_tasks.append(start_health_monitoring())
    
    # Start real-time broadcasting
    async def start_broadcasting():
        try:
            await real_time_broadcaster.start_broadcasting()
            logger.info("Real-time broadcasting started")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.WEBSOCKET, ErrorSeverity.HIGH,
                "Startup", "start_broadcasting"
            )
            logger.warning("Real-time broadcasting failed to start")
    
    startup_tasks.append(start_broadcasting())
    
    # Initialize Zerodha integration (optional for trading)
    async def initialize_zerodha():
        try:
            if settings.zerodha_credentials_configured:
                logger.info("Initializing Zerodha integration")
                success = await zerodha_integration.initialize()
                
                if success:
                    logger.info("Zerodha integration initialized successfully")
                    
                    # Verify Zerodha market data service is properly initialized
                    try:
                        from app.services.zerodha_market_data import zerodha_market_data_service
                        from app.services.zerodha_client import get_zerodha_client
                        
                        # Get the zerodha client
                        zerodha_client = get_zerodha_client()
                        if zerodha_client:
                            # Initialize the zerodha market data provider
                            zerodha_market_data_service.initialize_zerodha_provider(zerodha_client)
                            logger.info("Zerodha market data service provider initialized successfully")
                        else:
                            logger.warning("Zerodha client not available for market data service")
                            
                    except ImportError as ie:
                        logger.warning("Zerodha market data service not available", error=str(ie))
                    except Exception as e:
                        logger.error("Failed to initialize Zerodha market data service", error=str(e))
                else:
                    logger.warning("Zerodha integration failed to initialize - trading features may be limited")
            else:
                logger.info("Zerodha credentials not configured - running in demo mode")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "Startup", "initialize_zerodha"
            )
            logger.warning("Zerodha integration initialization failed - system will continue without trading features")
    
    startup_tasks.append(initialize_zerodha())
    
    # Start RL training scheduler if RL is enabled
    async def start_rl_training_scheduler():
        try:
            if settings.rl.RL_ENABLED:
                logger.info("Starting RL training scheduler")
                from app.rl_core.scheduled_training import scheduled_rl_trainer
                scheduled_rl_trainer.start_training_scheduler()
                logger.info("RL training scheduler started")
            else:
                logger.info("RL is disabled, skipping training scheduler")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
                "Startup", "start_rl_training_scheduler"
            )
            logger.warning("RL training scheduler failed to start")
    
    startup_tasks.append(start_rl_training_scheduler())
    
    # Execute all startup tasks
    try:
        await asyncio.gather(*startup_tasks, return_exceptions=True)
        logger.info("System startup completed successfully")
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.SYSTEM, ErrorSeverity.CRITICAL,
            "Startup", "lifespan_startup"
        )
        logger.error("Critical startup failure - system may not function properly")
        raise
    
    yield  # Application runs here
    
    # Shutdown
    logger.info("Shutting down NIFTY 50 Trading System")
    
    shutdown_tasks = []
    
    # Stop system health monitoring
    async def stop_health_monitoring():
        try:
            await system_health_monitor.stop_monitoring()
            logger.info("System health monitoring stopped")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
                "Shutdown", "stop_health_monitoring"
            )
    
    shutdown_tasks.append(stop_health_monitoring())
    
    # Stop real-time broadcasting
    async def stop_broadcasting():
        try:
            real_time_broadcaster.stop_broadcasting()
            logger.info("Real-time broadcasting stopped")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.WEBSOCKET, ErrorSeverity.MEDIUM,
                "Shutdown", "stop_broadcasting"
            )
    
    shutdown_tasks.append(stop_broadcasting())
    
    # Close database connections
    async def close_database():
        try:
            await database_manager.close()
            logger.info("Database connections closed")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.DATABASE, ErrorSeverity.MEDIUM,
                "Shutdown", "close_database"
            )
    
    shutdown_tasks.append(close_database())
    
    # Cleanup Zerodha integration
    async def cleanup_zerodha():
        try:
            await zerodha_integration.cleanup()
            logger.info("Zerodha integration cleanup completed")
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.LOW,
                "Shutdown", "cleanup_zerodha"
            )
    
    shutdown_tasks.append(cleanup_zerodha())
    
    # Execute all shutdown tasks
    try:
        await asyncio.gather(*shutdown_tasks, return_exceptions=True)
        
        # Final error statistics log
        error_stats = error_recovery_manager.get_error_statistics()
        logger.info("Shutdown completed", **error_stats)
        
    except Exception as e:
        logger.error("Error during shutdown", error=str(e))

# Create FastAPI application with enhanced configuration and lifespan
app = FastAPI(
    title="NIFTY 50 Automated Trading System",
    description="Real-time trading system for NIFTY 50 stocks with comprehensive error handling and monitoring",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan
)

# Add comprehensive error handling middleware
app.add_middleware(APIErrorHandler)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register custom exception handlers
app.add_exception_handler(SQLAlchemyError, database_exception_handler)
app.add_exception_handler(RequestValidationError, 
    lambda request, exc: ValidationErrorHandler.format_validation_error(exc.errors()))

# Override default HTTP exception handler
@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request, exc):
    """Custom HTTP exception handler with enhanced logging"""
    request_id = getattr(request.state, "request_id", "unknown")
    
    await error_recovery_manager.handle_error(
        exc, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
        "HTTPExceptionHandler", "custom_http_exception_handler",
        {"request_id": request_id, "path": request.url.path, "status_code": exc.status_code}
    )
    
    return create_error_response(
        error_type="http_exception",
        message=exc.detail,
        status_code=exc.status_code,
        request_id=request_id
    )

# Include API routes
app.include_router(api_router, prefix="/api/v1")

# WebSocket routes
@app.websocket("/ws")
async def websocket_route(websocket: WebSocket, client_id: str = None):
    """Main WebSocket endpoint"""
    await websocket_endpoint(websocket, client_id)

@app.websocket("/ws/info")
async def websocket_info_route(websocket: WebSocket):
    """WebSocket info endpoint"""
    await websocket_info_endpoint(websocket)

# Serve static files (frontend)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    """Root endpoint serving the main HTML file"""
    return FileResponse("static/index.html")

@app.get("/favicon.ico")
async def favicon():
    """Favicon endpoint to prevent 404 errors"""
    return {"status": "no favicon"}

@app.get("/health")
async def health_check():
    """Comprehensive health check endpoint for monitoring"""
    try:
        # Force a health check
        await system_health_monitor.force_health_check()
        
        # Get comprehensive system status
        system_status = system_health_monitor.get_system_status()
        
        # Determine overall health
        is_healthy = system_status["overall_status"] in ["healthy", "warning"]
        
        return {
            "status": "healthy" if is_healthy else "unhealthy",
            "timestamp": system_status["timestamp"],
            "uptime_seconds": system_status["uptime_seconds"],
            "overall_status": system_status["overall_status"],
            "components": {
                name: comp["status"] 
                for name, comp in system_status["components"].items()
            },
            "system_metrics": {
                name: {
                    "value": metric["value"],
                    "unit": metric["unit"],
                    "status": metric["status"]
                }
                for name, metric in system_status["system_metrics"].items()
            },
            "error_statistics": system_status["error_statistics"]
        }
    
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
            "HealthCheck", "health_check"
        )
        
        return {
            "status": "unhealthy",
            "timestamp": "unknown",
            "error": "Health check failed"
        }

# The deprecated @app.on_event handlers are removed and replaced with lifespan
# Startup and shutdown logic is now handled in the lifespan context manager above

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
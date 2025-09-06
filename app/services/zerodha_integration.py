"""
Zerodha Integration Service for the NIFTY 50 Trading System

This module handles the initialization and coordination of all Zerodha services
including API client, market data provider, and order management.
"""

import asyncio
from typing import Optional, Dict, Any
from datetime import datetime

from app.services.zerodha_client import (
    ZerodhaKiteClient, ZerodhaCredentials, 
    initialize_zerodha_client, get_zerodha_client
)
from app.services.zerodha_market_data import (
    ZerodhaMarketDataService, zerodha_market_data_service
)
from app.services.zerodha_order_manager import (
    ZerodhaOrderManager, initialize_zerodha_order_manager, 
    get_zerodha_order_manager
)
from app.core.config import settings
from app.core.logging import get_logger, log_exception, ErrorHandler
from app.core.error_handling import (
    error_recovery_manager, ErrorCategory, ErrorSeverity
)

logger = get_logger(__name__)

class ZerodhaIntegrationService:
    """Comprehensive Zerodha integration service"""
    
    def __init__(self):
        self.error_handler = ErrorHandler(logger, "ZerodhaIntegrationService")
        self.initialized = False
        self.initialization_time = None
        self.client: Optional[ZerodhaKiteClient] = None
        self.market_data_service: Optional[ZerodhaMarketDataService] = None
        self.order_manager: Optional[ZerodhaOrderManager] = None
    
    async def initialize(self) -> bool:
        """Initialize Zerodha integration with all services"""
        try:
            logger.info("Starting Zerodha integration initialization")
            
            # Check if Zerodha is enabled
            if not settings.ZERODHA_ENABLED:
                logger.info("Zerodha integration is disabled in settings")
                return False
            
            # Check credentials
            if not settings.zerodha_credentials_configured:
                logger.warning("Zerodha credentials not configured properly")
                return False
            
            # Create credentials object
            credentials = ZerodhaCredentials(
                api_key=settings.ZERODHA_API_KEY,
                api_secret=settings.ZERODHA_API_SECRET,
                access_token=settings.ZERODHA_ACCESS_TOKEN,
                user_id=settings.ZERODHA_USER_ID
            )
            
            # Initialize Zerodha client
            self.client = initialize_zerodha_client(credentials)
            
            # Validate session
            session_valid = await self.client.validate_session()
            if not session_valid:
                logger.error("Zerodha session validation failed")
                return False
            
            # Initialize market data service
            self.market_data_service = zerodha_market_data_service
            self.market_data_service.initialize_zerodha_provider(self.client)
            
            # Initialize order manager
            self.order_manager = initialize_zerodha_order_manager(self.client)
            
            # Get instruments list
            await self.client.get_instruments()
            
            self.initialized = True
            self.initialization_time = datetime.now()
            
            logger.info("Zerodha integration initialized successfully",
                       user_id=credentials.user_id,
                       initialization_time=self.initialization_time.isoformat())
            
            return True
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.CRITICAL,
                "ZerodhaIntegrationService", "initialize"
            )
            return False
    
    async def get_integration_status(self) -> Dict[str, Any]:
        """Get comprehensive integration status"""
        try:
            status = {
                "initialized": self.initialized,
                "initialization_time": self.initialization_time.isoformat() if self.initialization_time else None,
                "zerodha_enabled": settings.ZERODHA_ENABLED,
                "credentials_configured": settings.zerodha_credentials_configured,
                "paper_trading": settings.ZERODHA_PAPER_TRADING,
                "components": {}
            }
            
            if self.client:
                # Client status
                client_status = self.client.get_connection_status()
                session_valid = await self.client.validate_session()
                
                status["components"]["client"] = {
                    **client_status,
                    "session_valid": session_valid
                }
            
            if self.market_data_service:
                # Market data service status
                market_status = await self.market_data_service.get_market_status()
                service_info = await self.market_data_service.get_service_info()
                
                status["components"]["market_data"] = {
                    "market_status": market_status,
                    "service_info": service_info
                }
            
            if self.order_manager:
                # Order manager status
                order_stats = self.order_manager.get_order_statistics()
                
                status["components"]["order_manager"] = {
                    "statistics": order_stats
                }
            
            return status
        
        except Exception as e:
            self.error_handler.handle_error(e, "get_integration_status")
            return {
                "initialized": False,
                "error": str(e)
            }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check"""
        try:
            health = {
                "overall_health": "healthy",
                "timestamp": datetime.now().isoformat(),
                "checks": {}
            }
            
            issues = []
            
            # Check initialization
            if not self.initialized:
                issues.append("Integration not initialized")
                health["checks"]["initialization"] = {"status": "failed", "message": "Not initialized"}
            else:
                health["checks"]["initialization"] = {"status": "passed", "message": "Initialized"}
            
            # Check client connection
            if self.client:
                session_valid = await self.client.validate_session()
                if session_valid:
                    health["checks"]["client_session"] = {"status": "passed", "message": "Session valid"}
                else:
                    issues.append("Client session invalid")
                    health["checks"]["client_session"] = {"status": "failed", "message": "Session invalid"}
            else:
                issues.append("Client not available")
                health["checks"]["client_session"] = {"status": "failed", "message": "Client not available"}
            
            # Check market data
            if self.market_data_service:
                try:
                    market_status = await self.market_data_service.get_market_status()
                    if market_status.get("session_valid"):
                        health["checks"]["market_data"] = {"status": "passed", "message": "Market data available"}
                    else:
                        issues.append("Market data session invalid")
                        health["checks"]["market_data"] = {"status": "degraded", "message": "Session issues"}
                except Exception as e:
                    issues.append(f"Market data error: {str(e)}")
                    health["checks"]["market_data"] = {"status": "failed", "message": str(e)}
            else:
                health["checks"]["market_data"] = {"status": "not_available", "message": "Service not initialized"}
            
            # Check order management
            if self.order_manager:
                try:
                    order_stats = self.order_manager.get_order_statistics()
                    health["checks"]["order_manager"] = {"status": "passed", "message": "Order manager operational"}
                except Exception as e:
                    issues.append(f"Order manager error: {str(e)}")
                    health["checks"]["order_manager"] = {"status": "failed", "message": str(e)}
            else:
                health["checks"]["order_manager"] = {"status": "not_available", "message": "Service not initialized"}
            
            # Determine overall health
            if len(issues) == 0:
                health["overall_health"] = "healthy"
            elif len(issues) <= 2:
                health["overall_health"] = "degraded"
            else:
                health["overall_health"] = "unhealthy"
            
            health["issues"] = issues
            health["issue_count"] = len(issues)
            
            return health
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.SYSTEM, ErrorSeverity.MEDIUM,
                "ZerodhaIntegrationService", "health_check"
            )
            
            return {
                "overall_health": "unhealthy",
                "timestamp": datetime.now().isoformat(),
                "error": str(e)
            }
    
    async def test_market_data(self, symbols: Optional[list] = None) -> Dict[str, Any]:
        """Test market data functionality"""
        try:
            if not self.market_data_service:
                return {"error": "Market data service not available"}
            
            test_symbols = symbols or ["RELIANCE", "HDFCBANK", "TCS"]
            
            # Test live data
            live_data = await self.market_data_service.fetch_live_data(test_symbols)
            
            # Test historical data
            historical_data = await self.market_data_service.fetch_historical_data("RELIANCE", 10)
            
            return {
                "live_data_test": {
                    "requested_symbols": test_symbols,
                    "received_symbols": list(live_data.keys()),
                    "success": len(live_data) > 0,
                    "data_sample": live_data
                },
                "historical_data_test": {
                    "symbol": "RELIANCE",
                    "requested_periods": 10,
                    "received_periods": len(historical_data),
                    "success": len(historical_data) > 0
                }
            }
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaIntegrationService", "test_market_data"
            )
            return {"error": str(e)}
    
    async def test_order_management(self) -> Dict[str, Any]:
        """Test order management functionality (paper trading only)"""
        try:
            if not self.order_manager:
                return {"error": "Order manager not available"}
            
            if not settings.ZERODHA_PAPER_TRADING:
                return {"error": "Order testing only available in paper trading mode"}
            
            # Get order statistics
            stats = self.order_manager.get_order_statistics()
            
            # Test order validation (without placing)
            from app.services.zerodha_order_manager import OrderRequest, KiteTransactionType, KiteOrderType, KiteProductType
            
            test_order = OrderRequest(
                symbol="RELIANCE",
                transaction_type=KiteTransactionType.BUY,
                quantity=1,
                order_type=KiteOrderType.MARKET,
                product=KiteProductType.MIS
            )
            
            validation_error = await self.order_manager._validate_order_request(test_order)
            
            return {
                "order_statistics": stats,
                "validation_test": {
                    "test_order": {
                        "symbol": test_order.symbol,
                        "transaction_type": test_order.transaction_type.value,
                        "quantity": test_order.quantity
                    },
                    "validation_passed": validation_error is None,
                    "validation_error": validation_error
                },
                "paper_trading_mode": settings.ZERODHA_PAPER_TRADING
            }
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
                "ZerodhaIntegrationService", "test_order_management"
            )
            return {"error": str(e)}
    
    async def sync_all_data(self) -> Dict[str, Any]:
        """Synchronize all data with Zerodha"""
        try:
            results = {}
            
            if self.order_manager:
                # Sync orders
                order_sync = await self.order_manager.sync_orders()
                results["order_sync"] = order_sync
            
            if self.client:
                # Refresh instruments
                instruments = await self.client.get_instruments()
                results["instruments_sync"] = {
                    "instrument_count": len(instruments),
                    "timestamp": datetime.now().isoformat()
                }
            
            return {
                "sync_timestamp": datetime.now().isoformat(),
                "results": results
            }
        
        except Exception as e:
            await error_recovery_manager.handle_error(
                e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
                "ZerodhaIntegrationService", "sync_all_data"
            )
            return {"error": str(e)}
    
    async def cleanup(self):
        """Cleanup Zerodha integration resources"""
        try:
            if self.client:
                await self.client.close()
            
            if self.order_manager:
                await self.order_manager.cleanup_old_orders()
            
            logger.info("Zerodha integration cleanup completed")
        
        except Exception as e:
            self.error_handler.handle_error(e, "cleanup")

# Global Zerodha integration service
zerodha_integration = ZerodhaIntegrationService()

# Convenience functions
async def initialize_zerodha_integration() -> bool:
    """Initialize Zerodha integration"""
    return await zerodha_integration.initialize()

async def get_zerodha_status() -> Dict[str, Any]:
    """Get Zerodha integration status"""
    return await zerodha_integration.get_integration_status()

async def perform_zerodha_health_check() -> Dict[str, Any]:
    """Perform Zerodha health check"""
    return await zerodha_integration.health_check()
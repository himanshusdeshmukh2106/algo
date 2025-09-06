"""
Zerodha Integration API Endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for managing Zerodha integration,
testing connectivity, and monitoring integration status.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Depends, Body, Query, status
from pydantic import BaseModel

from app.services.zerodha_integration import (
    zerodha_integration, initialize_zerodha_integration,
    get_zerodha_status, perform_zerodha_health_check
)
from app.services.zerodha_client import get_zerodha_client, ZerodhaCredentials
from app.services.zerodha_order_manager import get_zerodha_order_manager
from app.core.config import settings
from app.core.logging import get_logger, log_trading_event
from app.core.error_handling import error_recovery_manager, ErrorCategory, ErrorSeverity
import os
from pathlib import Path

logger = get_logger(__name__)
router = APIRouter()

class ZerodhaCredentialsRequest(BaseModel):
    """Request model for Zerodha credentials"""
    api_key: str
    api_secret: str
    access_token: str
    user_id: str

class OrderTestRequest(BaseModel):
    """Request model for order testing"""
    symbol: str
    transaction_type: str  # BUY or SELL
    quantity: int
    order_type: str = "MARKET"  # MARKET, LIMIT, SL, SL-M

@router.get("/status")
async def get_integration_status():
    """Get comprehensive Zerodha integration status"""
    try:
        status_info = await get_zerodha_status()
        
        return {
            "status": "success",
            "timestamp": datetime.now(),
            "integration_status": status_info
        }
    
    except Exception as e:
        logger.error("Failed to get Zerodha status", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve Zerodha integration status"
        )

@router.get("/health")
async def get_health_status():
    """Get Zerodha integration health check"""
    try:
        health_info = await perform_zerodha_health_check()
        
        # Determine HTTP status based on health
        if health_info.get("overall_health") == "healthy":
            http_status = status.HTTP_200_OK
        elif health_info.get("overall_health") == "degraded":
            http_status = status.HTTP_206_PARTIAL_CONTENT
        else:
            http_status = status.HTTP_503_SERVICE_UNAVAILABLE
        
        return {
            "status": "success",
            "timestamp": datetime.now(),
            "health": health_info
        }
    
    except Exception as e:
        logger.error("Failed to perform health check", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to perform health check"
        )

@router.post("/initialize")
async def initialize_integration():
    """Initialize Zerodha integration"""
    try:
        if not settings.ZERODHA_ENABLED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha integration is disabled in settings"
            )
        
        if not settings.zerodha_credentials_configured:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha credentials not configured properly"
            )
        
        success = await initialize_zerodha_integration()
        
        if success:
            logger.info("Zerodha integration initialized via API")
            return {
                "status": "success",
                "message": "Zerodha integration initialized successfully",
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to initialize Zerodha integration"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
            "ZerodhaAPI", "initialize_integration"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Initialization failed: {str(e)}"
        )

@router.get("/config")
async def get_integration_config():
    """Get Zerodha integration configuration (without sensitive data)"""
    try:
        config_info = {
            "zerodha_enabled": settings.ZERODHA_ENABLED,
            "paper_trading": settings.ZERODHA_PAPER_TRADING,
            "credentials_configured": settings.zerodha_credentials_configured,
            "rate_limit": settings.ZERODHA_RATE_LIMIT,
            "timeout": settings.ZERODHA_TIMEOUT,
            "retry_attempts": settings.ZERODHA_RETRY_ATTEMPTS,
            "api_key_configured": bool(settings.ZERODHA_API_KEY),
            "user_id": settings.ZERODHA_USER_ID[:4] + "***" if settings.ZERODHA_USER_ID else None
        }
        
        return {
            "status": "success",
            "config": config_info,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get configuration", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve configuration"
        )

@router.get("/market-data/nifty50")
async def get_nifty50_realtime_data():
    """Get real-time data for all NIFTY 50 stocks"""
    try:
        from app.services.zerodha_market_data import zerodha_market_data_service
        
        # Fetch real-time data for all NIFTY 50 stocks
        market_data = await zerodha_market_data_service.fetch_all_nifty50_realtime()
        
        return {
            "status": "success",
            "data": market_data,
            "stocks_count": len(market_data),
            "timestamp": datetime.now(),
            "data_type": "realtime_ohlc"
        }
        
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
            "ZerodhaAPI", "get_nifty50_realtime_data"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch NIFTY 50 real-time data: {str(e)}"
        )

@router.get("/market-data/nifty50/cached")
async def get_nifty50_cached_data():
    """Get cached real-time data for NIFTY 50 stocks"""
    try:
        from app.services.zerodha_market_data import zerodha_market_data_service
        
        # Get cached data
        cached_data = await zerodha_market_data_service.get_nifty50_cached_data()
        
        return {
            "status": "success",
            "data": cached_data,
            "stocks_count": len(cached_data),
            "timestamp": datetime.now(),
            "data_type": "cached_ohlc"
        }
        
    except Exception as e:
        logger.error("Failed to get cached NIFTY 50 data", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get cached NIFTY 50 data: {str(e)}"
        )

@router.get("/market-data/test")
async def test_market_data(symbols: Optional[str] = Query(None, description="Comma-separated symbols to test")):
    """Test Zerodha market data functionality"""
    try:
        test_symbols = None
        if symbols:
            test_symbols = [s.strip().upper() for s in symbols.split(",")]
        
        test_results = await zerodha_integration.test_market_data(test_symbols)
        
        return {
            "status": "success",
            "test_results": test_results,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
            "ZerodhaAPI", "test_market_data"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Market data test failed: {str(e)}"
        )

@router.get("/market-data/status")
async def get_market_data_status():
    """Get market data service status"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            return {
                "status": "not_available",
                "message": "Zerodha client not initialized",
                "timestamp": datetime.now()
            }
        
        # Get market status
        from app.services.zerodha_market_data import zerodha_market_data_service
        market_status = await zerodha_market_data_service.get_market_status()
        service_info = await zerodha_market_data_service.get_service_info()
        
        return {
            "status": "success",
            "market_status": market_status,
            "service_info": service_info,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get market data status", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve market data status"
        )

@router.get("/orders/test")
async def test_order_management():
    """Test Zerodha order management functionality (paper trading only)"""
    try:
        test_results = await zerodha_integration.test_order_management()
        
        return {
            "status": "success",
            "test_results": test_results,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
            "ZerodhaAPI", "test_order_management"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Order management test failed: {str(e)}"
        )

@router.get("/orders/statistics")
async def get_order_statistics():
    """Get order management statistics"""
    try:
        order_manager = get_zerodha_order_manager()
        
        if not order_manager:
            return {
                "status": "not_available",
                "message": "Order manager not initialized",
                "timestamp": datetime.now()
            }
        
        stats = order_manager.get_order_statistics()
        
        return {
            "status": "success",
            "statistics": stats,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get order statistics", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve order statistics"
        )

@router.post("/orders/sync")
async def sync_orders():
    """Synchronize orders with Zerodha"""
    try:
        order_manager = get_zerodha_order_manager()
        
        if not order_manager:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order manager not available"
            )
        
        sync_result = await order_manager.sync_orders()
        
        log_trading_event(
            logger, "ORDERS_SYNCED",
            "SYSTEM", sync_result
        )
        
        return {
            "status": "success",
            "sync_result": sync_result,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.TRADING, ErrorSeverity.MEDIUM,
            "ZerodhaAPI", "sync_orders"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Order synchronization failed: {str(e)}"
        )

@router.get("/instruments")
async def get_instruments():
    """Get available instruments from Zerodha"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha client not available"
            )
        
        instruments = await zerodha_client.get_instruments()
        
        # Convert to list for JSON response
        instruments_list = []
        for symbol, instrument in instruments.items():
            instruments_list.append({
                "symbol": symbol,
                "instrument_token": instrument.instrument_token,
                "name": instrument.name,
                "last_price": instrument.last_price,
                "tick_size": instrument.tick_size,
                "lot_size": instrument.lot_size
            })
        
        return {
            "status": "success",
            "instruments": instruments_list,
            "count": len(instruments_list),
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get instruments", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve instruments: {str(e)}"
        )

@router.get("/positions")
async def get_positions():
    """Get current positions from Zerodha"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha client not available"
            )
        
        positions = await zerodha_client.get_positions()
        
        return {
            "status": "success",
            "positions": positions,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get positions", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve positions: {str(e)}"
        )

@router.get("/holdings")
async def get_holdings():
    """Get portfolio holdings from Zerodha"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha client not available"
            )
        
        holdings = await zerodha_client.get_holdings()
        
        return {
            "status": "success",
            "holdings": holdings,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get holdings", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve holdings: {str(e)}"
        )

@router.post("/sync")
async def sync_all_data():
    """Synchronize all data with Zerodha"""
    try:
        sync_results = await zerodha_integration.sync_all_data()
        
        return {
            "status": "success",
            "sync_results": sync_results,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.EXTERNAL_API, ErrorSeverity.MEDIUM,
            "ZerodhaAPI", "sync_all_data"
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Data synchronization failed: {str(e)}"
        )

@router.post("/validate-session")
async def validate_session():
    """Validate Zerodha API session"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha client not available"
            )
        
        is_valid = await zerodha_client.validate_session()
        
        return {
            "status": "success",
            "session_valid": is_valid,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to validate session", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Session validation failed: {str(e)}"
        )

@router.get("/connection-info")
async def get_connection_info():
    """Get Zerodha connection information"""
    try:
        zerodha_client = get_zerodha_client()
        
        if not zerodha_client:
            return {
                "status": "not_available",
                "message": "Zerodha client not initialized",
                "timestamp": datetime.now()
            }
        
        connection_info = zerodha_client.get_connection_status()
        
        return {
            "status": "success",
            "connection_info": connection_info,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get connection info", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve connection information"
        )

@router.get("/login-url")
async def get_login_url():
    """Generate Zerodha login URL for OAuth flow"""
    try:
        if not settings.ZERODHA_API_KEY:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Zerodha API key not configured"
            )
        
        # Create KiteConnect instance for login URL generation
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=settings.ZERODHA_API_KEY)
        
        # Generate login URL with callback
        login_url = kite.login_url()
        
        logger.info("Generated Zerodha login URL")
        
        return {
            "status": "success",
            "login_url": login_url,
            "message": "Visit this URL to authenticate with Zerodha",
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to generate login URL", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate login URL: {str(e)}"
        )

@router.get("/callback")
async def zerodha_callback(request_token: str = Query(...), action: str = Query(...)):
    """Handle Zerodha OAuth callback and generate access token"""
    try:
        logger.info("Zerodha OAuth callback received", 
                   request_token=request_token[:8] + "...", 
                   action=action)
        
        # Validate action parameter
        if action != "login":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid action parameter. Expected 'login'"
            )
        
        # Validate required configuration
        if not settings.ZERODHA_API_KEY or not settings.ZERODHA_API_SECRET:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Zerodha API credentials not properly configured"
            )
        
        # Generate session using request_token
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=settings.ZERODHA_API_KEY)
        
        # Generate access token
        data = kite.generate_session(request_token, api_secret=settings.ZERODHA_API_SECRET)
        access_token = data["access_token"]
        user_id = data["user_id"]
        
        # Update environment variables and restart integration
        success = await _update_zerodha_credentials(access_token, user_id)
        
        if success:
            # Log successful authentication
            log_trading_event(
                logger, "ZERODHA_AUTH_SUCCESS",
                "SYSTEM", {
                    "user_id": user_id,
                    "auth_method": "oauth_callback"
                }
            )
            
            return {
                "status": "success",
                "message": "Authentication successful! Zerodha integration is now active.",
                "user_id": user_id,
                "redirect": "/",  # Redirect to app's main page
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to update credentials and initialize integration"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        await error_recovery_manager.handle_error(
            e, ErrorCategory.EXTERNAL_API, ErrorSeverity.HIGH,
            "ZerodhaAPI", "oauth_callback",
            {"request_token": request_token[:8] + "...", "action": action}
        )
        
        logger.error("OAuth callback failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Authentication failed: {str(e)}"
        )

@router.post("/logout")
async def zerodha_logout():
    """Logout from Zerodha and clear stored credentials"""
    try:
        # Clear credentials from environment
        success = await _clear_zerodha_credentials()
        
        if success:
            # Cleanup integration
            await zerodha_integration.cleanup()
            
            log_trading_event(
                logger, "ZERODHA_LOGOUT",
                "SYSTEM", {"logout_method": "api_endpoint"}
            )
            
            return {
                "status": "success",
                "message": "Successfully logged out from Zerodha",
                "timestamp": datetime.now()
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to clear credentials"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Logout failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Logout failed: {str(e)}"
        )

# Helper functions for credential management
async def _update_zerodha_credentials(access_token: str, user_id: str) -> bool:
    """Update Zerodha credentials in environment and reinitialize integration"""
    try:
        # Update environment variables in memory
        os.environ["ZERODHA_ACCESS_TOKEN"] = access_token
        os.environ["ZERODHA_USER_ID"] = user_id
        os.environ["ZERODHA_ENABLED"] = "True"
        
        # Update settings object
        settings.ZERODHA_ACCESS_TOKEN = access_token
        settings.ZERODHA_USER_ID = user_id
        settings.ZERODHA_ENABLED = True
        
        # Update .env file for persistence
        await _update_env_file({
            "ZERODHA_ACCESS_TOKEN": access_token,
            "ZERODHA_USER_ID": user_id,
            "ZERODHA_ENABLED": "True"
        })
        
        # Reinitialize Zerodha integration with new credentials
        await zerodha_integration.cleanup()  # Clean up existing connections
        success = await zerodha_integration.initialize()
        
        if success:
            logger.info("Zerodha credentials updated and integration reinitialized",
                       user_id=user_id)
            return True
        else:
            logger.error("Failed to reinitialize Zerodha integration after credential update")
            return False
    
    except Exception as e:
        logger.error("Failed to update Zerodha credentials", error=str(e))
        return False

async def _clear_zerodha_credentials() -> bool:
    """Clear Zerodha credentials from environment"""
    try:
        # Clear environment variables
        os.environ["ZERODHA_ACCESS_TOKEN"] = ""
        os.environ["ZERODHA_ENABLED"] = "False"
        
        # Update settings object
        settings.ZERODHA_ACCESS_TOKEN = ""
        settings.ZERODHA_ENABLED = False
        
        # Update .env file
        await _update_env_file({
            "ZERODHA_ACCESS_TOKEN": "",
            "ZERODHA_ENABLED": "False"
        })
        
        logger.info("Zerodha credentials cleared")
        return True
    
    except Exception as e:
        logger.error("Failed to clear Zerodha credentials", error=str(e))
        return False

async def _update_env_file(updates: Dict[str, str]) -> None:
    """Update .env file with new values"""
    try:
        env_file_path = Path(".env")
        
        if not env_file_path.exists():
            logger.warning(".env file not found, creating new one")
            env_lines = []
        else:
            # Read existing .env file
            with open(env_file_path, 'r') as f:
                env_lines = f.readlines()
        
        # Update or add new values
        updated_lines = []
        updated_keys = set()
        
        for line in env_lines:
            line = line.strip()
            if '=' in line and not line.startswith('#'):
                key = line.split('=')[0]
                if key in updates:
                    updated_lines.append(f"{key}={updates[key]}\n")
                    updated_keys.add(key)
                else:
                    updated_lines.append(line + "\n")
            else:
                updated_lines.append(line + "\n")
        
        # Add new keys that weren't found in existing file
        for key, value in updates.items():
            if key not in updated_keys:
                updated_lines.append(f"{key}={value}\n")
        
        # Write updated content back to file
        with open(env_file_path, 'w') as f:
            f.writelines(updated_lines)
        
        logger.info("Updated .env file", updated_keys=list(updates.keys()))
    
    except Exception as e:
        logger.error("Failed to update .env file", error=str(e))
        raise
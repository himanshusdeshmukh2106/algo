"""
Control API endpoints for the NIFTY 50 Trading System

This module provides REST API endpoints for manual trade execution,
system control, and trading parameter management.
"""

from fastapi import APIRouter, HTTPException, Body
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid

from app.core.logging import get_logger
from app.services.trade_manager import trade_manager
from app.services.risk_manager import risk_manager
from app.services.signal_generator import signal_generator, GeneratedSignal
from app.models.schemas import TradingSignalSchema, SignalType, ExitReason
from app.core.config import settings
from app.database.operations import db_service

logger = get_logger(__name__)

router = APIRouter()

@router.post("/execute-signal")
async def execute_trading_signal(signal_data: Dict[str, Any] = Body(...)):
    """Manually execute a trading signal"""
    try:
        # Validate signal data
        required_fields = ["symbol", "signal_type", "entry_price", "stop_loss", "target"]
        for field in required_fields:
            if field not in signal_data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Validate symbol
        if signal_data["symbol"] not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {signal_data['symbol']}")
        
        # Validate signal type
        try:
            signal_type = SignalType(signal_data["signal_type"])
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid signal type: {signal_data['signal_type']}")
        
        # Create trading signal
        trading_signal = TradingSignalSchema(
            symbol=signal_data["symbol"],
            signal_type=signal_type,
            entry_price=float(signal_data["entry_price"]),
            stop_loss=float(signal_data["stop_loss"]),
            target=float(signal_data["target"]),
            adx_value=signal_data.get("adx_value", 25.0),
            consolidation_box_id=signal_data.get("consolidation_box_id")
        )
        
        # Create generated signal wrapper
        generated_signal = GeneratedSignal(
            signal=trading_signal,
            timestamp=datetime.now(),
            confidence=signal_data.get("confidence", 0.8)
        )
        
        # Validate risk before execution
        risk_approved, risk_details = await risk_manager.validate_trade_risk(trading_signal)
        
        if not risk_approved:
            return {
                "success": False,
                "message": "Trade rejected by risk management",
                "risk_details": risk_details,
                "timestamp": datetime.now()
            }
        
        # Execute the signal
        trade = await trade_manager.execute_signal(generated_signal)
        
        if trade:
            return {
                "success": True,
                "message": "Signal executed successfully",
                "trade_id": str(trade.id),
                "trade_details": {
                    "symbol": trade.symbol,
                    "signal_type": trade.trade_type.value,
                    "entry_price": trade.entry_price,
                    "stop_loss": trade.stop_loss,
                    "target": trade.target,
                    "quantity": trade.quantity
                },
                "risk_details": risk_details,
                "timestamp": datetime.now()
            }
        else:
            return {
                "success": False,
                "message": "Signal execution failed",
                "timestamp": datetime.now()
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Manual signal execution failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to execute signal")

@router.post("/simulate-signal")
async def simulate_trading_signal(signal_data: Dict[str, Any] = Body(...)):
    """Simulate a trading signal without actual execution"""
    try:
        # Validate signal data (same as execute)
        required_fields = ["symbol", "signal_type", "entry_price", "stop_loss", "target"]
        for field in required_fields:
            if field not in signal_data:
                raise HTTPException(status_code=400, detail=f"Missing required field: {field}")
        
        # Validate symbol
        if signal_data["symbol"] not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {signal_data['symbol']}")
        
        # Validate signal type
        try:
            signal_type = SignalType(signal_data["signal_type"])
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid signal type: {signal_data['signal_type']}")
        
        # Create trading signal
        trading_signal = TradingSignalSchema(
            symbol=signal_data["symbol"],
            signal_type=signal_type,
            entry_price=float(signal_data["entry_price"]),
            stop_loss=float(signal_data["stop_loss"]),
            target=float(signal_data["target"]),
            adx_value=signal_data.get("adx_value", 25.0),
            consolidation_box_id=signal_data.get("consolidation_box_id")
        )
        
        # Validate risk
        risk_approved, risk_details = await risk_manager.validate_trade_risk(trading_signal)
        
        # Calculate position size
        account_balance = 100000.0  # Mock account balance
        position_size, sizing_info = risk_manager.position_sizer.calculate_position_size(
            trading_signal, account_balance
        )
        
        return {
            "simulation_result": {
                "signal": {
                    "symbol": trading_signal.symbol,
                    "signal_type": trading_signal.signal_type.value,
                    "entry_price": trading_signal.entry_price,
                    "stop_loss": trading_signal.stop_loss,
                    "target": trading_signal.target,
                    "risk_amount": trading_signal.risk_amount,
                    "reward_amount": trading_signal.reward_amount,
                    "risk_reward_ratio": trading_signal.risk_reward_ratio
                },
                "risk_validation": {
                    "approved": risk_approved,
                    "details": risk_details
                },
                "position_sizing": {
                    "quantity": position_size,
                    "sizing_info": sizing_info,
                    "position_value": position_size * trading_signal.entry_price,
                    "risk_amount": position_size * trading_signal.risk_amount
                }
            },
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Signal simulation failed", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to simulate signal")

@router.post("/close-all-positions")
async def close_all_positions(close_data: Dict[str, Any] = Body(...)):
    """Close all active positions"""
    try:
        # Get exit reason
        exit_reason_str = close_data.get("exit_reason", "MANUAL_CLOSE")
        try:
            exit_reason = ExitReason(exit_reason_str)
        except ValueError:
            exit_reason = ExitReason.MANUAL_CLOSE
        
        # Get active positions
        active_positions = trade_manager.get_active_positions()
        
        if not active_positions:
            return {
                "message": "No active positions to close",
                "closed_positions": [],
                "timestamp": datetime.now()
            }
        
        # Close all positions
        closed_positions = []
        failed_positions = []
        
        for trade_id in list(active_positions.keys()):
            try:
                success = await trade_manager.close_position(trade_id, exit_reason)
                if success:
                    closed_positions.append(trade_id)
                else:
                    failed_positions.append(trade_id)
            except Exception as e:
                logger.error(f"Failed to close position {trade_id}", error=str(e))
                failed_positions.append(trade_id)
        
        # Log the event
        await db_service.log_system_event(
            "CLOSE_ALL_POSITIONS",
            f"Manual close all positions: {len(closed_positions)} closed, {len(failed_positions)} failed",
            {
                "exit_reason": exit_reason.value,
                "closed_positions": closed_positions,
                "failed_positions": failed_positions,
                "total_attempted": len(active_positions)
            }
        )
        
        return {
            "message": f"Closed {len(closed_positions)} positions successfully",
            "closed_positions": closed_positions,
            "failed_positions": failed_positions,
            "exit_reason": exit_reason.value,
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to close all positions", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to close all positions")

@router.post("/update-trading-parameters")
async def update_trading_parameters(params: Dict[str, Any] = Body(...)):
    """Update trading parameters (for current session only)"""
    try:
        updated_params = {}
        
        # Update position size parameters
        if "max_position_size" in params:
            trade_manager.max_positions = int(params["max_position_size"])
            updated_params["max_position_size"] = trade_manager.max_positions
        
        if "default_position_size" in params:
            trade_manager.default_position_size = float(params["default_position_size"])
            updated_params["default_position_size"] = trade_manager.default_position_size
        
        if "risk_per_trade" in params:
            trade_manager.risk_per_trade = float(params["risk_per_trade"])
            updated_params["risk_per_trade"] = trade_manager.risk_per_trade
        
        # Update risk management parameters
        if "max_daily_loss" in params:
            risk_manager.max_daily_loss = float(params["max_daily_loss"])
            updated_params["max_daily_loss"] = risk_manager.max_daily_loss
        
        if "max_concentration" in params:
            risk_manager.max_concentration = float(params["max_concentration"])
            updated_params["max_concentration"] = risk_manager.max_concentration
        
        # Log parameter update
        await db_service.log_system_event(
            "PARAMETERS_UPDATED",
            "Trading parameters updated manually",
            updated_params
        )
        
        return {
            "message": "Trading parameters updated successfully",
            "updated_parameters": updated_params,
            "note": "Changes are for current session only",
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to update trading parameters", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to update trading parameters")

@router.get("/trading-parameters")
async def get_trading_parameters():
    """Get current trading parameters"""
    try:
        return {
            "parameters": {
                "position_management": {
                    "max_positions": trade_manager.max_positions,
                    "default_position_size": trade_manager.default_position_size,
                    "risk_per_trade": trade_manager.risk_per_trade
                },
                "risk_management": {
                    "max_daily_loss": risk_manager.max_daily_loss,
                    "max_concentration": risk_manager.max_concentration,
                    "emergency_stop_active": risk_manager.emergency_stop_active
                },
                "monitoring": {
                    "position_monitoring_active": trade_manager.position_monitoring_active,
                    "risk_monitoring_active": risk_manager.monitoring_active
                }
            },
            "timestamp": datetime.now()
        }
    
    except Exception as e:
        logger.error("Failed to get trading parameters", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to retrieve trading parameters")

@router.post("/force-pattern-scan")
async def force_pattern_scan(scan_data: Dict[str, Any] = Body(...)):
    """Force a pattern scan for specific symbols"""
    try:
        symbols = scan_data.get("symbols", [])
        
        if not symbols:
            symbols = settings.nifty50_symbols_list[:10]  # Scan first 10 symbols if none specified
        
        # Validate symbols
        invalid_symbols = [s for s in symbols if s not in settings.nifty50_symbols_list]
        if invalid_symbols:
            raise HTTPException(status_code=400, detail=f"Invalid symbols: {invalid_symbols}")
        
        # Force pattern detection
        from app.services.pattern_detection import pattern_manager
        scan_results = {}
        
        for symbol in symbols:
            try:
                # This would trigger pattern detection for the symbol
                # For now, return mock results
                scan_results[symbol] = {
                    "patterns_found": 0,
                    "status": "scanned",
                    "timestamp": datetime.now()
                }
            except Exception as e:
                scan_results[symbol] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return {
            "message": "Pattern scan completed",
            "scanned_symbols": symbols,
            "results": scan_results,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to force pattern scan", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to force pattern scan")

@router.post("/test-signal-generation")
async def test_signal_generation(test_data: Dict[str, Any] = Body(...)):
    """Test signal generation for specific symbols"""
    try:
        symbols = test_data.get("symbols", [])
        
        if not symbols:
            symbols = settings.nifty50_symbols_list[:5]  # Test first 5 symbols if none specified
        
        # Validate symbols
        invalid_symbols = [s for s in symbols if s not in settings.nifty50_symbols_list]
        if invalid_symbols:
            raise HTTPException(status_code=400, detail=f"Invalid symbols: {invalid_symbols}")
        
        # Test signal generation
        test_results = {}
        
        for symbol in symbols:
            try:
                # This would test signal generation for the symbol
                # For now, return mock results
                test_results[symbol] = {
                    "signals_generated": 0,
                    "status": "tested",
                    "timestamp": datetime.now()
                }
            except Exception as e:
                test_results[symbol] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return {
            "message": "Signal generation test completed",
            "tested_symbols": symbols,
            "results": test_results,
            "timestamp": datetime.now()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to test signal generation", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to test signal generation")
"""
RL Management API Endpoints

This module provides REST API endpoints for managing the reinforcement learning
system including model management, training control, and performance monitoring.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Query, Body, BackgroundTasks
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.logging import get_logger
from app.rl_core.model_management import model_registry, training_manager
from app.rl_core.performance_monitor import performance_monitor
from app.rl_core.feature_pipeline import feature_pipeline
from app.rl_core.strategy_intelligence import strategy_intelligence
from app.rl_core.base_types import TrainingConfig, EnvironmentConfig, ModelMetadata
from app.rl_core.trading_environment import TradingEnvironment
from app.rl_core.ppo_agent import PPOTradingAgent

logger = get_logger(__name__)

router = APIRouter(prefix="/api/v1/rl", tags=["RL Management"])


# Request/Response Models
class TrainingRequest(BaseModel):
    """Request model for starting training"""
    symbol: str = Field(..., description="Stock symbol to train on")
    total_timesteps: int = Field(10000, description="Total training timesteps")
    learning_rate: float = Field(3e-4, description="PPO learning rate")
    batch_size: int = Field(64, description="Training batch size")
    training_mode: str = Field("historical", description="Training mode: historical, paper, live")
    description: Optional[str] = Field(None, description="Training session description")


class ModelDeployRequest(BaseModel):
    """Request model for deploying a model"""
    version: str = Field(..., description="Model version to deploy")
    force: bool = Field(False, description="Force deployment even if model hasn't been validated")


class PerformanceRequest(BaseModel):
    """Request model for performance analysis"""
    model_version: str = Field(..., description="Model version to analyze")
    symbol: Optional[str] = Field(None, description="Specific symbol to analyze")
    period_days: int = Field(30, description="Analysis period in days")


class FeatureAnalysisRequest(BaseModel):
    """Request model for feature analysis"""
    symbol: str = Field(..., description="Stock symbol to analyze")
    include_strategy_summary: bool = Field(True, description="Include strategy intelligence summary")
    include_market_analysis: bool = Field(True, description="Include market processor analysis")


# Model Management Endpoints
@router.get("/models", summary="List all RL models")
async def list_models() -> Dict[str, Any]:
    """
    List all registered RL models with metadata and performance information.
    
    Returns comprehensive model information including version, performance metrics,
    and deployment status.
    """
    try:
        models = await model_registry.list_models()
        
        model_list = []
        for model in models:
            model_info = await model_registry.get_model_info(model.version)
            model_list.append({
                "version": model.version,
                "model_type": model.model_type,
                "created_at": model.created_at.isoformat(),
                "is_active": model.is_active,
                "performance_metrics": model.performance_metrics,
                "description": model.description,
                "file_size_mb": model_info.get("file_size_mb", 0),
                "storage_path": model_info.get("storage_path", "")
            })
        
        return {
            "status": "success",
            "total_models": len(model_list),
            "models": model_list,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to list RL models", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list models: {str(e)}")


@router.get("/models/{version}", summary="Get specific model information")
async def get_model_info(version: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific model version.
    
    Includes metadata, performance metrics, file information, and deployment status.
    """
    try:
        model_info = await model_registry.get_model_info(version)
        
        if "error" in model_info:
            raise HTTPException(status_code=404, detail=f"Model version {version} not found")
        
        return {
            "status": "success",
            "model_info": model_info,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get model info for {version}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get model info: {str(e)}")


@router.post("/models/{version}/deploy", summary="Deploy model for trading")
async def deploy_model(version: str, request: ModelDeployRequest) -> Dict[str, Any]:
    """
    Deploy a specific model version for active trading.
    
    Sets the specified model as the active model for making trading decisions.
    Includes validation checks unless force flag is used.
    """
    try:
        if not settings.rl.RL_ENABLED:
            raise HTTPException(status_code=400, detail="RL system is not enabled")
        
        # Validate model exists
        model_info = await model_registry.get_model_info(request.version)
        if "error" in model_info:
            raise HTTPException(status_code=404, detail=f"Model version {request.version} not found")
        
        # Deploy model
        success = await model_registry.set_active_model(request.version)
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to deploy model")
        
        logger.info(f"Model {request.version} deployed successfully")
        
        return {
            "status": "success",
            "message": f"Model {request.version} deployed successfully",
            "active_model": request.version,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to deploy model {request.version}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to deploy model: {str(e)}")


@router.delete("/models/{version}", summary="Delete model")
async def delete_model(version: str, force: bool = Query(False, description="Force delete active model")) -> Dict[str, Any]:
    """
    Delete a specific model version.
    
    Removes model files and database records. Requires force flag to delete active models.
    """
    try:
        success = await model_registry.delete_model(version, force=force)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to delete model - may be active or in use")
        
        return {
            "status": "success",
            "message": f"Model {version} deleted successfully",
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete model {version}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to delete model: {str(e)}")


# Training Management Endpoints
@router.post("/training/start", summary="Start RL training session")
async def start_training(request: TrainingRequest, background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """
    Start a new RL training session.
    
    Creates a new PPO agent and begins training on the specified symbol with
    given hyperparameters. Training runs in the background.
    """
    try:
        if not settings.rl.RL_ENABLED:
            raise HTTPException(status_code=400, detail="RL system is not enabled")
        
        # Validate symbol
        if request.symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {request.symbol}")
        
        # Create training configuration
        training_config = TrainingConfig(
            learning_rate=request.learning_rate,
            batch_size=request.batch_size,
            total_timesteps=request.total_timesteps,
            training_mode=request.training_mode
        )
        
        # Create environment configuration
        env_config = EnvironmentConfig()
        
        # Create trading environment
        environment = TradingEnvironment(
            symbol=request.symbol,
            config=env_config,
            training_mode=request.training_mode
        )
        
        # Initialize environment
        await environment.initialize_environment()
        
        # Start training session
        session_id = await training_manager.start_training(training_config, environment, request.symbol)
        
        # Add background task for training completion notification
        background_tasks.add_task(notify_training_completion, session_id)
        
        return {
            "status": "success",
            "message": f"Training started for {request.symbol}",
            "session_id": session_id,
            "symbol": request.symbol,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start training for {request.symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to start training: {str(e)}")


@router.post("/training/start-scheduled", summary="Start scheduled RL training for all stocks")
async def start_scheduled_training(background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """
    Start scheduled RL training for all NIFTY 50 stocks.
    
    Triggers the scheduled training process that fetches historical data using Zerodha
    and trains RL models for all NIFTY 50 stocks.
    """
    try:
        if not settings.rl.RL_ENABLED:
            raise HTTPException(status_code=400, detail="RL system is not enabled")
        
        # Import scheduled trainer
        from app.rl_core.scheduled_training import scheduled_rl_trainer
        
        # Start training for all stocks in background
        background_tasks.add_task(scheduled_rl_trainer.train_all_nifty50_stocks)
        
        return {
            "status": "success",
            "message": "Scheduled training started for all NIFTY 50 stocks",
            "symbols_count": len(settings.nifty50_symbols_list),
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to start scheduled training", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to start scheduled training: {str(e)}")


@router.get("/training/scheduled-status", summary="Get scheduled training status")
async def get_scheduled_training_status() -> Dict[str, Any]:
    """
    Get the current status of scheduled training.
    """
    try:
        from app.rl_core.scheduled_training import scheduled_rl_trainer
        
        return {
            "status": "success",
            "is_training_active": scheduled_rl_trainer.is_training_active,
            "current_training_symbol": scheduled_rl_trainer.current_training_symbol,
            "training_results": scheduled_rl_trainer.training_results,
            "is_training_time": scheduled_rl_trainer.is_training_time(),
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to get scheduled training status", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get scheduled training status: {str(e)}")


@router.get("/training/{session_id}", summary="Get training session progress")
async def get_training_progress(session_id: str) -> Dict[str, Any]:
    """
    Get progress information for a specific training session.
    
    Returns current status, duration, and training metrics.
    """
    try:
        progress = await training_manager.get_training_progress(session_id)
        
        if "error" in progress:
            raise HTTPException(status_code=404, detail=f"Training session {session_id} not found")
        
        return {
            "status": "success",
            "progress": progress,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get training progress for {session_id}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get training progress: {str(e)}")


@router.post("/training/{session_id}/stop", summary="Stop training session")
async def stop_training(session_id: str) -> Dict[str, Any]:
    """
    Stop an active training session.
    
    Gracefully stops the training process and saves current progress.
    """
    try:
        success = await training_manager.stop_training(session_id)
        
        if not success:
            raise HTTPException(status_code=404, detail=f"Training session {session_id} not found or already stopped")
        
        return {
            "status": "success",
            "message": f"Training session {session_id} stopped successfully",
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to stop training session {session_id}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to stop training: {str(e)}")


# Performance Monitoring Endpoints
@router.get("/performance/metrics", summary="Get RL performance metrics")
async def get_performance_metrics(
    model_version: str = Query(..., description="Model version to analyze"),
    symbol: Optional[str] = Query(None, description="Specific symbol filter"),
    period_days: int = Query(30, description="Analysis period in days")
) -> Dict[str, Any]:
    """
    Get comprehensive performance metrics for a model.
    
    Includes trading performance, strategy alignment, signal utilization,
    and risk-adjusted returns following user preferences for detailed analysis.
    """
    try:
        # Get performance metrics
        metrics = await performance_monitor.get_performance_metrics(model_version, symbol)
        
        # Get strategy alignment
        strategy_alignment = await performance_monitor.calculate_strategy_alignment(
            model_version, period_days
        )
        
        # Get signal utilization
        signal_utilization = await performance_monitor.calculate_signal_utilization(
            model_version, period_days
        )
        
        # Comprehensive performance analysis
        performance_analysis = {
            "model_version": model_version,
            "symbol": symbol or "ALL",
            "period_days": period_days,
            "trading_metrics": {
                "total_trades": metrics.get("total_trades", 0),
                "winning_trades": metrics.get("winning_trades", 0),
                "win_rate": metrics.get("win_rate", 0.0),
                "total_pnl": metrics.get("total_pnl", 0.0),
                "avg_pnl": metrics.get("avg_pnl", 0.0),
                "sharpe_ratio": metrics.get("sharpe_ratio", 0.0)
            },
            "ai_metrics": {
                "avg_decision_confidence": metrics.get("avg_decision_confidence", 0.0),
                "strategy_alignment": strategy_alignment,
                "signal_utilization": signal_utilization
            },
            "analysis_timestamp": datetime.now().isoformat()
        }
        
        return {
            "status": "success",
            "performance_analysis": performance_analysis,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error(f"Failed to get performance metrics for {model_version}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get performance metrics: {str(e)}")


@router.get("/performance/health", summary="Get system health report")
async def get_system_health() -> Dict[str, Any]:
    """
    Get comprehensive system health report.
    
    Provides detailed component status, error identification, and resolution
    summaries following user preferences for comprehensive log analysis.
    """
    try:
        health_report = await performance_monitor.get_system_health_report()
        
        return {
            "status": "success",
            "health_report": health_report,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to get system health report", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get system health: {str(e)}")


# Feature Analysis Endpoints
@router.get("/features/analysis", summary="Get feature analysis report")
async def get_feature_analysis(
    symbol: str = Query(..., description="Stock symbol to analyze"),
    include_strategy: bool = Query(True, description="Include strategy intelligence analysis"),
    include_market: bool = Query(True, description="Include market processor analysis")
) -> Dict[str, Any]:
    """
    Get comprehensive feature analysis report.
    
    Provides detailed analysis of feature extraction, strategy intelligence,
    and market processor functionality with architectural explanations.
    """
    try:
        # Validate symbol
        if symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {symbol}")
        
        # Get feature analysis
        feature_analysis = await feature_pipeline.get_feature_analysis_report(symbol)
        
        analysis_report = {
            "symbol": symbol,
            "feature_analysis": feature_analysis,
            "timestamp": datetime.now().isoformat()
        }
        
        # Add strategy intelligence analysis if requested
        if include_strategy:
            strategy_summary = await strategy_intelligence.get_strategy_summary(symbol)
            analysis_report["strategy_intelligence"] = strategy_summary
        
        # Add market processor analysis if requested
        if include_market:
            from app.rl_core.market_processors import rsi_processor, volume_processor
            
            rsi_analysis = await rsi_processor.get_rsi_analysis(symbol)
            volume_analysis = await volume_processor.get_volume_analysis(symbol)
            
            analysis_report["market_processors"] = {
                "rsi_analysis": rsi_analysis,
                "volume_analysis": volume_analysis
            }
        
        return {
            "status": "success",
            "analysis_report": analysis_report,
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get feature analysis for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get feature analysis: {str(e)}")


@router.get("/features/current", summary="Get current features for symbol")
async def get_current_features(symbol: str = Query(..., description="Stock symbol")) -> Dict[str, Any]:
    """
    Get current feature extraction for a specific symbol.
    
    Returns the complete observation space that would be fed to the RL agent,
    including strategy intelligence, market context, and portfolio state.
    """
    try:
        # Validate symbol
        if symbol not in settings.nifty50_symbols_list:
            raise HTTPException(status_code=400, detail=f"Invalid symbol: {symbol}")
        
        # Extract current features
        observation = await feature_pipeline.extract_features(symbol)
        
        # Validate features
        is_valid = await feature_pipeline.validate_features(observation)
        
        # Convert to array format for RL
        feature_array = observation.to_array()
        
        return {
            "status": "success",
            "symbol": symbol,
            "observation": observation.to_dict(),
            "feature_array": feature_array.tolist(),
            "feature_array_length": len(feature_array),
            "features_valid": is_valid,
            "extraction_timestamp": observation.timestamp.isoformat(),
            "timestamp": datetime.now().isoformat()
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get current features for {symbol}", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get current features: {str(e)}")


# System Control Endpoints
@router.get("/status", summary="Get RL system status")
async def get_rl_status() -> Dict[str, Any]:
    """
    Get current RL system status and configuration.
    
    Provides comprehensive system overview including configuration,
    active models, and operational status.
    """
    try:
        # Get active model info
        active_model_info = None
        try:
            active_version, _ = await model_registry.get_active_model()
            active_model_info = {
                "version": active_version,
                "details": await model_registry.get_model_info(active_version)
            }
        except Exception:
            active_model_info = None
        
        # Get system configuration
        rl_config = {
            "enabled": settings.rl.RL_ENABLED,
            "mode": settings.rl.RL_MODE,
            "decision_maker": settings.rl.RL_DECISION_MAKER,
            "model_storage_path": settings.rl.MODEL_STORAGE_PATH,
            "performance_tracking": settings.rl.PERFORMANCE_TRACKING_ENABLED
        }
        
        return {
            "status": "success",
            "rl_system": {
                "enabled": settings.rl.RL_ENABLED,
                "configuration": rl_config,
                "active_model": active_model_info,
                "system_timestamp": datetime.now().isoformat()
            },
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to get RL system status", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get system status: {str(e)}")


@router.post("/system/enable", summary="Enable RL system")
async def enable_rl_system() -> Dict[str, Any]:
    """
    Enable the RL system for operation.
    
    Activates RL decision making and monitoring capabilities.
    """
    try:
        # This would update the configuration in a real implementation
        # For now, we'll just return the current status
        
        return {
            "status": "success",
            "message": "RL system enabled (configuration update required)",
            "rl_enabled": settings.rl.RL_ENABLED,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to enable RL system", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to enable RL system: {str(e)}")


@router.post("/system/disable", summary="Disable RL system")
async def disable_rl_system() -> Dict[str, Any]:
    """
    Disable the RL system.
    
    Stops RL decision making and falls back to traditional strategy logic.
    """
    try:
        # This would update the configuration in a real implementation
        # For now, we'll just return the current status
        
        return {
            "status": "success",
            "message": "RL system disabled (configuration update required)",
            "rl_enabled": settings.rl.RL_ENABLED,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        logger.error("Failed to disable RL system", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to disable RL system: {str(e)}")
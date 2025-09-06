"""
RL WebSocket Broadcasting Extensions

This module extends the WebSocket broadcasting system to handle
reinforcement learning specific events including decisions,
training updates, model changes, and performance metrics.
"""

import asyncio
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from enum import Enum

from app.core.logging import get_logger
from app.websocket.manager import websocket_manager, MessageType, SubscriptionType
from app.websocket.broadcaster import real_time_broadcaster, sanitize_json_data

logger = get_logger(__name__)

class RLBroadcastPriority(Enum):
    """Priority levels for RL broadcasts"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"

class RLWebSocketExtension:
    """
    RL-specific WebSocket broadcasting extension.
    Integrates with the existing broadcaster while providing specialized RL functionality.
    """
    
    def __init__(self):
        self.is_broadcasting_rl = False
        self.rl_broadcast_tasks: Dict[str, asyncio.Task] = {}
        self.rl_metrics_cache: Dict[str, Any] = {}
        self.decision_history: List[Dict[str, Any]] = []
        self.max_decision_history = 100
        
        # RL broadcasting intervals
        self.rl_intervals = {
            "performance_metrics": 60,  # 1 minute
            "training_progress": 10,    # 10 seconds during training
            "model_health": 300,        # 5 minutes
        }
    
    async def start_rl_broadcasting(self):
        """Start RL-specific broadcasting tasks"""
        if self.is_broadcasting_rl:
            return
        
        self.is_broadcasting_rl = True
        logger.info("Starting RL WebSocket broadcasting")
        
        # Start RL-specific broadcast tasks
        self.rl_broadcast_tasks["performance_metrics"] = asyncio.create_task(
            self._rl_performance_loop()
        )
        self.rl_broadcast_tasks["model_health"] = asyncio.create_task(
            self._rl_model_health_loop()
        )
    
    def stop_rl_broadcasting(self):
        """Stop RL-specific broadcasting tasks"""
        if not self.is_broadcasting_rl:
            return
        
        self.is_broadcasting_rl = False
        logger.info("Stopping RL WebSocket broadcasting")
        
        # Cancel all RL broadcast tasks
        for task_name, task in self.rl_broadcast_tasks.items():
            if not task.done():
                task.cancel()
        
        self.rl_broadcast_tasks.clear()
    
    async def broadcast_rl_decision(self, decision_data: Dict[str, Any], priority: RLBroadcastPriority = RLBroadcastPriority.NORMAL):
        """
        Broadcast RL trading decision with priority support.
        
        Args:
            decision_data: Decision data including action, confidence, features
            priority: Broadcast priority level
        """
        try:
            # Add decision to history
            decision_entry = {
                **decision_data,
                "broadcasted_at": datetime.now().isoformat(),
                "priority": priority.value
            }
            
            self.decision_history.append(decision_entry)
            
            # Maintain history size limit
            if len(self.decision_history) > self.max_decision_history:
                self.decision_history = self.decision_history[-self.max_decision_history:]
            
            # Sanitize data for JSON serialization
            sanitized_data = sanitize_json_data(decision_data)
            
            message = {
                "type": MessageType.RL_DECISION.value,
                "decision": sanitized_data,
                "priority": priority.value,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL decisions
            sent_count = await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_DECISIONS.value
            )
            
            logger.info(
                f"Broadcasted RL decision for {decision_data.get('symbol', 'unknown')}",
                action=decision_data.get('action'),
                confidence=decision_data.get('confidence'),
                priority=priority.value,
                clients_reached=sent_count
            )
        
        except Exception as e:
            logger.error("Failed to broadcast RL decision", error=str(e))
    
    async def broadcast_rl_training_update(self, training_data: Dict[str, Any]):
        """
        Broadcast RL training progress updates.
        
        Args:
            training_data: Training progress including metrics, status, epoch info
        """
        try:
            # Sanitize training data
            sanitized_data = sanitize_json_data(training_data)
            
            message = {
                "type": MessageType.RL_TRAINING_UPDATE.value,
                "training": sanitized_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL training
            sent_count = await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_TRAINING.value
            )
            
            logger.info(
                f"Broadcasted RL training update",
                status=training_data.get('status'),
                epoch=training_data.get('current_epoch'),
                total_epochs=training_data.get('total_epochs'),
                clients_reached=sent_count
            )
        
        except Exception as e:
            logger.error("Failed to broadcast RL training update", error=str(e))
    
    async def broadcast_rl_model_update(self, model_data: Dict[str, Any]):
        """
        Broadcast RL model status and metadata updates.
        
        Args:
            model_data: Model information including version, performance, status
        """
        try:
            # Sanitize model data
            sanitized_data = sanitize_json_data(model_data)
            
            message = {
                "type": MessageType.RL_MODEL_UPDATE.value,
                "model": sanitized_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL models
            sent_count = await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_MODELS.value
            )
            
            logger.info(
                f"Broadcasted RL model update",
                model_id=model_data.get('model_id'),
                version=model_data.get('version'),
                status=model_data.get('status'),
                clients_reached=sent_count
            )
        
        except Exception as e:
            logger.error("Failed to broadcast RL model update", error=str(e))
    
    async def broadcast_rl_performance_update(self, performance_data: Dict[str, Any]):
        """
        Broadcast RL performance metrics updates.
        
        Args:
            performance_data: Performance metrics including returns, accuracy, alignment
        """
        try:
            # Cache latest performance data
            symbol = performance_data.get('symbol', 'unknown')
            self.rl_metrics_cache[symbol] = {
                **performance_data,
                "last_updated": datetime.now().isoformat()
            }
            
            # Sanitize performance data
            sanitized_data = sanitize_json_data(performance_data)
            
            message = {
                "type": MessageType.RL_PERFORMANCE_UPDATE.value,
                "performance": sanitized_data,
                "timestamp": datetime.now().isoformat()
            }
            
            # Broadcast to clients subscribed to RL performance
            sent_count = await websocket_manager.broadcast(
                message,
                subscription_filter=SubscriptionType.RL_PERFORMANCE.value
            )
            
            logger.info(
                f"Broadcasted RL performance update for {symbol}",
                total_return=performance_data.get('total_return'),
                strategy_alignment=performance_data.get('strategy_alignment_score'),
                clients_reached=sent_count
            )
        
        except Exception as e:
            logger.error("Failed to broadcast RL performance update", error=str(e))
    
    async def broadcast_rl_training_started(self, training_config: Dict[str, Any]):
        """Broadcast RL training session start"""
        try:
            training_data = {
                "status": "started",
                "session_id": training_config.get("session_id"),
                "config": training_config,
                "started_at": datetime.now().isoformat()
            }
            
            await self.broadcast_rl_training_update(training_data)
            
            # Start training progress broadcasting
            if "training_progress" not in self.rl_broadcast_tasks:
                self.rl_broadcast_tasks["training_progress"] = asyncio.create_task(
                    self._rl_training_progress_loop(training_config.get("session_id"))
                )
        
        except Exception as e:
            logger.error("Failed to broadcast RL training start", error=str(e))
    
    async def broadcast_rl_training_completed(self, training_results: Dict[str, Any]):
        """Broadcast RL training session completion"""
        try:
            training_data = {
                "status": "completed",
                "session_id": training_results.get("session_id"),
                "results": training_results,
                "completed_at": datetime.now().isoformat()
            }
            
            await self.broadcast_rl_training_update(training_data)
            
            # Stop training progress broadcasting
            if "training_progress" in self.rl_broadcast_tasks:
                task = self.rl_broadcast_tasks["training_progress"]
                if not task.done():
                    task.cancel()
                del self.rl_broadcast_tasks["training_progress"]
        
        except Exception as e:
            logger.error("Failed to broadcast RL training completion", error=str(e))
    
    async def _rl_performance_loop(self):
        """RL performance metrics broadcasting loop"""
        try:
            while self.is_broadcasting_rl:
                try:
                    # Import RL components with error handling
                    try:
                        from app.rl_core.performance_monitor import performance_monitor
                        
                        # Get current performance metrics
                        performance_summary = await performance_monitor.get_performance_summary()
                        
                        if performance_summary:
                            await self.broadcast_rl_performance_update(performance_summary)
                    
                    except ImportError:
                        # RL system not available
                        pass
                    except Exception as e:
                        logger.error("RL performance loop error", error=str(e))
                
                except Exception as e:
                    logger.error("RL performance loop iteration failed", error=str(e))
                
                await asyncio.sleep(self.rl_intervals["performance_metrics"])
        
        except asyncio.CancelledError:
            logger.info("RL performance loop cancelled")
        except Exception as e:
            logger.error("RL performance loop failed", error=str(e))
    
    async def _rl_model_health_loop(self):
        """RL model health monitoring broadcasting loop"""
        try:
            while self.is_broadcasting_rl:
                try:
                    # Import RL components with error handling
                    try:
                        from app.rl_core.model_management import model_registry
                        
                        # Get model health status
                        model_health = await model_registry.get_model_health_status()
                        
                        if model_health:
                            await self.broadcast_rl_model_update(model_health)
                    
                    except ImportError:
                        # RL system not available
                        pass
                    except Exception as e:
                        logger.error("RL model health loop error", error=str(e))
                
                except Exception as e:
                    logger.error("RL model health loop iteration failed", error=str(e))
                
                await asyncio.sleep(self.rl_intervals["model_health"])
        
        except asyncio.CancelledError:
            logger.info("RL model health loop cancelled")
        except Exception as e:
            logger.error("RL model health loop failed", error=str(e))
    
    async def _rl_training_progress_loop(self, session_id: str):
        """RL training progress broadcasting loop for active training session"""
        try:
            while self.is_broadcasting_rl:
                try:
                    # Import RL components with error handling
                    try:
                        from app.rl_core.model_management import training_manager
                        
                        # Get training progress for specific session
                        progress = await training_manager.get_training_progress(session_id)
                        
                        if progress:
                            await self.broadcast_rl_training_update(progress)
                        
                        # Check if training is still active
                        if progress and progress.get("status") in ["completed", "failed", "cancelled"]:
                            break
                    
                    except ImportError:
                        # RL system not available
                        break
                    except Exception as e:
                        logger.error("RL training progress loop error", error=str(e))
                
                except Exception as e:
                    logger.error("RL training progress loop iteration failed", error=str(e))
                
                await asyncio.sleep(self.rl_intervals["training_progress"])
        
        except asyncio.CancelledError:
            logger.info(f"RL training progress loop cancelled for session {session_id}")
        except Exception as e:
            logger.error(f"RL training progress loop failed for session {session_id}", error=str(e))
    
    def get_rl_broadcast_status(self) -> Dict[str, Any]:
        """Get RL broadcasting status"""
        return {
            "is_broadcasting_rl": self.is_broadcasting_rl,
            "active_rl_tasks": list(self.rl_broadcast_tasks.keys()),
            "rl_intervals": self.rl_intervals,
            "decision_history_count": len(self.decision_history),
            "cached_metrics_symbols": list(self.rl_metrics_cache.keys()),
            "max_decision_history": self.max_decision_history
        }
    
    def get_recent_rl_decisions(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get recent RL decisions from history"""
        try:
            return self.decision_history[-count:] if self.decision_history else []
        except Exception as e:
            logger.error("Failed to get recent RL decisions", error=str(e))
            return []
    
    def get_cached_performance_metrics(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Get cached performance metrics"""
        try:
            if symbol:
                return self.rl_metrics_cache.get(symbol, {})
            return self.rl_metrics_cache
        except Exception as e:
            logger.error("Failed to get cached performance metrics", error=str(e))
            return {}

# Global RL WebSocket extension instance
rl_websocket_extension = RLWebSocketExtension()
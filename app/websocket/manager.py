"""
WebSocket Manager for the NIFTY 50 Trading System

This module handles WebSocket connections for real-time communication
between the backend and frontend clients.
"""

import asyncio
import json
from typing import Dict, List, Set, Any, Optional
from datetime import datetime, timedelta
from fastapi import WebSocket, WebSocketDisconnect
from enum import Enum
import uuid

from app.core.logging import get_logger

logger = get_logger(__name__)

class MessageType(Enum):
    """WebSocket message types"""
    PRICE_UPDATE = "price_update"
    SIGNAL_ALERT = "signal_alert"
    TRADE_UPDATE = "trade_update"
    PATTERN_UPDATE = "pattern_update"
    SYSTEM_STATUS = "system_status"
    ERROR = "error"
    HEARTBEAT = "heartbeat"
    SUBSCRIPTION_CONFIRM = "subscription_confirm"
    CONNECTION_STATUS = "connection_status"
    # RL-specific message types
    RL_DECISION = "rl_decision"
    RL_TRAINING_UPDATE = "rl_training_update"
    RL_MODEL_UPDATE = "rl_model_update"
    RL_PERFORMANCE_UPDATE = "rl_performance_update"

class SubscriptionType(Enum):
    """Subscription types for filtering messages"""
    ALL = "all"
    PRICE_UPDATES = "price_updates"
    SIGNALS = "signals"
    TRADES = "trades"
    PATTERNS = "patterns"
    SYSTEM = "system"
    # RL-specific subscription types
    RL_DECISIONS = "rl_decisions"
    RL_TRAINING = "rl_training"
    RL_MODELS = "rl_models"
    RL_PERFORMANCE = "rl_performance"

class WebSocketConnection:
    """Represents a single WebSocket connection"""
    
    def __init__(self, websocket: WebSocket, client_id: str):
        self.websocket = websocket
        self.client_id = client_id
        self.connected_at = datetime.now()
        self.last_heartbeat = datetime.now()
        self.subscriptions: Set[str] = set()
        self.metadata: Dict[str, Any] = {}
        self.message_count = 0
        self.is_active = True
    
    async def send_message(self, message: Dict[str, Any]) -> bool:
        """Send a message to this connection"""
        try:
            if not self.is_active:
                return False
            
            # Add timestamp if not present
            if "timestamp" not in message:
                message["timestamp"] = datetime.now().isoformat()
            
            await self.websocket.send_text(json.dumps(message))
            self.message_count += 1
            return True
        
        except WebSocketDisconnect:
            self.is_active = False
            return False
        except Exception as e:
            logger.error(f"Failed to send message to {self.client_id}", error=str(e))
            self.is_active = False
            return False
    
    def update_heartbeat(self):
        """Update the last heartbeat timestamp"""
        self.last_heartbeat = datetime.now()
    
    def is_stale(self, timeout_minutes: int = 5) -> bool:
        """Check if connection is stale based on heartbeat"""
        return (datetime.now() - self.last_heartbeat).total_seconds() > (timeout_minutes * 60)
    
    def add_subscription(self, subscription_type: str):
        """Add a subscription type"""
        self.subscriptions.add(subscription_type)
    
    def remove_subscription(self, subscription_type: str):
        """Remove a subscription type"""
        self.subscriptions.discard(subscription_type)
    
    def has_subscription(self, subscription_type: str) -> bool:
        """Check if client has a specific subscription"""
        return subscription_type in self.subscriptions or SubscriptionType.ALL.value in self.subscriptions

class WebSocketManager:
    """Enhanced WebSocket manager with connection health monitoring"""
    
    def __init__(self):
        # Store active connections
        self.connections: Dict[str, WebSocketConnection] = {}
        
        # Message queue for offline clients
        self.message_queue: Dict[str, List[Dict]] = {}
        
        # Statistics
        self.stats = {
            "total_connections": 0,
            "active_connections": 0,
            "messages_sent": 0,
            "messages_failed": 0,
            "reconnections": 0
        }
        
        # Health monitoring
        self.health_check_interval = 30  # seconds
        self.heartbeat_timeout = 300  # 5 minutes
        self.monitoring_task: Optional[asyncio.Task] = None
        self.is_monitoring = False
    
    async def connect(self, websocket: WebSocket, client_id: Optional[str] = None) -> str:
        """Accept a new WebSocket connection"""
        try:
            await websocket.accept()
            
            # Generate client ID if not provided
            if not client_id:
                client_id = str(uuid.uuid4())
            
            # Check if this is a reconnection
            is_reconnection = client_id in self.message_queue
            
            # Create connection object
            connection = WebSocketConnection(websocket, client_id)
            connection.metadata = {
                "ip_address": websocket.client.host if websocket.client else "unknown",
                "user_agent": websocket.headers.get("user-agent", "unknown"),
                "is_reconnection": is_reconnection
            }
            
            # Store connection
            self.connections[client_id] = connection
            
            # Update statistics
            self.stats["total_connections"] += 1
            if is_reconnection:
                self.stats["reconnections"] += 1
            
            self.stats["active_connections"] = len(self.connections)
            
            logger.info(f"WebSocket client {'reconnected' if is_reconnection else 'connected'}: {client_id}")
            
            # Send welcome message
            await connection.send_message({
                "type": MessageType.CONNECTION_STATUS.value,
                "status": "connected",
                "client_id": client_id,
                "is_reconnection": is_reconnection,
                "server_time": datetime.now().isoformat()
            })
            
            # Send queued messages if reconnection
            if is_reconnection:
                await self.send_queued_messages(client_id)
            
            # Start monitoring if not already running
            if not self.is_monitoring:
                await self.start_health_monitoring()
            
            return client_id
        
        except Exception as e:
            logger.error(f"Failed to connect WebSocket client {client_id}", error=str(e))
            raise
    
    async def disconnect(self, client_id: str, reason: str = "unknown"):
        """Remove a WebSocket connection"""
        try:
            if client_id in self.connections:
                connection = self.connections[client_id]
                connection.is_active = False
                del self.connections[client_id]
                
                # Update statistics
                self.stats["active_connections"] = len(self.connections)
                
                logger.info(f"WebSocket client disconnected: {client_id} (reason: {reason})")
                
                # Stop monitoring if no active connections
                if not self.connections and self.is_monitoring:
                    await self.stop_health_monitoring()
        
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect for {client_id}", error=str(e))
    
    async def send_personal_message(self, client_id: str, message: Dict[str, Any]) -> bool:
        """Send a message to a specific client"""
        try:
            if client_id not in self.connections:
                # Queue message for offline client
                self.message_queue.setdefault(client_id, []).append(message)
                return False
            
            connection = self.connections[client_id]
            success = await connection.send_message(message)
            
            if success:
                self.stats["messages_sent"] += 1
            else:
                self.stats["messages_failed"] += 1
                # Remove inactive connection
                await self.disconnect(client_id, "send_failed")
            
            return success
        
        except Exception as e:
            logger.error(f"Failed to send message to {client_id}", error=str(e))
            self.stats["messages_failed"] += 1
            return False
    
    async def broadcast(self, message: Dict[str, Any], 
                      subscription_filter: Optional[str] = None,
                      exclude_clients: Optional[List[str]] = None) -> int:
        """Broadcast a message to connected clients"""
        if exclude_clients is None:
            exclude_clients = []
        
        successful_sends = 0
        failed_clients = []
        
        # Add timestamp if not present
        if "timestamp" not in message:
            message["timestamp"] = datetime.now().isoformat()
        
        for client_id, connection in list(self.connections.items()):
            if client_id in exclude_clients:
                continue
            
            # Check subscription filter
            if subscription_filter and not connection.has_subscription(subscription_filter):
                continue
            
            try:
                success = await connection.send_message(message)
                if success:
                    successful_sends += 1
                else:
                    failed_clients.append(client_id)
            
            except Exception as e:
                logger.error(f"Broadcast failed for client {client_id}", error=str(e))
                failed_clients.append(client_id)
        
        # Clean up failed connections
        for client_id in failed_clients:
            await self.disconnect(client_id, "broadcast_failed")
        
        return successful_sends
    
    async def handle_client_message(self, client_id: str, message: Dict[str, Any]):
        """Handle incoming message from client"""
        try:
            if client_id not in self.connections:
                return
            
            connection = self.connections[client_id]
            message_type = message.get("type")
            
            if message_type == "heartbeat":
                connection.update_heartbeat()
                await connection.send_message({
                    "type": MessageType.HEARTBEAT.value,
                    "status": "pong",
                    "server_time": datetime.now().isoformat()
                })
            
            elif message_type == "subscribe":
                subscription_type = message.get("subscription")
                if subscription_type:
                    connection.add_subscription(subscription_type)
                    await connection.send_message({
                        "type": MessageType.SUBSCRIPTION_CONFIRM.value,
                        "action": "subscribed",
                        "subscription": subscription_type
                    })
            
            elif message_type == "unsubscribe":
                subscription_type = message.get("subscription")
                if subscription_type:
                    connection.remove_subscription(subscription_type)
                    await connection.send_message({
                        "type": MessageType.SUBSCRIPTION_CONFIRM.value,
                        "action": "unsubscribed",
                        "subscription": subscription_type
                    })
            
            else:
                logger.warning(f"Unknown message type from {client_id}: {message_type}")
        
        except Exception as e:
            logger.error(f"Failed to handle message from {client_id}", error=str(e))
    
    async def send_queued_messages(self, client_id: str) -> int:
        """Send queued messages to a reconnected client"""
        try:
            if client_id not in self.message_queue:
                return 0
            
            messages = self.message_queue[client_id]
            sent_count = 0
            
            # Limit queued messages to prevent overwhelming client
            max_queued = 50
            if len(messages) > max_queued:
                messages = messages[-max_queued:]
                logger.info(f"Truncated message queue for {client_id} to {max_queued} messages")
            
            for message in messages:
                success = await self.send_personal_message(client_id, message)
                if success:
                    sent_count += 1
            
            # Clear the queue after sending
            self.message_queue[client_id] = []
            
            logger.info(f"Sent {sent_count} queued messages to {client_id}")
            return sent_count
        
        except Exception as e:
            logger.error(f"Failed to send queued messages to {client_id}", error=str(e))
            return 0
    
    async def start_health_monitoring(self):
        """Start health monitoring task"""
        if self.is_monitoring:
            return
        
        self.is_monitoring = True
        self.monitoring_task = asyncio.create_task(self._health_monitoring_loop())
        logger.info("Started WebSocket health monitoring")
    
    async def stop_health_monitoring(self):
        """Stop health monitoring task"""
        if not self.is_monitoring:
            return
        
        self.is_monitoring = False
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
        
        logger.info("Stopped WebSocket health monitoring")
    
    async def _health_monitoring_loop(self):
        """Health monitoring loop"""
        try:
            while self.is_monitoring:
                await self._check_connection_health()
                await asyncio.sleep(self.health_check_interval)
        
        except asyncio.CancelledError:
            logger.info("Health monitoring loop cancelled")
        except Exception as e:
            logger.error("Health monitoring loop failed", error=str(e))
        finally:
            self.is_monitoring = False
    
    async def _check_connection_health(self):
        """Check health of all connections"""
        try:
            stale_clients = []
            
            for client_id, connection in self.connections.items():
                if connection.is_stale(self.heartbeat_timeout // 60):
                    stale_clients.append(client_id)
            
            # Disconnect stale clients
            for client_id in stale_clients:
                await self.disconnect(client_id, "stale_connection")
            
            if stale_clients:
                logger.info(f"Cleaned up {len(stale_clients)} stale connections")
        
        except Exception as e:
            logger.error("Connection health check failed", error=str(e))
    
    def get_connection_info(self, client_id: str) -> Optional[Dict[str, Any]]:
        """Get connection information for a client"""
        if client_id not in self.connections:
            return None
        
        connection = self.connections[client_id]
        
        return {
            "client_id": client_id,
            "connected_at": connection.connected_at.isoformat(),
            "last_heartbeat": connection.last_heartbeat.isoformat(),
            "is_active": connection.is_active,
            "subscriptions": list(connection.subscriptions),
            "message_count": connection.message_count,
            "queued_messages": len(self.message_queue.get(client_id, [])),
            "metadata": connection.metadata
        }
    
    def get_all_connections(self) -> List[Dict[str, Any]]:
        """Get information for all connections"""
        return [self.get_connection_info(client_id) for client_id in self.connections.keys()]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get WebSocket manager statistics"""
        return {
            **self.stats,
            "active_connections": len(self.connections),
            "total_subscriptions": sum(len(conn.subscriptions) for conn in self.connections.values()),
            "queued_messages": sum(len(queue) for queue in self.message_queue.values()),
            "monitoring_active": self.is_monitoring,
            "health_check_interval": self.health_check_interval,
            "heartbeat_timeout": self.heartbeat_timeout
        }
    
    async def cleanup_old_queues(self, max_age_hours: int = 24):
        """Clean up old message queues"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            cleaned_queues = 0
            
            # This would require tracking queue creation time
            # For now, just clear queues for clients not connected
            for client_id in list(self.message_queue.keys()):
                if client_id not in self.connections:
                    del self.message_queue[client_id]
                    cleaned_queues += 1
            
            if cleaned_queues > 0:
                logger.info(f"Cleaned up {cleaned_queues} old message queues")
            
            return cleaned_queues
        
        except Exception as e:
            logger.error("Failed to cleanup old queues", error=str(e))
            return 0

# Global WebSocket manager instance
websocket_manager = WebSocketManager()
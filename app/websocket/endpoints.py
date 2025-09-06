"""
WebSocket endpoints for the NIFTY 50 Trading System

This module provides WebSocket endpoints for real-time communication.
"""

import json
from fastapi import WebSocket, WebSocketDisconnect, Query
from typing import Optional

from app.core.logging import get_logger
from app.websocket.manager import websocket_manager, MessageType

logger = get_logger(__name__)

async def websocket_endpoint(websocket: WebSocket, client_id: Optional[str] = Query(None)):
    """Main WebSocket endpoint for real-time communication"""
    connection_id = None
    
    try:
        # Connect the client
        connection_id = await websocket_manager.connect(websocket, client_id)
        
        # Handle incoming messages
        while True:
            try:
                # Receive message from client
                data = await websocket.receive_text()
                message = json.loads(data)
                
                # Handle the message
                await websocket_manager.handle_client_message(connection_id, message)
            
            except WebSocketDisconnect:
                logger.info(f"WebSocket client {connection_id} disconnected normally")
                break
            
            except json.JSONDecodeError as e:
                # Send error message for invalid JSON
                await websocket_manager.send_personal_message(connection_id, {
                    "type": MessageType.ERROR.value,
                    "message": "Invalid JSON format",
                    "error": str(e)
                })
            
            except Exception as e:
                logger.error(f"Error handling message from {connection_id}", error=str(e))
                await websocket_manager.send_personal_message(connection_id, {
                    "type": MessageType.ERROR.value,
                    "message": "Internal server error",
                    "error": str(e)
                })
    
    except Exception as e:
        logger.error(f"WebSocket connection error for {connection_id}", error=str(e))
    
    finally:
        # Clean up connection
        if connection_id:
            await websocket_manager.disconnect(connection_id, "connection_closed")

async def websocket_info_endpoint(websocket: WebSocket):
    """WebSocket endpoint for connection information"""
    try:
        await websocket.accept()
        
        # Send connection statistics
        stats = websocket_manager.get_statistics()
        connections = websocket_manager.get_all_connections()
        
        info_message = {
            "type": "connection_info",
            "statistics": stats,
            "active_connections": connections
        }
        
        await websocket.send_text(json.dumps(info_message))
        await websocket.close()
    
    except Exception as e:
        logger.error("WebSocket info endpoint error", error=str(e))
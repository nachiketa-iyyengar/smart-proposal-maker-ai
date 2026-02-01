"""WebSocket endpoints for real-time updates."""

import asyncio
import json
import logging
from typing import Dict, Set

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.security import get_current_user_from_token

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger(__name__)

settings = get_settings()


class ConnectionManager:
    """Manage WebSocket connections for real-time task updates."""
    
    def __init__(self):
        # Map proposal_id -> Set of WebSocket connections
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # Map proposal_id -> Redis pubsub listener task
        self.redis_listeners: Dict[str, asyncio.Task] = {}
        # Redis client for state storage
        self._redis: Redis = None
    
    async def get_redis(self) -> Redis:
        """Get or create Redis client."""
        if self._redis is None:
            self._redis = Redis.from_url(
                settings.redis_url,
                decode_responses=True
            )
        return self._redis
    
    async def connect(self, websocket: WebSocket, proposal_id: str):
        """Accept WebSocket connection and start Redis listener."""
        await websocket.accept()
        
        if proposal_id not in self.active_connections:
            self.active_connections[proposal_id] = set()
            # Start Redis listener for this proposal
            self.redis_listeners[proposal_id] = asyncio.create_task(
                self._listen_to_redis(proposal_id)
            )
            logger.info(f"Started Redis listener for proposal {proposal_id}")
        
        self.active_connections[proposal_id].add(websocket)
        logger.info(f"WebSocket connected for proposal {proposal_id}. Total connections: {len(self.active_connections[proposal_id])}")
    
    def disconnect(self, websocket: WebSocket, proposal_id: str):
        """Remove WebSocket connection and cleanup if no more clients."""
        if proposal_id in self.active_connections:
            self.active_connections[proposal_id].discard(websocket)
            
            # Cleanup if no more connections for this proposal
            if not self.active_connections[proposal_id]:
                del self.active_connections[proposal_id]
                if proposal_id in self.redis_listeners:
                    self.redis_listeners[proposal_id].cancel()
                    del self.redis_listeners[proposal_id]
                logger.info(f"Stopped Redis listener for proposal {proposal_id}")
    
    async def broadcast_to_proposal(self, proposal_id: str, message: dict):
        """Send message to all WebSocket clients subscribed to a proposal."""
        if proposal_id not in self.active_connections:
            return
        
        disconnected = set()
        for connection in self.active_connections[proposal_id]:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send message to WebSocket: {e}")
                disconnected.add(connection)
        
        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn, proposal_id)
    
    async def _listen_to_redis(self, proposal_id: str):
        """Listen to Redis Pub/Sub channel for proposal updates."""
        channel = f"proposal:{proposal_id}:progress"
        redis = await self.get_redis()
        pubsub = redis.pubsub()
        
        try:
            await pubsub.subscribe(channel)
            logger.info(f"Subscribed to Redis channel: {channel}")
            
            async for message in pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        # Forward to all WebSocket clients for this proposal
                        await self.broadcast_to_proposal(proposal_id, data)
                        
                        # Stop listening if task is complete or failed
                        if data.get("status") in ("completed", "failed"):
                            break
                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to decode Redis message: {e}")
                        
        except asyncio.CancelledError:
            logger.info(f"Redis listener cancelled for proposal {proposal_id}")
        except Exception as e:
            logger.error(f"Redis listener error for proposal {proposal_id}: {e}")
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()


# Global connection manager instance
manager = ConnectionManager()


@router.websocket("/ws/proposals/{proposal_id}")
async def proposal_websocket(websocket: WebSocket, proposal_id: str):
    """
    WebSocket endpoint for real-time proposal generation updates.
    
    Clients connect here to receive live progress updates when AI generates
    proposal content. The connection authenticates via token query parameter.
    
    Args:
        proposal_id: UUID of the proposal to monitor
        token: JWT token passed as query parameter for authentication
    """
    # Authenticate using token from query params
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing authentication token")
        return
    
    try:
        user = await get_current_user_from_token(token)
        if not user:
            await websocket.close(code=4001, reason="Invalid authentication token")
            return
    except Exception as e:
        logger.error(f"WebSocket authentication error: {e}")
        await websocket.close(code=4001, reason="Authentication failed")
        return
    
    await manager.connect(websocket, proposal_id)
    
    try:
        # Send current state immediately if available
        redis = await manager.get_redis()
        state = await redis.get(f"proposal:{proposal_id}:state")
        if state:
            await websocket.send_text(state)
        
        # Keep connection alive and handle client messages
        while True:
            try:
                # Wait for any message from client (ping/pong)
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=30.0
                )
                
                # Handle client ping
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
                
            except asyncio.TimeoutError:
                # Send keepalive ping
                try:
                    await websocket.send_json({"type": "keepalive"})
                except Exception:
                    break
                    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for proposal {proposal_id}")
    except Exception as e:
        logger.error(f"WebSocket error for proposal {proposal_id}: {e}")
    finally:
        manager.disconnect(websocket, proposal_id)


async def publish_progress(proposal_id: str, data: dict):
    """
    Publish progress update to Redis Pub/Sub channel.
    
    This is called from Celery tasks to broadcast updates.
    
    Args:
        proposal_id: UUID of the proposal
        data: Progress data to broadcast
    """
    channel = f"proposal:{proposal_id}:progress"
    redis = await manager.get_redis()
    
    # Publish to channel for real-time delivery
    await redis.publish(channel, json.dumps(data))
    
    # Also store in Redis for clients that connect later (TTL: 1 hour)
    await redis.setex(f"proposal:{proposal_id}:state", 3600, json.dumps(data))
    
    logger.debug(f"Published progress for proposal {proposal_id}: {data.get('status')}")

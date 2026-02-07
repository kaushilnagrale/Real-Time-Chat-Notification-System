"""
WebSocket Connection Manager

This is the CORE of the real-time system. Manages all active WebSocket
connections and routes messages between users.

Concepts:

1. WebSocket Protocol:
   - Unlike HTTP (request-response), WebSocket is FULL-DUPLEX:
     both client and server can send messages at any time.
   - Single TCP connection stays open for the session lifetime.
   - Low overhead: no HTTP headers on each message (~2-6 bytes framing).
   - Flow: HTTP Upgrade Request → 101 Switching Protocols → WS connection

2. Connection State Management:
   - active_connections: dict mapping user_id → list of WebSocket objects
     (a user can have multiple tabs/devices open)
   - room_members: dict mapping room_id → set of user_ids currently
     subscribed to that room's events

3. Concurrency with asyncio:
   - asyncio.gather(): Send messages to multiple users in parallel
   - No thread locks needed — asyncio is single-threaded with an event loop
   - But we still need to handle disconnections gracefully mid-broadcast

4. Message Routing:
   - Room-based: Messages go to all members of a room
   - Direct: Messages go to a specific user (all their connections)
   - Broadcast: System messages go to all connected users

5. Scalability Concern:
   - This in-memory manager works for a SINGLE server instance.
   - For multiple servers, Redis Pub/Sub (see redis_service.py) is used
     to relay messages between instances.
"""

import asyncio
import json
import uuid
from typing import Dict, List, Set, Optional
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect

from services.redis_service import redis_service


class ConnectionManager:
    """
    Manages WebSocket connections, message routing, and presence.

    Architecture:
    ┌──────────┐     ┌──────────────────┐     ┌──────────┐
    │ Client A │◄───►│                  │◄───►│ Client B │
    └──────────┘     │  Connection      │     └──────────┘
    ┌──────────┐     │  Manager         │     ┌──────────┐
    │ Client C │◄───►│                  │◄───►│ Client D │
    └──────────┘     │  (this class)    │     └──────────┘
                     └────────┬─────────┘
                              │
                     ┌────────▼─────────┐
                     │  Redis Pub/Sub   │
                     │  (multi-server)  │
                     └──────────────────┘
    """

    def __init__(self):
        # user_id → [WebSocket, WebSocket, ...] (multiple devices)
        self.active_connections: Dict[str, List[dict]] = {}
        # room_id → {user_id, user_id, ...}
        self.room_members: Dict[str, Set[str]] = {}

    async def connect(self, websocket: WebSocket, user_id: str, username: str) -> str:
        """
        Accept a new WebSocket connection.

        Returns a unique connection_id to distinguish multiple
        connections from the same user (multi-tab/device support).
        """
        await websocket.accept()

        connection_id = str(uuid.uuid4())
        connection = {
            "id": connection_id,
            "websocket": websocket,
            "user_id": user_id,
            "username": username,
            "connected_at": datetime.utcnow(),
        }

        # Add to active connections
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(connection)

        # Update presence in Redis
        await redis_service.set_user_online(user_id)
        await redis_service.add_user_connection(user_id, connection_id)

        print(f"✅ {username} connected (ID: {connection_id[:8]}...)")
        return connection_id

    async def disconnect(self, user_id: str, connection_id: str):
        """
        Handle WebSocket disconnection.
        Only marks user as offline if ALL their connections are closed.
        """
        if user_id in self.active_connections:
            self.active_connections[user_id] = [
                conn for conn in self.active_connections[user_id]
                if conn["id"] != connection_id
            ]

            # Clean up empty list
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

        # Check if user has remaining connections
        is_last = await redis_service.remove_user_connection(user_id, connection_id)
        if is_last:
            await redis_service.set_user_offline(user_id)
            # Broadcast offline status to relevant rooms
            await self.broadcast_presence(user_id, False)

        print(f"🔌 Connection {connection_id[:8]}... disconnected")

    def join_room(self, room_id: str, user_id: str):
        """Subscribe a user to a room's message stream."""
        if room_id not in self.room_members:
            self.room_members[room_id] = set()
        self.room_members[room_id].add(user_id)

    def leave_room(self, room_id: str, user_id: str):
        """Unsubscribe a user from a room's message stream."""
        if room_id in self.room_members:
            self.room_members[room_id].discard(user_id)
            if not self.room_members[room_id]:
                del self.room_members[room_id]

    async def send_to_user(self, user_id: str, message: dict):
        """
        Send a message to ALL connections of a specific user.
        Handles stale connections gracefully.
        """
        if user_id not in self.active_connections:
            return

        stale_connections = []
        for conn in self.active_connections[user_id]:
            try:
                await conn["websocket"].send_json(message)
            except Exception:
                stale_connections.append(conn["id"])

        # Clean up any stale connections
        for conn_id in stale_connections:
            await self.disconnect(user_id, conn_id)

    async def send_to_room(self, room_id: str, message: dict, exclude_user: str = None):
        """
        Broadcast a message to all users in a room.

        Uses asyncio.gather for parallel delivery:
        - User A, B, C in room → sends to all 3 simultaneously
        - exclude_user: Don't echo the message back to the sender
        """
        if room_id not in self.room_members:
            return

        tasks = []
        for user_id in self.room_members[room_id]:
            if user_id != exclude_user:
                tasks.append(self.send_to_user(user_id, message))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def broadcast_presence(self, user_id: str, is_online: bool):
        """
        Notify all relevant users about a presence change.
        Only notifies users who share a room with the user.
        """
        affected_users = set()
        for room_id, members in self.room_members.items():
            if user_id in members:
                affected_users.update(members)

        affected_users.discard(user_id)  # Don't notify self

        message = {
            "type": "presence",
            "user_id": user_id,
            "is_online": is_online,
            "timestamp": datetime.utcnow().isoformat(),
        }

        tasks = [self.send_to_user(uid, message) for uid in affected_users]
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def broadcast_typing(self, room_id: str, user_id: str, username: str):
        """Send typing indicator to all other room members."""
        message = {
            "type": "typing",
            "room_id": room_id,
            "user_id": user_id,
            "username": username,
            "timestamp": datetime.utcnow().isoformat(),
        }
        await self.send_to_room(room_id, message, exclude_user=user_id)

    def get_online_count(self) -> int:
        """Get the number of currently connected users."""
        return len(self.active_connections)


# Singleton instance — shared across all route handlers
manager = ConnectionManager()

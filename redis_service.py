"""
Redis Service — Presence Tracking & Pub/Sub

Concepts:
- Redis as a Cache Layer: In-memory data store for frequently accessed,
  ephemeral data (online status, typing indicators). Much faster than
  MongoDB for real-time state.

- Pub/Sub (Publish/Subscribe): Redis channels enable real-time message
  broadcasting across multiple server instances. Essential for horizontal
  scaling — if User A connects to Server 1 and User B to Server 2,
  pub/sub ensures messages are routed correctly.

  Flow:
  Server1 publishes → Redis Channel → Server2 receives → delivers to User B

- TTL (Time-To-Live): Keys auto-expire. Perfect for:
  - Typing indicators (expire after 3 seconds if not refreshed)
  - Online presence (expire after 60 seconds, refreshed by heartbeat)

- Redis Data Structures Used:
  - SET: Track online users in a room (SADD, SREM, SMEMBERS)
  - STRING with TTL: Typing indicators
  - HASH: User session data (socket ID, connected rooms)
"""

import json
from typing import Optional, Set
import redis.asyncio as redis

from config import settings


class RedisService:
    """Manages all Redis operations for the chat application."""

    def __init__(self):
        self.redis: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None

    async def connect(self):
        """Initialize Redis connection pool."""
        self.redis = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True,  # Auto-decode bytes to strings
        )
        self.pubsub = self.redis.pubsub()
        print("✅ Connected to Redis")

    async def disconnect(self):
        """Clean up Redis connections."""
        if self.pubsub:
            await self.pubsub.close()
        if self.redis:
            await self.redis.close()
        print("🔌 Disconnected from Redis")

    # ─── Online Presence ──────────────────────────────────────

    async def set_user_online(self, user_id: str):
        """
        Mark user as online with a 60-second TTL.
        Client sends heartbeat every 30s to keep this alive.
        If heartbeat stops (disconnect/crash), key expires automatically.
        """
        await self.redis.set(f"presence:{user_id}", "online", ex=60)
        await self.redis.sadd("online_users", user_id)

    async def set_user_offline(self, user_id: str):
        """Remove user's online presence."""
        await self.redis.delete(f"presence:{user_id}")
        await self.redis.srem("online_users", user_id)

    async def is_user_online(self, user_id: str) -> bool:
        """Check if a specific user is currently online."""
        return await self.redis.exists(f"presence:{user_id}") > 0

    async def get_online_users(self) -> Set[str]:
        """Get all currently online user IDs."""
        return await self.redis.smembers("online_users")

    # ─── Typing Indicators ────────────────────────────────────

    async def set_typing(self, user_id: str, room_id: str, username: str):
        """
        Set typing indicator with 3-second TTL.
        Frontend sends this every 2 seconds while user is typing.
        Auto-expires when user stops typing (no more events).
        """
        key = f"typing:{room_id}:{user_id}"
        await self.redis.set(key, username, ex=3)

    async def get_typing_users(self, room_id: str) -> list:
        """Get all users currently typing in a room."""
        pattern = f"typing:{room_id}:*"
        typing_users = []
        async for key in self.redis.scan_iter(match=pattern):
            username = await self.redis.get(key)
            if username:
                user_id = key.split(":")[-1]
                typing_users.append({
                    "user_id": user_id,
                    "username": username
                })
        return typing_users

    # ─── Pub/Sub for Multi-Server Broadcasting ────────────────

    async def publish_message(self, channel: str, data: dict):
        """
        Publish a message to a Redis channel.
        All server instances subscribed to this channel will receive it.
        """
        await self.redis.publish(channel, json.dumps(data))

    async def subscribe(self, channel: str):
        """Subscribe to a Redis channel for incoming messages."""
        await self.pubsub.subscribe(channel)

    async def unsubscribe(self, channel: str):
        """Unsubscribe from a Redis channel."""
        await self.pubsub.unsubscribe(channel)

    # ─── User Session Tracking ────────────────────────────────

    async def add_user_connection(self, user_id: str, connection_id: str):
        """Track active WebSocket connection for a user."""
        await self.redis.sadd(f"connections:{user_id}", connection_id)

    async def remove_user_connection(self, user_id: str, connection_id: str):
        """Remove a WebSocket connection tracking entry."""
        await self.redis.srem(f"connections:{user_id}", connection_id)
        # If no more connections, user is offline
        remaining = await self.redis.scard(f"connections:{user_id}")
        return remaining == 0  # True if user has no more connections


# Singleton instance
redis_service = RedisService()

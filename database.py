"""
Database Connection Module

Concepts:
- Motor: Async MongoDB driver for Python (built on PyMongo)
- Connection Pooling: Motor maintains a pool of connections to MongoDB,
  reusing them across requests for efficiency.
- Singleton Pattern: Single db instance shared across the application
  to prevent connection leaks.

MongoDB vs SQL for Chat Apps:
- Flexible schema: Messages can have different fields (text, image, file)
- Document model maps naturally to JSON (WebSocket messages)
- Horizontal scaling via sharding for high write throughput
- TTL indexes for auto-expiring typing indicators
"""

from motor.motor_asyncio import AsyncIOMotorClient
from config import settings


class Database:
    """
    Async MongoDB connection manager.
    Uses Motor (async driver) for non-blocking database operations,
    which is critical for real-time applications.
    """

    client: AsyncIOMotorClient = None
    db = None

    # Collection references (lazy initialization)
    @property
    def users(self):
        return self.db["users"]

    @property
    def messages(self):
        return self.db["messages"]

    @property
    def rooms(self):
        return self.db["rooms"]


db = Database()


async def connect_db():
    """Initialize MongoDB connection on application startup."""
    db.client = AsyncIOMotorClient(settings.MONGO_URI)
    db.db = db.client[settings.MONGO_DB_NAME]

    # ─── Create Indexes ───────────────────────────────────────
    # Indexes dramatically speed up queries on large collections.

    # Unique index on email for fast login lookups
    await db.users.create_index("email", unique=True)
    await db.users.create_index("username", unique=True)

    # Compound index: fetch messages for a room, sorted by time
    await db.messages.create_index([("room_id", 1), ("created_at", -1)])

    # Index for finding a user's rooms
    await db.rooms.create_index("members")

    print("✅ Connected to MongoDB")


async def close_db():
    """Close MongoDB connection on application shutdown."""
    if db.client:
        db.client.close()
        print("🔌 Disconnected from MongoDB")

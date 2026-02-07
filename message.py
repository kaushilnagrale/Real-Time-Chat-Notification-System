"""
Message & Room Models
Defines schemas for chat messages and rooms (1-to-1 and group).

Concepts:
- Polymorphic room types (direct message vs group)
- Message status tracking (sent → delivered → read)
- Embedded vs referenced document patterns in MongoDB
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Literal
from datetime import datetime


# ─── Message Models ───────────────────────────────────────────

class MessageCreate(BaseModel):
    """Schema for sending a new message via WebSocket."""
    room_id: str
    content: str = Field(..., min_length=1, max_length=5000)
    message_type: Literal["text", "image", "file", "system"] = "text"


class MessageResponse(BaseModel):
    """Schema for message data in API responses."""
    id: str
    room_id: str
    sender_id: str
    sender_username: str
    content: str
    message_type: str = "text"
    status: str = "sent"  # sent | delivered | read
    created_at: datetime
    updated_at: Optional[datetime] = None


class MessageInDB(BaseModel):
    """Full message document as stored in MongoDB."""
    room_id: str
    sender_id: str
    sender_username: str
    content: str
    message_type: str = "text"
    status: str = "sent"
    read_by: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None


# ─── Room Models ──────────────────────────────────────────────

class RoomCreate(BaseModel):
    """Schema for creating a new chat room."""
    name: Optional[str] = None  # Required for group chats
    room_type: Literal["direct", "group"] = "direct"
    members: List[str]  # List of user IDs


class RoomResponse(BaseModel):
    """Schema for room data in API responses."""
    id: str
    name: Optional[str]
    room_type: str
    members: List[str]
    created_by: str
    last_message: Optional[MessageResponse] = None
    unread_count: int = 0
    created_at: datetime
    updated_at: Optional[datetime] = None


class RoomInDB(BaseModel):
    """Full room document as stored in MongoDB."""
    name: Optional[str] = None
    room_type: str = "direct"
    members: List[str]
    created_by: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None

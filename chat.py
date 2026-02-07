"""
Chat REST API Routes

Handles CRUD operations for rooms and message history.
WebSockets handle real-time messaging; REST handles everything else.

Concepts:
- REST vs WebSocket Separation:
  - REST: Create rooms, fetch history, search messages (request-response)
  - WebSocket: Send/receive live messages, typing, presence (streaming)

- Cursor-Based Pagination:
  Instead of page numbers (skip/limit), we use the last message's
  timestamp as a cursor. This is more efficient for real-time data
  where new items are constantly being inserted.

  Page-based: "Give me page 5" → But what if 20 new messages arrived?
  Cursor-based: "Give me messages before this timestamp" → Always consistent
"""

from datetime import datetime
from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Depends, Query, status

from auth.jwt_handler import get_current_user
from models.message import RoomCreate, RoomResponse, MessageResponse
from database import db
from services.redis_service import redis_service

router = APIRouter(prefix="/api/chat", tags=["Chat"])


# ─── Room Endpoints ──────────────────────────────────────────

@router.post("/rooms", status_code=status.HTTP_201_CREATED)
async def create_room(room_data: RoomCreate, user: dict = Depends(get_current_user)):
    """
    Create a new chat room (direct message or group).

    For direct messages:
    - Check if a DM room already exists between the two users
    - If yes, return the existing room (no duplicates)

    For group chats:
    - Name is required
    - Creator is automatically added as a member
    """
    user_id = user["user_id"]

    # Ensure creator is in the members list
    members = list(set(room_data.members + [user_id]))

    if room_data.room_type == "direct":
        if len(members) != 2:
            raise HTTPException(
                status_code=400,
                detail="Direct message rooms must have exactly 2 members"
            )

        # Check for existing DM room
        existing = await db.rooms.find_one({
            "room_type": "direct",
            "members": {"$all": members, "$size": 2}
        })
        if existing:
            return await _format_room(existing, user_id)

    elif room_data.room_type == "group":
        if not room_data.name:
            raise HTTPException(
                status_code=400,
                detail="Group rooms require a name"
            )

    # Create the room
    room_doc = {
        "name": room_data.name,
        "room_type": room_data.room_type,
        "members": members,
        "created_by": user_id,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }

    result = await db.rooms.insert_one(room_doc)
    room_doc["_id"] = result.inserted_id

    return await _format_room(room_doc, user_id)


@router.get("/rooms")
async def get_user_rooms(user: dict = Depends(get_current_user)):
    """
    Get all rooms the current user is a member of.
    Includes the last message and unread count for each room.
    Sorted by most recent activity.
    """
    user_id = user["user_id"]

    rooms = await db.rooms.find(
        {"members": user_id}
    ).sort("updated_at", -1).to_list(50)

    result = []
    for room in rooms:
        formatted = await _format_room(room, user_id)
        result.append(formatted)

    return result


@router.get("/rooms/{room_id}")
async def get_room(room_id: str, user: dict = Depends(get_current_user)):
    """Get details for a specific room."""
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "members": user["user_id"]
    })

    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    return await _format_room(room, user["user_id"])


@router.post("/rooms/{room_id}/members")
async def add_member(
    room_id: str,
    member_id: str = Query(...),
    user: dict = Depends(get_current_user)
):
    """Add a member to a group room."""
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "room_type": "group",
        "members": user["user_id"]
    })

    if not room:
        raise HTTPException(status_code=404, detail="Group room not found")

    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$addToSet": {"members": member_id}}
    )

    return {"message": "Member added successfully"}


# ─── Message Endpoints ────────────────────────────────────────

@router.get("/rooms/{room_id}/messages")
async def get_messages(
    room_id: str,
    before: Optional[str] = Query(None, description="Cursor: ISO timestamp"),
    limit: int = Query(50, ge=1, le=100),
    user: dict = Depends(get_current_user),
):
    """
    Get message history for a room with cursor-based pagination.

    Usage:
    - First load: GET /messages (gets latest 50)
    - Load more: GET /messages?before=2024-01-15T10:30:00 (older messages)

    Why cursor-based pagination?
    In a chat app, new messages arrive constantly. With page numbers,
    loading "page 2" would show different results each time.
    Cursors give a stable reference point.
    """
    # Verify membership
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "members": user["user_id"]
    })
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    # Build query
    query = {"room_id": room_id}
    if before:
        query["created_at"] = {"$lt": datetime.fromisoformat(before)}

    # Fetch messages (newest first)
    messages = await db.messages.find(query).sort(
        "created_at", -1
    ).limit(limit).to_list(limit)

    # Reverse to show oldest first in the response
    messages.reverse()

    return [
        {
            "id": str(msg["_id"]),
            "room_id": msg["room_id"],
            "sender_id": msg["sender_id"],
            "sender_username": msg["sender_username"],
            "content": msg["content"],
            "message_type": msg.get("message_type", "text"),
            "status": msg.get("status", "sent"),
            "read_by": msg.get("read_by", []),
            "created_at": msg["created_at"].isoformat(),
        }
        for msg in messages
    ]


@router.get("/rooms/{room_id}/messages/search")
async def search_messages(
    room_id: str,
    q: str = Query(..., min_length=1),
    user: dict = Depends(get_current_user),
):
    """
    Search messages within a room using MongoDB text search.
    Requires a text index on the 'content' field.
    """
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "members": user["user_id"]
    })
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    messages = await db.messages.find({
        "room_id": room_id,
        "content": {"$regex": q, "$options": "i"}
    }).sort("created_at", -1).limit(20).to_list(20)

    return [
        {
            "id": str(msg["_id"]),
            "sender_username": msg["sender_username"],
            "content": msg["content"],
            "created_at": msg["created_at"].isoformat(),
        }
        for msg in messages
    ]


# ─── User Endpoints ──────────────────────────────────────────

@router.get("/users")
async def get_users(user: dict = Depends(get_current_user)):
    """Get all users (for starting new conversations)."""
    users = await db.users.find(
        {"_id": {"$ne": ObjectId(user["user_id"])}},
        {"hashed_password": 0}  # Exclude password from response
    ).to_list(100)

    online_users = await redis_service.get_online_users()

    return [
        {
            "id": str(u["_id"]),
            "username": u["username"],
            "email": u["email"],
            "avatar_color": u.get("avatar_color", "#6366f1"),
            "is_online": str(u["_id"]) in online_users,
        }
        for u in users
    ]


# ─── Helper Functions ─────────────────────────────────────────

async def _format_room(room: dict, current_user_id: str) -> dict:
    """Format a room document for API response with metadata."""
    room_id = str(room["_id"])

    # Get last message
    last_msg = await db.messages.find_one(
        {"room_id": room_id},
        sort=[("created_at", -1)]
    )

    # Count unread messages (messages not read by current user)
    unread_count = await db.messages.count_documents({
        "room_id": room_id,
        "sender_id": {"$ne": current_user_id},
        "read_by": {"$nin": [current_user_id]}
    })

    # For DM rooms, get the other user's info for display
    name = room.get("name")
    if room["room_type"] == "direct":
        other_id = [m for m in room["members"] if m != current_user_id]
        if other_id:
            other_user = await db.users.find_one({"_id": ObjectId(other_id[0])})
            if other_user:
                name = other_user["username"]

    return {
        "id": room_id,
        "name": name,
        "room_type": room["room_type"],
        "members": room["members"],
        "created_by": room["created_by"],
        "unread_count": unread_count,
        "last_message": {
            "id": str(last_msg["_id"]),
            "content": last_msg["content"],
            "sender_username": last_msg["sender_username"],
            "created_at": last_msg["created_at"].isoformat(),
        } if last_msg else None,
        "created_at": room["created_at"].isoformat(),
        "updated_at": room.get("updated_at", room["created_at"]).isoformat(),
    }

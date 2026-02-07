"""
WebSocket Event Handlers

Processes incoming WebSocket messages and routes them to the appropriate
handler based on message type.

Concepts:

1. Event-Driven Architecture:
   - Client sends JSON messages with a "type" field
   - Server dispatches to the correct handler based on type
   - Similar to Socket.IO's event system but using raw WebSockets

2. Message Protocol:
   All WebSocket messages follow this structure:
   {
       "type": "chat_message" | "typing" | "read_receipt" | "join_room" | ...,
       "payload": { ... event-specific data ... }
   }

3. Persistence Strategy:
   - Messages → MongoDB (permanent storage, message history)
   - Typing/Presence → Redis (ephemeral, auto-expiring)
   - This separation is intentional: we don't need typing indicators
     from 3 hours ago, but we do need message history.
"""

import json
from datetime import datetime
from bson import ObjectId

from websocket.manager import manager
from services.redis_service import redis_service
from database import db


async def handle_websocket_message(data: dict, user_id: str, username: str):
    """
    Main message dispatcher.
    Routes incoming WebSocket messages to specific handlers.
    """
    msg_type = data.get("type")
    payload = data.get("payload", {})

    handlers = {
        "chat_message": handle_chat_message,
        "typing": handle_typing,
        "read_receipt": handle_read_receipt,
        "join_room": handle_join_room,
        "leave_room": handle_leave_room,
        "heartbeat": handle_heartbeat,
    }

    handler = handlers.get(msg_type)
    if handler:
        await handler(payload, user_id, username)
    else:
        await manager.send_to_user(user_id, {
            "type": "error",
            "message": f"Unknown message type: {msg_type}"
        })


async def handle_chat_message(payload: dict, user_id: str, username: str):
    """
    Process and broadcast a new chat message.

    Flow:
    1. Validate the message
    2. Store in MongoDB (persistence)
    3. Send to all room members via WebSocket (real-time)
    4. Send notification to offline users (push)
    """
    room_id = payload.get("room_id")
    content = payload.get("content", "").strip()

    if not room_id or not content:
        return

    # Verify user is a member of this room
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "members": user_id
    })
    if not room:
        await manager.send_to_user(user_id, {
            "type": "error",
            "message": "You are not a member of this room"
        })
        return

    # Create message document
    message_doc = {
        "room_id": room_id,
        "sender_id": user_id,
        "sender_username": username,
        "content": content,
        "message_type": payload.get("message_type", "text"),
        "status": "sent",
        "read_by": [user_id],  # Sender has "read" their own message
        "created_at": datetime.utcnow(),
    }

    # Store in MongoDB
    result = await db.messages.insert_one(message_doc)
    message_id = str(result.inserted_id)

    # Update room's last activity
    await db.rooms.update_one(
        {"_id": ObjectId(room_id)},
        {"$set": {"updated_at": datetime.utcnow()}}
    )

    # Broadcast to room members
    broadcast_data = {
        "type": "new_message",
        "message": {
            "id": message_id,
            "room_id": room_id,
            "sender_id": user_id,
            "sender_username": username,
            "content": content,
            "message_type": message_doc["message_type"],
            "status": "sent",
            "created_at": message_doc["created_at"].isoformat(),
        },
    }

    await manager.send_to_room(room_id, broadcast_data)

    # Also publish to Redis for multi-server support
    await redis_service.publish_message(f"room:{room_id}", broadcast_data)

    # Send delivery confirmation back to sender
    await manager.send_to_user(user_id, {
        "type": "message_sent",
        "message_id": message_id,
        "room_id": room_id,
        "status": "sent",
    })


async def handle_typing(payload: dict, user_id: str, username: str):
    """
    Handle typing indicator events.

    Sets a Redis key with 3-second TTL and broadcasts to room.
    Frontend sends this every 2 seconds while user is actively typing.
    """
    room_id = payload.get("room_id")
    if not room_id:
        return

    # Store in Redis with auto-expiry
    await redis_service.set_typing(user_id, room_id, username)

    # Broadcast to other room members
    await manager.broadcast_typing(room_id, user_id, username)


async def handle_read_receipt(payload: dict, user_id: str, username: str):
    """
    Mark messages as read by a user.

    Updates MongoDB and notifies the message sender
    so their UI can show "read" status (blue checkmarks).
    """
    room_id = payload.get("room_id")
    message_ids = payload.get("message_ids", [])

    if not room_id or not message_ids:
        return

    # Update messages in MongoDB
    object_ids = [ObjectId(mid) for mid in message_ids if ObjectId.is_valid(mid)]
    await db.messages.update_many(
        {"_id": {"$in": object_ids}},
        {"$addToSet": {"read_by": user_id}}
    )

    # Notify room members about the read receipt
    await manager.send_to_room(room_id, {
        "type": "read_receipt",
        "room_id": room_id,
        "user_id": user_id,
        "message_ids": message_ids,
        "timestamp": datetime.utcnow().isoformat(),
    }, exclude_user=user_id)


async def handle_join_room(payload: dict, user_id: str, username: str):
    """
    Subscribe user to a room's real-time updates.
    Called when user opens a chat room in the UI.
    """
    room_id = payload.get("room_id")
    if not room_id:
        return

    # Verify membership
    room = await db.rooms.find_one({
        "_id": ObjectId(room_id),
        "members": user_id
    })
    if not room:
        return

    manager.join_room(room_id, user_id)

    # Notify others in the room
    await manager.send_to_room(room_id, {
        "type": "user_joined",
        "room_id": room_id,
        "user_id": user_id,
        "username": username,
    }, exclude_user=user_id)


async def handle_leave_room(payload: dict, user_id: str, username: str):
    """Unsubscribe user from a room's real-time updates."""
    room_id = payload.get("room_id")
    if room_id:
        manager.leave_room(room_id, user_id)


async def handle_heartbeat(payload: dict, user_id: str, username: str):
    """
    Process heartbeat from client to maintain presence.

    The client sends a heartbeat every 30 seconds.
    This refreshes the Redis TTL, keeping the user "online".
    If the client disconnects unexpectedly (crash, network loss),
    heartbeats stop → Redis key expires → user appears offline.

    This is more reliable than relying solely on WebSocket
    disconnect events, which may not fire in all scenarios.
    """
    await redis_service.set_user_online(user_id)
    await manager.send_to_user(user_id, {"type": "heartbeat_ack"})

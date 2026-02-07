"""
FastAPI Application Entry Point

This is where everything comes together: REST routes, WebSocket
endpoint, database connections, middleware, and lifecycle events.

Concepts:

1. ASGI (Asynchronous Server Gateway Interface):
   FastAPI runs on ASGI (via Uvicorn), which is Python's async
   equivalent of WSGI. It supports HTTP, WebSocket, and background
   tasks in a single application — critical for chat apps.

2. Application Lifecycle:
   - startup: Connect to MongoDB and Redis
   - running: Handle HTTP requests and WebSocket connections
   - shutdown: Clean up connections gracefully

3. CORS (Cross-Origin Resource Sharing):
   Browser security prevents frontend (localhost:3000) from calling
   backend (localhost:8000) by default. CORS middleware explicitly
   allows this cross-origin communication.

4. WebSocket Endpoint:
   - Authentication via query parameter (browsers can't send custom
     headers during WebSocket handshake)
   - Persistent connection loop that processes messages until disconnect
"""

import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from config import settings
from database import connect_db, close_db
from services.redis_service import redis_service
from auth.jwt_handler import decode_token
from auth.routes import router as auth_router
from routes.chat import router as chat_router
from websocket.manager import manager
from websocket.handlers import handle_websocket_message


# ─── Application Lifecycle ────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages startup and shutdown events.
    Uses Python's async context manager pattern:
    - Before yield: startup logic
    - After yield: shutdown/cleanup logic
    """
    # Startup
    await connect_db()
    await redis_service.connect()
    print("🚀 Chat server is running!")
    yield
    # Shutdown
    await redis_service.disconnect()
    await close_db()
    print("👋 Chat server shut down gracefully")


# ─── Create FastAPI Application ───────────────────────────────

app = FastAPI(
    title="Real-Time Chat API",
    description="WebSocket-based chat application with FastAPI",
    version="1.0.0",
    lifespan=lifespan,
)

# ─── CORS Middleware ──────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Register REST Routers ────────────────────────────────────

app.include_router(auth_router)
app.include_router(chat_router)


# ─── WebSocket Endpoint ──────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)):
    """
    Main WebSocket endpoint for real-time communication.

    Connection Flow:
    1. Client connects: ws://localhost:8000/ws?token=<JWT>
    2. Server validates JWT from query parameter
    3. Server accepts connection and registers it
    4. Server enters message loop (reads messages until disconnect)
    5. On disconnect, cleans up connection and updates presence

    Why query parameter for auth?
    The WebSocket API in browsers doesn't support custom headers.
    Common workarounds:
    - Query parameter (used here): Simple, visible in logs
    - First message auth: More secure but adds complexity
    - Cookie-based: Works but has CSRF concerns

    Message Loop Pattern:
    The while True loop is the standard pattern for WebSocket servers.
    It blocks (asynchronously) waiting for the next message from the
    client. When the client disconnects, receive_json() raises
    WebSocketDisconnect, breaking the loop.
    """
    # ─── Authenticate ─────────────────────────────────────
    try:
        payload = decode_token(token)
        user_id = payload["sub"]
        username = payload["username"]
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    # ─── Connect ──────────────────────────────────────────
    connection_id = await manager.connect(websocket, user_id, username)

    # Broadcast online status to other users
    await manager.broadcast_presence(user_id, True)

    # Auto-join all user's rooms
    from database import db
    from bson import ObjectId
    user_rooms = await db.rooms.find({"members": user_id}).to_list(100)
    for room in user_rooms:
        manager.join_room(str(room["_id"]), user_id)

    # ─── Message Loop ─────────────────────────────────────
    try:
        while True:
            # Async wait for next message from client
            data = await websocket.receive_json()
            await handle_websocket_message(data, user_id, username)

    except WebSocketDisconnect:
        # Normal disconnection (client closed tab, navigated away)
        await manager.disconnect(user_id, connection_id)

    except Exception as e:
        # Unexpected error — still need to clean up
        print(f"❌ WebSocket error for {username}: {e}")
        await manager.disconnect(user_id, connection_id)


# ─── Health Check ─────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring and load balancers."""
    return {
        "status": "healthy",
        "connections": manager.get_online_count(),
    }


# ─── Run Server ──────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,  # Auto-reload on code changes (dev only!)
    )

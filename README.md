# Real-Time Chat & Notification System

A production-grade real-time chat application built with **FastAPI**, **React**, **WebSockets**, **MongoDB**, and **Redis**. Supports 1-to-1 messaging, group chats, online presence, typing indicators, read receipts, and persistent message history.

---

## Features

| Feature | Description |
|---------|-------------|
| **1-to-1 Chat** | Direct messaging between two users |
| **Group Chat** | Multi-user rooms with named conversations |
| **Online Presence** | Real-time online/offline status with green dots |
| **Typing Indicators** | "User is typing..." with animated dots |
| **Read Receipts** | Single check (sent) and double check (read) indicators |
| **Message History** | Persistent storage with cursor-based pagination |
| **Multi-Device** | Same user can be logged in from multiple tabs |
| **Auto-Reconnect** | Exponential backoff reconnection on disconnect |
| **JWT Auth** | Stateless authentication with token-based sessions |
| **Unread Counts** | Badge counts on rooms with unread messages |

---

## Architecture

### System Overview

```
                        CLIENT (React)
  ┌─────────┐  ┌─────────────┐  ┌─────────────────────┐
  │ AuthCtx │  │  ChatCtx    │  │  WebSocket Service   │
  │         │  │  (state)    │  │  (real-time events)  │
  └────┬────┘  └──────┬──────┘  └──────────┬───────────┘
       │    REST API   │         WebSocket  │
───────┼───────────────┼────────────────────┼────────────
       │              │                     │
       ▼              ▼                     ▼
                    SERVER (FastAPI)
  ┌──────────┐  ┌──────────────┐  ┌────────────────────┐
  │ Auth     │  │  REST Routes │  │  WebSocket Handler  │
  │ (JWT)    │  │  (CRUD)      │  │  (Message Router)   │
  └────┬─────┘  └──────┬───────┘  └──────────┬─────────┘
       │               │                      │
       ▼               ▼                      ▼
  ┌──────────────┐              ┌──────────────────┐
  │   MongoDB    │              │      Redis       │
  │  (messages,  │              │  (presence,      │
  │   rooms,     │              │   typing,        │
  │   users)     │              │   pub/sub)       │
  └──────────────┘              └──────────────────┘
```

### Data Flow: Sending a Message

```
1. User types message -> React state updates
2. User presses Enter -> WebSocket sends JSON
3. Server receives -> Validates membership -> Stores in MongoDB
4. Server broadcasts to all room members via WebSocket
5. Server publishes to Redis (for multi-server support)
6. Recipients React state updates -> UI re-renders
7. Sender receives confirmation -> Shows checkmark
```

---

## Tech Stack & Concepts

### Backend

| Technology | Purpose | Why This Choice |
|------------|---------|-----------------|
| **FastAPI** | Web framework | Native async/await, auto docs, WebSocket support |
| **WebSockets** | Real-time comms | Full-duplex, low-latency, persistent connections |
| **MongoDB (Motor)** | Primary database | Flexible schema, async driver |
| **Redis** | Cache & Pub/Sub | In-memory speed, cross-server messaging |
| **JWT (PyJWT)** | Authentication | Stateless tokens, no session storage |
| **bcrypt** | Password hashing | Adaptive cost factor, brute-force resistant |

### Frontend

| Technology | Purpose | Why This Choice |
|------------|---------|-----------------|
| **React 18** | UI framework | Component model, hooks for state |
| **Context API** | State management | Sufficient for this scale |
| **Tailwind CSS** | Styling | Utility-first, rapid prototyping |
| **Vite** | Build tool | Fast HMR, ESM-native |
| **Axios** | HTTP client | Interceptors for auth |

### Key Concepts Demonstrated

#### 1. WebSocket Protocol
Unlike HTTP request-response, WebSockets provide full-duplex communication over a single TCP connection. Both sides can send messages at any time. Overhead is ~2-6 bytes per frame vs ~700+ bytes for HTTP headers.

#### 2. Connection Manager Pattern
The ConnectionManager class maintains all active WebSocket connections in memory, mapping user_id to WebSocket connections (supports multiple devices) and room_id to user_ids (for message routing).

#### 3. Pub/Sub for Horizontal Scaling
Redis Pub/Sub enables multi-server deployments. Without it, users on different server instances could not communicate.

#### 4. Presence with TTL
Client sends heartbeat every 30s. Redis key has 60s TTL. If heartbeats stop, key expires and user appears offline. More reliable than WebSocket onclose alone.

#### 5. Cursor-Based Pagination
Traditional page-based pagination breaks in real-time apps. Cursor-based uses the last item's timestamp as a stable reference point.

#### 6. JWT Authentication for WebSockets
Browsers cannot send custom headers during WebSocket handshake. JWT is passed as a query parameter. Server validates before accepting.

#### 7. Event-Driven Architecture
Both client and server use an event emitter pattern. Messages carry a type field for routing with handlers registered per event type.

---

## Project Structure

```
realtime-chat/
├── backend/
│   ├── main.py                 # FastAPI app, WebSocket endpoint, lifecycle
│   ├── config.py               # Environment variables & settings
│   ├── database.py             # MongoDB connection & index creation
│   ├── auth/
│   │   ├── jwt_handler.py      # JWT create/verify, password hashing
│   │   └── routes.py           # POST /register, POST /login
│   ├── models/
│   │   ├── user.py             # User schemas (create, response, DB)
│   │   └── message.py          # Message & Room schemas
│   ├── websocket/
│   │   ├── manager.py          # Connection tracking & message routing
│   │   └── handlers.py         # Event handlers (chat, typing, presence)
│   ├── routes/
│   │   └── chat.py             # REST endpoints (rooms, messages, users)
│   ├── services/
│   │   └── redis_service.py    # Presence, typing, pub/sub operations
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── main.jsx            # React entry point
│   │   ├── App.jsx             # Routing & auth guards
│   │   ├── contexts/
│   │   │   ├── AuthContext.jsx  # Auth state & JWT management
│   │   │   └── ChatContext.jsx  # Chat state & WebSocket subscriptions
│   │   ├── services/
│   │   │   ├── api.js          # Axios HTTP client with interceptors
│   │   │   └── websocket.js    # WebSocket client with auto-reconnect
│   │   ├── components/
│   │   │   ├── Sidebar.jsx     # Room list & search
│   │   │   ├── ChatWindow.jsx  # Messages & input area
│   │   │   ├── MessageBubble.jsx
│   │   │   ├── TypingIndicator.jsx
│   │   │   └── NewChatModal.jsx
│   │   └── pages/
│   │       ├── AuthPage.jsx    # Login/Register form
│   │       └── ChatPage.jsx    # Main chat layout
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Getting Started

### Prerequisites
- Docker & Docker Compose
- (Or) Node.js 18+, Python 3.11+, MongoDB, Redis

### Option 1: Docker (Recommended)

```bash
git clone https://github.com/yourusername/realtime-chat.git
cd realtime-chat
docker-compose up --build

# Frontend: http://localhost:3000
# Backend docs: http://localhost:8000/docs
```

### Option 2: Manual Setup

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## API Documentation

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/auth/register | Create new account |
| POST | /api/auth/login | Login & get JWT token |

### Chat

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/chat/rooms | List user's rooms |
| POST | /api/chat/rooms | Create room (DM or group) |
| GET | /api/chat/rooms/:id | Get room details |
| GET | /api/chat/rooms/:id/messages | Message history (paginated) |
| GET | /api/chat/rooms/:id/messages/search | Search messages |
| GET | /api/chat/users | List all users |
| POST | /api/chat/rooms/:id/members | Add member to group |

Interactive docs at http://localhost:8000/docs (Swagger UI)

---

## WebSocket Protocol

### Connection
```
ws://localhost:8000/ws?token=<JWT_TOKEN>
```

### Client to Server Messages

```json
{ "type": "chat_message", "payload": { "room_id": "abc", "content": "Hello!" } }
{ "type": "typing", "payload": { "room_id": "abc" } }
{ "type": "read_receipt", "payload": { "room_id": "abc", "message_ids": ["id1"] } }
{ "type": "join_room", "payload": { "room_id": "abc" } }
{ "type": "leave_room", "payload": { "room_id": "abc" } }
{ "type": "heartbeat", "payload": {} }
```

### Server to Client Messages

```json
{ "type": "new_message", "message": { "id": "...", "content": "Hi!", ... } }
{ "type": "typing", "room_id": "abc", "username": "alice" }
{ "type": "presence", "user_id": "...", "is_online": true }
{ "type": "read_receipt", "room_id": "abc", "message_ids": ["id1"] }
{ "type": "message_sent", "message_id": "...", "status": "sent" }
{ "type": "heartbeat_ack" }
```

---

## Key Design Decisions

**Why MongoDB over PostgreSQL?** Chat messages have variable structure. Document model maps naturally to JSON. Horizontal scaling via sharding is simpler for write-heavy workloads.

**Why Redis for Presence & Typing?** In-memory microsecond operations. TTL for auto-expiring ephemeral data. Built-in Pub/Sub for cross-server broadcasting.

**Why WebSocket over SSE?** WebSocket is bidirectional. SSE is unidirectional and would require separate HTTP for sending.

**Why Not Socket.IO?** Raw WebSocket is a web standard with no client library dependency. FastAPI has native support. Understanding the raw protocol is more valuable.

---

## Resume Bullet

> Implemented a real-time chat application using WebSockets, supporting concurrent users, live notifications, and persistent message storage with FastAPI, React, MongoDB, and Redis.

---

## Potential Extensions

- File/Image uploads with presigned S3 URLs
- End-to-end encryption with Signal Protocol
- Push notifications via Firebase Cloud Messaging
- Message reactions with emoji
- Voice/Video calls via WebRTC
- Rate limiting with Redis sliding window
- Full-text search with MongoDB Atlas Search

---

## License

MIT License

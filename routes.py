"""
Authentication Routes
Handles user registration and login.

Concepts:
- REST API Design: POST for creating resources (register) and actions (login)
- Input Validation: Pydantic models validate request bodies automatically
- Error Handling: Proper HTTP status codes (409 Conflict, 401 Unauthorized)
"""

import random
from datetime import datetime
from fastapi import APIRouter, HTTPException, status

from models.user import UserCreate, UserLogin, UserResponse
from auth.jwt_handler import hash_password, verify_password, create_access_token
from database import db

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Predefined avatar colors for visual distinction
AVATAR_COLORS = [
    "#6366f1", "#ec4899", "#14b8a6", "#f59e0b",
    "#8b5cf6", "#06b6d4", "#ef4444", "#22c55e",
]


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    """
    Register a new user.

    Flow:
    1. Check if email/username already exists
    2. Hash the password (never store plaintext!)
    3. Create user document in MongoDB
    4. Return JWT token for immediate login
    """
    # Check for existing user
    existing = await db.users.find_one(
        {"$or": [{"email": user_data.email}, {"username": user_data.username}]}
    )
    if existing:
        field = "email" if existing.get("email") == user_data.email else "username"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User with this {field} already exists",
        )

    # Create user document
    user_doc = {
        "username": user_data.username,
        "email": user_data.email,
        "hashed_password": hash_password(user_data.password),
        "avatar_color": random.choice(AVATAR_COLORS),
        "is_online": False,
        "last_seen": None,
        "created_at": datetime.utcnow(),
    }

    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)

    # Generate JWT token
    token = create_access_token(user_id, user_data.username)

    return {
        "token": token,
        "user": {
            "id": user_id,
            "username": user_data.username,
            "email": user_data.email,
            "avatar_color": user_doc["avatar_color"],
        },
    }


@router.post("/login")
async def login(credentials: UserLogin):
    """
    Authenticate a user and return a JWT token.

    Security:
    - Generic error message prevents email enumeration attacks
    - Password verified against bcrypt hash
    """
    user = await db.users.find_one({"email": credentials.email})

    if not user or not verify_password(credentials.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    user_id = str(user["_id"])
    token = create_access_token(user_id, user["username"])

    return {
        "token": token,
        "user": {
            "id": user_id,
            "username": user["username"],
            "email": user["email"],
            "avatar_color": user.get("avatar_color", "#6366f1"),
        },
    }

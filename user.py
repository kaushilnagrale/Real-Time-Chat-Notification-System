"""
User Model
Defines the schema for user documents in MongoDB.

Concepts:
- Pydantic models for validation and serialization
- Password hashing with bcrypt for security
- MongoDB document structure with ObjectId handling
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime
from bson import ObjectId


class PyObjectId(str):
    """Custom type for MongoDB ObjectId serialization."""

    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return str(v)


class UserCreate(BaseModel):
    """Schema for user registration."""
    username: str = Field(..., min_length=3, max_length=30)
    email: EmailStr
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    """Schema for user login."""
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """Schema for user data in API responses (no password)."""
    id: str
    username: str
    email: str
    avatar_color: str
    is_online: bool = False
    last_seen: Optional[datetime] = None
    created_at: datetime


class UserInDB(BaseModel):
    """Full user document as stored in MongoDB."""
    username: str
    email: str
    hashed_password: str
    avatar_color: str = "#6366f1"
    is_online: bool = False
    last_seen: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

"""
JWT Authentication Handler

Concepts:
- JSON Web Tokens (JWT): Stateless authentication tokens containing
  encoded user claims, signed with a secret key.
- Token Flow:
  1. User sends credentials → Server verifies → Server issues JWT
  2. Client stores JWT → Sends in Authorization header on each request
  3. Server decodes JWT → Extracts user identity → Authorizes request
- bcrypt: Adaptive hash function for password storage. Uses salt rounds
  to make brute-force attacks computationally expensive.
"""

from datetime import datetime, timedelta
from typing import Optional
import jwt
from passlib.context import CryptContext
from fastapi import HTTPException, Depends, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from config import settings

# Password hashing context using bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# FastAPI security scheme for Bearer token extraction
security = HTTPBearer()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(user_id: str, username: str) -> str:
    """
    Create a JWT access token.

    Payload contains:
    - sub: Subject (user ID) — standard JWT claim
    - username: Custom claim for display purposes
    - exp: Expiration time — token auto-invalidates after this
    - iat: Issued-at time — when the token was created
    """
    payload = {
        "sub": user_id,
        "username": username,
        "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRATION_MINUTES),
        "iat": datetime.utcnow(),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Decode and validate a JWT token.
    Raises HTTPException if token is expired or invalid.
    """
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """
    FastAPI dependency that extracts and validates the current user
    from the Authorization header.

    Usage in route:
        @app.get("/protected")
        async def protected_route(user: dict = Depends(get_current_user)):
            return {"user_id": user["sub"]}
    """
    payload = decode_token(credentials.credentials)
    return {"user_id": payload["sub"], "username": payload["username"]}


def get_token_from_query(token: str = Query(...)) -> dict:
    """
    Extract user from query parameter token.
    Used for WebSocket connections since browsers can't send
    custom headers during the WebSocket handshake.
    """
    return decode_token(token)

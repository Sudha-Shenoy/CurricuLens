"""
CurricuLens Authentication API Routes
Handles user registration, login, session verification, and logout.
"""

from typing import Optional
from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.services.auth_service import (
    register_user,
    login_user,
    get_user_from_token,
    logout_token,
    AuthError,
)
from app.services.auth_guard import extract_strict_bearer_token

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    name: str = Field(..., description="Full name of the user")
    email: str = Field(..., description="Email address")
    password: str = Field(..., description="Account password (min 8 chars, letters + numbers)")
    confirm_password: str = Field(..., description="Password confirmation")


class LoginRequest(BaseModel):
    email: str = Field(..., description="Registered email address")
    password: str = Field(..., description="Account password")


def _extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    return extract_strict_bearer_token(authorization)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_endpoint(payload: RegisterRequest):
    """Registers a new user account with PBKDF2-hashed credentials."""
    try:
        return register_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            confirm_password=payload.confirm_password,
        )
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}",
        )


@router.post("/login", status_code=status.HTTP_200_OK)
def login_endpoint(payload: LoginRequest):
    """Authenticates user credentials and issues a session token."""
    try:
        return login_user(email=payload.email, password=payload.password)
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}",
        )


@router.get("/me", status_code=status.HTTP_200_OK)
def me_endpoint(authorization: Optional[str] = Header(None)):
    """Verifies the active Bearer token and returns current user info."""
    token = _extract_bearer_token(authorization)
    try:
        user = get_user_from_token(token)
        return {"success": True, "user": user}
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e))


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout_endpoint(authorization: Optional[str] = Header(None)):
    """Invalidates the active session token."""
    token = _extract_bearer_token(authorization)
    logout_token(token)
    return {"success": True, "message": "Logged out successfully."}

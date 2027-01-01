"""Pydantic models for authentication API responses."""

from __future__ import annotations

from pydantic import BaseModel


class AuthRequest(BaseModel):
    """Login request body."""

    email: str
    password: str


class AuthResponse(BaseModel):
    """Successful login response with JWT token."""

    access_token: str
    token_type: str = "bearer"
    user_id: int
    email: str
    role: str
    company_id: int


class UserResponse(BaseModel):
    """User info returned from /auth/me."""

    id: int
    email: str
    role: str
    company_id: int
    company_name: str | None = None
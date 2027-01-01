"""
EcoGen-AI Authentication Module
===============================
JWT-based authentication with role-based access control for a single company model.

Users can be:
- Admin (company administrator, full access to all employee data)
- Employee (individual user, access only to their own GPU data)
"""

import os
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional, Annotated

from fastapi import FastAPI, Depends, HTTPException, Header, Query, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
import jwt
from sqlalchemy.orm import Session

# Try importing from local, fallback to parent path
try:
    from ..users.models import User, Company, Role
    from ..ingestion_layer.database.db import get_database, engine
except ImportError:
    from src.users.models import User, Company, Role
    from src.ingestion_layer.database.db import get_database, engine

# JWT Configuration
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "eco-gen-secret-key-dev-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

security = HTTPBearer()

auth_app = FastAPI(
    title="EcoGen-AI Authentication",
    description="JWT authentication and role-based access control",
    version="1.0.0",
)


# Token models
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    email: str
    role: str
    company_id: int


class TokenData(BaseModel):
    user_id: Optional[int] = None
    role: Optional[str] = None
    company_id: Optional[int] = None


class UserResponse(BaseModel):
    id: int
    email: str
    first_name: str = ""
    last_name: str = ""
    role: str
    company_id: int
    company_name: str = ""

    model_config = {"from_attributes": True}


# Initialize roles on startup
def init_roles(db: Session) -> dict[str, int]:
    """Ensure roles exist and return role_id mapping."""
    roles = {}
    for role_name in ["admin", "employee"]:
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name)
            db.add(role)
            db.commit()
            db.refresh(role)
        roles[role_name] = role.id
    return roles


def create_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create a JWT token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode["exp"] = expire
    to_encode["iat"] = datetime.utcnow()
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> TokenData:
    """Verify JWT token and return token data."""
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = int(payload.get("sub", "0"))
        role: str = payload.get("role")
        company_id: int = payload.get("company_id")

        if user_id is None or user_id == 0:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        return TokenData(user_id=user_id, role=role, company_id=company_id)
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def get_current_user(
    token_data: TokenData = Depends(verify_token),
    db: Session = Depends(get_database)
) -> User:
    """Get current user from token."""
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Get current active user."""
    return current_user


# Admin required decorator
def require_admin(current_user: User = Depends(get_current_user), db: Session = Depends(get_database)):
    """Require admin role for endpoint access."""
    role = db.query(Role).filter(Role.id == current_user.role_id).first()
    if not role or role.name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


# Startup
@auth_app.on_event("startup")
def on_startup():
    """Initialize auth module."""
    with Session(bind=engine) as db:
        init_roles(db)


@auth_app.post("/login", response_model=Token)
def login(
    email: str,
    password: str,
    db: Session = Depends(get_database)
):
    """
    Login endpoint - accepts email and password as form data or JSON body.
    Returns JWT token on success.
    """
    # Check if email/password were provided
    if not email or not password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email and password required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Hash the provided password and compare
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    user = db.query(User).filter(
        User.email == email,
        User.password_hash == password_hash
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Get user's role
    role = db.query(Role).filter(Role.id == user.role_id).first()

    # Create token (sub must be a string for JWT)
    token = create_token({
        "sub": str(user.id),
        "role": role.name if role else "employee",
        "company_id": user.company_id
    })

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.id,
        "email": email,
        "role": role.name if role else "employee",
        "company_id": user.company_id
    }


@auth_app.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_database)
):
    """Get current user info."""
    role = db.query(Role).filter(Role.id == current_user.role_id).first()
    company = db.query(Company).filter(Company.id == current_user.company_id).first()

    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        first_name=current_user.first_name or "",
        last_name=current_user.last_name or "",
        role=role.name if role else "employee",
        company_id=current_user.company_id,
        company_name=company.name if company else ""
    )


@auth_app.get("/verify", response_model=dict)
def verify_token_endpoint(token_data: TokenData = Depends(verify_token)):
    """Verify that the token is valid."""
    return {
        "valid": True,
        "user_id": token_data.user_id,
        "role": token_data.role,
        "company_id": token_data.company_id
    }


# Register endpoint for initial setup
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    first_name: str = ""
    last_name: str = ""
    role: str = "employee"  # "admin" or "employee"


@auth_app.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    user_data: UserCreate,
    db: Session = Depends(get_database)
):
    """
    Register a new user. Primarily for initial setup.
    In production, this would be admin-only or disabled.
    """
    # Check if user exists
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Get or create role
    role = db.query(Role).filter(Role.name == user_data.role).first()
    if not role:
        role = Role(name=user_data.role)
        db.add(role)
        db.commit()
        db.refresh(role)

    # Create company if needed (for simplicity, use company_id=1)
    company = db.query(Company).first()
    if not company:
        company = Company(name="EcoGen AI Company")
        db.add(company)
        db.commit()
        db.refresh(company)

    # Create user
    password_hash = hashlib.sha256(user_data.password.encode()).hexdigest()
    user = User(
        email=user_data.email,
        password_hash=password_hash,
        company_id=company.id,
        role_id=role.id,
        first_name=user_data.first_name,
        last_name=user_data.last_name
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return UserResponse(
        id=user.id,
        email=user.email,
        first_name=user.first_name or "",
        last_name=user.last_name or "",
        role=user_data.role,
        company_id=user.company_id,
        company_name=company.name
    )
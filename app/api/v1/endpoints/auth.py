from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_owner
from app.db.session import get_db
from app.models.user import User
from app.schemas.token import LoginRequest, Token
from app.schemas.user import UserCreate, UserResponse
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/login", response_model=Token, summary="User login with JSON")
def login_json(
    login_data: LoginRequest,
    db: Annotated[Session, Depends(get_db)]
) -> Token:
    """Authenticate a user using JSON payload and return an access token."""
    auth_service = AuthService(db)
    return auth_service.login(login_data.email, login_data.password)


@router.post("/login-form", response_model=Token, summary="OAuth2 compatible token login for Swagger UI")
def login_form(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)]
) -> Token:
    """OAuth2 compatible token login for Swagger UI interactive authentication."""
    auth_service = AuthService(db)
    return auth_service.login(form_data.username, form_data.password)


@router.get("/me", response_model=UserResponse, summary="Get current logged in user")
def get_me(
    current_user: Annotated[User, Depends(get_current_active_user)]
) -> UserResponse:
    """Return the profile information of the currently authenticated user."""
    return UserResponse.model_validate(current_user)


@router.post("/register", response_model=UserResponse, summary="Register a new user (Owner only)")
def register_user(
    user_in: UserCreate,
    current_user: Annotated[User, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)]
) -> UserResponse:
    """Allows an OWNER to create new supervisor or owner accounts."""
    auth_service = AuthService(db)
    created_user = auth_service.create_user(user_in)
    return UserResponse.model_validate(created_user)

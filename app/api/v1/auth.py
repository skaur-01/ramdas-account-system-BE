from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.user import User
from app.schemas.auth import CurrentUser, LoginRequest, RegisterRequest, Token, UserOut
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return AuthService(db).authenticate(payload)


@router.post("/login/form", response_model=Token, include_in_schema=False)
def login_form(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return AuthService(db).authenticate(LoginRequest(email=form.username, password=form.password))


@router.post("/register", response_model=UserOut, dependencies=[Depends(require_admin)])
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = AuthService(db).register(payload)
    return UserOut(
        id=user.id, email=user.email, full_name=user.full_name,
        is_active=user.is_active, role=user.role.name,
    )


@router.get("/me", response_model=CurrentUser)
def me(user: User = Depends(get_current_user)):
    return CurrentUser(
        id=user.id, email=user.email, full_name=user.full_name,
        is_active=user.is_active, role=user.role.name,
    )

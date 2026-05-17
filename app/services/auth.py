from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.users import RoleRepository, UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, Token


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.roles = RoleRepository(db)

    def authenticate(self, payload: LoginRequest) -> Token:
        user = self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is disabled")
        token = create_access_token(user.id, extra={"role": user.role.name, "email": user.email})
        return Token(access_token=token)

    def register(self, payload: RegisterRequest) -> User:
        existing = self.users.get_by_email(payload.email)
        if existing:
            raise HTTPException(status_code=400, detail="Email already in use")
        role = self.roles.get_by_name(payload.role.lower())
        if not role:
            raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role}'")
        user = User(
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role_id=role.id,
            is_active=True,
        )
        return self.users.add(user)

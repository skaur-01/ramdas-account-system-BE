from typing import Iterable

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.business import Business
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
        user_id = int(payload.get("sub"))
    except (ValueError, TypeError):
        raise credentials_exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_exc
    return user


def get_current_business(
    x_business_id: int | None = Header(default=None, alias="X-Business-Id"),
    db: Session = Depends(get_db),
) -> Business:
    """
    Resolve the active business from the `X-Business-Id` header. Falls back to
    the first active business if the header is missing — convenient for tools
    like Postman / Swagger and for the very first frontend request before the
    user has picked a business.
    """
    biz: Business | None = None
    if x_business_id is not None:
        biz = db.get(Business, x_business_id)
    if biz is None:
        biz = db.scalar(
            select(Business).where(Business.active == True).order_by(Business.id).limit(1)  # noqa: E712
        )
    if biz is None:
        raise HTTPException(status_code=400, detail="No active business configured")
    if not biz.active:
        raise HTTPException(status_code=400, detail=f"Business '{biz.name}' is inactive")
    return biz


def get_optional_business(
    x_business_id: int | None = Header(default=None, alias="X-Business-Id"),
    db: Session = Depends(get_db),
) -> Business | None:
    """
    For endpoints (like reports) that can run scoped OR consolidated.
    Returns None when no header is sent — the caller decides how to handle that.
    """
    if x_business_id is None:
        return None
    biz = db.get(Business, x_business_id)
    if biz is None:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def require_roles(*allowed: str):
    allowed_set = {r.lower() for r in allowed}

    def dependency(user: User = Depends(get_current_user)) -> User:
        role_name = (user.role.name if user.role else "").lower()
        if role_name not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {sorted(allowed_set)}",
            )
        return user

    return dependency


def require_admin(user: User = Depends(get_current_user)) -> User:
    if (user.role.name if user.role else "").lower() != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def require_manager_or_admin(user: User = Depends(get_current_user)) -> User:
    role = (user.role.name if user.role else "").lower()
    if role not in {"admin", "manager"}:
        raise HTTPException(status_code=403, detail="Manager or Admin only")
    return user

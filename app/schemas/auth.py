from pydantic import BaseModel, EmailStr


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    role: str

    model_config = {"from_attributes": True}


class CurrentUser(UserOut):
    pass


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role: str = "staff"

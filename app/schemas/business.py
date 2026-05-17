from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class BusinessBase(BaseModel):
    code: str = Field(min_length=1, max_length=20, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=200)
    tagline: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    gst_number: str | None = Field(default=None, max_length=30)
    pan_number: str | None = Field(default=None, max_length=20)
    bank_details: str | None = None
    terms: str | None = None
    active: bool = True


class BusinessCreate(BusinessBase):
    pass


class BusinessUpdate(BaseModel):
    name: str | None = None
    tagline: str | None = None
    address: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    gst_number: str | None = None
    pan_number: str | None = None
    bank_details: str | None = None
    terms: str | None = None
    active: bool | None = None


class BusinessOut(BusinessBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class PartyBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    gst_number: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=500)
    active: bool = True
    # If this party is actually one of YOUR other businesses, set its id here.
    # The system will auto-create matching entries in that linked business.
    linked_business_id: int | None = None


class PartyCreate(PartyBase):
    pass


class PartyUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    gst_number: str | None = None
    notes: str | None = None
    active: bool | None = None
    linked_business_id: int | None = None


class PartyOut(PartyBase):
    id: int
    business_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

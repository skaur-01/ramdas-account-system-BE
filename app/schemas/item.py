from datetime import datetime

from pydantic import BaseModel, Field


class ItemBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    unit: str = Field(default="Ton", max_length=20)
    description: str | None = Field(default=None, max_length=500)
    active: bool = True


class ItemCreate(ItemBase):
    pass


class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    unit: str | None = Field(default=None, max_length=20)
    description: str | None = Field(default=None, max_length=500)
    active: bool | None = None


class ItemOut(ItemBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import Role


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str | None
    role: Role
    created_at: datetime


class ProfilePage(BaseModel):
    items: list[ProfileOut]
    page: int
    size: int
    total: int

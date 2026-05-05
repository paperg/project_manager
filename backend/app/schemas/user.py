from pydantic import BaseModel, Field

from app.schemas.common import UserRole


class UserInDB(BaseModel):
    id: str = Field(alias="_id")
    username: str
    full_name: str
    role: UserRole
    hashed_password: str


class UserPublic(BaseModel):
    id: str
    username: str
    full_name: str
    role: UserRole
    total_score: float = 0

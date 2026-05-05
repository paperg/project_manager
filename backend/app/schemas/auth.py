from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserPublic


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    username: str = Field(min_length=1, max_length=50)
    full_name: str | None = Field(default=None, min_length=1, max_length=100, alias="fullName")
    password: str = Field(min_length=1, max_length=100)


class ResetPasswordRequest(BaseModel):
    password: str = Field(min_length=1)


class ChangePasswordByCredentialRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    old_password: str = Field(min_length=1, max_length=100)
    new_password: str = Field(min_length=1)


class UpdateUserNameRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic

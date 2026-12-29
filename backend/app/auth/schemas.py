from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

Role = Literal["admin", "operator", "reviewer"]

class User(BaseModel):
    id: UUID
    username: str
    role: Role
    active: bool

class Login(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    username: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_.-]*$")
    password: str = Field(min_length=1, max_length=128)

class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: User

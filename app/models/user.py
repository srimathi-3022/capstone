from pydantic import BaseModel
from typing import Optional


class User(BaseModel):
    email: str
    password: str
    role: str
    name: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    email: str
    role: str
    name: Optional[str] = None

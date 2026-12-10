from pydantic import BaseModel, EmailStr, Field
from .models import UserRole

# Pydantic schmea for register a new user
class UserCreate(BaseModel):
    firstname: str = Field(min_length=1, max_length=100)
    lastname: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
from pydantic import BaseModel, EmailStr, Field

# Pydantic schema for user login
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

# Pydantic schema for token response
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
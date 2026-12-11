from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from . config import settings

password_hash = PasswordHash.recommended()

# Method to hash the given plain password
def hash_password(password: str) -> str:
    return password_hash.hash(password)

# Method to verify the given plain password and hashdd password
def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)

# Method to create access token
def create_access_token(data: dict) -> str:
    payload = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload.update(
        {   
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": expire
        }
    )

    access_token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    return access_token

# Method to create refresh token
def create_refresh_token(data: dict) -> str:
    payload = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    payload.update(
        {
            "type": "refresh",
            "iat": datetime.now(timezone.utc),
            "exp": expire
        }
    )

    refresh_token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    return refresh_token

# Method to decode the access token
def decode_access_token(token: str) -> dict:
    token_payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms = [settings.JWT_ALGORITHM]
    )

    return token_payload
from datetime import datetime, timedelta, timezone

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

import jwt

from app.core.config import settings

ALGORITHM = 'HS256'
_passwords = PasswordHasher()


def hash_password(password: str) -> str:
    return _passwords.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        if hashed.startswith('$2'):
            # Existing bcrypt accounts. Never truncate a password to fit.
            data = plain.encode('utf-8')
            return len(data) <= 72 and bcrypt.checkpw(data, hashed.encode('utf-8'))
        return _passwords.verify(hashed, plain)
    except (VerificationError, InvalidHashError, ValueError):
        return False


def create_access_token(user_id: str, email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.auth_token_expire_minutes)
    payload = {'sub': user_id, 'email': email, 'exp': expire}
    return jwt.encode(payload, settings.auth_secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.auth_secret_key, algorithms=[ALGORITHM])

import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher()
_dummy_hash = _password_hasher.hash("rembly-dummy-password")


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_password_hasher.hash, password)


async def verify_password(password_hash: str, password: str) -> bool:
    try:
        return await asyncio.to_thread(_password_hasher.verify, password_hash, password)
    except (VerificationError, VerifyMismatchError):
        return False


async def verify_without_user(password: str) -> bool:
    return await verify_password(_dummy_hash, password)


def password_needs_rehash(password_hash: str) -> bool:
    return _password_hasher.check_needs_rehash(password_hash)

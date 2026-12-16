import asyncio
import hashlib
import secrets
import time

from fastapi import HTTPException
from pydantic import SecretStr

from app.core.config import ACCESS_TOKEN_TTL, REFRESH_TOKEN_TTL
from app.models.blog import Token, User
from app.repositories.users import UserRepository
from app.schemas.blog import Login, PasswordChange, Register, Tokens


def hash_password(password: str, salt: str | None = None) -> str:
    """Создать новую соль для регистрации либо повторить хеширование при входе."""
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=67108864
    )
    return salt + ":" + key.hex()


async def matches(user: User, password: SecretStr) -> bool:
    salt = user.password_hash.split(":")[0]
    candidate = await asyncio.to_thread(hash_password, password.get_secret_value(), salt)
    return secrets.compare_digest(candidate, user.password_hash)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class AuthService:
    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    async def register(self, data: Register) -> User:
        hashed = await asyncio.to_thread(hash_password, data.password.get_secret_value())
        user = await self.repo.add(data.login, data.first_name, data.last_name, hashed)
        if user is None:
            raise HTTPException(409, "Логин уже занят")
        return user

    async def login(self, data: Login) -> Tokens:
        user = await self.repo.find(data.login)
        if not user or not await matches(user, data.password):
            raise HTTPException(401, "Неверный логин или пароль")
        return await self.issue(user.id)

    async def by_access(self, token: str) -> User | None:
        return await self.repo.by_access(digest(token))

    async def issue(self, user_id: int) -> Tokens:
        # Клиент получает токены, а в SQLite попадают только их SHA-256 отпечатки.
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(time.time())
        await self.repo.save_tokens(
            [
                Token(
                    user_id=user_id,
                    digest=digest(access),
                    kind="access",
                    expires_at=now + ACCESS_TOKEN_TTL,
                ),
                Token(
                    user_id=user_id,
                    digest=digest(refresh),
                    kind="refresh",
                    expires_at=now + REFRESH_TOKEN_TTL,
                ),
            ]
        )
        return Tokens(access_token=access, refresh_token=refresh)

    async def refresh(self, token: str) -> Tokens:
        user_id = await self.repo.consume_refresh(digest(token))
        if not user_id:
            raise HTTPException(401, "Недействительный токен обновления")
        return await self.issue(user_id)

    async def change_password(self, user: User, data: PasswordChange) -> None:
        if not await matches(user, data.old_password):
            raise HTTPException(403, "Текущий пароль неверен")
        if data.old_password == data.new_password:
            raise HTTPException(400, "Новый пароль совпадает с текущим")
        user.password_hash = await asyncio.to_thread(
            hash_password, data.new_password.get_secret_value()
        )
        await self.repo.revoke(user.id)

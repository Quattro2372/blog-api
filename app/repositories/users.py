import time

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.blog import Token, User


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def find(self, login: str) -> User | None:
        return await self.db.scalar(select(User).where(User.login == login))

    async def add(
        self, login: str, first_name: str, last_name: str, password_hash: str
    ) -> User | None:
        # Только конфликт по логину даёт пустой результат. Другие ошибки БД не скрываем.
        stmt = (
            insert(User)
            .values(
                login=login, first_name=first_name, last_name=last_name, password_hash=password_hash
            )
            .on_conflict_do_nothing(index_elements=[User.login])
            .returning(User)
        )
        user = await self.db.scalar(stmt)
        await self.db.commit()
        return user

    async def by_access(self, digest: str) -> User | None:
        return await self.db.scalar(
            select(User)
            .join(Token)
            .where(Token.digest == digest, Token.kind == "access", Token.expires_at > time.time())
        )

    async def consume_refresh(self, digest: str) -> int | None:
        # Один запрос DELETE ... RETURNING исключает повторное использование токена.
        return await self.db.scalar(
            delete(Token)
            .where(Token.digest == digest, Token.kind == "refresh", Token.expires_at > time.time())
            .returning(Token.user_id)
        )

    async def save_tokens(self, tokens: list[Token]) -> None:
        await self.db.execute(delete(Token).where(Token.expires_at <= time.time()))
        self.db.add_all(tokens)
        await self.db.commit()

    async def revoke(self, user_id: int) -> None:
        await self.db.execute(delete(Token).where(Token.user_id == user_id))
        await self.db.commit()

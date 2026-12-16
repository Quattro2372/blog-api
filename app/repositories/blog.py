from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, defer, undefer

from app.models.blog import Article, Category, Comment, Like
from app.schemas.blog import Pagination, Status


class BlogRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def categories(self) -> list[Category]:
        return list(await self.db.scalars(select(Category).order_by(Category.id)))

    async def get[T](self, model: type[T], key: int) -> T | None:
        return await self.db.get(model, key)

    async def save[T: Article | Comment](self, obj: T) -> T:
        self.db.add(obj)
        await self.db.commit()
        await self.db.refresh(obj)
        return obj

    async def remove(self, obj: Article | Comment) -> None:
        await self.db.delete(obj)
        await self.db.commit()

    async def paginate(
        self, stmt: Select, paging: Pagination, key: InstrumentedAttribute[int]
    ) -> dict[str, object]:
        total = await self.db.scalar(
            select(func.count()).select_from(stmt.with_only_columns(key).order_by(None).subquery())
        )
        rows = await self.db.scalars(
            stmt.limit(paging.size).offset((paging.page - 1) * paging.size)
        )
        return {"total": total, "page": paging.page, "size": paging.size, "items": rows.all()}

    async def articles(
        self,
        paging: Pagination,
        category_id: int | None,
        author_id: int | None,
        status: Status | None,
    ) -> dict[str, object]:
        # Черновики в кабинете сортируются по последнему сохранению.
        order = Article.published_at if status == "published" else Article.updated_at
        stmt = (
            select(Article)
            .options(defer(Article.content, raiseload=True), undefer(Article.excerpt))
            .order_by(order.desc(), Article.id.desc())
        )
        if status:
            stmt = stmt.where(Article.status == status)
        if category_id:
            stmt = stmt.where(Article.category_id == category_id)
        if author_id:
            stmt = stmt.where(Article.author_id == author_id)
        return await self.paginate(stmt, paging, Article.id)

    async def view(self, article: Article) -> None:
        await self.db.execute(
            update(Article).where(Article.id == article.id).values(views=Article.views + 1)
        )
        await self.db.commit()
        await self.db.refresh(article)

    async def like(self, article: Article, user_id: int, value: bool) -> None:
        if value:
            stmt = (
                insert(Like).values(article_id=article.id, user_id=user_id).on_conflict_do_nothing()
            )
        else:
            stmt = delete(Like).where(Like.article_id == article.id, Like.user_id == user_id)
        await self.db.execute(stmt)
        await self.db.commit()
        await self.db.refresh(article)

    async def liked_ids(self, user_id: int, ids: list[int]) -> set[int]:
        stmt = select(Like.article_id).where(Like.user_id == user_id, Like.article_id.in_(ids))
        return set(await self.db.scalars(stmt))

    async def comments(
        self,
        paging: Pagination,
        article_id: int | None,
        author_id: int | None,
        hidden: bool,
        owner_id: int | None,
    ) -> dict[str, object]:
        stmt = (
            select(Comment)
            .join(Article)
            .where(Article.status == "published", Comment.hidden == hidden)
            .order_by(Comment.id.desc())
        )
        if article_id:
            stmt = stmt.where(Comment.article_id == article_id)
        if author_id:
            stmt = stmt.where(Comment.author_id == author_id)
        if hidden:
            stmt = stmt.where(Article.author_id == owner_id)
        return await self.paginate(stmt, paging, Comment.id)

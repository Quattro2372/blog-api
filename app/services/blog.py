import asyncio
from datetime import UTC, datetime

from fastapi import HTTPException

from app.models.blog import Article, Category, Comment, User
from app.repositories.blog import BlogRepository
from app.schemas.blog import (
    ArticleIn,
    ArticleOut,
    ArticlePreview,
    CommentBody,
    CommentIn,
    CommentOut,
    Page,
    Pagination,
    Status,
)
from app.services.analysis import analyze
from app.services.events import publish


def check_owner(obj: Article | Comment, user: User) -> None:
    if user.id != obj.author_id:
        raise HTTPException(403, "Действие доступно только автору")


class BlogService:
    def __init__(self, repo: BlogRepository) -> None:
        self.repo = repo

    async def categories(self) -> list[Category]:
        return await self.repo.categories()

    async def articles(
        self,
        paging: Pagination,
        viewer: User | None,
        category_id: int | None,
        author_id: int | None,
        status: Status | None,
    ) -> Page[ArticlePreview]:
        result = await self.repo.articles(paging, category_id, author_id, status)
        page = Page[ArticlePreview].model_validate(result)
        if viewer:
            liked = await self.repo.liked_ids(viewer.id, [a.id for a in page.items])
            for item in page.items:
                item.liked = item.id in liked
        return page

    @staticmethod
    def output(article: Article, liked: bool) -> ArticleOut:
        result = ArticleOut.model_validate(article)
        result.liked = liked
        return result

    async def get_article(self, article_id: int, viewer: User | None = None) -> Article:
        """Без viewer доступны только публикации, даже при прямом обращении по ID."""
        article = await self.repo.get(Article, article_id)
        if not article or (
            article.status == "draft" and (not viewer or viewer.id != article.author_id)
        ):
            raise HTTPException(404, "Статья не найдена")
        return article

    async def read(self, article_id: int, viewer: User | None) -> ArticleOut:
        article = await self.get_article(article_id, viewer)
        is_author = viewer is not None and viewer.id == article.author_id
        if article.status == "published" and not is_author:
            await self.repo.view(article)
        liked = viewer and await self.repo.liked_ids(viewer.id, [article.id])
        return self.output(article, bool(liked))

    async def write(self, data: ArticleIn, user: User, article_id: int | None = None) -> ArticleOut:
        if article_id is None:
            article = Article(author_id=user.id)
        else:
            article = await self.get_article(article_id, user)
            check_owner(article, user)
        if not await self.repo.get(Category, data.category_id):
            raise HTTPException(404, "Категория не найдена")
        # Уведомляем читателей только при переходе в опубликованное состояние.
        new_post = article.status != "published" and data.status == "published"
        analysis = await asyncio.to_thread(analyze, data.title + ". " + data.content)
        article.title = data.title
        article.content = data.content
        article.category_id = data.category_id
        article.status = data.status
        article.sentiment = analysis["sentiment"]
        article.age_rating = analysis["age_rating"]
        article.updated_at = datetime.now(UTC).replace(tzinfo=None)
        if new_post and article.published_at is None:
            article.published_at = article.updated_at
        await self.repo.save(article)
        if new_post:
            await publish(article.id)
        liked = await self.repo.liked_ids(user.id, [article.id])
        return self.output(article, bool(liked))

    async def delete_article(self, article_id: int, user: User) -> None:
        article = await self.get_article(article_id, user)
        check_owner(article, user)
        await self.repo.remove(article)

    async def like(self, article_id: int, user: User, value: bool) -> ArticleOut:
        article = await self.get_article(article_id)
        await self.repo.like(article, user.id, value)
        return self.output(article, value)

    async def comments(
        self,
        paging: Pagination,
        article_id: int | None,
        author_id: int | None,
        hidden: bool,
        viewer: User | None,
    ) -> Page[CommentOut]:
        if hidden and not viewer:
            raise HTTPException(401, "Требуется вход")
        return Page[CommentOut].model_validate(
            await self.repo.comments(
                paging, article_id, author_id, hidden, viewer.id if viewer else None
            )
        )

    async def get_comment(self, comment_id: int, viewer: User | None) -> Comment:
        comment = await self.repo.get(Comment, comment_id)
        if not comment:
            raise HTTPException(404, "Комментарий не найден")
        article = await self.get_article(comment.article_id)
        if comment.hidden and (
            not viewer or viewer.id not in (article.author_id, comment.author_id)
        ):
            raise HTTPException(404, "Комментарий не найден")
        return comment

    async def add_comment(self, data: CommentIn, user: User) -> Comment:
        await self.get_article(data.article_id)
        return await self.repo.save(Comment(author_id=user.id, **data.model_dump()))

    async def edit_comment(self, comment_id: int, data: CommentBody, user: User) -> Comment:
        comment = await self.get_comment(comment_id, user)
        check_owner(comment, user)
        comment.content = data.content
        return await self.repo.save(comment)

    async def delete_comment(self, comment_id: int, user: User) -> None:
        comment = await self.get_comment(comment_id, user)
        check_owner(comment, user)
        await self.repo.remove(comment)

    async def moderate(self, comment_id: int, user: User, hidden: bool) -> Comment:
        comment = await self.get_comment(comment_id, user)
        article = await self.get_article(comment.article_id)
        check_owner(article, user)
        comment.hidden = hidden
        return await self.repo.save(comment)

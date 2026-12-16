from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.dependencies import Blog, Current, Paging, Viewer
from app.models.blog import Category
from app.schemas.blog import (
    ArticleIn,
    ArticleOut,
    ArticlePreview,
    CategoryOut,
    Identifier,
    Page,
    Status,
)
from app.services.events import events

router = APIRouter(tags=["Статьи"])


@router.get("/events", response_class=StreamingResponse)
async def updates() -> StreamingResponse:
    """Поток уведомлений о публикациях в формате Server-Sent Events."""
    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@router.get("/categories", response_model=list[CategoryOut])
async def categories(service: Blog) -> list[Category]:
    """Список категорий."""
    return await service.categories()


@router.get("/articles", response_model=Page[ArticlePreview])
async def feed(
    service: Blog,
    paging: Paging,
    viewer: Viewer,
    category_id: Identifier | None = None,
    author_id: Identifier | None = None,
) -> Page[ArticlePreview]:
    """Лента опубликованных статей."""
    return await service.articles(paging, viewer, category_id, author_id, "published")


@router.get("/me/articles", response_model=Page[ArticlePreview])
async def cabinet(
    service: Blog,
    paging: Paging,
    user: Current,
    category_id: Identifier | None = None,
    status: Status | None = None,
) -> Page[ArticlePreview]:
    """Мои публикации и черновики."""
    return await service.articles(paging, user, category_id, user.id, status)


@router.post("/articles", response_model=ArticleOut, status_code=201)
async def create(data: ArticleIn, user: Current, service: Blog) -> ArticleOut:
    """Создать статью. По умолчанию сохраняется черновик."""
    return await service.write(data, user)


@router.get("/articles/{article_id}", response_model=ArticleOut)
async def read(article_id: Identifier, viewer: Viewer, service: Blog) -> ArticleOut:
    """Прочитать статью. Открытия автором не учитываются в просмотрах."""
    return await service.read(article_id, viewer)


@router.put("/articles/{article_id}", response_model=ArticleOut)
async def edit(article_id: Identifier, data: ArticleIn, user: Current, service: Blog) -> ArticleOut:
    """Заменить статью, опубликовать её или вернуть в черновики."""
    return await service.write(data, user, article_id)


@router.delete("/articles/{article_id}", status_code=204)
async def remove(article_id: Identifier, user: Current, service: Blog) -> None:
    """Удалить свою статью вместе с комментариями и лайками."""
    await service.delete_article(article_id, user)


@router.put("/articles/{article_id}/like", response_model=ArticleOut)
async def like(article_id: Identifier, user: Current, service: Blog) -> ArticleOut:
    """Поставить лайк."""
    return await service.like(article_id, user, True)


@router.delete("/articles/{article_id}/like", response_model=ArticleOut)
async def unlike(article_id: Identifier, user: Current, service: Blog) -> ArticleOut:
    """Снять лайк."""
    return await service.like(article_id, user, False)

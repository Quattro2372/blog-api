from fastapi import APIRouter

from app.api.dependencies import Blog, Current, Paging, Viewer
from app.models.blog import Comment
from app.schemas.blog import CommentBody, CommentIn, CommentOut, Identifier, Moderation, Page

router = APIRouter(prefix="/comments", tags=["Комментарии"])


@router.get("", response_model=Page[CommentOut])
async def comments(
    service: Blog,
    paging: Paging,
    viewer: Viewer,
    article_id: Identifier | None = None,
    author_id: Identifier | None = None,
    hidden: bool = False,
) -> Page[CommentOut]:
    """Комментарии с фильтрами. Скрытые видны в списке только автору статьи."""
    return await service.comments(paging, article_id, author_id, hidden, viewer)


@router.post("", response_model=CommentOut, status_code=201)
async def create(data: CommentIn, user: Current, service: Blog) -> Comment:
    """Добавить комментарий к публикации."""
    return await service.add_comment(data, user)


@router.get("/{comment_id}", response_model=CommentOut)
async def read(comment_id: Identifier, viewer: Viewer, service: Blog) -> Comment:
    """Прочитать комментарий."""
    return await service.get_comment(comment_id, viewer)


@router.put("/{comment_id}", response_model=CommentOut)
async def edit(comment_id: Identifier, data: CommentBody, user: Current, service: Blog) -> Comment:
    """Отредактировать свой комментарий."""
    return await service.edit_comment(comment_id, data, user)


@router.delete("/{comment_id}", status_code=204)
async def remove(comment_id: Identifier, user: Current, service: Blog) -> None:
    """Удалить свой комментарий."""
    await service.delete_comment(comment_id, user)


@router.patch("/{comment_id}/moderation", response_model=CommentOut)
async def moderate(
    comment_id: Identifier, data: Moderation, user: Current, service: Blog
) -> Comment:
    """Автор статьи может скрыть или восстановить комментарий."""
    return await service.moderate(comment_id, user, data.hidden)

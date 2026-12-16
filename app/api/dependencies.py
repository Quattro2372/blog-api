from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.core.database import get_db
from app.models.blog import User
from app.repositories.blog import BlogRepository
from app.repositories.users import UserRepository
from app.schemas.blog import Pagination
from app.services.auth import AuthService
from app.services.blog import BlogService

Database = Annotated[AsyncSession, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def auth_service(db: Database) -> AuthService:
    return AuthService(UserRepository(db))


Auth = Annotated[AuthService, Depends(auth_service)]


def blog_service(db: Database) -> BlogService:
    return BlogService(BlogRepository(db))


Blog = Annotated[BlogService, Depends(blog_service)]


async def optional_user(
    request: Request,
    service: Auth,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User | None:
    if not credentials and "authorization" not in request.headers:
        return None
    if credentials:
        user = await service.by_access(credentials.credentials)
        if user:
            return user
    raise HTTPException(401, "Сеанс истёк. Войдите снова", headers={"WWW-Authenticate": "Bearer"})


Viewer = Annotated[User | None, Depends(optional_user)]


async def require_user(user: Viewer) -> User:
    if not user:
        raise HTTPException(401, "Требуется вход", headers={"WWW-Authenticate": "Bearer"})
    return user


Current = Annotated[User, Depends(require_user)]


def pagination(
    page: int = Query(1, ge=1, le=1000000),
    size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> Pagination:
    return Pagination(page=page, size=size)


Paging = Annotated[Pagination, Depends(pagination)]

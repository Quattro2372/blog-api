from fastapi import APIRouter

from app.api.dependencies import Auth, Current
from app.models.blog import User
from app.schemas.blog import Login, PasswordChange, Profile, Refresh, Register, Tokens

router = APIRouter(tags=["Пользователи"])


@router.post("/auth/register", status_code=201, response_model=Profile)
async def register(data: Register, service: Auth) -> User:
    """Зарегистрироваться."""
    return await service.register(data)


@router.post("/auth/login", response_model=Tokens)
async def login(data: Login, service: Auth) -> Tokens:
    """Получить пару токенов."""
    return await service.login(data)


@router.post("/auth/refresh", response_model=Tokens)
async def refresh(data: Refresh, service: Auth) -> Tokens:
    """Обменять одноразовый refresh-токен на новую пару."""
    return await service.refresh(data.refresh_token)


@router.put("/auth/password", status_code=204)
async def password(data: PasswordChange, user: Current, service: Auth) -> None:
    """Сменить пароль и завершить все сеансы."""
    await service.change_password(user, data)


@router.get("/me", response_model=Profile)
async def profile(user: Current) -> User:
    """Мой профиль."""
    return user

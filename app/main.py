import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import articles, auth, comments
from app.core.database import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Alembic создаёт локальную БД до первого запроса и при запуске без Docker.
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    await asyncio.to_thread(command.upgrade, config, "head")
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="Платформа для блогов", version="1.0.0", lifespan=lifespan)
for router in (auth.router, articles.router, comments.router):
    app.include_router(router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Не возвращаем введённые пароли и токены в сообщениях об ошибке.
    errors = [{k: err[k] for k in ("loc", "msg", "type")} for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})

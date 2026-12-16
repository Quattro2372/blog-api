"""Alembic uses the same database URL and metadata as the application."""

import asyncio

from alembic import context

from app.core.database import Base, engine
from app.models import blog  # noqa: F401


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


async def run():
    async with engine.connect() as connection:
        await connection.run_sync(migrate)
    await engine.dispose()


asyncio.run(run())

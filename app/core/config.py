"""Настройки базы, срок действия токенов в секундах и размер страниц."""

import os
from pathlib import Path

DB_PATH = Path(os.getenv("BLOG_DB", "blog.db")).resolve()
ACCESS_TOKEN_TTL = 30 * 60
REFRESH_TOKEN_TTL = 7 * 24 * 60 * 60
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 50

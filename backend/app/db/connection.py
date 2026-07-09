"""Database connection utilities."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

import tsurugi_dbapi as tsurugi

from app.config import settings


@contextmanager
def get_connection() -> Generator[tsurugi.Connection, None, None]:
    with tsurugi.connect(
        endpoint=settings.tsurugi_endpoint,
        user=settings.tsurugi_user,
        password=settings.tsurugi_password,
    ) as conn:
        yield conn

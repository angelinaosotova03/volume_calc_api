import logging

import tables  # noqa: registers all models with SQLModel.metadata
from db import engine as _engine
from db.calculations import get_recent, save  # noqa: F401
from sqlmodel import SQLModel

log = logging.getLogger(__name__)

__all__ = ["init", "close", "is_ready", "ping", "save", "get_recent"]


def init(database_url: str) -> None:
    _engine.setup(database_url)
    SQLModel.metadata.create_all(_engine.get())
    log.info("БД инициализирована")


def close() -> None:
    _engine.dispose()


def is_ready() -> bool:
    return _engine.ready()


def ping() -> bool:
    return _engine.ping()

import logging

import tables  # noqa: registers all models with SQLModel.metadata
from db import engine as _engine
from db.calculations import get_recent, save  # noqa: F401
from db.fields import (  # noqa: F401
    create_composition,
    create_field,
    delete_composition,
    delete_field,
    get_composition,
    get_composition_by_id,
    get_field,
    list_compositions,
    list_compositions_for_user,
    list_fields,
    update_composition,
    update_field,
)
from sqlmodel import SQLModel

log = logging.getLogger(__name__)

__all__ = [
    "init", "close", "is_ready", "ping", "save", "get_recent",
    "create_field", "list_fields", "get_field", "update_field", "delete_field",
    "create_composition", "list_compositions", "list_compositions_for_user",
    "get_composition", "get_composition_by_id", "update_composition", "delete_composition",
]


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

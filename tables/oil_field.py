from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class OilField(SQLModel, table=True):
    __tablename__ = "oil_fields"

    id:         int | None = Field(default=None, primary_key=True)
    username:   str        = Field(index=True)
    name:       str
    created_at: datetime   = Field(default_factory=lambda: datetime.now(timezone.utc))

from sqlmodel import Session, select

from db import engine
from tables.volume_calculation import VolumeCalculation


def save(data: dict) -> VolumeCalculation:
    row = VolumeCalculation(**data)
    with Session(engine.get()) as session:
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def get_recent(username: str, limit: int = 20) -> list[VolumeCalculation]:
    with Session(engine.get()) as session:
        return list(
            session.exec(
                select(VolumeCalculation)
                .where(VolumeCalculation.username == username)
                .order_by(VolumeCalculation.created_at.desc())  # type: ignore[union-attr]
                .limit(limit)
            ).all()
        )

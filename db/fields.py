from sqlmodel import Session, select

from db import engine
from tables.acid_composition import AcidComposition
from tables.oil_field import OilField


# ─── Месторождения ────────────────────────────────────────────────────────────

def create_field(username: str, name: str) -> OilField:
    row = OilField(username=username, name=name)
    with Session(engine.get()) as session:
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def list_fields(username: str) -> list[OilField]:
    with Session(engine.get()) as session:
        return list(
            session.exec(
                select(OilField)
                .where(OilField.username == username)
                .order_by(OilField.created_at.desc())  # type: ignore[union-attr]
            ).all()
        )


def get_field(field_id: int, username: str) -> OilField | None:
    with Session(engine.get()) as session:
        return session.exec(
            select(OilField).where(OilField.id == field_id, OilField.username == username)
        ).first()


def update_field(field_id: int, username: str, name: str) -> OilField | None:
    with Session(engine.get()) as session:
        row = session.exec(
            select(OilField).where(OilField.id == field_id, OilField.username == username)
        ).first()
        if row is None:
            return None
        row.name = name
        session.add(row)
        session.commit()
        session.refresh(row)
        return row


def delete_field(field_id: int, username: str) -> bool:
    with Session(engine.get()) as session:
        row = session.exec(
            select(OilField).where(OilField.id == field_id, OilField.username == username)
        ).first()
        if row is None:
            return False
        for comp in session.exec(
            select(AcidComposition).where(AcidComposition.field_id == field_id)
        ).all():
            session.delete(comp)
        session.delete(row)
        session.commit()
        return True


# ─── Кислотные составы ────────────────────────────────────────────────────────

def create_composition(field_id: int, username: str, data: dict) -> AcidComposition:
    row = AcidComposition(field_id=field_id, username=username, **data)
    with Session(engine.get()) as session:
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def list_compositions(field_id: int, username: str) -> list[AcidComposition]:
    with Session(engine.get()) as session:
        return list(
            session.exec(
                select(AcidComposition)
                .where(AcidComposition.field_id == field_id, AcidComposition.username == username)
                .order_by(AcidComposition.created_at.desc())  # type: ignore[union-attr]
            ).all()
        )


def list_compositions_for_user(username: str) -> list[tuple[AcidComposition, str]]:
    with Session(engine.get()) as session:
        rows = session.exec(
            select(AcidComposition, OilField.name)
            .join(OilField, OilField.id == AcidComposition.field_id)  # type: ignore[arg-type]
            .where(AcidComposition.username == username)
            .order_by(AcidComposition.created_at.desc())  # type: ignore[union-attr]
        ).all()
        return [(comp, field_name) for comp, field_name in rows]


def get_composition_by_id(comp_id: int, username: str) -> AcidComposition | None:
    with Session(engine.get()) as session:
        return session.exec(
            select(AcidComposition).where(AcidComposition.id == comp_id, AcidComposition.username == username)
        ).first()


def get_composition(comp_id: int, field_id: int, username: str) -> AcidComposition | None:
    with Session(engine.get()) as session:
        return session.exec(
            select(AcidComposition).where(
                AcidComposition.id == comp_id,
                AcidComposition.field_id == field_id,
                AcidComposition.username == username,
            )
        ).first()


def update_composition(comp_id: int, field_id: int, username: str, data: dict) -> AcidComposition | None:
    with Session(engine.get()) as session:
        row = session.exec(
            select(AcidComposition).where(
                AcidComposition.id == comp_id,
                AcidComposition.field_id == field_id,
                AcidComposition.username == username,
            )
        ).first()
        if row is None:
            return None
        for key, value in data.items():
            setattr(row, key, value)
        session.add(row)
        session.commit()
        session.refresh(row)
        return row


def delete_composition(comp_id: int, field_id: int, username: str) -> bool:
    with Session(engine.get()) as session:
        row = session.exec(
            select(AcidComposition).where(
                AcidComposition.id == comp_id,
                AcidComposition.field_id == field_id,
                AcidComposition.username == username,
            )
        ).first()
        if row is None:
            return False
        session.delete(row)
        session.commit()
        return True

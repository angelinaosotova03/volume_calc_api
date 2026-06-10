from datetime import datetime, timezone

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

# Список доступных дополнительных компонентов (выбираются из выпадающего списка)
ADDITIVE_NAMES = [
    "Сонкор-9022 Б",
    "Нефтенол К",
    "Алдинол МК",
    "Нефтенол ГФ",
    "ГФ-1",
    "Хлористый аммоний",
    "Нефтенол ВВД",
]


class AcidComposition(SQLModel, table=True):
    __tablename__ = "acid_compositions"

    id:          int | None = Field(default=None, primary_key=True)
    field_id:    int        = Field(foreign_key="oil_fields.id", index=True)
    username:    str        = Field(index=True)
    name:        str
    hcl:         float      = Field(default=0.0, ge=0, le=100, description="HCl, % масс.")
    citric_acid: float      = Field(default=0.0, ge=0, le=100, description="лимонная кислота, % масс.")
    acetic_acid: float      = Field(default=0.0, ge=0, le=100, description="уксусная кислота, % масс.")

    # HF и БФФА — взаимоисключающий выбор:
    # hf_mode == "hf"   → используется поле hf (доля HF в объёме КС, %)
    # hf_mode == "bffa" → используется поле bffa_chf (целевая концентрация HF, %),
    #                      масса БФФА рассчитывается по формуле на этапе расчёта объёмов
    hf_mode:     str        = Field(default="hf", description="режим: 'hf' — плавиковая кислота по %, 'bffa' — БФФА по расчёту")
    hf:          float      = Field(default=0.0, ge=0, le=100, description="HF, % об. КС (режим hf_mode='hf')")
    bffa_chf:    float      = Field(default=0.0, ge=0, le=100, description="целевая концентрация HF, % масс. (режим hf_mode='bffa')")

    # Дополнительные компоненты: список {"name": ..., "concentration": ...(% об. КС)}
    additives:   list[dict] = Field(default_factory=list, sa_column=Column(JSON))

    created_at:  datetime   = Field(default_factory=lambda: datetime.now(timezone.utc))

from datetime import datetime, timezone

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class VolumeCalculation(SQLModel, table=True):
    __tablename__ = "volume_calculations"

    id:                int | None = Field(default=None, primary_key=True)
    well_id:           str        = Field(index=True)
    username:          str        = Field(default="unknown", index=True)
    composition_id:    int | None = Field(default=None, foreign_key="acid_compositions.id", index=True)
    ks_vol:            float
    fluid_vol:         float
    tovar_kislota_vol: float
    plavikov_vol:      float
    citric_acid_vol:   float = Field(default=0.0)
    acetic_acid_vol:   float = Field(default=0.0)
    bffa_mass:         float = Field(default=0.0)
    additives:         list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    water_vol:         float
    perf_sum:          float
    created_at:        datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

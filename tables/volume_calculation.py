from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class VolumeCalculation(SQLModel, table=True):
    __tablename__ = "volume_calculations"

    id:                int | None = Field(default=None, primary_key=True)
    well_id:           str        = Field(index=True)
    username:          str        = Field(default="unknown", index=True)
    ks_vol:            float
    fluid_vol:         float
    tovar_kislota_vol: float
    hlor_bar_mass:     float
    hlor_bar_vol:      float
    stabilizer_vol:    float
    inhibitor_vol:     float
    intensifier_vol:   float
    plavikov_vol:      float
    water_vol:         float
    perf_sum:          float
    created_at:        datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

import logging
import os
import sys
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

import calc
import db
from auth import get_current_user

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
    force=True,
)

log = logging.getLogger("volume_calc_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv()
    db_url = os.getenv("DATABASE_URL", "")
    if db_url:
        try:
            db.init(db_url)
        except Exception as e:
            log.error("не удалось подключиться к БД: %s", e)
    else:
        log.warning("DATABASE_URL не задан — сохранение в БД отключено")
    yield
    db.close()


app = FastAPI(
    title="Volume Calc API",
    version="1.0.0",
    description="Расчёт объёмов реагентов для матричного кислотного ОПЗ",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter(prefix="/api/v1/volumes", tags=["volumes"])


# ─── Схемы ────────────────────────────────────────────────────────────────────

class NKTSection(BaseModel):
    d:        float = Field(..., gt=0, description="наружный диаметр НКТ, м")
    thikness: float = Field(..., gt=0, description="толщина стенки НКТ, м")
    bottom:   float = Field(..., gt=0, description="глубина низа секции, м")

    @model_validator(mode="after")
    def check_wall(self):
        if self.d <= 2 * self.thikness:
            raise ValueError("Ø НКТ должен быть > 2 × толщина стенки")
        return self


class VolumesRequest(BaseModel):
    well_id:      str              = Field(..., min_length=1)
    perf_sum:     float            = Field(..., gt=0, description="перфорированная толщина, м")
    nkt_sections: list[NKTSection] = Field(..., min_length=1)
    ek_d:         float            = Field(..., gt=0, description="наружный диаметр ЭК, м")
    ek_thikness:  float            = Field(..., gt=0, description="толщина стенки ЭК, м")
    perf_depth:   float            = Field(..., gt=0, description="глубина перфорации, м")
    grp_done:     int              = Field(0, ge=0, le=1)
    grp_mass:     float            = Field(0.0, ge=0, description="масса пропанта ГРП, т")

    @model_validator(mode="after")
    def check_geometry(self):
        if self.ek_d <= 2 * self.ek_thikness:
            raise ValueError("Ø ЭК должен быть > 2 × толщина стенки ЭК")
        if self.grp_done == 1 and self.grp_mass <= 0:
            raise ValueError("grp_mass должен быть > 0 при grp_done=1")
        return self


class VolumesResponse(BaseModel):
    well_id:           str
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


class VolumeHistoryItem(BaseModel):
    id:                int
    well_id:           str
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
    created_at:        str


# ─── Эндпоинты ────────────────────────────────────────────────────────────────

@router.post("/calculate", response_model=VolumesResponse)
def calculate_volumes(
    body: VolumesRequest,
    current_user: str = Depends(get_current_user),
):
    result = calc.calculate(
        well_id=body.well_id,
        perf_sum=body.perf_sum,
        nkt_sections=[s.model_dump() for s in body.nkt_sections],
        ek_d=body.ek_d,
        ek_thikness=body.ek_thikness,
        perf_depth=body.perf_depth,
        grp_done=body.grp_done,
        grp_mass=body.grp_mass,
    )
    if db.is_ready():
        try:
            db.save({**result, "username": current_user})
        except Exception as e:
            log.error("ошибка записи в БД: %s", e)
    return VolumesResponse(**{k: v for k, v in result.items() if k != "perf_sum"})


@router.get("/history", response_model=list[VolumeHistoryItem])
def get_history(
    limit: int = 20,
    current_user: str = Depends(get_current_user),
):
    if not db.is_ready():
        raise HTTPException(503, "БД недоступна")
    rows = db.get_recent(current_user, limit)
    return [
        VolumeHistoryItem(
            id=r["id"],
            well_id=r["well_id"],
            ks_vol=r["ks_vol"],
            fluid_vol=r["fluid_vol"],
            tovar_kislota_vol=r["tovar_kislota_vol"],
            hlor_bar_mass=r["hlor_bar_mass"],
            hlor_bar_vol=r["hlor_bar_vol"],
            stabilizer_vol=r["stabilizer_vol"],
            inhibitor_vol=r["inhibitor_vol"],
            intensifier_vol=r["intensifier_vol"],
            plavikov_vol=r["plavikov_vol"],
            water_vol=r["water_vol"],
            perf_sum=r["perf_sum"],
            created_at=r["created_at"].isoformat() if hasattr(r["created_at"], "isoformat") else str(r["created_at"]),
        )
        for r in rows
    ]


app.include_router(router)


@app.get("/health", tags=["service"])
def health():
    return {"status": "ok" if db.ping() else "degraded", "db_ready": db.is_ready()}

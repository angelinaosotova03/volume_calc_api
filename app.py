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
from tables.acid_composition import ADDITIVE_NAMES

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
fields_router = APIRouter(prefix="/api/v1/fields", tags=["fields"])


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
    composition_id: int | None     = Field(None, description="id выбранного кислотного состава месторождения")

    @model_validator(mode="after")
    def check_geometry(self):
        if self.ek_d <= 2 * self.ek_thikness:
            raise ValueError("Ø ЭК должен быть > 2 × толщина стенки ЭК")
        if self.grp_done == 1 and self.grp_mass <= 0:
            raise ValueError("grp_mass должен быть > 0 при grp_done=1")
        return self


class AdditiveItem(BaseModel):
    name:          str   = Field(..., min_length=1, description="наименование доп. компонента")
    concentration: float = Field(0.0, ge=0, le=100, description="концентрация, % об. КС")

    @model_validator(mode="after")
    def check_name(self):
        if self.name not in ADDITIVE_NAMES:
            raise ValueError(f"неизвестный доп. компонент: {self.name}")
        return self


class AdditiveResult(BaseModel):
    name: str
    vol:  float


class VolumesResponse(BaseModel):
    well_id:           str
    composition_id:    int | None = None
    ks_vol:            float
    fluid_vol:         float
    tovar_kislota_vol: float
    plavikov_vol:      float
    citric_acid_vol:   float
    acetic_acid_vol:   float
    bffa_mass:         float
    additives:         list[AdditiveResult]
    water_vol:         float


class VolumeHistoryItem(BaseModel):
    id:                int
    well_id:           str
    composition_id:    int | None = None
    ks_vol:            float
    fluid_vol:         float
    tovar_kislota_vol: float
    plavikov_vol:      float
    citric_acid_vol:   float = 0.0
    acetic_acid_vol:   float = 0.0
    bffa_mass:         float = 0.0
    additives:         list[AdditiveResult] = Field(default_factory=list)
    water_vol:         float
    perf_sum:          float
    created_at:        str


class AcidCompositionIn(BaseModel):
    name:        str   = Field(..., min_length=1, description="наименование состава")
    hcl:         float = Field(0.0, ge=0, le=100, description="HCl, % масс.")
    citric_acid: float = Field(0.0, ge=0, le=100, description="лимонная кислота, % масс.")
    acetic_acid: float = Field(0.0, ge=0, le=100, description="уксусная кислота, % масс.")
    hf_mode:     str   = Field("hf", description="режим: 'hf' — плавиковая кислота по %, 'bffa' — БФФА по расчёту")
    hf:          float = Field(0.0, ge=0, le=100, description="HF, % об. КС (режим hf_mode='hf')")
    bffa_chf:    float = Field(0.0, ge=0, le=100, description="целевая концентрация HF, % масс. (режим hf_mode='bffa')")
    additives:   list[AdditiveItem] = Field(default_factory=list, description="дополнительные компоненты")

    @model_validator(mode="after")
    def check_hf_mode(self):
        if self.hf_mode not in ("hf", "bffa"):
            raise ValueError("hf_mode должен быть 'hf' или 'bffa'")
        return self


class AcidCompositionResponse(AcidCompositionIn):
    id:         int
    field_id:   int
    created_at: str


class CompositionWithFieldResponse(AcidCompositionResponse):
    field_name: str


class OilFieldIn(BaseModel):
    name: str = Field(..., min_length=1, description="наименование месторождения")


class OilFieldResponse(OilFieldIn):
    id:         int
    created_at: str


class OilFieldDetailResponse(OilFieldResponse):
    compositions: list[AcidCompositionResponse]


def _composition_to_response(c) -> AcidCompositionResponse:
    return AcidCompositionResponse(
        id=c.id, field_id=c.field_id, name=c.name,
        hcl=c.hcl, citric_acid=c.citric_acid, acetic_acid=c.acetic_acid,
        hf_mode=c.hf_mode, hf=c.hf, bffa_chf=c.bffa_chf, additives=c.additives,
        created_at=c.created_at.isoformat() if hasattr(c.created_at, "isoformat") else str(c.created_at),
    )


def _field_to_response(f) -> OilFieldResponse:
    return OilFieldResponse(
        id=f.id, name=f.name,
        created_at=f.created_at.isoformat() if hasattr(f.created_at, "isoformat") else str(f.created_at),
    )


# ─── Эндпоинты ────────────────────────────────────────────────────────────────

@router.post("/calculate", response_model=VolumesResponse)
def calculate_volumes(
    body: VolumesRequest,
    current_user: str = Depends(get_current_user),
):
    composition_id = None
    composition_dict = None
    if body.composition_id is not None:
        if not db.is_ready():
            raise HTTPException(503, "БД недоступна")
        composition = db.get_composition_by_id(body.composition_id, current_user)
        if composition is None:
            raise HTTPException(404, "Кислотный состав не найден")
        composition_id = composition.id
        composition_dict = {
            "hcl":         composition.hcl,
            "citric_acid": composition.citric_acid,
            "acetic_acid": composition.acetic_acid,
            "hf_mode":     composition.hf_mode,
            "hf":          composition.hf,
            "bffa_chf":    composition.bffa_chf,
            "additives":   composition.additives,
        }

    result = calc.calculate(
        well_id=body.well_id,
        perf_sum=body.perf_sum,
        nkt_sections=[s.model_dump() for s in body.nkt_sections],
        ek_d=body.ek_d,
        ek_thikness=body.ek_thikness,
        perf_depth=body.perf_depth,
        grp_done=body.grp_done,
        grp_mass=body.grp_mass,
        composition=composition_dict,
    )
    result["composition_id"] = composition_id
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
            id=r.id,
            well_id=r.well_id,
            composition_id=r.composition_id,
            ks_vol=r.ks_vol,
            fluid_vol=r.fluid_vol,
            tovar_kislota_vol=r.tovar_kislota_vol,
            plavikov_vol=r.plavikov_vol,
            citric_acid_vol=r.citric_acid_vol,
            acetic_acid_vol=r.acetic_acid_vol,
            bffa_mass=r.bffa_mass,
            additives=r.additives,
            water_vol=r.water_vol,
            perf_sum=r.perf_sum,
            created_at=r.created_at.isoformat() if hasattr(r.created_at, "isoformat") else str(r.created_at),
        )
        for r in rows
    ]


def _ensure_db_ready() -> None:
    if not db.is_ready():
        raise HTTPException(503, "БД недоступна")


def _get_owned_field(field_id: int, current_user: str):
    field = db.get_field(field_id, current_user)
    if field is None:
        raise HTTPException(404, "Месторождение не найдено")
    return field


@fields_router.get("", response_model=list[OilFieldResponse])
def list_oil_fields(current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    return [_field_to_response(f) for f in db.list_fields(current_user)]


@fields_router.post("", response_model=OilFieldResponse, status_code=201)
def create_oil_field(body: OilFieldIn, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    return _field_to_response(db.create_field(current_user, body.name))


@fields_router.get("/additive-names", response_model=list[str])
def get_additive_names(current_user: str = Depends(get_current_user)):
    return ADDITIVE_NAMES


@fields_router.get("/compositions", response_model=list[CompositionWithFieldResponse])
def list_all_compositions(current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    return [
        CompositionWithFieldResponse(**_composition_to_response(c).model_dump(), field_name=field_name)
        for c, field_name in db.list_compositions_for_user(current_user)
    ]


@fields_router.get("/{field_id}", response_model=OilFieldDetailResponse)
def get_oil_field(field_id: int, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    field = _get_owned_field(field_id, current_user)
    comps = db.list_compositions(field_id, current_user)
    return OilFieldDetailResponse(
        **_field_to_response(field).model_dump(),
        compositions=[_composition_to_response(c) for c in comps],
    )


@fields_router.put("/{field_id}", response_model=OilFieldResponse)
def update_oil_field(field_id: int, body: OilFieldIn, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    field = db.update_field(field_id, current_user, body.name)
    if field is None:
        raise HTTPException(404, "Месторождение не найдено")
    return _field_to_response(field)


@fields_router.delete("/{field_id}", status_code=204)
def delete_oil_field(field_id: int, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    if not db.delete_field(field_id, current_user):
        raise HTTPException(404, "Месторождение не найдено")


@fields_router.get("/{field_id}/compositions", response_model=list[AcidCompositionResponse])
def list_field_compositions(field_id: int, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    _get_owned_field(field_id, current_user)
    return [_composition_to_response(c) for c in db.list_compositions(field_id, current_user)]


@fields_router.post("/{field_id}/compositions", response_model=AcidCompositionResponse, status_code=201)
def create_field_composition(field_id: int, body: AcidCompositionIn, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    _get_owned_field(field_id, current_user)
    return _composition_to_response(db.create_composition(field_id, current_user, body.model_dump()))


@fields_router.put("/{field_id}/compositions/{comp_id}", response_model=AcidCompositionResponse)
def update_field_composition(field_id: int, comp_id: int, body: AcidCompositionIn, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    _get_owned_field(field_id, current_user)
    comp = db.update_composition(comp_id, field_id, current_user, body.model_dump())
    if comp is None:
        raise HTTPException(404, "Состав не найден")
    return _composition_to_response(comp)


@fields_router.delete("/{field_id}/compositions/{comp_id}", status_code=204)
def delete_field_composition(field_id: int, comp_id: int, current_user: str = Depends(get_current_user)):
    _ensure_db_ready()
    _get_owned_field(field_id, current_user)
    if not db.delete_composition(comp_id, field_id, current_user):
        raise HTTPException(404, "Состав не найден")


app.include_router(router)
app.include_router(fields_router)


@app.get("/health", tags=["service"])
def health():
    return {"status": "ok" if db.ping() else "degraded", "db_ready": db.is_ready()}

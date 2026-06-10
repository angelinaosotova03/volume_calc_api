import math

# Нормы расхода реагентов для матричного кислотного ОПЗ
_KS_PER_PERF_M      = 0.8    # м³ КС на 1 м перфорации
_TOVAR_KISLOTA_FRAC = 0.45   # доля товарной HCl 33% в объёме КС (без заданного состава)
_PLAVIKOV_FRAC      = 0.02   # доля плавиковой кислоты в объёме КС (без заданного состава)

# Константы для расчёта навески БФФА (NH4HF2) под целевую концентрацию HF
_M_NH4HF2    = 57.04   # молярная масса NH4HF2, г/моль
_M_HF        = 20.01   # молярная масса HF, г/моль
_SOLUTION_RHO = 1000.0 # плотность раствора КС, кг/м³


def _inner_vol(d: float, thikness: float, length: float) -> float:
    r = (d - 2 * thikness) / 2
    return math.pi * r * r * length


def calculate(
    well_id:      str,
    perf_sum:     float,
    nkt_sections: list[dict],
    ek_d:         float,
    ek_thikness:  float,
    perf_depth:   float,
    grp_done:     int,
    grp_mass:     float,
    composition:  dict | None = None,
) -> dict:
    # Объём внутренней полости НКТ (сумма по секциям)
    nkt_vol, prev_bottom = 0.0, 0.0
    for sec in nkt_sections:
        nkt_vol += _inner_vol(sec["d"], sec["thikness"], sec["bottom"] - prev_bottom)
        prev_bottom = sec["bottom"]
    nkt_shoe = nkt_sections[-1]["bottom"]

    # Объём кольцевого пространства (НКТ–ЭК) от башмака НКТ до перфораций
    ek_r_inner  = (ek_d - 2 * ek_thikness) / 2
    nkt_r_outer = nkt_sections[-1]["d"] / 2
    annular_vol = math.pi * (ek_r_inner ** 2 - nkt_r_outer ** 2) * max(0.0, perf_depth - nkt_shoe)

    # Объём трещины ГРП: формула из UI — 1000 × 0.37 × масса / 1550
    grp_frac_vol = (1000 * 0.37 * grp_mass / 1550) if grp_done else 0.0

    # КС — основной объём кислотного состава
    ks_vol = perf_sum * _KS_PER_PERF_M

    # Продавочная жидкость = объём скважины от насоса до перфораций + объём трещины
    fluid_vol = nkt_vol + annular_vol + grp_frac_vol

    # Доли кислотных компонентов в объёме КС: если задан кислотный состав
    # месторождения — берём его проценты (HCl, лимонная, уксусная), иначе —
    # нормы по умолчанию (только товарная HCl и плавиковая HF).
    if composition is not None:
        tovar_kislota_frac = composition.get("hcl", 0.0) / 100
        citric_acid_frac   = composition.get("citric_acid", 0.0) / 100
        acetic_acid_frac   = composition.get("acetic_acid", 0.0) / 100

        # HF и БФФА — взаимоисключающий выбор: либо плавиковая кислота по
        # проценту объёма КС, либо навеска БФФА под целевую концентрацию HF
        # (рассчитывается по объёму КС как объёму раствора).
        if composition.get("hf_mode", "hf") == "bffa":
            plavikov_frac = 0.0
            c_hf          = composition.get("bffa_chf", 0.0)
            mass_hf       = (c_hf / 100) * _SOLUTION_RHO * ks_vol
            bffa_mass     = mass_hf * _M_NH4HF2 / (2 * _M_HF)
        else:
            plavikov_frac = composition.get("hf", 0.0) / 100
            bffa_mass     = 0.0
    else:
        tovar_kislota_frac = _TOVAR_KISLOTA_FRAC
        plavikov_frac      = _PLAVIKOV_FRAC
        citric_acid_frac   = 0.0
        acetic_acid_frac   = 0.0
        bffa_mass          = 0.0

    composition = composition or {}

    # Дополнительные компоненты: каждый задаётся как доля объёма КС (% об. КС),
    # объём считается так же, как для лимонной/уксусной кислот.
    additives_in = composition.get("additives") or []
    additives_result = []
    additives_vol_total = 0.0
    for item in additives_in:
        conc = (item.get("concentration") or 0.0) / 100
        vol  = ks_vol * conc
        additives_vol_total += vol
        additives_result.append({"name": item.get("name", ""), "vol": round(vol, 3)})

    # Реагенты
    tovar_kislota_vol = ks_vol * tovar_kislota_frac
    plavikov_vol      = ks_vol * plavikov_frac
    citric_acid_vol   = ks_vol * citric_acid_frac
    acetic_acid_vol   = ks_vol * acetic_acid_frac
    water_vol         = max(
        0.0,
        ks_vol - tovar_kislota_vol - plavikov_vol - citric_acid_vol - acetic_acid_vol - additives_vol_total,
    )

    def r3(v: float) -> float:
        return round(v, 3)

    return {
        "well_id":           well_id,
        "ks_vol":            r3(ks_vol),
        "fluid_vol":         r3(fluid_vol),
        "tovar_kislota_vol": r3(tovar_kislota_vol),
        "plavikov_vol":      r3(plavikov_vol),
        "citric_acid_vol":   r3(citric_acid_vol),
        "acetic_acid_vol":   r3(acetic_acid_vol),
        "bffa_mass":         r3(bffa_mass),
        "additives":         additives_result,
        "water_vol":         r3(water_vol),
        "perf_sum":          perf_sum,
    }

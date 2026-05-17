import math

# Нормы расхода реагентов для матричного кислотного ОПЗ
_KS_PER_PERF_M      = 0.8    # м³ КС на 1 м перфорации
_TOVAR_KISLOTA_FRAC = 0.45   # доля товарной HCl 33% в объёме КС
_PLAVIKOV_FRAC      = 0.02   # доля плавиковой кислоты в объёме КС
_STABILIZER_FRAC    = 0.008  # доля стабилизатора Fe³⁺
_INHIBITOR_FRAC     = 0.004  # доля ингибитора коррозии
_INTENSIFIER_FRAC   = 0.006  # доля активатора/интенсификатора
_BACL2_KG_PER_M3    = 5.0    # кг BaCl₂ на м³ КС
_BACL2_SOLUTION_RHO = 1200.0 # кг/м³ — плотность раствора BaCl₂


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

    # Реагенты
    tovar_kislota_vol = ks_vol * _TOVAR_KISLOTA_FRAC
    plavikov_vol      = ks_vol * _PLAVIKOV_FRAC
    stabilizer_vol    = ks_vol * _STABILIZER_FRAC
    inhibitor_vol     = ks_vol * _INHIBITOR_FRAC
    intensifier_vol   = ks_vol * _INTENSIFIER_FRAC
    hlor_bar_mass     = ks_vol * _BACL2_KG_PER_M3
    hlor_bar_vol      = hlor_bar_mass / _BACL2_SOLUTION_RHO
    water_vol         = max(
        0.0,
        ks_vol - tovar_kislota_vol - plavikov_vol
        - stabilizer_vol - inhibitor_vol - intensifier_vol - hlor_bar_vol,
    )

    def r3(v: float) -> float:
        return round(v, 3)

    return {
        "well_id":           well_id,
        "ks_vol":            r3(ks_vol),
        "fluid_vol":         r3(fluid_vol),
        "tovar_kislota_vol": r3(tovar_kislota_vol),
        "hlor_bar_mass":     r3(hlor_bar_mass),
        "hlor_bar_vol":      r3(hlor_bar_vol),
        "stabilizer_vol":    r3(stabilizer_vol),
        "inhibitor_vol":     r3(inhibitor_vol),
        "intensifier_vol":   r3(intensifier_vol),
        "plavikov_vol":      r3(plavikov_vol),
        "water_vol":         r3(water_vol),
        "perf_sum":          perf_sum,
    }

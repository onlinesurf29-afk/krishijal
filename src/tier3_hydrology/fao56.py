from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

from src.contracts.schemas import DailyWeatherPoint, IrrigationMode


@dataclass(frozen=True)
class WaterBalanceMetrics:
    kc_applied: float
    cumulative_et0_16d_mm: float
    cumulative_etc_16d_mm: float
    effective_rainfall_16d_mm: float
    projected_water_balance_mm: float
    longest_dry_spell_days: int
    survival_ratio: float
    final_depletion_mm: float
    raw_threshold_mm: float


def compute_hargreaves_et0(
    t_max_c: float,
    t_min_c: float,
    latitude_deg: float,
    day_of_year: int,
) -> float:
    """FAO-56 Eq. 52 Hargreaves fallback for daily ET0 (mm/day) if API ET0 is missing."""
    t_mean = 0.5 * (t_max_c + t_min_c)
    td = max(0.5, t_max_c - t_min_c)

    lat_rad = math.radians(latitude_deg)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * day_of_year / 365.0)
    delta = 0.409 * math.sin((2.0 * math.pi * day_of_year / 365.0) - 1.39)
    ws_arg = max(-1.0, min(1.0, -math.tan(lat_rad) * math.tan(delta)))
    ws = math.acos(ws_arg)

    ra = (
        (24.0 * 60.0 / math.pi)
        * 0.0820
        * dr
        * (
            ws * math.sin(lat_rad) * math.sin(delta)
            + math.cos(lat_rad) * math.cos(delta) * math.sin(ws)
        )
    )
    # Convert extraterrestrial radiation MJ m-2 day-1 to equivalent evaporation (mm/day)
    ra_mm = 0.408 * max(0.0, ra)
    et0 = 0.0023 * (t_mean + 17.8) * math.sqrt(td) * ra_mm
    return round(max(0.5, et0), 2)


def effective_rainfall_mm(precip_mm: float) -> float:
    """Semi-arid effective rainfall: excludes light crust evaporation (<2 mm) and heavy runoff."""
    if precip_mm < 2.0:
        return 0.0
    if precip_mm <= 40.0:
        return 0.80 * precip_mm
    return (0.80 * 40.0) + 0.55 * (precip_mm - 40.0)


def compute_stage_kc(
    kc_ini: float,
    kc_mid: float,
    kc_end: float,
    stage_days: Mapping[str, int],
    day_offset: int,
) -> float:
    """Standard FAO-56 four-stage piecewise crop coefficient Kc(t)."""
    l_ini = max(1, int(stage_days.get("ini", 15)))
    l_dev = max(1, int(stage_days.get("dev", 25)))
    l_mid = max(1, int(stage_days.get("mid", 30)))
    l_late = max(1, int(stage_days.get("late", 15)))

    if day_offset <= l_ini:
        kc = kc_ini
    elif day_offset <= l_ini + l_dev:
        frac = (day_offset - l_ini) / l_dev
        kc = kc_ini + frac * (kc_mid - kc_ini)
    elif day_offset <= l_ini + l_dev + l_mid:
        kc = kc_mid
    else:
        late_day = min(l_late, day_offset - (l_ini + l_dev + l_mid))
        frac = late_day / l_late
        kc = kc_mid + frac * (kc_end - kc_mid)

    return max(0.15, min(1.45, kc))


def compute_effective_window_kc(kc_ini: float, kc_mid: float) -> float:
    """Blended pre-sowing decision Kc capturing establishment + peak seasonal crop thirst."""
    blended = (0.35 * kc_ini) + (0.65 * kc_mid)
    return round(max(0.25, min(1.45, blended)), 3)


def compute_longest_dry_spell(
    daily_weather: Sequence[DailyWeatherPoint],
    rain_threshold_mm: float = 2.5,
) -> int:
    """Longest consecutive streak of dry days (IMD dry-day threshold < 2.5 mm/day)."""
    longest = 0
    current = 0
    for day in daily_weather[:16]:
        if day.precipitation_mm < rain_threshold_mm:
            current += 1
            if current > longest:
                longest = current
        else:
            current = 0
    return min(16, longest)


def simulate_root_zone_balance(
    daily_weather: Sequence[DailyWeatherPoint],
    kc_applied: float,
    soil_awc_mm: float,
    initial_soil_moisture_pct: float,
    depletion_fraction_p: float,
    irrigation_mode: IrrigationMode,
) -> WaterBalanceMetrics:
    """
    Daily FAO-56 root-zone water balance over the 16-day forecast window:
        Dr,t = Dr,(t-1) - P_eff,t - I_t + ETc,t
    where ETc,t = Kc * ET0,t and RAW = p * TAW.
    """
    window = list(daily_weather[:16])
    taw = max(30.0, float(soil_awc_mm))
    p_frac = max(0.25, min(0.80, float(depletion_fraction_p)))
    raw_threshold = p_frac * taw

    # Initial moisture reserve & depletion
    init_frac = max(0.0, min(1.0, float(initial_soil_moisture_pct) / 100.0))
    initial_moisture_mm = taw * init_frac
    depletion = taw - initial_moisture_mm

    # Supplemental irrigation allowance over 16 days
    irrigation_budget_mm = {
        IrrigationMode.RAINFED: 0.0,
        IrrigationMode.DEPLETED_BOREWELL: 12.0,
        IrrigationMode.PROTECTIVE: 35.0,
    }.get(irrigation_mode, 0.0)
    irrigation_used = 0.0

    cum_et0 = 0.0
    cum_etc = 0.0
    cum_eff_rain = 0.0

    for day in window:
        et0 = max(0.0, float(day.et0_mm))
        etc = et0 * kc_applied
        eff_rain = effective_rainfall_mm(float(day.precipitation_mm))

        cum_et0 += et0
        cum_etc += etc
        cum_eff_rain += eff_rain

        depletion = max(0.0, depletion - eff_rain + etc)

        # Trigger protective irrigation if depletion crosses RAW threshold
        if depletion > raw_threshold and irrigation_used < irrigation_budget_mm:
            needed = depletion - (0.5 * raw_threshold)
            applied = min(irrigation_budget_mm - irrigation_used, max(0.0, needed))
            depletion = max(0.0, depletion - applied)
            irrigation_used += applied

        # Clamp at TAW (permanent wilting ceiling)
        depletion = min(taw, depletion)

    available_water_mm = initial_moisture_mm + cum_eff_rain + irrigation_budget_mm
    projected_balance_mm = round(available_water_mm - cum_etc, 2)
    survival_ratio = round(
        max(0.0, min(2.0, available_water_mm / max(1.0, cum_etc))),
        3,
    )
    longest_dry = compute_longest_dry_spell(window)

    return WaterBalanceMetrics(
        kc_applied=round(kc_applied, 3),
        cumulative_et0_16d_mm=round(cum_et0, 2),
        cumulative_etc_16d_mm=round(cum_etc, 2),
        effective_rainfall_16d_mm=round(cum_eff_rain, 2),
        projected_water_balance_mm=projected_balance_mm,
        longest_dry_spell_days=longest_dry,
        survival_ratio=survival_ratio,
        final_depletion_mm=round(depletion, 2),
        raw_threshold_mm=round(raw_threshold, 2),
    )
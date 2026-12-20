from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from src.contracts.schemas import (
    DailyWeatherPoint,
    LocationContext,
    SeasonalOutlookSummary,
    WeatherSource,
)
from src.tier3_hydrology.fao56 import compute_hargreaves_et0, compute_longest_dry_spell

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_SEASONAL_URL = "https://seasonal-api.open-meteo.com/v1/seasonal"

PROJECT_ROOT = Path(__file__).resolve().parents[2]
IMD_CACHE_PATH = PROJECT_ROOT / "data" / "cache" / "imd_latur_baseline.json"

# Fallback 30-year IMD monthly climatology for Latur / Marathwada (rain_mm, et0_mm/day, t_max, t_min)
LATUR_MONTHLY_NORMALS: Dict[int, Dict[str, float]] = {
    1: {"rain_mm": 6.0, "et0_mm": 4.2, "t_max_c": 30.5, "t_min_c": 14.5},
    2: {"rain_mm": 5.0, "et0_mm": 5.1, "t_max_c": 33.4, "t_min_c": 16.8},
    3: {"rain_mm": 8.0, "et0_mm": 6.2, "t_max_c": 37.2, "t_min_c": 20.5},
    4: {"rain_mm": 14.0, "et0_mm": 7.1, "t_max_c": 40.1, "t_min_c": 23.8},
    5: {"rain_mm": 28.0, "et0_mm": 7.4, "t_max_c": 40.8, "t_min_c": 25.0},
    6: {"rain_mm": 135.0, "et0_mm": 5.6, "t_max_c": 34.8, "t_min_c": 23.4},
    7: {"rain_mm": 185.0, "et0_mm": 4.5, "t_max_c": 30.8, "t_min_c": 22.3},
    8: {"rain_mm": 175.0, "et0_mm": 4.3, "t_max_c": 30.0, "t_min_c": 21.8},
    9: {"rain_mm": 180.0, "et0_mm": 4.5, "t_max_c": 31.0, "t_min_c": 21.5},
    10: {"rain_mm": 72.0, "et0_mm": 4.7, "t_max_c": 32.1, "t_min_c": 19.6},
    11: {"rain_mm": 22.0, "et0_mm": 4.3, "t_max_c": 30.8, "t_min_c": 16.4},
    12: {"rain_mm": 7.0, "et0_mm": 3.9, "t_max_c": 29.8, "t_min_c": 14.2},
}

DISTRICT_RAIN_FACTOR: Dict[str, float] = {
    "Latur": 1.00,
    "Beed": 0.92,
    "Dharashiv": 0.95,
    "Solapur": 0.80,
    "Jalna": 0.96,
    "Ahilyanagar": 0.84,
    "Akola": 1.05,
    "Pune": 1.12,
}


def _load_imd_cache() -> Dict[str, Any]:
    if not IMD_CACHE_PATH.exists():
        return {}
    try:
        raw = IMD_CACHE_PATH.read_text(encoding="utf-8").strip()
        return json.loads(raw) if raw else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_daily_payload(
    daily: Dict[str, Any],
    latitude: float,
) -> List[DailyWeatherPoint]:
    times = daily.get("time", [])
    t_max_list = daily.get("temperature_2m_max", [])
    t_min_list = daily.get("temperature_2m_min", [])
    rain_list = daily.get("precipitation_sum", [])
    et0_list = daily.get("et0_fao_evapotranspiration", [])

    if not times:
        raise ValueError("Open-Meteo returned empty daily series.")

    points: List[DailyWeatherPoint] = []
    for i, iso_day in enumerate(times[:16]):
        day_dt = date.fromisoformat(iso_day)
        t_max = float(t_max_list[i]) if i < len(t_max_list) and t_max_list[i] is not None else 33.0
        t_min = float(t_min_list[i]) if i < len(t_min_list) and t_min_list[i] is not None else 20.0
        rain = float(rain_list[i]) if i < len(rain_list) and rain_list[i] is not None else 0.0
        raw_et0 = et0_list[i] if i < len(et0_list) else None
        if raw_et0 is None:
            et0 = compute_hargreaves_et0(t_max, t_min, latitude, day_dt.timetuple().tm_yday)
        else:
            et0 = max(0.0, float(raw_et0))

        points.append(
            DailyWeatherPoint(
                day_date=day_dt,
                t_max_c=round(t_max, 1),
                t_min_c=round(t_min, 1),
                precipitation_mm=round(max(0.0, rain), 2),
                et0_mm=round(et0, 2),
            )
        )
    return points


def _build_offline_16d_weather(location: LocationContext) -> List[DailyWeatherPoint]:
    """Generate a realistic 16-day profile anchored to location.sowing_date from IMD normals."""
    cache = _load_imd_cache()
    start_date = location.sowing_date

    district_entry = cache.get(location.district) or cache.get(location.district.lower())
    if isinstance(district_entry, dict) and isinstance(district_entry.get("daily_weather"), list):
        parsed: List[DailyWeatherPoint] = []
        for idx, row in enumerate(district_entry["daily_weather"][:16]):
            day_dt = start_date + timedelta(days=idx)
            parsed.append(
                DailyWeatherPoint(
                    day_date=day_dt,
                    t_max_c=float(row.get("t_max_c", 33.0)),
                    t_min_c=float(row.get("t_min_c", 21.0)),
                    precipitation_mm=max(0.0, float(row.get("precipitation_mm", 0.0))),
                    et0_mm=max(0.0, float(row.get("et0_mm", 5.0))),
                )
            )
        if parsed:
            return parsed

    month_key = str(start_date.month)
    monthly_cfg: Optional[Dict[str, Any]] = None
    if isinstance(district_entry, dict):
        monthly_cfg = district_entry.get("monthly_normals", {}).get(month_key) or district_entry.get(month_key)

    base = LATUR_MONTHLY_NORMALS[start_date.month]
    factor = DISTRICT_RAIN_FACTOR.get(location.district, 1.0)

    monthly_rain = float(monthly_cfg.get("rain_mm", base["rain_mm"] * factor)) if monthly_cfg else base["rain_mm"] * factor
    daily_et0 = float(monthly_cfg.get("et0_mm", base["et0_mm"])) if monthly_cfg else base["et0_mm"]
    t_max = float(monthly_cfg.get("t_max_c", base["t_max_c"])) if monthly_cfg else base["t_max_c"]
    t_min = float(monthly_cfg.get("t_min_c", base["t_min_c"])) if monthly_cfg else base["t_min_c"]

    # Distribute 16-day rainfall into realistic rain pulses (indices 0, 11, 12) to preserve dry-spell dynamics
    expected_16d_rain = monthly_rain * (16.0 / 30.0)
    rain_weights = [0.0] * 16
    if expected_16d_rain >= 15.0:
        rain_weights[0] = 0.25
        rain_weights[11] = 0.40
        rain_weights[12] = 0.35
    elif expected_16d_rain >= 3.0:
        rain_weights[11] = 1.0

    points: List[DailyWeatherPoint] = []
    for i in range(16):
        day_dt = start_date + timedelta(days=i)
        rain_i = round(expected_16d_rain * rain_weights[i], 2)
        et0_delta = -0.35 if rain_i > 2.5 else (0.15 * ((i % 3) - 1))
        points.append(
            DailyWeatherPoint(
                day_date=day_dt,
                t_max_c=round(t_max + (0.4 if rain_i == 0 else -1.2), 1),
                t_min_c=round(t_min + (0.2 if rain_i == 0 else -0.4), 1),
                precipitation_mm=max(0.0, rain_i),
                et0_mm=round(max(1.5, daily_et0 + et0_delta), 2),
            )
        )
    return points


def _fetch_open_meteo_16d_live(
    location: LocationContext,
    timeout_s: float = 4.0,
) -> Tuple[List[DailyWeatherPoint], Optional[float]]:
    """Fetch live 16-day forecast + root-zone soil moisture starting from today."""
    params = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration",
        "hourly": "soil_moisture_9_to_27cm",
        "timezone": "Asia/Kolkata",
        "forecast_days": 16,
    }
    resp = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=timeout_s)
    resp.raise_for_status()
    payload = resp.json()

    points = _parse_daily_payload(payload.get("daily", {}), location.latitude)

    root_moisture_pct: Optional[float] = None
    hourly_sm = payload.get("hourly", {}).get("soil_moisture_9_to_27cm", [])
    valid_sm = [float(v) for v in hourly_sm[:24] if v is not None]
    if valid_sm:
        avg_vol = sum(valid_sm) / len(valid_sm)
        root_moisture_pct = round(max(5.0, min(100.0, (avg_vol / 0.40) * 100.0)), 1)

    return points, root_moisture_pct


def _fetch_open_meteo_16d_archive(
    location: LocationContext,
    timeout_s: float = 5.0,
) -> List[DailyWeatherPoint]:
    """Fetch observed historical 16-day weather from Open-Meteo Archive API for past sowing dates."""
    start_dt = location.sowing_date
    end_dt = min(date.today() - timedelta(days=2), start_dt + timedelta(days=15))
    params = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "start_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat(),
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration",
        "timezone": "Asia/Kolkata",
    }
    resp = requests.get(OPEN_METEO_ARCHIVE_URL, params=params, timeout=timeout_s)
    resp.raise_for_status()
    return _parse_daily_payload(resp.json().get("daily", {}), location.latitude)


def _fetch_seasonal_anomaly_pct(
    location: LocationContext,
    anchor_month: int,
    timeout_s: float = 3.0,
) -> Optional[float]:
    """Query Open-Meteo Seasonal Forecast API and compare against anchor_month's IMD normal."""
    params = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "daily": "precipitation_sum",
        "forecast_days": 45,
        "timezone": "Asia/Kolkata",
    }
    try:
        resp = requests.get(OPEN_METEO_SEASONAL_URL, params=params, timeout=timeout_s)
        resp.raise_for_status()
        daily = resp.json().get("daily", {})
        precip_series = daily.get("precipitation_sum")
        if not precip_series:
            member_keys = [k for k in daily.keys() if k.startswith("precipitation_sum")]
            if not member_keys:
                return None
            n_days = min(45, len(daily[member_keys[0]]))
            precip_series = []
            for d in range(n_days):
                vals = [float(daily[k][d]) for k in member_keys if d < len(daily[k]) and daily[k][d] is not None]
                precip_series.append(sum(vals) / len(vals) if vals else 0.0)

        forecast_45d = sum(float(v) for v in precip_series[:45] if v is not None)
        next_month = 1 if anchor_month == 12 else anchor_month + 1
        factor = DISTRICT_RAIN_FACTOR.get(location.district, 1.0)
        normal_45d = (
            LATUR_MONTHLY_NORMALS[anchor_month]["rain_mm"]
            + 0.5 * LATUR_MONTHLY_NORMALS[next_month]["rain_mm"]
        ) * factor

        if normal_45d <= 1.0:
            return 0.0
        anomaly = ((forecast_45d - normal_45d) / normal_45d) * 100.0
        return round(max(-80.0, min(80.0, anomaly)), 1)
    except Exception:
        return None


def _build_seasonal_outlook(
    location: LocationContext,
    daily_weather: List[DailyWeatherPoint],
    anomaly_pct: Optional[float],
    root_moisture_pct: Optional[float],
    source: WeatherSource,
    window_tag_en: str = "",
    window_tag_mr: str = "",
) -> SeasonalOutlookSummary:
    longest_dry = compute_longest_dry_spell(daily_weather)
    total_rain_16d = sum(d.precipitation_mm for d in daily_weather)
    anchor_month = daily_weather[0].day_date.month

    if anomaly_pct is None:
        normal_16d = (
            LATUR_MONTHLY_NORMALS[anchor_month]["rain_mm"]
            * DISTRICT_RAIN_FACTOR.get(location.district, 1.0)
            * (len(daily_weather) / 30.0)
        )
        if normal_16d > 5.0:
            anomaly_pct = round(max(-60.0, min(60.0, ((total_rain_16d - normal_16d) / normal_16d) * 100.0)), 1)
        else:
            anomaly_pct = -15.0 if longest_dry >= 10 else 0.0

    moisture = (
        root_moisture_pct
        if root_moisture_pct is not None
        else round(max(10.0, min(95.0, float(location.initial_soil_moisture_pct))), 1)
    )

    if anomaly_pct <= -15.0 or longest_dry >= 10:
        outlook = "deficit_risk"
        summary_en = (
            f"{longest_dry}-day dry spell detected in 16-day window "
            f"(rain {total_rain_16d:.1f} mm); outlook indicates {abs(anomaly_pct):.1f}% rainfall deficit risk."
        )
        summary_mr = (
            f"पुढील १६ दिवसांत {longest_dry} दिवसांचा पावसाचा खंड (एकूण पाऊस {total_rain_16d:.1f} मिमी) "
            f"असून {abs(anomaly_pct):.1f}% कमी पावसाचा धोका आहे."
        )
    elif anomaly_pct >= 15.0 and longest_dry <= 6:
        outlook = "favorable"
        summary_en = (
            f"Favorable moisture window ({total_rain_16d:.1f} mm over 16 days, max dry spell {longest_dry} days); "
            f"rainfall {anomaly_pct:+.1f}% vs. normal."
        )
        summary_mr = (
            f"१६ दिवसांत समाधानकारक पाऊस ({total_rain_16d:.1f} मिमी) असून "
            f"सरासरीपेक्षा {anomaly_pct:+.1f}% जास्त ओलावा अपेक्षित आहे."
        )
    else:
        outlook = "near_normal"
        summary_en = (
            f"Near-normal moisture conditions ({total_rain_16d:.1f} mm over 16 days, "
            f"longest dry spell {longest_dry} days); anomaly {anomaly_pct:+.1f}%."
        )
        summary_mr = (
            f"१६ दिवसांत सरासरी इतकी ओलावा स्थिती ({total_rain_16d:.1f} मिमी पाऊस, "
            f"कमाल {longest_dry} दिवसांचा कोरडा टप्पा) राहील."
        )

    if window_tag_en:
        summary_en += f" {window_tag_en}"
    if window_tag_mr:
        summary_mr += f" {window_tag_mr}"

    if source == WeatherSource.IMD_OFFLINE_CACHE:
        summary_en += " [Offline IMD baseline active]"
        summary_mr += " [ऑफलाइन IMD हवामान नोंदीवर आधारित]"

    return SeasonalOutlookSummary(
        ec46_6wk_precip_anomaly_pct=anomaly_pct,
        seas5_seasonal_outlook=outlook,
        root_zone_moisture_pct=moisture,
        summary_en=summary_en,
        summary_mr=summary_mr,
    )


def fetch_weather_bundle(
    location: LocationContext,
    force_offline: bool = False,
    timeout_s: float = 4.0,
) -> Tuple[WeatherSource, List[DailyWeatherPoint], SeasonalOutlookSummary]:
    """
    Date-aware weather fetcher:
      - Past sowing_date (<= today - 16d): Open-Meteo Historical Archive for exact sowing window.
      - Near-today sowing_date: Open-Meteo Live 16-day Forecast + Seasonal API.
      - Future sowing_date (> today + 7d) or force_offline=True: IMD 30-year monthly baseline.
    """
    today = date.today()
    day_diff = (location.sowing_date - today).days

    if not force_offline:
        # Case 1: Historical sowing date (e.g., Kharif 2026-06-20) -> real Open-Meteo Archive data
        if day_diff <= -16:
            try:
                archive_points = _fetch_open_meteo_16d_archive(location, timeout_s=max(5.0, timeout_s))
                outlook = _build_seasonal_outlook(
                    location,
                    archive_points,
                    anomaly_pct=None,
                    root_moisture_pct=None,
                    source=WeatherSource.OPEN_METEO_LIVE,
                    window_tag_en=f"[Open-Meteo historical archive: {archive_points[0].day_date} to {archive_points[-1].day_date}]",
                    window_tag_mr="[Open-Meteo ऐतिहासिक हवामान नोंदीवर आधारित]",
                )
                return WeatherSource.OPEN_METEO_LIVE, archive_points, outlook
            except Exception:
                pass

        # Case 2: Near-current sowing date -> Live Open-Meteo 16-day forecast + seasonal API
        elif -16 < day_diff <= 7:
            try:
                daily_points, root_sm = _fetch_open_meteo_16d_live(location, timeout_s=timeout_s)
                anchor_month = daily_points[0].day_date.month
                anomaly = _fetch_seasonal_anomaly_pct(
                    location, anchor_month=anchor_month, timeout_s=min(3.0, timeout_s)
                )
                outlook = _build_seasonal_outlook(
                    location,
                    daily_points,
                    anomaly_pct=anomaly,
                    root_moisture_pct=root_sm,
                    source=WeatherSource.OPEN_METEO_LIVE,
                )
                return WeatherSource.OPEN_METEO_LIVE, daily_points, outlook
            except Exception:
                pass

    # Case 3: Offline mode, far-future planning date, or API timeout -> IMD baseline for sowing_date month
    offline_points = _build_offline_16d_weather(location)
    outlook = _build_seasonal_outlook(
        location, offline_points, None, None, WeatherSource.IMD_OFFLINE_CACHE
    )
    return WeatherSource.IMD_OFFLINE_CACHE, offline_points, outlook
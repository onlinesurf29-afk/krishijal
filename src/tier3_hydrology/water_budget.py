from __future__ import annotations

from typing import Dict, Optional

from src.contracts.schemas import (
    CropSlug,
    HydrologicalAssessment,
    IrrigationMode,
    LocationContext,
    Tier2Output,
    Tier3Output,
    TrafficLightStatus,
)
from src.tier3_hydrology.fao56 import simulate_root_zone_balance
from src.tier3_hydrology.weather_client import fetch_weather_bundle
from src.tier4_portfolio.intercrop import load_crop_data


def _classify_crop_water_risk(
    crop_name_en: str,
    crop_name_mr: str,
    duration_days: int,
    survival_ratio: float,
    balance_mm: float,
    longest_dry_spell: int,
    max_dry_tol: int,
    etc_16d_mm: float,
    seasonal_risk_flag: bool,
    irrigation_mode: IrrigationMode,
) -> tuple[TrafficLightStatus, bool, str, str]:
    """Map FAO-56 water balance & crop duration to GREEN / AMBER / RED with bilingual reasons."""
    # Perennial / annual water-intensive guard (e.g., Sugarcane: 330 days, ~1,800-2,200 mm/yr)
    if duration_days >= 300:
        if irrigation_mode in (IrrigationMode.RAINFED, IrrigationMode.DEPLETED_BOREWELL):
            reason_en = (
                f"{crop_name_en} is a {duration_days}-day annual crop requiring year-round irrigation; "
                f"unsuitable under rainfed/depleted-borewell conditions in semi-arid regions even after early rains "
                f"(16-day ETc {etc_16d_mm:.1f} mm)."
            )
            reason_mr = (
                f"{crop_name_mr} हे {duration_days} दिवसांचे वार्षिक व जास्त पाणी लागणारे पीक आहे; "
                f"सुरुवातीचा पाऊस असला तरी कोरडवाहू किंवा कमी पाण्याच्या शेतीसाठी हे पीक अयोग्य आहे."
            )
            return TrafficLightStatus.RED, True, reason_en, reason_mr
        reason_en = (
            f"{crop_name_en} ({duration_days} days) requires assured year-round irrigation beyond "
            f"1 protective watering (16-day ETc {etc_16d_mm:.1f} mm, balance {balance_mm:+.1f} mm)."
        )
        reason_mr = (
            f"{crop_name_mr} ({duration_days} दिवस) पिकासाठी केवळ एका संरक्षित पाण्यापेक्षा "
            f"वर्षभर खात्रीशीर सिंचनाची गरज असते."
        )
        return TrafficLightStatus.AMBER, False, reason_en, reason_mr

    dry_spell_exceeded = longest_dry_spell > max_dry_tol
    severe_dry_exceed = longest_dry_spell >= (max_dry_tol + 3)

    # RED: Hydrological elimination (severe moisture deficit or unsustainable dry spell)
    if (
        survival_ratio < 0.65
        or balance_mm < -25.0
        or (severe_dry_exceed and irrigation_mode != IrrigationMode.PROTECTIVE)
        or (dry_spell_exceeded and survival_ratio < 0.85 and irrigation_mode == IrrigationMode.RAINFED)
    ):
        reason_en = (
            f"16-day water demand (ETc {etc_16d_mm:.1f} mm) causes a severe deficit "
            f"({balance_mm:+.1f} mm) across a {longest_dry_spell}-day dry spell "
            f"(tolerance: {max_dry_tol} days) — high risk of wilting or yield failure."
        )
        reason_mr = (
            f"{crop_name_mr} पिकासाठी पाण्याची गरज ({etc_16d_mm:.1f} मिमी) जास्त असून "
            f"{longest_dry_spell} दिवसांच्या पावसाच्या खंडामुळे पाण्याची तीव्र तूट "
            f"({balance_mm:+.1f} मिमी) निर्माण होईल — पीक धोक्यात येऊ शकते."
        )
        return TrafficLightStatus.RED, True, reason_en, reason_mr

    # GREEN: Survives forecast window cleanly without critical depletion
    green_ratio_min = 0.88 if seasonal_risk_flag else 0.82
    if survival_ratio >= green_ratio_min and balance_mm >= -10.0 and not dry_spell_exceeded:
        reason_en = (
            f"Favorable moisture balance (16-day ETc {etc_16d_mm:.1f} mm, survival ratio {survival_ratio:.2f}) "
            f"allows {crop_name_en} to withstand the {longest_dry_spell}-day dry spell safely."
        )
        reason_mr = (
            f"अनुकूल पाण्याच्या संतुलनामुळे ({etc_16d_mm:.1f} मिमी ETc) {crop_name_mr} पीक "
            f"{longest_dry_spell} दिवसांचा कोरडा टप्पा सुरक्षितपणे सहन करू शकेल."
        )
        return TrafficLightStatus.GREEN, False, reason_en, reason_mr

    # AMBER: Viable with caution or 1 protective irrigation
    reason_en = (
        f"Moderate moisture stress (balance {balance_mm:+.1f} mm, {longest_dry_spell}-day dry spell); "
        f"viable with moisture conservation or 1 protective irrigation."
    )
    reason_mr = (
        f"{crop_name_mr} पिकावर मध्यम पाण्याचा ताण ({balance_mm:+.1f} मिमी) राहू शकतो; "
        f"ओलावा संवर्धन किंवा एक संरक्षित पाणी दिल्यास पीक सुरक्षित राहील."
    )
    return TrafficLightStatus.AMBER, False, reason_en, reason_mr


def evaluate_water_budget(
    tier2: Tier2Output,
    location: LocationContext,
    force_offline: bool = False,
    crop_catalog: Optional[dict] = None,
) -> Tier3Output:
    """
    Tier 3 Virtual Hydrological Sensor:
    Fetches 16-day + seasonal forecast (or IMD offline cache) and runs FAO-56
    root-zone water balance for every Tier 2 biochemical candidate.
    """
    crops_db = crop_catalog if crop_catalog is not None else load_crop_data()
    weather_source, daily_weather, seasonal_outlook = fetch_weather_bundle(
        location, force_offline=force_offline
    )
    seasonal_risk_flag = seasonal_outlook.seas5_seasonal_outlook == "deficit_risk"

    assessments: Dict[CropSlug, HydrologicalAssessment] = {}

    for cand in tier2.candidates:
        crop_id = cand.crop_id
        crop_meta = crops_db.get(crop_id, {})
        fao = crop_meta.get("fao56", {})

        duration_days = int(crop_meta.get("duration_days", 100))
        kc_ini = float(fao.get("kc_ini", 0.40))
        kc_mid = float(fao.get("kc_mid", 1.05))
        depletion_p = float(fao.get("depletion_fraction_p", 0.50))
        max_dry_tol = int(fao.get("max_dry_spell_tolerance_days", 10))

        # Blend establishment (initial) & peak-thirst Kc for pre-sowing 16-day screening
        kc_applied = round(max(0.25, min(1.45, (0.55 * kc_ini) + (0.45 * kc_mid))), 3)

        metrics = simulate_root_zone_balance(
            daily_weather=daily_weather,
            kc_applied=kc_applied,
            soil_awc_mm=location.soil_awc_mm,
            initial_soil_moisture_pct=location.initial_soil_moisture_pct,
            depletion_fraction_p=depletion_p,
            irrigation_mode=location.irrigation_mode,
        )

        status, eliminated, reason_en, reason_mr = _classify_crop_water_risk(
            crop_name_en=cand.crop_name_en,
            crop_name_mr=cand.crop_name_mr,
            duration_days=duration_days,
            survival_ratio=metrics.survival_ratio,
            balance_mm=metrics.projected_water_balance_mm,
            longest_dry_spell=metrics.longest_dry_spell_days,
            max_dry_tol=max_dry_tol,
            etc_16d_mm=metrics.cumulative_etc_16d_mm,
            seasonal_risk_flag=seasonal_risk_flag,
            irrigation_mode=location.irrigation_mode,
        )

        assessments[crop_id] = HydrologicalAssessment(
            crop_id=crop_id,
            kc_applied=metrics.kc_applied,
            cumulative_et0_16d_mm=metrics.cumulative_et0_16d_mm,
            cumulative_etc_16d_mm=metrics.cumulative_etc_16d_mm,
            effective_rainfall_16d_mm=metrics.effective_rainfall_16d_mm,
            projected_water_balance_mm=metrics.projected_water_balance_mm,
            longest_dry_spell_days=metrics.longest_dry_spell_days,
            survival_ratio=metrics.survival_ratio,
            seasonal_risk_flag=seasonal_risk_flag,
            status=status,
            eliminated_by_hydrology=eliminated,
            reason_en=reason_en,
            reason_mr=reason_mr,
        )

    return Tier3Output(
        weather_source=weather_source,
        forecast_window_days=len(daily_weather),
        daily_weather=daily_weather,
        seasonal_outlook=seasonal_outlook,
        assessments=assessments,
    )
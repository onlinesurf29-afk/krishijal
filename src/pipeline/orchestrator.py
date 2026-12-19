from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from src.contracts.schemas import (
    CropRecommendationCard,
    IntercropOption,
    KrishiJalResponse,
    LocationContext,
    PipelineTelemetry,
    SoilProfile,
    Tier2Output,
    Tier3Output,
    TrafficLightStatus,
    WeatherSource,
)
from src.tier1_ocr.extractor import extract_soil_profile
from src.tier2_ml.predictor import predict_biochemical_candidates
from src.tier3_hydrology.water_budget import evaluate_water_budget
from src.tier4_portfolio.intercrop import get_intercrop_options, load_crop_data
from src.tier4_portfolio.mandi_client import get_mandi_price, load_mandi_prices
from src.tier4_portfolio.vernacular import build_vernacular_artifacts


def _build_intercrop_option(
    crop_id: str,
    crop_data: dict,
    assessments: dict,
) -> Optional[IntercropOption]:
    """Select the safest valid companion intercrop for a recommended crop."""
    options = get_intercrop_options(crop_id, crop_data)
    if not options:
        return None

    # Prefer a companion crop that was not hydrologically eliminated
    chosen = options[0]
    for opt in options:
        comp_id = opt.get("companion_crop_id")
        comp_eval = assessments.get(comp_id)
        if comp_eval is not None and not comp_eval.eliminated_by_hydrology:
            chosen = opt
            break

    try:
        return IntercropOption(
            companion_crop_id=chosen["companion_crop_id"],
            companion_name_en=chosen["companion_name_en"],
            companion_name_mr=chosen["companion_name_mr"],
            row_ratio=str(chosen.get("row_ratio", "2:1")),
            drought_hedge_benefit_en=chosen.get("drought_hedge_benefit_en", ""),
            drought_hedge_benefit_mr=chosen.get("drought_hedge_benefit_mr", ""),
            expected_ler=float(chosen.get("expected_ler", 1.20)),
        )
    except Exception:
        return None


def build_portfolio_cards(
    tier2: Tier2Output,
    tier3: Tier3Output,
    location: LocationContext,
) -> Tuple[List[CropRecommendationCard], List[CropRecommendationCard]]:
    """Combine Tier 2 soil suitability, Tier 3 water survival, and Tier 4 Latur economics."""
    crop_data = load_crop_data()
    mandi_data = load_mandi_prices()

    recommended: List[CropRecommendationCard] = []
    eliminated: List[CropRecommendationCard] = []

    for cand in tier2.candidates:
        cid = cand.crop_id
        hydro = tier3.assessments[cid]
        meta = crop_data.get(cid, {})
        econ = meta.get("economics_latur", {})

        mandi_info = get_mandi_price(cid, mandi_data) or {}
        market_name = str(mandi_info.get("market") or f"{location.district} APMC")
        modal_price = float(
            mandi_info.get("modal_price_inr_qtl")
            or econ.get("fallback_modal_price_inr_qtl")
            or 2500.0
        )
        raw_source = mandi_info.get("price_source", "apmc_offline_cache")
        price_source = "agmarknet_live" if raw_source == "agmarknet_live" else "apmc_offline_cache"

        avg_yield = float(econ.get("avg_yield_qtl_per_acre", 7.0))
        input_cost = float(econ.get("input_cost_inr_per_acre", 9000.0))

        # Adjust expected yield under water stress for realistic economic ranking
        if hydro.status == TrafficLightStatus.GREEN:
            yield_factor = 1.00
        elif hydro.status == TrafficLightStatus.AMBER:
            yield_factor = 0.82
        else:
            yield_factor = 0.40

        est_net_profit = round((avg_yield * yield_factor * modal_price) - input_cost, 2)

        # Composite score (0–100): soil match + hydrological survival
        soil_component = cand.rf_probability * 45.0
        water_component = min(1.0, hydro.survival_ratio) * 55.0
        if hydro.status == TrafficLightStatus.RED:
            final_score = round(min(45.0, (soil_component + water_component) * 0.45), 1)
        elif hydro.status == TrafficLightStatus.AMBER:
            final_score = round(min(84.0, max(55.0, soil_component + water_component)), 1)
        else:
            final_score = round(min(98.0, max(72.0, soil_component + water_component + 8.0)), 1)

        soil_pct = int(round(cand.rf_probability * 100))
        explanation_en = f"Soil suitability: {soil_pct}%. {hydro.reason_en}"
        explanation_mr = f"माती अनुकूलता: {soil_pct}%. {hydro.reason_mr}"

        intercrop_opt = (
            None
            if hydro.eliminated_by_hydrology
            else _build_intercrop_option(cid, crop_data, tier3.assessments)
        )

        card = CropRecommendationCard(
            crop_id=cid,
            crop_name_en=cand.crop_name_en,
            crop_name_mr=cand.crop_name_mr,
            final_status=hydro.status,
            final_score=final_score,
            rf_probability=round(cand.rf_probability, 4),
            etc_16d_mm=hydro.cumulative_etc_16d_mm,
            water_balance_mm=hydro.projected_water_balance_mm,
            eliminated_by_hydrology=hydro.eliminated_by_hydrology,
            decision_explanation_en=explanation_en,
            decision_explanation_mr=explanation_mr,
            mandi_market_name=market_name,
            mandi_modal_price_inr_qtl=modal_price,
            price_source=price_source,
            est_net_profit_inr_per_acre=est_net_profit,
            recommended_intercrop=intercrop_opt,
        )

        if hydro.eliminated_by_hydrology:
            eliminated.append(card)
        else:
            recommended.append(card)

    recommended.sort(key=lambda c: (c.final_status != TrafficLightStatus.GREEN, -c.final_score))
    eliminated.sort(key=lambda c: -c.rf_probability)
    return recommended, eliminated


def run_krishijal_pipeline(
    location: LocationContext,
    soil_profile: Optional[SoilProfile] = None,
    image_bytes: Optional[bytes] = None,
    force_offline: bool = False,
    generate_audio: bool = True,
) -> KrishiJalResponse:
    """Execute the full KrishiJal Tier 1 -> 4 advisory pipeline."""
    t_start = time.perf_counter()
    latencies: dict[str, float] = {}
    fallback_flags: list[str] = []

    # Tier 1: OCR (if image_bytes passed and soil_profile not already provided)
    t1 = time.perf_counter()
    if soil_profile is None:
        if image_bytes is None:
            raise ValueError("Provide either soil_profile or image_bytes.")
        soil_profile = extract_soil_profile(image_bytes)
    latencies["tier1_ms"] = round((time.perf_counter() - t1) * 1000.0, 2)
    if soil_profile.source == "preset":
        fallback_flags.append("soil_preset_fallback")

    # Tier 2: Biochemical Random Forest gatekeeper
    t2 = time.perf_counter()
    tier2_out = predict_biochemical_candidates(soil_profile, top_k=8)
    latencies["tier2_ms"] = round((time.perf_counter() - t2) * 1000.0, 2)

    # Tier 3: Virtual Hydrological Sensor (FAO-56 + Open-Meteo / IMD cache)
    t3 = time.perf_counter()
    tier3_out = evaluate_water_budget(tier2_out, location, force_offline=force_offline)
    latencies["tier3_ms"] = round((time.perf_counter() - t3) * 1000.0, 2)
    if tier3_out.weather_source == WeatherSource.IMD_OFFLINE_CACHE:
        fallback_flags.append("imd_offline_weather")

    # Tier 4: Portfolio cards + Marathi vernacular audio & IVR
    t4 = time.perf_counter()
    rec_cards, elim_cards = build_portfolio_cards(tier2_out, tier3_out, location)
    vernacular = build_vernacular_artifacts(
        rec_cards,
        elim_cards,
        location,
        generate_audio=(generate_audio and not force_offline),
    )
    latencies["tier4_ms"] = round((time.perf_counter() - t4) * 1000.0, 2)
    latencies["total_ms"] = round((time.perf_counter() - t_start) * 1000.0, 2)

    if any(c.price_source == "apmc_offline_cache" for c in rec_cards + elim_cards):
        fallback_flags.append("apmc_offline_cache")

    telemetry = PipelineTelemetry(
        run_id=f"kj-{uuid.uuid4().hex[:8]}",
        timestamp_utc=datetime.now(timezone.utc),
        tier_latencies_ms=latencies,
        fallback_flags=fallback_flags,
        crops_eliminated_count=len(elim_cards),
    )

    return KrishiJalResponse(
        soil_profile=soil_profile,
        location=location,
        weather_source=tier3_out.weather_source,
        daily_weather=tier3_out.daily_weather,
        seasonal_outlook=tier3_out.seasonal_outlook,
        recommended_cards=rec_cards,
        eliminated_cards=elim_cards,
        vernacular=vernacular,
        telemetry=telemetry,
    )
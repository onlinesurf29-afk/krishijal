from datetime import date

from src.contracts.schemas import (
    IrrigationMode,
    KrishiJalResponse,
    LocationContext,
    SoilProfile,
    TrafficLightStatus,
    WeatherSource,
)
from src.pipeline.orchestrator import run_krishijal_pipeline
from src.tier2_ml.predictor import predict_biochemical_candidates
from src.tier3_hydrology.water_budget import evaluate_water_budget


def _latur_black_soil() -> SoilProfile:
    return SoilProfile(
        nitrogen_kg_ha=200.63,
        phosphorus_kg_ha=4.19,
        potassium_kg_ha=122.85,
        ph=7.7,
        source="manual_override",
        ocr_confidence=1.0,
    )


def _latur_kharif_location() -> LocationContext:
    return LocationContext(
        district="Latur",
        taluka="Latur",
        latitude=18.39721,
        longitude=76.56784,
        sowing_date=date(2026, 6, 20),
        soil_awc_mm=90.0,
        initial_soil_moisture_pct=45.0,
        irrigation_mode=IrrigationMode.RAINFED,
        farm_area_acres=2.0,
    )


def test_tier3_offline_drought_eliminates_water_heavy_crops():
    soil = _latur_black_soil()
    location = _latur_kharif_location()

    tier2 = predict_biochemical_candidates(soil, top_k=8)
    tier3 = evaluate_water_budget(tier2, location, force_offline=True)

    assert tier3.weather_source == WeatherSource.IMD_OFFLINE_CACHE
    assert len(tier3.daily_weather) == 16
    assert "bajra" in tier3.assessments
    assert "sugarcane" in tier3.assessments

    # Water-heavy sugarcane must be flagged RED in a rainfed dry spell
    assert tier3.assessments["sugarcane"].status == TrafficLightStatus.RED
    assert tier3.assessments["sugarcane"].eliminated_by_hydrology is True

    # Drought-hardy Bajra must have strictly better survival ratio than Sugarcane
    assert tier3.assessments["bajra"].survival_ratio > tier3.assessments["sugarcane"].survival_ratio


def test_end_to_end_orchestrator_returns_valid_response():
    response = run_krishijal_pipeline(
        location=_latur_kharif_location(),
        soil_profile=_latur_black_soil(),
        force_offline=True,
        generate_audio=False,
    )

    assert isinstance(response, KrishiJalResponse)
    assert response.weather_source == WeatherSource.IMD_OFFLINE_CACHE
    assert len(response.recommended_cards) + len(response.eliminated_cards) == 8
    assert response.telemetry.crops_eliminated_count == len(response.eliminated_cards)
    assert response.vernacular.summary_text_mr
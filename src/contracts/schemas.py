from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

CropSlug = Literal[
    "bajra",
    "jowar",
    "moong",
    "urad",
    "tur",
    "soybean",
    "cotton",
    "sugarcane",
]


class TrafficLightStatus(str, Enum):
    GREEN = "GREEN"   # Biochemically suited & survives water budget
    AMBER = "AMBER"   # Marginal moisture stress; viable with 1 protective irrigation
    RED = "RED"       # Eliminated due to severe dry-spell water deficit or soil mismatch


class IrrigationMode(str, Enum):
    RAINFED = "rainfed"
    PROTECTIVE = "protective_1_irrigation"
    DEPLETED_BOREWELL = "depleted_borewell"


class WeatherSource(str, Enum):
    OPEN_METEO_LIVE = "open_meteo_live"
    IMD_OFFLINE_CACHE = "imd_offline_cache"


class SoilProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nitrogen_kg_ha: float = Field(..., ge=0.0, le=1000.0)
    phosphorus_kg_ha: float = Field(..., ge=0.0, le=300.0)
    potassium_kg_ha: float = Field(..., ge=0.0, le=1200.0)
    ph: float = Field(..., ge=3.5, le=10.5)
    organic_carbon_pct: Optional[float] = Field(default=None, ge=0.0, le=5.0)
    ec_ds_m: Optional[float] = Field(default=None, ge=0.0, le=20.0)

    source: Literal["ocr", "preset", "manual_override", "hybrid"] = "ocr"
    soil_preset_type: Optional[str] = Field(
        default=None,
        description="Used when farmer selects 'No Soil Card' preset (deep_black, medium_black, shallow)",
    )
    ocr_confidence: float = Field(..., ge=0.0, le=1.0)
    needs_manual_review: bool = False
    raw_ocr_warnings: List[str] = Field(default_factory=list)


class LocationContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    district: str = "Latur"
    taluka: str = "Latur"
    latitude: float = Field(default=18.39721, ge=-90.0, le=90.0)
    longitude: float = Field(default=76.56784, ge=-180.0, le=180.0)
    elevation_m: float = Field(default=636.0, ge=0.0)
    sowing_date: date = Field(default_factory=date.today)
    soil_awc_mm: float = Field(default=90.0, ge=30.0, le=250.0)
    initial_soil_moisture_pct: float = Field(default=45.0, ge=0.0, le=100.0)
    irrigation_mode: IrrigationMode = IrrigationMode.RAINFED
    farm_area_acres: float = Field(default=2.0, gt=0.0, le=100.0)


class BiochemicalCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_id: CropSlug
    crop_name_en: str
    crop_name_mr: str
    rf_probability: float = Field(..., ge=0.0, le=1.0)
    npk_deviation_score: float = Field(..., ge=0.0)
    feature_deviations: Dict[str, float] = Field(default_factory=dict)
    biochemical_rank: int = Field(..., ge=1)


class Tier2Output(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_version: str = "rf_icar_v1.0"
    candidates: List[BiochemicalCandidate] = Field(..., min_length=1)


class DailyWeatherPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_date: date
    t_max_c: float
    t_min_c: float
    precipitation_mm: float = Field(..., ge=0.0)
    et0_mm: float = Field(..., ge=0.0)


class SeasonalOutlookSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ec46_6wk_precip_anomaly_pct: float
    seas5_seasonal_outlook: Literal["favorable", "near_normal", "deficit_risk"]
    root_zone_moisture_pct: float = Field(..., ge=0.0, le=100.0)
    summary_en: str
    summary_mr: str


class HydrologicalAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_id: CropSlug
    kc_applied: float = Field(..., gt=0.0, le=1.5)
    cumulative_et0_16d_mm: float = Field(..., ge=0.0)
    cumulative_etc_16d_mm: float = Field(..., ge=0.0)
    effective_rainfall_16d_mm: float = Field(..., ge=0.0)
    projected_water_balance_mm: float
    longest_dry_spell_days: int = Field(..., ge=0, le=16)
    survival_ratio: float = Field(..., ge=0.0, le=2.0)
    seasonal_risk_flag: bool = False
    status: TrafficLightStatus
    eliminated_by_hydrology: bool
    reason_en: str
    reason_mr: str


class Tier3Output(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weather_source: WeatherSource
    forecast_window_days: int = 16
    daily_weather: List[DailyWeatherPoint] = Field(..., min_length=1)
    seasonal_outlook: SeasonalOutlookSummary
    assessments: Dict[CropSlug, HydrologicalAssessment]


class IntercropOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    companion_crop_id: CropSlug
    companion_name_en: str
    companion_name_mr: str
    row_ratio: str
    drought_hedge_benefit_en: str
    drought_hedge_benefit_mr: str
    expected_ler: float = Field(..., ge=1.0, le=2.0)


class CropRecommendationCard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crop_id: CropSlug
    crop_name_en: str
    crop_name_mr: str
    final_status: TrafficLightStatus
    final_score: float = Field(..., ge=0.0, le=100.0)

    rf_probability: float
    etc_16d_mm: float
    water_balance_mm: float
    eliminated_by_hydrology: bool
    decision_explanation_en: str
    decision_explanation_mr: str

    mandi_market_name: str = "Latur APMC"
    mandi_modal_price_inr_qtl: float = Field(..., ge=0.0)
    price_source: Literal["agmarknet_live", "apmc_offline_cache"] = "apmc_offline_cache"
    est_net_profit_inr_per_acre: float
    recommended_intercrop: Optional[IntercropOption] = None


class VernacularArtifacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary_text_mr: str
    audio_file_path: Optional[str] = None
    ivr_menu_script_mr: List[str] = Field(default_factory=list)


class PipelineTelemetry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    timestamp_utc: datetime = Field(default_factory=datetime.utcnow)
    tier_latencies_ms: Dict[str, float] = Field(default_factory=dict)
    fallback_flags: List[str] = Field(default_factory=list)
    crops_eliminated_count: int = 0


class KrishiJalResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    soil_profile: SoilProfile
    location: LocationContext
    weather_source: WeatherSource
    daily_weather: List[DailyWeatherPoint]
    seasonal_outlook: SeasonalOutlookSummary
    recommended_cards: List[CropRecommendationCard]
    eliminated_cards: List[CropRecommendationCard]
    vernacular: VernacularArtifacts
    telemetry: PipelineTelemetry
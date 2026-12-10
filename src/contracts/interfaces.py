from __future__ import annotations

from typing import Protocol

from src.contracts.schemas import (
    CropRecommendationCard,
    LocationContext,
    SoilProfile,
    Tier2Output,
    Tier3Output,
    VernacularArtifacts,
)


class Tier1SoilExtractor(Protocol):
    def extract_soil_profile(self, image_bytes: bytes) -> SoilProfile:
        ...


class Tier2BiochemicalRanker(Protocol):
    def predict_biochemical_candidates(self, soil: SoilProfile, top_k: int = 8) -> Tier2Output:
        ...


class Tier3HydrologicalEngine(Protocol):
    def evaluate_water_budget(self, tier2: Tier2Output, location: LocationContext) -> Tier3Output:
        ...


class Tier4PortfolioAdvisor(Protocol):
    def build_portfolio_cards(
        self,
        tier2: Tier2Output,
        tier3: Tier3Output,
        location: LocationContext,
    ) -> tuple[list[CropRecommendationCard], list[CropRecommendationCard]]:
        ...

    def build_vernacular_artifacts(
        self,
        rec_cards: list[CropRecommendationCard],
        elim_cards: list[CropRecommendationCard],
        location: LocationContext,
        generate_audio: bool = True,
    ) -> VernacularArtifacts:
        ...
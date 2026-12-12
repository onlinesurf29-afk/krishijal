import pytest
from src.contracts.schemas import SoilProfile
from src.tier2_ml.features import FROZEN_CROP_SLUGS, compute_candidate_deviations
from src.tier2_ml.predictor import predict_biochemical_candidates


def test_ranked_predictions_match_frozen_contract():
    soil = SoilProfile(
        nitrogen_kg_ha=75.27,
        phosphorus_kg_ha=5.26,
        potassium_kg_ha=108.18,
        ph=7.97,
        ocr_confidence=0.88,
        needs_manual_review=False,
    )
    output = predict_biochemical_candidates(soil, top_k=8)

    assert len(output.candidates) == 8
    probs = [c.rf_probability for c in output.candidates]
    assert probs == sorted(probs, reverse=True)
    assert sum(probs) == pytest.approx(1.0, abs=0.02)
    assert {c.crop_id for c in output.candidates} == set(FROZEN_CROP_SLUGS)
    assert [c.biochemical_rank for c in output.candidates] == list(range(1, 9))
    assert output.candidates[0].crop_name_mr != ""


def test_signed_nutrient_delta_directions():
    score, deltas = compute_candidate_deviations(75.27, 5.26, 108.18, 7.97, "sugarcane")
    assert score > 0
    assert deltas["n"] < 0
    assert deltas["p"] < 0

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd

from src.contracts.schemas import BiochemicalCandidate, SoilProfile, Tier2Output
from src.tier2_ml.features import (
    build_feature_dataframe,
    compute_candidate_deviations,
    load_crop_metadata,
)

MODEL_PATH = Path("models/rf_crop_model.joblib")
_MODEL_BUNDLE: Optional[Dict[str, Any]] = None


def _get_model_bundle(model_path: Path = MODEL_PATH) -> Dict[str, Any]:
    global _MODEL_BUNDLE
    if _MODEL_BUNDLE is None:
        if not model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found at {model_path}. Run `python -m src.tier2_ml.train` first."
            )
        _MODEL_BUNDLE = joblib.load(model_path)
    return _MODEL_BUNDLE


def predict_biochemical_candidates(soil: SoilProfile, top_k: int = 8) -> Tier2Output:
    """Rank semi-arid crop candidates matching frozen src/contracts/schemas.py."""
    bundle = _get_model_bundle()
    clf = bundle["model"]
    feature_cols: List[str] = bundle["feature_columns"]
    classes: List[str] = bundle["classes"]
    model_version: str = bundle.get("model_version", "rf_icar_v1.0")
    crop_specs = load_crop_metadata()

    df_soil = pd.DataFrame([{
        "n": soil.nitrogen_kg_ha,
        "p": soil.phosphorus_kg_ha,
        "k": soil.potassium_kg_ha,
        "ph": soil.ph,
    }])
    X = build_feature_dataframe(df_soil, crop_specs=crop_specs).reindex(columns=feature_cols)

    probs = clf.predict_proba(X)[0]
    ranked_pairs = sorted(zip(classes, probs), key=lambda pair: float(pair[1]), reverse=True)[:top_k]

    candidates: List[BiochemicalCandidate] = []
    for rank_idx, (crop_id, prob) in enumerate(ranked_pairs, start=1):
        slug = str(crop_id)
        dev_score, signed_deltas = compute_candidate_deviations(
            soil.nitrogen_kg_ha,
            soil.phosphorus_kg_ha,
            soil.potassium_kg_ha,
            soil.ph,
            slug,
            crop_specs=crop_specs,
        )
        candidates.append(
            BiochemicalCandidate(
                crop_id=slug,  # type: ignore[arg-type]
                crop_name_en=crop_specs[slug]["crop_name_en"],
                crop_name_mr=crop_specs[slug]["crop_name_mr"],
                rf_probability=round(float(prob), 4),
                npk_deviation_score=dev_score,
                feature_deviations=signed_deltas,
                biochemical_rank=rank_idx,
            )
        )

    return Tier2Output(model_version=model_version, candidates=candidates)

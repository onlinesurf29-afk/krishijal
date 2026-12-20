from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

FROZEN_CROP_SLUGS: List[str] = [
    "bajra",
    "jowar",
    "moong",
    "urad",
    "tur",
    "soybean",
    "cotton",
    "sugarcane",
]

LATUR_CROPS_PATH = Path("data/domain/latur_crops.json")

# Fallback ranges matching data/domain/latur_crops.json
DEFAULT_CROP_SPECS: Dict[str, Dict[str, Any]] = {
    "bajra": {
        "crop_name_en": "Pearl Millet (Bajra)",
        "crop_name_mr": "बाजरी",
        "icar_optimal_soil": {"N": [60, 120], "P": [25, 50], "K": [120, 220], "pH": [6.5, 8.2]},
    },
    "jowar": {
        "crop_name_en": "Sorghum (Jowar)",
        "crop_name_mr": "ज्वारी",
        "icar_optimal_soil": {"N": [70, 130], "P": [30, 55], "K": [130, 240], "pH": [6.5, 8.3]},
    },
    "moong": {
        "crop_name_en": "Green Gram (Moong)",
        "crop_name_mr": "मूग",
        "icar_optimal_soil": {"N": [20, 50], "P": [35, 60], "K": [120, 200], "pH": [6.2, 7.8]},
    },
    "urad": {
        "crop_name_en": "Black Gram (Urad)",
        "crop_name_mr": "उडीद",
        "icar_optimal_soil": {"N": [20, 50], "P": [35, 60], "K": [120, 210], "pH": [6.2, 7.8]},
    },
    "tur": {
        "crop_name_en": "Pigeon Pea (Tur)",
        "crop_name_mr": "तूर",
        "icar_optimal_soil": {"N": [25, 60], "P": [40, 70], "K": [140, 240], "pH": [6.5, 8.0]},
    },
    "soybean": {
        "crop_name_en": "Soybean",
        "crop_name_mr": "सोयाबीन",
        "icar_optimal_soil": {"N": [30, 75], "P": [50, 80], "K": [150, 260], "pH": [6.0, 7.6]},
    },
    "cotton": {
        "crop_name_en": "Cotton (Kapus)",
        "crop_name_mr": "कापूस",
        "icar_optimal_soil": {"N": [80, 150], "P": [40, 70], "K": [180, 320], "pH": [6.5, 8.2]},
    },
    "sugarcane": {
        "crop_name_en": "Sugarcane (Oos)",
        "crop_name_mr": "ऊस",
        "icar_optimal_soil": {"N": [180, 280], "P": [70, 115], "K": [200, 350], "pH": [6.5, 8.0]},
    },
}


def load_crop_metadata(crops_json_path: Path = LATUR_CROPS_PATH) -> Dict[str, Dict[str, Any]]:
    """Load canonical English/Marathi crop names and ICAR optimal soil intervals."""
    specs = {k: dict(v) for k, v in DEFAULT_CROP_SPECS.items()}
    if crops_json_path.exists():
        raw = json.loads(crops_json_path.read_text(encoding="utf-8"))
        for slug in FROZEN_CROP_SLUGS:
            if slug in raw:
                specs[slug]["crop_name_en"] = raw[slug].get("crop_name_en", specs[slug]["crop_name_en"])
                specs[slug]["crop_name_mr"] = raw[slug].get("crop_name_mr", specs[slug]["crop_name_mr"])
                if "icar_optimal_soil" in raw[slug]:
                    specs[slug]["icar_optimal_soil"] = raw[slug]["icar_optimal_soil"]
    return specs


def _interval_stats(bounds: List[float]) -> Tuple[float, float]:
    low, high = float(bounds[0]), float(bounds[1])
    midpoint = (low + high) / 2.0
    half_width = max((high - low) / 2.0, 1e-6)
    return midpoint, half_width


def build_feature_dataframe(
    df_soil: pd.DataFrame, crop_specs: Dict[str, Dict[str, Any]] | None = None
) -> pd.DataFrame:
    """Compute raw NPK/pH, stoichiometry ratios, and Paper 7 optimal-deviation features."""
    specs = crop_specs or load_crop_metadata()
    cols = {c.lower(): c for c in df_soil.columns}

    n = df_soil[cols["n"]].astype(float)
    p = df_soil[cols["p"]].astype(float)
    k = df_soil[cols["k"]].astype(float)
    ph = df_soil[cols["ph"]].astype(float)

    feats: Dict[str, pd.Series] = {
        "n": n,
        "p": p,
        "k": k,
        "ph": ph,
        "npk_total": n + p + k,
        "n_to_p_ratio": n / (p + 1.0),
        "n_to_k_ratio": n / (k + 1.0),
        "p_to_k_ratio": p / (k + 1.0),
    }

    nutrient_map = [("n", n, "N"), ("p", p, "P"), ("k", k, "K"), ("ph", ph, "pH")]
    for slug in FROZEN_CROP_SLUGS:
        opt_soil = specs[slug]["icar_optimal_soil"]
        sq_terms = []
        for short_key, series, json_key in nutrient_map:
            mid, half_w = _interval_stats(opt_soil[json_key])
            norm_dev = (series - mid) / half_w
            feats[f"dev_{slug}_{short_key}"] = norm_dev
            feats[f"abs_dev_{slug}_{short_key}"] = norm_dev.abs()
            sq_terms.append(norm_dev ** 2)
        feats[f"euclid_dev_{slug}"] = np.sqrt(sum(sq_terms))

    return pd.DataFrame(feats, index=df_soil.index)


def compute_candidate_deviations(
    nitrogen_kg_ha: float,
    phosphorus_kg_ha: float,
    potassium_kg_ha: float,
    ph: float,
    crop_id: str,
    crop_specs: Dict[str, Dict[str, Any]] | None = None,
) -> Tuple[float, Dict[str, float]]:
    """Return (non-negative Paper 7 deviation score, signed nutrient deltas from ICAR midpoint)."""
    specs = crop_specs or load_crop_metadata()
    opt_soil = specs[crop_id]["icar_optimal_soil"]

    values = {
        "n": (nitrogen_kg_ha, "N"),
        "p": (phosphorus_kg_ha, "P"),
        "k": (potassium_kg_ha, "K"),
        "ph": (ph, "pH"),
    }

    signed_deltas: Dict[str, float] = {}
    sq_norm_sum = 0.0
    for short_key, (actual, json_key) in values.items():
        mid, half_w = _interval_stats(opt_soil[json_key])
        delta = actual - mid
        signed_deltas[short_key] = round(delta, 2)
        sq_norm_sum += (delta / half_w) ** 2

    deviation_score = round(float(math.sqrt(sq_norm_sum)), 4)
    return deviation_score, signed_deltas

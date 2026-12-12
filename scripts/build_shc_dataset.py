"""
KrishiJal — Domain-Guided Weak Supervision Dataset Builder
----------------------------------------------------------
Reads genuine unlabelled Maharashtra Soil Health Card (SHC) records
(elemental available N, P, K in kg/ha + pH) and labels multi-crop
biochemical suitability using ICAR/FAO agronomic thresholds.

Outputs:
  1. data/raw/shc_multilabel_suitability.csv  (for multi-label Tier 2 RF)
  2. data/raw/icar_semi_arid_crops.csv        (long format with record_type)
  3. data/raw/real_study_validation.csv       (held-out real study rows, if present)
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

# Paths
RAW_DIR = Path("data/raw")
UNLABELLED_SHC_PATH = RAW_DIR / "maharashtra_shc_unlabelled.csv"
REAL_STUDY_PATH = RAW_DIR / "real_study_crops.csv"  # Optional: N, P, K, ph, crop_id

OUT_MULTILABEL = RAW_DIR / "shc_multilabel_suitability.csv"
OUT_LONG_CSV = RAW_DIR / "icar_semi_arid_crops.csv"
OUT_VALIDATION = RAW_DIR / "real_study_validation.csv"

TARGET_PER_CROP = 250
SUITABILITY_CUTOFF = 0.70
RNG = np.random.default_rng(42)

# Elemental Soil Health Card (kg/ha) & pH thresholds for the 8 frozen crops.
# Standard Indian SHC scale: N Low <280 | P (elemental) Low <10, Med 10-25 | K Low <110, Med 110-280.
# NOTE (Anju/Ankita): Cross-check & refine these bounds against soil_reference_ranges.md.
ICAR_SHC_RULES: dict[str, dict[str, tuple[float, float] | float]] = {
    "bajra": {
        "ph_opt": (6.5, 8.2), "ph_abs": (5.8, 8.6),
        "n_min": 100.0, "p_min": 3.5, "k_min": 100.0,
        "synth_mean": (165.0, 9.0, 185.0, 7.5), "synth_std": (45.0, 4.5, 55.0, 0.55),
    },
    "jowar": {
        "ph_opt": (6.5, 8.3), "ph_abs": (5.8, 8.6),
        "n_min": 120.0, "p_min": 4.0, "k_min": 110.0,
        "synth_mean": (185.0, 11.0, 210.0, 7.6), "synth_std": (50.0, 5.0, 60.0, 0.50),
    },
    "moong": {
        "ph_opt": (6.2, 7.7), "ph_abs": (5.8, 8.1),
        "n_min": 90.0, "p_min": 5.0, "k_min": 100.0,
        "synth_mean": (150.0, 12.0, 175.0, 7.0), "synth_std": (40.0, 4.5, 50.0, 0.45),
    },
    "urad": {
        "ph_opt": (6.2, 7.7), "ph_abs": (5.8, 8.1),
        "n_min": 90.0, "p_min": 5.0, "k_min": 105.0,
        "synth_mean": (155.0, 12.5, 185.0, 7.1), "synth_std": (40.0, 4.5, 50.0, 0.45),
    },
    "tur": {
        "ph_opt": (6.5, 8.0), "ph_abs": (5.8, 8.4),
        "n_min": 100.0, "p_min": 4.0, "k_min": 110.0,
        "synth_mean": (175.0, 11.5, 205.0, 7.4), "synth_std": (45.0, 4.5, 55.0, 0.48),
    },
    "soybean": {
        "ph_opt": (6.2, 7.6), "ph_abs": (5.8, 8.0),
        "n_min": 120.0, "p_min": 6.0, "k_min": 120.0,
        "synth_mean": (185.0, 14.0, 225.0, 7.1), "synth_std": (45.0, 5.0, 55.0, 0.42),
    },
    "cotton": {
        "ph_opt": (6.8, 8.2), "ph_abs": (6.0, 8.6),
        "n_min": 150.0, "p_min": 5.0, "k_min": 130.0,
        "synth_mean": (215.0, 13.0, 255.0, 7.7), "synth_std": (55.0, 5.5, 65.0, 0.45),
    },
    "sugarcane": {
        "ph_opt": (6.5, 7.9), "ph_abs": (6.0, 8.3),
        "n_min": 190.0, "p_min": 8.0, "k_min": 150.0,
        "synth_mean": (260.0, 17.5, 290.0, 7.4), "synth_std": (60.0, 6.0, 70.0, 0.40),
    },
}

CROPS = list(ICAR_SHC_RULES.keys())


def normalize_shc_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names and convert P2O5/K2O oxides to elemental P/K if present."""
    col_map = {c.strip().lower(): c for c in df.columns}
    out = pd.DataFrame()

    # Nitrogen (N)
    for key in ("n", "nitrogen", "nitrogen_kg_ha", "available_n"):
        if key in col_map:
            out["N"] = pd.to_numeric(df[col_map[key]], errors="coerce")
            break

    # Phosphorus (elemental P; convert P2O5 -> P by dividing by 2.29)
    if "p2o5" in col_map and "p" not in col_map:
        out["P"] = pd.to_numeric(df[col_map["p2o5"]], errors="coerce") / 2.29
    else:
        for key in ("p", "phosphorus", "phosphorus_kg_ha", "available_p"):
            if key in col_map:
                out["P"] = pd.to_numeric(df[col_map[key]], errors="coerce")
                break

    # Potassium (elemental K; convert K2O -> K by dividing by 1.20)
    if "k2o" in col_map and "k" not in col_map:
        out["K"] = pd.to_numeric(df[col_map["k2o"]], errors="coerce") / 1.20
    else:
        for key in ("k", "potassium", "potassium_kg_ha", "available_k"):
            if key in col_map:
                out["K"] = pd.to_numeric(df[col_map[key]], errors="coerce")
                break

    # Soil pH
    for key in ("ph", "soil_ph"):
        if key in col_map:
            out["ph"] = pd.to_numeric(df[col_map[key]], errors="coerce")
            break

    missing = {"N", "P", "K", "ph"} - set(out.columns)
    if missing:
        raise ValueError(f"Missing required SHC columns in input CSV: {missing}")

    # Filter out NaNs and physically impossible SHC values
    out = out.dropna(subset=["N", "P", "K", "ph"])
    out = out[
        out["N"].between(10.0, 900.0)
        & out["P"].between(0.5, 250.0)
        & out["K"].between(20.0, 1100.0)
        & out["ph"].between(4.0, 10.0)
    ].reset_index(drop=True)
    return out


def crop_suitability_score(n: float, p: float, k: float, ph: float, crop_id: str) -> float:
    """Return a [0.0, 1.0] biochemical suitability score for one soil profile."""
    rule = ICAR_SHC_RULES[crop_id]
    ph_abs_lo, ph_abs_hi = rule["ph_abs"]  # type: ignore[misc]
    if not (ph_abs_lo <= ph <= ph_abs_hi):
        return 0.0

    ph_opt_lo, ph_opt_hi = rule["ph_opt"]  # type: ignore[misc]
    if ph_opt_lo <= ph <= ph_opt_hi:
        ph_score = 1.0
    elif ph < ph_opt_lo:
        ph_score = max(0.0, (ph - ph_abs_lo) / (ph_opt_lo - ph_abs_lo))
    else:
        ph_score = max(0.0, (ph_abs_hi - ph) / (ph_abs_hi - ph_opt_hi))

    n_score = min(1.0, n / float(rule["n_min"]))
    p_score = min(1.0, p / float(rule["p_min"]))
    k_score = min(1.0, k / float(rule["k_min"]))

    # pH carries highest weight because alkalinity/acidity locks out nutrient uptake
    return 0.40 * ph_score + 0.25 * n_score + 0.20 * p_score + 0.15 * k_score


def sample_synthetic_topup(crop_id: str, count: int) -> pd.DataFrame:
    """Generate clearly labelled Gaussian top-up rows ONLY when real SHC matches < TARGET_PER_CROP."""
    rule = ICAR_SHC_RULES[crop_id]
    mean = rule["synth_mean"]  # type: ignore[assignment]
    std = rule["synth_std"]    # type: ignore[assignment]
    ph_lo, ph_hi = rule["ph_abs"]  # type: ignore[misc]

    rows = []
    while len(rows) < count:
        n = float(np.clip(RNG.normal(mean[0], std[0]), 40.0, 550.0))
        p = float(np.clip(RNG.normal(mean[1], std[1]), 2.0, 60.0))
        k = float(np.clip(RNG.normal(mean[2], std[2]), 60.0, 550.0))
        ph = float(np.clip(RNG.normal(mean[3], std[3]), ph_lo, ph_hi))
        if crop_suitability_score(n, p, k, ph, crop_id) >= SUITABILITY_CUTOFF:
            rows.append({
                "N": round(n, 2),
                "P": round(p, 2),
                "K": round(k, 2),
                "ph": round(ph, 2),
                "crop_id": crop_id,
                "record_type": "synthetic_icar_range",
            })
    return pd.DataFrame(rows)


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Keep any real crop-labelled study rows strictly isolated for validation
    if REAL_STUDY_PATH.exists():
        real_df = pd.read_csv(REAL_STUDY_PATH)
        real_df["record_type"] = "real_study"
        real_df.to_csv(OUT_VALIDATION, index=False)
        print(f"[OK] Saved {len(real_df)} isolated real-study validation rows -> {OUT_VALIDATION}")
    else:
        print(f"[INFO] No {REAL_STUDY_PATH} found yet (skipping held-out real study export).")

    # 2. Load real unlabelled Maharashtra SHC records
    if not UNLABELLED_SHC_PATH.exists():
        raise FileNotFoundError(
            f"Place your unlabelled Maharashtra SHC file at: {UNLABELLED_SHC_PATH}"
        )

    shc = normalize_shc_columns(pd.read_csv(UNLABELLED_SHC_PATH))
    print(f"[OK] Loaded {len(shc)} clean Maharashtra SHC soil profiles.")

    # 3. Weak-supervision multi-label matrix (0/1 suitability per crop)
    multilabel = shc.copy()
    for crop in CROPS:
        scores = [
            crop_suitability_score(r.N, r.P, r.K, r.ph, crop)
            for r in shc.itertuples(index=False)
        ]
        multilabel[crop] = [1 if s >= SUITABILITY_CUTOFF else 0 for s in scores]
    multilabel["record_type"] = "weak_supervision_mh_shc"
    multilabel.to_csv(OUT_MULTILABEL, index=False)
    print(f"[OK] Exported multi-label dataset -> {OUT_MULTILABEL}")

    # 4. Build balanced long-format CSV (real MH SHC weak labels first, synthetic top-up only if needed)
    long_parts = []
    print("\nCrop-wise Provenance Summary:")
    print(f"{'crop_id':<12} | {'weak_mh_shc':>11} | {'synthetic_topup':>15} | {'total':>6}")
    print("-" * 55)

    for crop in CROPS:
        matched = multilabel[multilabel[crop] == 1][["N", "P", "K", "ph"]].copy()
        if len(matched) > TARGET_PER_CROP:
            matched = matched.sample(n=TARGET_PER_CROP, random_state=42)
        matched["crop_id"] = crop
        matched["record_type"] = "weak_supervision_mh_shc"

        deficit = max(0, TARGET_PER_CROP - len(matched))
        if deficit > 0:
            synth = sample_synthetic_topup(crop, deficit)
            combined = pd.concat([matched, synth], ignore_index=True)
        else:
            combined = matched

        long_parts.append(combined)
        print(f"{crop:<12} | {len(matched):>11} | {deficit:>15} | {len(combined):>6}")

    final_long = pd.concat(long_parts, ignore_index=True)
    final_long[["N", "P", "K", "ph"]] = final_long[["N", "P", "K", "ph"]].round(2)
    final_long.to_csv(OUT_LONG_CSV, index=False)
    print(f"\n[OK] Exported {len(final_long)} rows -> {OUT_LONG_CSV}")


if __name__ == "__main__":
    main()

"""
KrishiJal — Domain-Guided Weak Supervision Dataset Builder
----------------------------------------------------------
Builds Tier 2 soil-suitability datasets from:
  1. Unlabelled individual Maharashtra SHC CSV (if present at data/raw/maharashtra_shc_unlabelled.csv), OR
  2. Official 2026-27 Govt. of India SHC (RKVY) district/block aggregate CSVs in
     data/raw/shc_dashboard/ (stratified sampling across ICAR-IISS kg/ha critical limits), OR
  3. Pure ICAR range fallback if neither source is present.

Crop suitability envelopes are loaded dynamically from data/domain/latur_crops.json
so JSON domain ranges, feature engineering, and dataset labels never drift.

Outputs:
1. data/raw/shc_multilabel_suitability.csv  (0/1 multi-label matrix)
2. data/raw/icar_semi_arid_crops.csv        (balanced long format with record_type)
3. data/raw/real_study_validation.csv       (held-out real study rows, if present)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Paths
ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
DASHBOARD_DIR = RAW_DIR / "shc_dashboard"
CROPS_JSON_PATH = ROOT_DIR / "data" / "domain" / "latur_crops.json"

UNLABELLED_SHC_PATH = RAW_DIR / "maharashtra_shc_unlabelled.csv"
REAL_STUDY_PATH = RAW_DIR / "real_study_crops.csv"  # Optional: N, P, K, ph, crop_id

OUT_MULTILABEL = RAW_DIR / "shc_multilabel_suitability.csv"
OUT_LONG_CSV = RAW_DIR / "icar_semi_arid_crops.csv"
OUT_VALIDATION = RAW_DIR / "real_study_validation.csv"

TARGET_PER_CROP = 250
RKVY_POOL_SIZE = 8000
MULTILABEL_CUTOFF = 0.75
PRIMARY_MIN_SCORE = 0.65
RNG = np.random.default_rng(42)

# Official ICAR-IISS / Govt. of India Soil Health Card (SHC) critical limits (elemental kg/ha & pH)
ICAR_IISS_BANDS: dict[str, list[tuple[float, float]]] = {
    "N": [(90.0, 279.0), (280.0, 560.0), (561.0, 680.0)],   # Low <280 | Med 280-560 | High >560
    "P": [(2.5, 9.9), (10.0, 25.0), (25.1, 48.0)],          # Low <10  | Med 10-25   | High >25
    "K": [(60.0, 119.0), (120.0, 280.0), (281.0, 560.0)],   # Low <120 | Med 120-280 | High >280
    "ph": [(5.5, 6.49), (6.5, 7.5), (7.51, 8.5)],           # Acidic <6.5 | Neutral 6.5-7.5 | Alkaline >7.5
}


def load_crop_soil_specs(crops_json_path: Path = CROPS_JSON_PATH) -> dict[str, dict[str, list[float]]]:
    """Read crop-wise soil suitability ranges directly from data/domain/latur_crops.json."""
    if not crops_json_path.exists():
        raise FileNotFoundError(f"Crop metadata not found at: {crops_json_path}")
    raw: dict[str, Any] = json.loads(crops_json_path.read_text(encoding="utf-8"))
    specs: dict[str, dict[str, list[float]]] = {}
    for crop_id, meta in raw.items():
        soil = meta.get("icar_optimal_soil", {})
        specs[crop_id] = {
            "N": [float(soil["N"][0]), float(soil["N"][1])],
            "P": [float(soil["P"][0]), float(soil["P"][1])],
            "K": [float(soil["K"][0]), float(soil["K"][1])],
            "pH": [float(soil["pH"][0]), float(soil["pH"][1])],
        }
    return specs


def normalize_shc_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names and convert P2O5/K2O oxides to elemental P/K if present."""
    col_map = {c.strip().lower(): c for c in df.columns}
    out = pd.DataFrame()

    for key in ("n", "nitrogen", "nitrogen_kg_ha", "available_n"):
        if key in col_map:
            out["N"] = pd.to_numeric(df[col_map[key]], errors="coerce")
            break

    if "p2o5" in col_map and "p" not in col_map:
        out["P"] = pd.to_numeric(df[col_map["p2o5"]], errors="coerce") / 2.29
    else:
        for key in ("p", "phosphorus", "phosphorus_kg_ha", "available_p"):
            if key in col_map:
                out["P"] = pd.to_numeric(df[col_map[key]], errors="coerce")
                break

    if "k2o" in col_map and "k" not in col_map:
        out["K"] = pd.to_numeric(df[col_map["k2o"]], errors="coerce") / 1.20
    else:
        for key in ("k", "potassium", "potassium_kg_ha", "available_k"):
            if key in col_map:
                out["K"] = pd.to_numeric(df[col_map[key]], errors="coerce")
                break

    for key in ("ph", "soil_ph"):
        if key in col_map:
            out["ph"] = pd.to_numeric(df[col_map[key]], errors="coerce")
            break

    missing = {"N", "P", "K", "ph"} - set(out.columns)
    if missing:
        raise ValueError(f"Missing required SHC columns in input CSV: {missing}")

    out = out.dropna(subset=["N", "P", "K", "ph"])
    out = out[
        out["N"].between(10.0, 900.0)
        & out["P"].between(0.5, 250.0)
        & out["K"].between(20.0, 1100.0)
        & out["ph"].between(4.0, 10.0)
    ].reset_index(drop=True)
    return out


def _sample_from_bands(probs: np.ndarray, bands: list[tuple[float, float]], size: int) -> np.ndarray:
    """Draw continuous values stratified by empirical Low/Medium/High probabilities."""
    cats = RNG.choice(len(bands), size=size, p=probs)
    vals = np.empty(size, dtype=float)
    for idx, (lo, hi) in enumerate(bands):
        mask = cats == idx
        if mask.any():
            # Beta(2, 2) concentrates smoothly inside each ICAR band instead of hard box edges
            vals[mask] = lo + RNG.beta(2.0, 2.0, size=int(mask.sum())) * (hi - lo)
    return vals


def load_rkvy_dashboard_pool(dashboard_dir: Path = DASHBOARD_DIR, pool_size: int = RKVY_POOL_SIZE) -> pd.DataFrame:
    """
    Read official 2026-27 Govt. of India SHC (RKVY) block-level CSVs from data/raw/shc_dashboard/
    and draw stratified continuous (N, P, K, pH) soil profiles across ICAR-IISS kg/ha bands.
    """
    csv_files = sorted(dashboard_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No RKVY SHC dashboard CSVs found in {dashboard_dir}")

    frames = []
    for path in csv_files:
        # Portal exports start with 2 banner lines ('Cycle: 2026-27...' + blank line)
        raw_lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        skip = 2 if raw_lines and raw_lines[0].lower().startswith("cycle:") else 0
        df = pd.read_csv(path, skiprows=skip)
        df.columns = [c.strip() for c in df.columns]
        frames.append(df)

    agg = pd.concat(frames, ignore_index=True)

    # Normalize portal column name quirk ('P H_Acidic' -> 'pH_Acidic')
    col_lookup = {c.replace(" ", "").lower(): c for c in agg.columns}

    def _category_probs(keys: tuple[str, str, str]) -> tuple[np.ndarray, int]:
        counts = np.array([pd.to_numeric(agg[col_lookup[k]], errors="coerce").fillna(0).sum() for k in keys], dtype=float)
        total = float(counts.sum())
        if total <= 0:
            raise ValueError(f"Zero total samples for RKVY columns: {keys}")
        return counts / total, int(total)

    n_probs, n_total = _category_probs(("n_low", "n_medium", "n_high"))
    p_probs, _ = _category_probs(("p_low", "p_medium", "p_high"))
    k_probs, _ = _category_probs(("k_low", "k_medium", "k_high"))
    ph_probs, _ = _category_probs(("ph_acidic", "ph_neutral", "ph_alkaline"))

    print(
        f"[OK] Loaded {len(csv_files)} official RKVY SHC files ({len(agg)} blocks, {n_total:,} lab tests)\n"
        f"     N  (L/M/H): {n_probs[0]*100:.1f}% / {n_probs[1]*100:.1f}% / {n_probs[2]*100:.1f}%\n"
        f"     P  (L/M/H): {p_probs[0]*100:.1f}% / {p_probs[1]*100:.1f}% / {p_probs[2]*100:.1f}%\n"
        f"     K  (L/M/H): {k_probs[0]*100:.1f}% / {k_probs[1]*100:.1f}% / {k_probs[2]*100:.1f}%\n"
        f"     pH (Ac/N/Al): {ph_probs[0]*100:.1f}% / {ph_probs[1]*100:.1f}% / {ph_probs[2]*100:.1f}%"
    )

    return pd.DataFrame({
        "N": _sample_from_bands(n_probs, ICAR_IISS_BANDS["N"], pool_size),
        "P": _sample_from_bands(p_probs, ICAR_IISS_BANDS["P"], pool_size),
        "K": _sample_from_bands(k_probs, ICAR_IISS_BANDS["K"], pool_size),
        "ph": _sample_from_bands(ph_probs, ICAR_IISS_BANDS["ph"], pool_size),
    })


def _band_suitability(val: float, lo: float, hi: float, margin_ratio: float = 0.35) -> float:
    """1.0 inside [lo, hi], linear decay outside within an agronomic buffer."""
    if lo <= val <= hi:
        return 1.0
    width = max(hi - lo, 0.5)
    margin = max(width * margin_ratio, 0.4 if hi <= 10.0 else 1.0)
    dist = (lo - val) if val < lo else (val - hi)
    return max(0.0, 1.0 - dist / margin)


def crop_band_score(n: float, p: float, k: float, ph: float, spec: dict[str, list[float]]) -> float:
    """[0.0, 1.0] multi-label suitability score against a crop's [lo, hi] SHC envelope."""
    ph_lo, ph_hi = spec["pH"]
    if ph < ph_lo - 0.8 or ph > ph_hi + 0.8:
        return 0.0
    s_ph = _band_suitability(ph, ph_lo, ph_hi, margin_ratio=0.45)
    s_n = _band_suitability(n, spec["N"][0], spec["N"][1], margin_ratio=0.35)
    s_p = _band_suitability(p, spec["P"][0], spec["P"][1], margin_ratio=0.35)
    s_k = _band_suitability(k, spec["K"][0], spec["K"][1], margin_ratio=0.35)
    return 0.35 * s_ph + 0.25 * s_n + 0.20 * s_p + 0.20 * s_k


def crop_affinity_score(n: float, p: float, k: float, ph: float, spec: dict[str, list[float]]) -> float:
    """Smooth center-weighted affinity used to assign a non-overlapping primary crop label."""
    def _axis(v: float, lo: float, hi: float) -> float:
        mid = 0.5 * (lo + hi)
        half = max(0.5 * (hi - lo), 0.25)
        z = abs(v - mid) / half
        return float(np.exp(-0.35 * (z ** 2)))

    ph_lo, ph_hi = spec["pH"]
    if ph < ph_lo - 0.8 or ph > ph_hi + 0.8:
        return 0.0
    return (
        0.30 * _axis(ph, ph_lo, ph_hi)
        + 0.30 * _axis(n, spec["N"][0], spec["N"][1])
        + 0.20 * _axis(p, spec["P"][0], spec["P"][1])
        + 0.20 * _axis(k, spec["K"][0], spec["K"][1])
    )


def sample_synthetic_topup(crop_id: str, spec: dict[str, list[float]], count: int) -> pd.DataFrame:
    """Generate transparently labelled Gaussian top-up rows ONLY when matched rows < TARGET_PER_CROP."""
    n_lo, n_hi = spec["N"]
    p_lo, p_hi = spec["P"]
    k_lo, k_hi = spec["K"]
    ph_lo, ph_hi = spec["pH"]

    rows = []
    while len(rows) < count:
        n = float(np.clip(RNG.normal(0.5 * (n_lo + n_hi), max((n_hi - n_lo) / 3.5, 10.0)), 40.0, 650.0))
        p = float(np.clip(RNG.normal(0.5 * (p_lo + p_hi), max((p_hi - p_lo) / 3.5, 2.0)), 2.0, 65.0))
        k = float(np.clip(RNG.normal(0.5 * (k_lo + k_hi), max((k_hi - k_lo) / 3.5, 15.0)), 60.0, 650.0))
        ph = float(np.clip(RNG.normal(0.5 * (ph_lo + ph_hi), max((ph_hi - ph_lo) / 3.5, 0.2)), ph_lo - 0.5, ph_hi + 0.5))
        if crop_band_score(n, p, k, ph, spec) >= MULTILABEL_CUTOFF:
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
    crop_specs = load_crop_soil_specs()
    crops = list(crop_specs.keys())
    print(f"[OK] Loaded crop soil ranges for {len(crops)} crops from {CROPS_JSON_PATH.name}")

    # 1. Keep any real crop-labelled study rows strictly isolated for validation
    if REAL_STUDY_PATH.exists():
        real_df = pd.read_csv(REAL_STUDY_PATH)
        real_df["record_type"] = "real_study"
        real_df.to_csv(OUT_VALIDATION, index=False)
        print(f"[OK] Saved {len(real_df)} isolated real-study validation rows -> {OUT_VALIDATION}")
    else:
        print(f"[INFO] No {REAL_STUDY_PATH.name} found yet (skipping held-out real study export).")

    # 2. Load soil pool: Individual MH SHC CSV -> Official RKVY Dashboard CSVs -> Pure ICAR fallback
    if UNLABELLED_SHC_PATH.exists():
        shc = normalize_shc_columns(pd.read_csv(UNLABELLED_SHC_PATH))
        source_tag = "weak_supervision_mh_shc"
        print(f"[OK] Loaded {len(shc)} clean individual Maharashtra SHC soil profiles.")
    elif DASHBOARD_DIR.exists() and any(DASHBOARD_DIR.glob("*.csv")):
        shc = load_rkvy_dashboard_pool(DASHBOARD_DIR, pool_size=RKVY_POOL_SIZE)
        source_tag = "rkvy_shc_stratified"
    else:
        print("[WARN] Neither individual SHC CSV nor RKVY dashboard CSVs found — using pure synthetic_icar_range.")
        shc = pd.DataFrame(columns=["N", "P", "K", "ph"])
        source_tag = "synthetic_icar_range"

    # 3. Export multi-label suitability matrix (0/1 per crop)
    if not shc.empty:
        multilabel = shc.copy()
        affinity_mat = np.zeros((len(shc), len(crops)), dtype=float)
        for j, crop in enumerate(crops):
            spec = crop_specs[crop]
            band_scores = [
                crop_band_score(r.N, r.P, r.K, r.ph, spec)
                for r in shc.itertuples(index=False)
            ]
            multilabel[crop] = [1 if s >= MULTILABEL_CUTOFF else 0 for s in band_scores]
            affinity_mat[:, j] = [
                crop_affinity_score(r.N, r.P, r.K, r.ph, spec)
                for r in shc.itertuples(index=False)
            ]
        multilabel["record_type"] = source_tag
        multilabel[["N", "P", "K", "ph"]] = multilabel[["N", "P", "K", "ph"]].round(2)
        multilabel.to_csv(OUT_MULTILABEL, index=False)
        print(f"[OK] Exported multi-label dataset ({len(multilabel)} rows) -> {OUT_MULTILABEL}")

        best_idx = np.argmax(affinity_mat, axis=1)
        shc = shc.copy()
        shc["best_crop"] = [crops[i] for i in best_idx]
        shc["best_score"] = affinity_mat[np.arange(len(shc)), best_idx]

    # 4. Build balanced long-format CSV (primary best-fit matches first, synthetic top-up only if needed)
    long_parts = []
    print("\nCrop-wise Provenance Summary:")
    print(f"{'crop_id':<12} | {source_tag:>20} | {'synthetic_topup':>15} | {'total':>6}")
    print("-" * 64)

    for crop in crops:
        if not shc.empty:
            matched = shc[(shc["best_crop"] == crop) & (shc["best_score"] >= PRIMARY_MIN_SCORE)][
                ["N", "P", "K", "ph"]
            ].copy()
            if len(matched) > TARGET_PER_CROP:
                matched = matched.sample(n=TARGET_PER_CROP, random_state=42)
            matched["crop_id"] = crop
            matched["record_type"] = source_tag
        else:
            matched = pd.DataFrame(columns=["N", "P", "K", "ph", "crop_id", "record_type"])

        deficit = max(0, TARGET_PER_CROP - len(matched))
        if deficit > 0:
            synth = sample_synthetic_topup(crop, crop_specs[crop], deficit)
            combined = pd.concat([matched, synth], ignore_index=True)
        else:
            combined = matched

        long_parts.append(combined)
        print(f"{crop:<12} | {len(matched):>20} | {deficit:>15} | {len(combined):>6}")

    final_long = pd.concat(long_parts, ignore_index=True)
    final_long[["N", "P", "K", "ph"]] = final_long[["N", "P", "K", "ph"]].round(2)
    final_long.to_csv(OUT_LONG_CSV, index=False)
    print(f"\n[OK] Exported {len(final_long)} rows -> {OUT_LONG_CSV}")


if __name__ == "__main__":
    main()
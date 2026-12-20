import csv
import json
import time
from pathlib import Path
from src.tier1_ocr.extractor import extract_soil_profile

SAMPLE_DIR = Path("tests/sample_cards")
GT_FILE = SAMPLE_DIR / "ground_truth.json"
OUT_CSV = Path("benchmarks/tier1_ocr_results.csv")


def run_benchmark() -> None:
    image_files = sorted(
        p for p in SAMPLE_DIR.iterdir()
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
    )
    if not image_files:
        print(f"No card files found in {SAMPLE_DIR}/.")
        return

    gt_data = json.loads(GT_FILE.read_text(encoding="utf-8")) if GT_FILE.exists() else {}
    rows = []

    field_map = [
        ("n", "nitrogen_kg_ha"),
        ("p", "phosphorus_kg_ha"),
        ("k", "potassium_kg_ha"),
        ("ph", "ph"),
    ]

    for img_path in image_files:
        t0 = time.perf_counter()
        profile = extract_soil_profile(img_path.read_bytes())
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        gt = gt_data.get(img_path.name, {})
        exact_hits = 0
        if gt:
            for short_k, schema_k in field_map:
                pred_val = getattr(profile, schema_k)
                true_val = gt.get(short_k)
                if true_val is not None and abs(pred_val - true_val) <= 0.5:
                    exact_hits += 1

        rows.append({
            "image": img_path.name,
            "nitrogen_kg_ha": profile.nitrogen_kg_ha,
            "phosphorus_kg_ha": profile.phosphorus_kg_ha,
            "potassium_kg_ha": profile.potassium_kg_ha,
            "ph": profile.ph,
            "organic_carbon_pct": profile.organic_carbon_pct,
            "ec_ds_m": profile.ec_ds_m,
            "exact_hits": f"{exact_hits}/4" if gt else "N/A",
            "ocr_confidence": profile.ocr_confidence,
            "needs_manual_review": profile.needs_manual_review,
            "latency_ms": latency_ms,
        })

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Saved Tier 1 benchmark for {len(rows)} cards -> {OUT_CSV}")


if __name__ == "__main__":
    run_benchmark()

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from src.tier2_ml.features import (
    FROZEN_CROP_SLUGS,
    _interval_stats,
    build_feature_dataframe,
    load_crop_metadata,
)

DATASET_PATH = Path("data/raw/icar_semi_arid_crops.csv")
MODEL_OUT_PATH = Path("models/rf_crop_model.joblib")
BENCHMARK_DIR = Path("benchmarks")
REQUIRED_SOIL_COLS = ["n", "p", "k", "ph"]
TARGET_CANDIDATES = ("crop_id", "crop", "label")


def _bootstrap_from_icar_bounds(n_per_crop: int = 75) -> pd.DataFrame:
    """Generate stratified training records from verified ICAR intervals in latur_crops.json."""
    specs = load_crop_metadata()
    rng = np.random.default_rng(42)
    rows = []
    for slug in FROZEN_CROP_SLUGS:
        opt = specs[slug]["icar_optimal_soil"]
        n_mid, n_hw = _interval_stats(opt["N"])
        p_mid, p_hw = _interval_stats(opt["P"])
        k_mid, k_hw = _interval_stats(opt["K"])
        ph_mid, ph_hw = _interval_stats(opt["pH"])

        for _ in range(n_per_crop):
            rows.append({
                "n": round(float(np.clip(rng.normal(n_mid, n_hw * 0.65), 5.0, 450.0)), 2),
                "p": round(float(np.clip(rng.normal(p_mid, p_hw * 0.65), 2.0, 200.0)), 2),
                "k": round(float(np.clip(rng.normal(k_mid, k_hw * 0.65), 10.0, 500.0)), 2),
                "ph": round(float(np.clip(rng.normal(ph_mid, ph_hw * 0.55), 4.8, 9.2)), 2),
                "crop_id": slug,
            })
    return pd.DataFrame(rows)


def _load_and_validate_dataset(csv_path: Path) -> Tuple[pd.DataFrame, pd.Series, str]:
    specs = load_crop_metadata()
    df = pd.DataFrame()
    data_source = "icar_csv"

    if csv_path.exists():
        raw_df = pd.read_csv(csv_path)
        raw_df.columns = [c.strip().lower() for c in raw_df.columns]
        if len(raw_df) >= 40:
            df = raw_df

    if df.empty:
        print(f"Note: {csv_path} has <40 rows; bootstrapping training set from data/domain/latur_crops.json.")
        df = _bootstrap_from_icar_bounds(n_per_crop=75)
        data_source = "latur_crops_icar_intervals"

    target_col = next((c for c in TARGET_CANDIDATES if c in df.columns), None)
    if target_col is None:
        raise ValueError(f"Dataset must contain 'crop_id', 'crop', or 'label'. Found: {list(df.columns)}")

    missing = [c for c in REQUIRED_SOIL_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required soil columns: {missing}")

    if "record_type" in df.columns:
        prov_counts = df["record_type"].fillna("unspecified").astype(str).value_counts().to_dict()
        print(f"Provenance summary (record_type, ignored in features): {prov_counts}")

    selected_cols = REQUIRED_SOIL_COLS + [target_col]
    df = df[selected_cols].dropna(subset=selected_cols).copy()
    for col in REQUIRED_SOIL_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=selected_cols).copy()

    df[target_col] = df[target_col].astype(str).str.strip().str.lower()

    invalid_slugs = set(df[target_col].unique()) - set(FROZEN_CROP_SLUGS)
    if invalid_slugs:
        raise ValueError(f"Non-canonical crop slugs {invalid_slugs}. Allowed: {FROZEN_CROP_SLUGS}")

    X = build_feature_dataframe(df[REQUIRED_SOIL_COLS], crop_specs=specs)
    y = df[target_col]
    return X, y, data_source


def _save_ieee_plots(
    y_true: pd.Series,
    y_pred: np.ndarray,
    clf: RandomForestClassifier,
    feature_names: list,
    out_dir: Path,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    cm = confusion_matrix(y_true, y_pred, labels=FROZEN_CROP_SLUGS)
    fig, ax = plt.subplots(figsize=(7.5, 6.2), dpi=300)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=FROZEN_CROP_SLUGS)
    disp.plot(ax=ax, cmap="Blues", colorbar=True, values_format="d")
    ax.set_title("Tier 2 Random Forest (5-Fold CV) Confusion Matrix", fontsize=11, fontweight="bold")
    plt.xticks(rotation=35, ha="right")
    plt.tight_layout()
    fig.savefig(out_dir / "tier2_confusion_matrix.png", dpi=300)
    plt.close(fig)

    importances = pd.Series(clf.feature_importances_, index=feature_names).sort_values(ascending=True).tail(15)
    fig, ax = plt.subplots(figsize=(7.2, 5.0), dpi=300)
    importances.plot(kind="barh", ax=ax, color="#2E7D32")
    ax.set_xlabel("Gini Feature Importance")
    ax.set_title("Top 15 Biochemical & Optimal-Deviation Features", fontsize=11, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out_dir / "tier2_feature_importance.png", dpi=300)
    plt.close(fig)


def train_model(csv_path: Path = DATASET_PATH, model_out: Path = MODEL_OUT_PATH) -> Dict[str, object]:
    X, y, data_source = _load_and_validate_dataset(csv_path)

    clf = RandomForestClassifier(
        n_estimators=150,
        max_depth=12,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_preds = cross_val_predict(clf, X, y, cv=skf)

    cv_acc = round(float(accuracy_score(y, oof_preds)), 4)
    cv_f1 = round(float(f1_score(y, oof_preds, average="macro")), 4)

    print(f"\n=== Tier 2 Random Forest Stratified 5-Fold CV ({data_source}) ===")
    print(f"Samples: {len(y)} | Features: {X.shape[1]} | Accuracy: {cv_acc:.4f} | Macro-F1: {cv_f1:.4f}\n")
    print(classification_report(y, oof_preds, labels=FROZEN_CROP_SLUGS, digits=4))

    clf.fit(X, y)

    model_out.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model": clf,
        "feature_columns": list(X.columns),
        "classes": list(clf.classes_),
        "model_version": "rf_icar_v1.0",
        "data_source": data_source,
        "cv_accuracy": cv_acc,
        "cv_macro_f1": cv_f1,
    }
    joblib.dump(bundle, model_out)
    _save_ieee_plots(y, oof_preds, clf, list(X.columns), BENCHMARK_DIR)

    metrics = {
        "data_source": data_source,
        "cv_accuracy": cv_acc,
        "cv_macro_f1": cv_f1,
        "n_samples": int(len(y)),
    }
    (BENCHMARK_DIR / "tier2_cv_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"Saved model -> {model_out}")
    return metrics


if __name__ == "__main__":
    train_model()

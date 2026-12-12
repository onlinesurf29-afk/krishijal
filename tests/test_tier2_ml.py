from pathlib import Path
import pandas as pd

from src.tier2_ml.features import FROZEN_CROP_SLUGS
from src.tier2_ml.train import _load_and_validate_dataset, train_model


def test_train_ignores_record_type_column(tmp_path: Path):
    rows = []
    for idx in range(48):
        slug = FROZEN_CROP_SLUGS[idx % len(FROZEN_CROP_SLUGS)]
        rows.append({
            "N": 120.0 + idx,
            "P": 18.0 + (idx % 10),
            "K": 210.0 + (idx % 15),
            "pH": 7.0 + ((idx % 5) - 2) * 0.2,
            "crop_id": slug,
            "record_type": "weak_supervision_mh_shc" if idx % 2 == 0 else "synthetic_icar_range",
        })

    csv_file = tmp_path / "sample_icar.csv"
    pd.DataFrame(rows).to_csv(csv_file, index=False)

    X, y, source = _load_and_validate_dataset(csv_file)
    assert source == "icar_csv"
    assert len(X) == 48
    assert len(y) == 48
    assert "record_type" not in X.columns

    out_model = tmp_path / "rf_test.joblib"
    metrics = train_model(csv_path=csv_file, model_out=out_model)
    assert out_model.exists()
    assert metrics["data_source"] == "icar_csv"
    assert metrics["n_samples"] == 48

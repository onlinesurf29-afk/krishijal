from src.tier1_ocr.extractor import _apply_oxide_conversion


def test_oxide_to_elemental_conversion_and_warning():
    parsed = {
        "nitrogen_kg_ha": 160.0,
        "phosphorus_kg_ha": 45.8,
        "potassium_kg_ha": 240.0,
        "ph": 7.4,
        "organic_carbon_pct": None,
        "ec_ds_m": None,
    }
    rows_with_tokens = [
        ("available phosphorus (p2o5) 45.8", [("available phosphorus (p2o5) 45.8", 0.9)]),
        ("available potassium (k2o) 240.0", [("available potassium (k2o) 240.0", 0.9)]),
    ]
    warnings: list[str] = []

    _apply_oxide_conversion(parsed, rows_with_tokens, " ".join(r for r, _ in rows_with_tokens), warnings)

    assert parsed["phosphorus_kg_ha"] == 20.0
    assert parsed["potassium_kg_ha"] == 200.0
    assert len(warnings) == 2

from src.tier1_ocr.extractor import _apply_oxide_conversion


def test_oxide_to_elemental_conversion_and_warning():
    parsed = {
        "nitrogen_kg_ha": 160.0,
        "phosphorus_kg_ha": 45.8,
        "potassium_kg_ha": 240.0,
        "ph": 7.4,
        "organic_carbon_pct": None,
        "ec_ds_m": None,
    }
    rows_with_tokens = [
        ("available phosphorus (p2o5) 45.8", [("available phosphorus (p2o5) 45.8", 0.9)]),
        ("available potassium (k2o) 240.0", [("available potassium (k2o) 240.0", 0.9)]),
    ]
    warnings: list[str] = []

    _apply_oxide_conversion(parsed, rows_with_tokens, " ".join(r for r, _ in rows_with_tokens), warnings)

    assert parsed["phosphorus_kg_ha"] == 20.0
    assert parsed["potassium_kg_ha"] == 200.0
    assert len(warnings) == 2

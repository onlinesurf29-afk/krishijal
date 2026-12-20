import pytest
from src.tier1_ocr.extractor import _normalize_text, _parse_fields, extract_soil_profile
from tests.test_tier1_smoke import make_synthetic_shc_bytes


def test_corrupt_bytes_raise_value_error():
    with pytest.raises(ValueError, match="unable to decode"):
        extract_soil_profile(b"not-an-image-or-pdf")


@pytest.mark.parametrize(
    "raw_row,expected",
    [
        ("available nitrogen (n) 245.0 kg/ha range 280 560", {"nitrogen_kg_ha": 245.0}),
        ("available phosphorus (p) 18,5 kg/ha", {"phosphorus_kg_ha": 18.5}),
        ("पालाश (k) ३१०.५ kg/ha", {"potassium_kg_ha": 310.5}),
        ("dh 7.97 moderately alkaline", {"ph": 7.97}),
        ("सामू ७.२", {"ph": 7.2}),
    ],
)
def test_bilingual_and_ocr_noise_parsing(raw_row, expected):
    norm = _normalize_text(raw_row)
    parsed, _ = _parse_fields([(norm, [(norm, 0.92)])], norm)
    for key, val in expected.items():
        assert parsed[key] == pytest.approx(val, abs=1e-2)


def test_smoke_card_extraction():
    profile = extract_soil_profile(make_synthetic_shc_bytes())
    assert profile.nitrogen_kg_ha == pytest.approx(245.0)
    assert profile.phosphorus_kg_ha == pytest.approx(18.5)
    assert profile.ph == pytest.approx(7.4)
    assert 0.0 <= profile.ocr_confidence <= 1.0

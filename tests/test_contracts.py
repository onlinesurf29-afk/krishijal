import json
from pathlib import Path
from src.contracts.schemas import KrishiJalResponse


def test_mock_fixture_matches_frozen_contract():
    fixture_path = Path("tests/fixtures/mock_pipeline_output.json")
    raw = json.loads(fixture_path.read_text(encoding="utf-8"))
    parsed = KrishiJalResponse.model_validate(raw)

    assert parsed.location.district == "Latur"
    assert parsed.recommended_cards[0].crop_id == "bajra"
    assert parsed.eliminated_cards[0].eliminated_by_hydrology is True

import json
from pathlib import Path


def load_json_file(file_name):
    """Load a JSON file from the domain data folder."""

    project_root = Path(__file__).resolve().parents[2]
    file_path = project_root / "data" / "domain" / file_name

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_soil_presets():
    """Load predefined soil profiles."""

    return load_json_file("soil_presets.json")


def load_district_data():
    """Load district and location information."""

    return load_json_file("districts.json")


def get_soil_preset(preset_id):
    """Get a soil preset using its ID."""

    presets = load_soil_presets()

    if preset_id not in presets:
        return None

    return presets[preset_id]


def get_district(district_id):
    """Get district information using its ID."""

    districts = load_district_data()

    if district_id not in districts:
        return None

    return districts[district_id]

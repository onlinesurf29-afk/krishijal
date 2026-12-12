import json
from pathlib import Path


def load_crop_data():
    project_root = Path(__file__).resolve().parents[2]

    file_path = project_root / "data" / "domain" / "latur_crops.json"

    with open(file_path, "r", encoding="utf-8") as file:
        crop_data = json.load(file)

    return crop_data

def get_intercrop_options(crop_id, crop_data):
    if crop_id not in crop_data:
        return []

    intercrops = crop_data[crop_id].get("intercrops", [])

    return intercrops

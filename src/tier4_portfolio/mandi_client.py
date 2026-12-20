
import json
from pathlib import Path


def load_mandi_prices():
    project_root = Path(__file__).resolve().parents[2]
    file_path = project_root / "data" / "domain" / "mandi_prices_cache.json"

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data


def get_mandi_price(crop_id, mandi_data=None):
    if mandi_data is None:
        mandi_data = load_mandi_prices()

    crop_prices = mandi_data.get("prices", {}).get(crop_id)

    if crop_prices is None:
        return None

    return {
        "market": mandi_data.get("metadata", {}).get(
            "market", "Latur APMC"
        ),
        "modal_price_inr_qtl": crop_prices.get("modal_price_inr_qtl"),
        "msp_2026_27_inr_qtl": crop_prices.get("msp_2026_27_inr_qtl"),
        "frp_2026_27_inr_qtl": crop_prices.get("frp_2026_27_inr_qtl"),
        "price_source": "apmc_offline_cache",
    }

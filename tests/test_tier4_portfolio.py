from src.tier4_portfolio import intercrop, mandi_client, presets


def test_soil_presets_and_districts_load():
    soil_presets = presets.load_soil_presets()
    districts = presets.load_district_data()

    assert isinstance(soil_presets, dict) and len(soil_presets) > 0
    assert isinstance(districts, dict) and len(districts) > 0

    first_preset_id = next(iter(soil_presets))
    first_district_id = next(iter(districts))

    assert presets.get_soil_preset(first_preset_id) is not None
    assert presets.get_district(first_district_id) is not None
    assert presets.get_soil_preset("unknown_preset") is None
    assert presets.get_district("unknown_district") is None


def test_mandi_price_lookup():
    price = mandi_client.get_mandi_price("bajra")

    assert price is not None
    assert price["modal_price_inr_qtl"] is not None
    assert price["msp_2026_27_inr_qtl"] is not None
    assert price["price_source"] == "apmc_offline_cache"
    assert mandi_client.get_mandi_price("unknown_crop") is None


def test_intercrop_lookup():
    crops = intercrop.load_crop_data()
    options = intercrop.get_intercrop_options("bajra", crops)

    assert "bajra" in crops
    assert isinstance(options, list)
    assert intercrop.get_intercrop_options("unknown_crop", crops) == []
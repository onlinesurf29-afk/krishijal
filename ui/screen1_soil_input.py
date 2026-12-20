from __future__ import annotations

from datetime import date
import hashlib
import json
from pathlib import Path

import streamlit as st

from src.contracts.schemas import (
    CropRecommendationCard,
    IrrigationMode,
    KrishiJalResponse,
    LocationContext,
    SoilProfile,
)
from src.tier4_portfolio import presets


def _read_fixture(root: Path) -> KrishiJalResponse:
    return KrishiJalResponse.model_validate(
        json.loads((root / "tests" / "fixtures" / "mock_pipeline_output.json").read_text(encoding="utf-8"))
    )


def _make_location(district_name: str, irrigation_label: str, awc: float, acres: float, sowing_date: date) -> LocationContext:
    district = presets.get_district(district_name) or presets.get_district("Latur")
    mode = IrrigationMode.PROTECTIVE if irrigation_label == "One protective irrigation" else IrrigationMode.RAINFED
    return LocationContext(
        district=district_name,
        taluka=district_name,
        latitude=district["latitude"],
        longitude=district["longitude"],
        elevation_m=district.get("elevation_m", 636),
        sowing_date=sowing_date,
        soil_awc_mm=awc,
        irrigation_mode=mode,
        farm_area_acres=acres,
    )


def _soil_from_values(values: dict, source: str, preset_id: str | None = None, confidence: float = 0.0, needs_review: bool = True) -> SoilProfile:
    return SoilProfile(
        nitrogen_kg_ha=float(values["n"]),
        phosphorus_kg_ha=float(values["p"]),
        potassium_kg_ha=float(values["k"]),
        ph=float(values["ph"]),
        organic_carbon_pct=values.get("organic_carbon_pct"),
        source=source,
        soil_preset_type=preset_id,
        ocr_confidence=confidence,
        needs_manual_review=needs_review,
        raw_ocr_warnings=values.get("raw_ocr_warnings", []),
    )


def _values_from_profile(profile: SoilProfile) -> dict:
    return {
        "n": profile.nitrogen_kg_ha,
        "p": profile.phosphorus_kg_ha,
        "k": profile.potassium_kg_ha,
        "ph": profile.ph,
        "organic_carbon_pct": profile.organic_carbon_pct,
        "raw_ocr_warnings": profile.raw_ocr_warnings,
    }


def _run_tier2(soil: SoilProfile):
    try:
        from src.tier2_ml.predictor import predict_biochemical_candidates
        return predict_biochemical_candidates(soil, top_k=8), None
    except Exception as exc:
        return None, type(exc).__name__


def _with_user_input(mock: KrishiJalResponse, soil: SoilProfile, location: LocationContext, tier2_output) -> KrishiJalResponse:
    candidate_by_crop = {c.crop_id: c for c in tier2_output.candidates} if tier2_output else {}

    def sync_score(card: CropRecommendationCard) -> CropRecommendationCard:
        candidate = candidate_by_crop.get(card.crop_id)
        if candidate is None:
            return card
        return card.model_copy(update={"rf_probability": candidate.rf_probability})

    recommended = [sync_score(card) for card in mock.recommended_cards]
    eliminated = [sync_score(card) for card in mock.eliminated_cards]
    return mock.model_copy(update={
        "soil_profile": soil,
        "location": location,
        "recommended_cards": recommended,
        "eliminated_cards": eliminated,
    })


def render_screen1(root: Path) -> KrishiJalResponse | None:
    mr = st.session_state.get("language") == "मराठी"
    st.markdown("<div class='kj-step'>Step 1 of 3</div>", unsafe_allow_html=True)
    st.title("तुमच्या शेताबद्दल सांगा" if mr else "Tell us about your farm")
    st.caption("जमिनीची माहिती पीक निवडण्यास मदत करते." if mr else "Your soil details help us compare crops against the Latur dry-spell scenario.")
    st.radio("Language / भाषा", ["English", "मराठी"], horizontal=True, label_visibility="collapsed", key="language")

    district_ids = list(presets.load_district_data())
    district_name = st.selectbox("जिल्हा" if mr else "District / जिल्हा", district_ids, index=district_ids.index("Latur") if "Latur" in district_ids else 0)
    irrigation_label = st.radio(
        "पाण्याची सोय" if mr else "Irrigation mode / पाण्याची सोय",
        ["Rainfed", "One protective irrigation"], horizontal=True,
        format_func=lambda x: ("पावसावर अवलंबून" if x == "Rainfed" else "एक संरक्षक पाणी") if mr else x,
    )
    fixture = _read_fixture(root)
    default_sowing = fixture.location.sowing_date
    sowing_date = st.date_input("Sowing date / पेरणीची तारीख", value=default_sowing)
    acres = st.number_input("Farm area (acres) / क्षेत्र (एकर)", min_value=.1, max_value=100.0, value=fixture.location.farm_area_acres, step=.1)

    st.markdown("---")
    path = st.radio(
        "मातीची माहिती कशी द्याल?" if mr else "How would you like to add soil details?",
        ["Soil Health Card", "No Soil Card"], horizontal=True, key="soil_path",
        format_func=lambda x: ("मृदा आरोग्य पत्रिका" if x == "Soil Health Card" else "मृदा पत्रिका नाही") if mr else x,
    )
    has_card = path == "Soil Health Card"
    if has_card:
        st.session_state.pop("loaded_preset_signature", None)
    uploaded_bytes = None
    if has_card:
        st.markdown("#### 📷 मृदा आरोग्य पत्रिका अपलोड करा" if mr else "#### 📷 Upload Soil Health Card")
        uploaded = st.file_uploader("Upload a clear card image or PDF", type=["png", "jpg", "jpeg", "pdf"], label_visibility="collapsed")
        uploaded_bytes = uploaded.getvalue() if uploaded else None
        if uploaded_bytes:
            upload_signature = hashlib.sha256(uploaded_bytes).hexdigest()
            if st.session_state.get("active_ocr_upload") != upload_signature:
                st.session_state.active_ocr_upload = upload_signature
                st.session_state.ocr_soil_profile = None
                medium = presets.get_soil_preset("medium_black")
                for key, value in {
                    "soil_n": medium["nitrogen_kg_ha"],
                    "soil_p": medium["phosphorus_kg_ha"],
                    "soil_k": medium["potassium_kg_ha"],
                    "soil_ph": medium["ph"],
                }.items():
                    st.session_state[key] = float(value)
        elif st.session_state.get("active_ocr_upload"):
            st.session_state.active_ocr_upload = None
            st.session_state.ocr_soil_profile = None
            medium = presets.get_soil_preset("medium_black")
            for key, value in {
                "soil_n": medium["nitrogen_kg_ha"],
                "soil_p": medium["phosphorus_kg_ha"],
                "soil_k": medium["potassium_kg_ha"],
                "soil_ph": medium["ph"],
            }.items():
                st.session_state[key] = float(value)
        read_col, sample_col = st.columns(2)
        with read_col:
            read_ocr = st.button("पत्रिका वाचा (OCR)" if mr else "Read card (OCR)", disabled=uploaded_bytes is None)
        with sample_col:
            sample = st.button("नमुना मूल्ये भरा" if mr else "Load sample card values")
        if uploaded_bytes:
            st.caption("File received. OCR reads the file only after you press Read card.")
        if read_ocr and uploaded_bytes:
            try:
                from src.tier1_ocr.extractor import extract_soil_profile
                profile = extract_soil_profile(uploaded_bytes)
                st.session_state.ocr_soil_profile = profile
                for key, value in _values_from_profile(profile).items():
                    if key in ("n", "p", "k", "ph"):
                        st.session_state[f"soil_{key}"] = value
                st.success("OCR complete. Check every field before continuing." if not mr else "OCR पूर्ण. पुढे जाण्यापूर्वी मूल्ये तपासा.")
                for warning in profile.raw_ocr_warnings:
                    st.warning(warning)
            except Exception as exc:
                st.session_state.ocr_soil_profile = None
                st.warning(f"OCR could not read this file ({type(exc).__name__}). Enter or correct the values manually.")
        if sample:
            st.session_state.ocr_soil_profile = None
            for key, value in {"n": 200.63, "p": 4.19, "k": 122.85, "ph": 7.7}.items():
                st.session_state[f"soil_{key}"] = value
            st.session_state.sample_card_loaded = True
    else:
        st.markdown("#### 🌱 मृदा पत्रिका नसेल तरी चालेल" if mr else "#### 🌱 No Soil Card? Choose your soil type")
        presets_data = presets.load_soil_presets()
        preset_ids = {"Deep Black": "deep_black", "Medium Black": "medium_black", "Shallow / Light": "shallow"}
        preset_labels = {"Deep Black": "Deep Black · खोल काळी", "Medium Black": "Medium Black · मध्यम काळी", "Shallow / Light": "Shallow / Light · हलकी जमीन"}
        soil_type = st.radio(
            "Choose your soil type",
            list(preset_ids), horizontal=True,
            format_func=lambda s: preset_labels[s] if mr else s,
            key="soil_type_choice",
        )
        preset_id = preset_ids[soil_type]
        preset = presets_data[preset_id]
        signature = f"{district_name}:{preset_id}"
        if st.session_state.get("loaded_preset_signature") != signature:
            for key, field in [("n", "nitrogen_kg_ha"), ("p", "phosphorus_kg_ha"), ("k", "potassium_kg_ha"), ("ph", "ph")]:
                st.session_state[f"soil_{key}"] = float(preset[field])
            st.session_state.loaded_preset_signature = signature
        st.success(preset["description_mr"] if mr else preset["description_en"])
        st.caption("Preset values are starter estimates; review them with a Soil Health Card or local soil advice when possible.")

    profile = st.session_state.get("ocr_soil_profile")
    if profile is None:
        default_preset = presets.get_soil_preset("medium_black")
        initial = {"n": default_preset["nitrogen_kg_ha"], "p": default_preset["phosphorus_kg_ha"], "k": default_preset["potassium_kg_ha"], "ph": default_preset["ph"]}
    else:
        initial = _values_from_profile(profile)
    for key in ("n", "p", "k", "ph"):
        st.session_state.setdefault(f"soil_{key}", float(initial[key]))
    st.markdown("#### मूल्ये तपासा / Check or edit nutrient values")
    c1, c2, c3, c4 = st.columns(4)
    with c1: n = st.slider("नत्र · N" if mr else "Nitrogen · N (kg/ha)", 0.0, 600.0, key="soil_n")
    with c2: p = st.slider("स्फुरद · P" if mr else "Phosphorus · P (kg/ha)", 0.0, 150.0, key="soil_p")
    with c3: k = st.slider("पालाश · K" if mr else "Potassium · K (kg/ha)", 0.0, 800.0, key="soil_k")
    with c4: ph = st.slider("मातीचा pH" if mr else "Soil pH", 4.0, 10.0, step=.1, key="soil_ph")

    if st.button("पीक पर्याय पहा →" if mr else "See crop choices →", type="primary", use_container_width=True):
        values = {"n": n, "p": p, "k": k, "ph": ph}
        if path == "No Soil Card":
            preset_id = preset_ids[soil_type]
            soil_data = presets_data[preset_id]
            soil_profile = _soil_from_values(
                {**values, "organic_carbon_pct": soil_data.get("organic_carbon_pct")},
                "preset", preset_id, confidence=1.0, needs_review=False,
            )
            awc = float(soil_data["soil_awc_mm"])
        else:
            ocr_profile = st.session_state.get("ocr_soil_profile")
            if ocr_profile is not None:
                baseline = _values_from_profile(ocr_profile)
                changed = any(abs(values[x] - float(baseline[x])) > .001 for x in ("n", "p", "k", "ph"))
                soil_profile = _soil_from_values(
                    {**baseline, **values},
                    "manual_override" if changed else ocr_profile.source,
                    confidence=ocr_profile.ocr_confidence,
                    needs_review=True if changed else ocr_profile.needs_manual_review,
                )
            else:
                soil_profile = _soil_from_values(values, "manual_override", confidence=0.0, needs_review=True)
            awc = float(presets.get_district(district_name).get("default_soil_awc_mm", 90.0))
        location = _make_location(district_name, irrigation_label, awc, acres, sowing_date)
        force_offline = bool(st.session_state.get("offline_mode", False))
        try:
            from src.pipeline.orchestrator import run_krishijal_pipeline

            with st.spinner("पाण्याचे अंदाजपत्रक मोजत आहे..." if mr else "Running Tier 2 ML & Tier 3 FAO-56 water budget..."):
                response = run_krishijal_pipeline(
                    location=location,
                    soil_profile=soil_profile,
                    force_offline=force_offline,
                    generate_audio=not force_offline,
                )
            st.session_state.tier2_error = None
            st.session_state.tier2_ran = True
            return response
        except Exception as exc:
            mock = _read_fixture(root)
            tier2, tier2_error = _run_tier2(soil_profile)
            response = _with_user_input(mock, soil_profile, location, tier2)
            st.session_state.tier2_error = tier2_error or type(exc).__name__
            st.session_state.tier2_ran = tier2 is not None
            st.warning(
                f"Live Tier 3 pipeline fallback triggered ({type(exc).__name__}). Showing bundled Latur scenario."
            )
            return response
    return None

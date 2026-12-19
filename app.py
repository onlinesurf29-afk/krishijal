from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from src.contracts.schemas import KrishiJalResponse
from src.tier4_portfolio.vernacular import build_vernacular_artifacts
from ui.screen1_soil_input import render_screen1
from ui.screen2_recommendations import render_screen2
from ui.screen3_audio_ivr import render_screen3

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "tests" / "fixtures" / "mock_pipeline_output.json"

st.set_page_config(page_title="KrishiJal | Farmer advisory", page_icon="🌱", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap');
:root { --green:#176b45; --ink:#17251d; --muted:#64736a; --paper:#f5f7f3; }
html, body, [class*="css"] { font-family:'DM Sans','Noto Sans Devanagari',sans-serif; }
.stApp { background:var(--paper); }
.block-container { max-width:1180px; padding-top:2.8rem; }
.kj-step { color:#176b45; font-size:.78rem; font-weight:700; letter-spacing:.08em; text-transform:uppercase; }
.kj-brand { font-size:1.2rem; font-weight:700; color:#17251d; }
div[data-testid="stRadio"] > div { gap:10px; }
div[data-testid="stRadio"] label { background:white; border:1px solid #dfe6dd; padding:10px 13px; border-radius:12px; }
div.stButton > button { border-radius:10px; min-height:44px; font-weight:600; }
</style>
""", unsafe_allow_html=True)

if "screen" not in st.session_state:
    st.session_state.screen = 1
if st.session_state.get("_next_screen") is not None:
    st.session_state.screen = st.session_state.pop("_next_screen")
if "krishijal_response" not in st.session_state:
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    st.session_state.krishijal_response = KrishiJalResponse.model_validate(raw)
if "language" not in st.session_state:
    st.session_state.language = "English"
if "offline_mode" not in st.session_state:
    st.session_state.offline_mode = False

with st.sidebar:
    st.markdown("## 🌱 KrishiJal")
    st.caption("Farmer advisory · Latur pilot")
    st.toggle(
        "Offline IMD cache",
        key="offline_mode",
        help="Switch ON to bypass live Open-Meteo API calls and run strictly on the bundled offline IMD 30-year baseline.",
    )
    st.caption(
        "Mode: Offline IMD 30-year baseline"
        if st.session_state.offline_mode
        else "Mode: Live Open-Meteo 16-day + ECMWF seasonal forecast"
    )
    st.markdown("---")
    st.radio("Go to screen", [1, 2, 3], format_func=lambda n: ["1 · Soil & place", "2 · Crop choices", "3 · Audio & IVR"][n-1], key="screen")

st.markdown("<div class='kj-brand'>🌱 KrishiJal</div>", unsafe_allow_html=True)
cols = st.columns(3)
for idx, label in enumerate(["1  Soil & place", "2  Crop choices", "3  Audio & IVR"], start=1):
    with cols[idx-1]:
        active = st.session_state.screen == idx
        st.markdown(f"<div style='padding:11px 14px;border-radius:11px;background:{'#e3f1e8' if active else '#fff'};border:1px solid {'#a9ceb6' if active else '#e3e8e1'};font-weight:700;color:{'#176b45' if active else '#65736b'}'>{label}</div>", unsafe_allow_html=True)

if st.session_state.screen == 1:
    response = render_screen1(ROOT)
    if response is not None:
        st.session_state.krishijal_response = response
        st.session_state._next_screen = 2
        st.rerun()
elif st.session_state.screen == 2:
    render_screen2(st.session_state.krishijal_response, offline_mode=st.session_state.offline_mode)
    left, right = st.columns(2)
    with left:
        if st.button("← Edit soil and location", use_container_width=True):
            st.session_state._next_screen = 1
            st.rerun()
    with right:
        if st.button("Next: audio and phone keypad →", type="primary", use_container_width=True):
            st.session_state._next_screen = 3
            st.rerun()
else:
    response = st.session_state.krishijal_response
    cards = response.recommended_cards
    artifacts = build_vernacular_artifacts(
        cards,
        response.eliminated_cards,
        response.location,
        generate_audio=not st.session_state.offline_mode,
    )
    render_screen3(artifacts, response)
    left, right = st.columns(2)
    with left:
        if st.button("← Back to crop choices", use_container_width=True):
            st.session_state._next_screen = 2
            st.rerun()
    with right:
        if st.button("Start another farm", type="primary", use_container_width=True):
            for key in ("soil_n", "soil_p", "soil_k", "soil_ph", "ocr_soil_profile", "sample_card_loaded", "loaded_preset_signature", "tier2_ran", "tier2_error", "tier2_candidates", "ivr_demo_pin"):
                st.session_state.pop(key, None)
            st.session_state._next_screen = 1
            st.rerun()

st.markdown("<div style='text-align:center;color:#819087;font-size:.76rem;padding:24px 0 8px'>Prototype advisory. Confirm field decisions with local agricultural experts.</div>", unsafe_allow_html=True)

from __future__ import annotations

from pathlib import Path

import streamlit as st


def render_screen3(artifacts, response) -> None:
    marathi = st.session_state.get("language") == "मराठी"
    st.markdown("<div class='kj-step'>Step 3 of 3</div>", unsafe_allow_html=True)
    st.title("ऐका किंवा साध्या फोनवरून माहिती घ्या" if marathi else "Listen or use a basic phone")
    st.caption("मराठी आवाज सल्ला आणि 2G keypad demo · No phone call is placed.")
    left, right = st.columns([1,1], gap="large")
    with left:
        st.subheader("Marathi voice advice")
        text = artifacts.summary_text_mr
        st.markdown(f"<div style='background:#fff;border:1px solid #e0e7df;padding:18px;border-radius:14px;font-size:1.15rem;line-height:1.8'>{text}</div>", unsafe_allow_html=True)
        audio_path = Path(artifacts.audio_file_path) if artifacts.audio_file_path else None
        if audio_path and audio_path.exists():
            st.audio(audio_path.read_bytes(), format="audio/mp3")
        else:
            st.info("Audio could not be generated. The written Marathi advice and IVR prompts remain available.")
            if st.button("Try generating audio again"):
                from src.tier4_portfolio.vernacular import synthesize_marathi_audio
                synthesize_marathi_audio.cache_clear()
                new_path = synthesize_marathi_audio(text)
                if new_path and Path(new_path).exists():
                    st.audio(Path(new_path).read_bytes(), format="audio/mp3")
                else:
                    st.warning("gTTS needs a working internet connection; this demo is continuing without audio.")
    with right:
        st.subheader("2G keypad simulator")
        st.caption("Local demo only. A PIN entered here is not sent or saved.")
        if "ivr_stage" not in st.session_state:
            st.session_state.ivr_stage = "welcome"
        script = artifacts.ivr_menu_script_mr or response.vernacular.ivr_menu_script_mr
        fallback = ["नमस्कार, कृषी-जल मध्ये आपले स्वागत आहे.", "पिकाचा सल्ला ऐकण्यासाठी १ दाबा.", "सिंचन पर्यायासाठी २ दाबा.", "जिल्हा शोधण्यासाठी सहा अंकी पिन कोड द्या."]
        prompts = {
            "welcome": script[0] if script else fallback[0],
            "advice": script[1] if len(script) > 1 else fallback[1],
            "water": script[2] if len(script) > 2 else fallback[2],
            "pin": script[3] if len(script) > 3 else fallback[3],
            "pin_result": "डेमो पिन कोड नोंदवला. पिकाचा सल्ला ऐकण्यासाठी १ दाबा.",
        }
        stage = st.session_state.ivr_stage
        if stage not in prompts:
            stage = "welcome"
            st.session_state.ivr_stage = stage
        st.markdown(f"<div style='background:#173c2d;color:#f3f7ed;padding:18px;border-radius:14px;min-height:96px;font-size:1.05rem;line-height:1.7'>☎ &nbsp;{prompts[stage]}</div>", unsafe_allow_html=True)
        c1,c2,c3 = st.columns(3)
        for col, key, label in [(c1,"advice","1 · Crop advice"),(c2,"water","2 · Irrigation"),(c3,"pin","3 · PIN")]:
            with col:
                if st.button(label, use_container_width=True):
                    st.session_state.ivr_stage = key
                    st.rerun()
        if st.session_state.ivr_stage == "pin":
            pin = st.text_input("Demo PIN (6 digits)", max_chars=6, placeholder="413512", key="ivr_demo_pin")
            if st.button("Submit PIN locally"):
                if pin.isdigit() and len(pin) == 6:
                    st.session_state.ivr_stage = "pin_result"
                    st.rerun()
                else:
                    st.warning("Enter six digits to continue.")
        if st.button("↻ Call again", use_container_width=True):
            st.session_state.ivr_stage = "welcome"
            st.rerun()

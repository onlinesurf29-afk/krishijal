from __future__ import annotations

from datetime import date
import html

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.contracts.schemas import CropRecommendationCard, KrishiJalResponse
from src.tier4_portfolio.intercrop import load_crop_data

COLORS = {
    "GREEN": ("#e8f5eb", "#197546", "✓"),
    "AMBER": ("#fff4d8", "#9a6900", "!"),
    "RED": ("#fde9e7", "#ad3932", "×"),
}


def _status(value) -> str:
    return str(getattr(value, "value", value)).upper()


def _money(value: float) -> str:
    return f"₹{value:,.0f}"


def _crop_card(card: CropRecommendationCard, seasonal_text: str, marathi: bool = False) -> None:
    status = _status(card.final_status)
    bg, fg, icon = COLORS.get(status, COLORS["AMBER"])
    name = card.crop_name_mr if marathi else card.crop_name_en
    explanation = card.decision_explanation_mr if marathi else card.decision_explanation_en
    intercrop = card.recommended_intercrop
    pairing = "—"
    if intercrop:
        companion = intercrop.companion_name_mr if marathi else intercrop.companion_name_en
        pairing = f"{companion} · {intercrop.row_ratio}"

    st.markdown(f"""
    <div style="background:{bg};border:1px solid {fg}35;border-radius:16px;padding:17px 19px;margin:8px 0 13px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
        <div>
          <div style="font-size:.76rem;font-weight:700;color:{fg};letter-spacing:.06em">{icon} {html.escape(status)} · {card.rf_probability*100:.0f}% SOIL MODEL PROBABILITY</div>
          <div style="font-size:1.24rem;font-weight:700;color:#17251d;margin-top:5px">{html.escape(name)}</div>
          <div style="color:#45534a;margin-top:6px;line-height:1.45">{html.escape(explanation)}</div>
        </div>
        <div style="background:#ffffffb8;padding:8px 10px;border-radius:10px;color:{fg};font-size:.83rem;font-weight:700;white-space:nowrap">{html.escape(seasonal_text)}</div>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:13px">
        <span style="background:#fff;padding:7px 10px;border-radius:9px">Water balance <b>{card.water_balance_mm:+.1f} mm</b></span>
        <span style="background:#fff;padding:7px 10px;border-radius:9px">APMC <b>{_money(card.mandi_modal_price_inr_qtl)}/qtl</b></span>
        <span style="background:#fff;padding:7px 10px;border-radius:9px">Net/acre <b>{_money(card.est_net_profit_inr_per_acre)}</b></span>
        <span style="background:#fff;padding:7px 10px;border-radius:9px">Intercrop <b>{html.escape(pairing)}</b></span>
      </div>
    </div>""", unsafe_allow_html=True)


def _kc_for_day(crop: dict, age_days: int) -> float:
    rules = crop["fao56"]
    kc_ini, kc_mid, kc_end = rules["kc_ini"], rules["kc_mid"], rules["kc_end"]
    stage = rules["stage_days"]
    ini, dev, mid, late = stage["ini"], stage["dev"], stage["mid"], stage["late"]
    age = max(0, age_days)
    if age < ini:
        return kc_ini
    if age < ini + dev:
        return kc_ini + (kc_mid - kc_ini) * ((age - ini) / max(1, dev))
    if age < ini + dev + mid:
        return kc_mid
    if age < ini + dev + mid + late:
        return kc_mid + (kc_end - kc_mid) * ((age - ini - dev - mid) / max(1, late))
    return kc_end


def _draw_water_chart(response: KrishiJalResponse) -> None:
    daily = response.daily_weather
    if not daily:
        st.caption("No daily forecast points were returned.")
        return
    first_crop = response.recommended_cards[0].crop_id if response.recommended_cards else "bajra"
    crop = load_crop_data().get(first_crop)
    sowing = response.location.sowing_date
    if isinstance(sowing, str):
        sowing = date.fromisoformat(sowing)
    rain, cumulative_etc = [], []
    total = 0.0
    for i, point in enumerate(daily):
        fao = crop.get("fao56", {}) if crop else {}
        kc_ini = float(fao.get("kc_ini", 0.40))
        kc_mid = float(fao.get("kc_mid", 1.05))
        kc_applied = round(max(0.25, min(1.45, (0.55 * kc_ini) + (0.45 * kc_mid))), 3)

        rain, cumulative_etc = [], []
        total = 0.0
        for point in daily:
           total += point.et0_mm * kc_applied
           rain.append(max(0.0, float(point.precipitation_mm)))
           cumulative_etc.append(round(total, 1))

    max_rain = max(rain) if rain else 0.0
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=[p.day_date for p in daily], y=rain, name="Rainfall", marker_color="#60b5d1")
    fig.add_scatter(
        x=[p.day_date for p in daily],
        y=cumulative_etc,
        name="Cumulative ETc",
        line={"color": "#d18a42", "width": 3},
        secondary_y=True,
    )
    fig.update_layout(
        height=335,
        margin={"l": 8, "r": 8, "t": 28, "b": 20},
        legend={"orientation": "h", "y": 1.12},
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    fig.update_yaxes(
        title_text="Rainfall (mm)",
        secondary_y=False,
        rangemode="tozero",
        range=[0.0, max(10.0, max_rain * 1.25)],
    )
    fig.update_yaxes(title_text="ETc (mm)", secondary_y=True, rangemode="tozero")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        f"Cumulative ETc uses daily ET₀ × FAO-56 Kc for {first_crop} "
        f"({daily[0].day_date} to {daily[-1].day_date})."
    )


def render_screen2(response: KrishiJalResponse, offline_mode: bool = False) -> None:
    marathi = st.session_state.get("language") == "मराठी"
    st.markdown("<div class='kj-step'>Step 2 of 3</div>", unsafe_allow_html=True)
    st.title("तुमच्या शेतासाठी पीक पर्याय" if marathi else "Crop choices for your farm")
    st.caption(
        "जमिनीचा मेळ, पुढील १६ दिवसांची पाण्याची गरज आणि हंगामी अंदाज."
        if marathi
        else "Soil fit, the 16-day crop water budget, and the seasonal outlook."
    )

    is_mock = response.telemetry.run_id == "lat01-demo"
    source = getattr(response.weather_source, "value", response.weather_source)
    total_ms = response.telemetry.tier_latencies_ms.get("total_ms")
    latency_txt = f" · Pipeline {total_ms:.0f} ms" if total_ms is not None else ""

    if is_mock:
        st.info("Showing starter Latur example. Submit your farm on Step 1 to run the live Tier 2 + Tier 3 pipeline.")
    elif source == "imd_offline_cache":
        st.info(
            f"Offline IMD 30-year baseline active for {response.location.district} "
            f"(sowing window: {response.location.sowing_date}){latency_txt}."
        )
    else:
        st.success(
            f"Live Tier 3 FAO-56 hydrology active · Source: {source} · "
            f"{response.location.district} ({response.location.sowing_date}){latency_txt}."
        )

    seasonal = response.seasonal_outlook
    if source == "imd_offline_cache":
        tag_prefix = "IMD Baseline"
    elif "historical archive" in seasonal.summary_en.lower():
        tag_prefix = "Archive"
    else:
        tag_prefix = "EC46"
    seasonal_text = f"{tag_prefix} {seasonal.ec46_6wk_precip_anomaly_pct:+.1f}% · {seasonal.seas5_seasonal_outlook.replace('_',' ')}"
    st.markdown(f"**Seasonal outlook:** {seasonal.summary_mr if marathi else seasonal.summary_en}")

    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        st.subheader("शिफारस / Recommended" if marathi else "Recommended for consideration")
        if not response.recommended_cards:
            st.warning(
                "या कोरड्या कालावधीत सर्व पिकांवर तीव्र पाण्याचा ताण आहे. संरक्षित पाणी किंवा पुढील पावसाची प्रतीक्षा करा."
                if marathi
                else "All crops face severe moisture stress under this dry window. Consider protective irrigation or waiting for sowing rain."
            )
        for card in response.recommended_cards:
            _crop_card(card, seasonal_text, marathi)
        if response.eliminated_cards:
            st.subheader("सध्या टाळा / Avoid in this scenario" if marathi else "Avoid in this scenario")
            for card in response.eliminated_cards:
                _crop_card(card, seasonal_text, marathi)
    with right:
        st.subheader("16-day water picture")
        _draw_water_chart(response)
        st.markdown("#### Traffic lights")
        st.markdown(
            "**Green** lower projected water stress  \n"
            "**Amber** monitor moisture; consider protective irrigation  \n"
            "**Red** eliminated due to projected water deficit / dry spell"
        )
        if is_mock:
            st.caption("Displaying bundled Latur demo scenario.")
        else:
            st.caption(
                f"Live end-to-end run ({response.telemetry.run_id}): Tier 2 Random Forest soil scoring + "
                f"Tier 3 FAO-56 root-zone water budget + Tier 4 Latur APMC economics."
            )
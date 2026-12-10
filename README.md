# KrishiJal: Drought-Adaptive Crop Recommendation & Hydrological Water-Budgeting System

**Vishwakarma Institute of Technology (VIT), Pune**  
**Course:** Engineering Design and Innovation – 1 (EDI-1, 2026–27)  
**Department:** B.Tech CSE (Artificial Intelligence) · Division: CSAI-A · Group 8  
**Project Guide:** Prof. Smita Bhagwat  

---

## Overview

**KrishiJal** is a zero-hardware, 4-tier agro-hydrological decision support system built for smallholder farmers in semi-arid Maharashtra (anchored and empirically validated in **Latur, Marathwada**). Unlike conventional soil-only crop recommendation models that assume unlimited water availability, KrishiJal pairs biochemical soil suitability with forward-looking **FAO-56 crop evapotranspiration ($ET_c$)** water budgeting to filter out water-thirsty crops before mid-season dry spells (*dushkar*) cause crop failure.

### Key Capabilities
1. **Tier 1 — Document Intelligence (OCR) & "No Soil Card" Presets:** Extracts N, P, K, and pH directly from Government Soil Health Card photos using OpenCV (deskewing, bilateral filtering, CLAHE) and bilingual EasyOCR (English/Devanagari), plus a one-tap soil-depth preset (*Deep Black / Medium Black / Shallow*) for farmers without a printed card.
2. **Tier 2 — Biochemical ML Gatekeeper:** Evaluates crop biological compatibility using a Scikit-Learn Random Forest classifier enhanced with ICAR nutrient optimal-deviation features, outputting ranked suitability probabilities across 8 semi-arid crops (`bajra`, `jowar`, `moong`, `urad`, `tur`, `soybean`, `cotton`, `sugarcane`).
3. **Tier 3 — Dual-Horizon Virtual Hydrological Sensor:** Replaces fragile physical IoT soil probes (₹0 hardware cost) by combining Open-Meteo's **16-day forecast** with **ECMWF EC46 (6-week) / SEAS5 (7-month)** seasonal outlooks and a bundled **IMD 30-year offline baseline** to compute daily crop water demand ($ET_c = ET_0 \times K_c$) and flag root-zone moisture deficits.
4. **Tier 4 — Risk-Hedged Portfolios & Vernacular Accessibility:** Joins survival scores with APMC mandi prices to recommend drought-hedged intercropping mixes (e.g., *Bajra + Moong 2:1*, *Soybean + Tur 4:2*) via a 3-screen Streamlit web app featuring Green/Amber/Red traffic-light cards, Marathi `gTTS` voice output, and a 2G missed-call DTMF IVR preview.

---

## Team Roles & Module Ownership

| Roll No. (PRN) | Member | Role | Owned Modules |
| :--- | :--- | :--- | :--- |
| **135** (`12614414`) | **Ameya Ahuja** *(GL)* | Tier 3 Hydrology & Master Integration | `src/contracts/`, `src/tier3_hydrology/`, `src/pipeline/orchestrator.py` |
| **136** (`12615451`) | **Anant Chaturvedi** | Algo Lead (Tier 1 OCR & Tier 2 ML) | `src/tier1_ocr/`, `src/tier2_ml/`, `models/rf_crop_model.joblib` |
| **139** (`12614396`) | **Anshul Jaiswal** | UI Lead (Tier 4 Streamlit, Audio & IVR) | `app.py`, `ui/`, `src/tier4_portfolio/vernacular.py` |
| **138** (`12610398`) | **Ankita Shinde** | Domain Expert (Latur Agronomy & Mandi) | `data/domain/`, `src/tier4_portfolio/{presets,mandi_client,intercrop}.py` |
| **137** (`12611253`) | **Anjum Tadvi (Anju)** | Literature Lead (ICAR Data & IEEE Paper) | `data/raw/`, `benchmarks/evaluate_paper.py`, `paper/` |

---

## Repository Structure

```text
krishijal/
├── app.py                                    # 3-screen Streamlit entry point
├── requirements.txt                          # Pinned headless Python dependencies
├── data/
│   ├── raw/icar_semi_arid_crops.csv          # Verified 8-crop ICAR training dataset
│   ├── domain/districts.json                 # Supported semi-arid Maharashtra districts
│   ├── domain/latur_crops.json               # FAO-56 Kc stages, durations & intercrop rules
│   ├── domain/soil_presets.json              # NBSS&LUP presets for 'No Soil Card' flow
│   ├── domain/mandi_prices_cache.json        # Latur APMC fallback modal prices & MSP
│   └── cache/imd_latur_baseline.json         # Offline 30-year IMD rainfall/ET0 normals
├── models/rf_crop_model.joblib               # Trained Random Forest artifact
├── src/
│   ├── contracts/{schemas.py, interfaces.py} # Frozen Pydantic v2 I/O contracts
│   ├── tier1_ocr/{preprocess.py, extractor.py}
│   ├── tier2_ml/{features.py, train.py, predictor.py}
│   ├── tier3_hydrology/{weather_client.py, fao56.py, water_budget.py}
│   ├── tier4_portfolio/{presets.py, mandi_client.py, intercrop.py, vernacular.py}
│   └── pipeline/orchestrator.py              # Master Tier 1 -> 4 coordinator & telemetry
├── ui/{screen1_soil_input.py, screen2_recommendations.py, screen3_audio_ivr.py}
├── benchmarks/evaluate_paper.py              # Ablation benchmarks & 300-DPI IEEE plots
└── tests/{test_contracts.py, fixtures/mock_pipeline_output.json}
```

---

## Local Setup & Quick Start

### 1. Clone and Install Dependencies
```bash
git clone [https://github.com/](https://github.com/)<your-username>/krishijal.git
cd krishijal
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Verify Data Contracts
```bash
pytest tests/test_contracts.py -v
```

### 3. Launch the Streamlit Application
```bash
streamlit run app.py
```
*Use the sidebar toggle to switch between **Live Open-Meteo API** and **Offline IMD Cache** mode.*

---

## Data Sources & Attribution
* **Soil & Agronomic Thresholds:** ICAR / NBSS&LUP Soil Health Card guidelines and FAO Irrigation & Drainage Paper 56.
* **Meteorological Forecasts:** [Open-Meteo](https://open-meteo.com/) (16-Day Weather Forecast API & ECMWF EC46/SEAS5 Seasonal Forecast API) with India Meteorological Department (IMD) 30-year district climatological normals for offline fallback.
* **Market Prices:** Agmarknet / Data.gov.in APMC modal spot prices.

Soil Reference Ranges – KrishiJal

1. Purpose

This document records the crop-wise soil reference ranges currently available in "data/domain/latur_crops.json".

These ranges are intended for project reference and further agronomic verification.

2. Crop-wise Soil Reference Ranges

Crop ID| N| P| K| pH
bajra| 60–120| 25–50| 120–220| 6.5–8.2
jowar| 70–130| 30–55| 130–240| 6.5–8.3
moong| 20–50| 35–60| 120–200| 6.2–7.8
urad| 20–50| 35–60| 120–210| 6.2–7.8
tur| 25–60| 40–70| 140–240| 6.5–8.0
soybean| 30–75| 50–80| 150–260| 6.0–7.6
cotton| 80–150| 40–70| 180–320| 6.5–8.2
sugarcane| 180–280| 70–115| 200–350| 6.5–8.0

3. Data Source

- Current project reference: "data/domain/latur_crops.json"
- Reference section: "icar_optimal_soil"
- Independent verification against original ICAR publications is still pending.

4. Unit Verification

- N, P and K units: Pending independent verification.
- pH: Dimensionless measurement.
- Do not assume N, P and K are kg/ha until the original source confirms the units.

5. Dataset Status

- Target crops: 8
- Planned records per crop: 250
- Planned total: 2,000
- Verified real field records: Pending
- Synthetic records: Not generated; awaiting team approval.
- Kaggle dataset: Reviewed for exploratory comparison only; not merged into the production dataset.

6. Important Note

These ranges are project reference values, not independently verified ICAR recommendations. They must not be treated as measured field observations or used alone to claim scientific validation of the crop recommendation model.


7. Official ICAR Reference – Kharif Agro-Advisories 2025

Source: Indian Council of Agricultural Research (ICAR).

Official document: ICAR Kharif Agro-Advisories for Farmers 2025.

Official URL: https://icar.gov.in/en/icar-kharif-agro-advisories-farmers-2025-0

Relevant information:

- Pigeonpea: Crop management, soil conditions and fertilizer recommendations.
- Soybean: Fertilizer recommendation of 50:75:40 kg NPK/ha in the Maharashtra advisory.

Important limitation:
These are crop-management and fertilizer recommendations. They are not direct evidence for the optimal available soil N, P and K ranges recorded in this project's JSON.

Reference ranges remain pending independent scientific verification.


8. Pigeonpea – ICAR Maharashtra Advisory 2025

Source: ICAR Kharif Agro-Advisories for Farmers 2025.

- Suitable soil: Well-drained black cotton soil.
- Recommended soil pH: 7.0–8.5.
- Fertilizer recommendation: 25–30 kg N, 40–50 kg P₂O₅ and 30 kg K₂O per hectare.

Limitation:
Fertilizer application rates are not equivalent to available soil nutrient concentrations. Therefore, these values cannot directly validate the project's N, P and K reference ranges.

Project status: Partial reference verification completed. Further soil nutrient verification required.


9. Soybean – Marathwada Soil Research

Reference: Malode, K. R., Patil, V. D., and Lakhe, S. R. (2022). Physical and Chemical Properties of Soybean-growing Soil in Different Agro-ecological Zones of Marathwada Region. AGROPEDOLOGY, 30(2), 112–117.

Study locations: Latur, Osmanabad, Beed, Nanded and Parbhani.

Study sample: 9 soil profiles.

Reported available soil nutrient ranges:

- Available N: 37.60–334.80 kg/ha
- Available P: 1.00–27.10 kg/ha
- Available K: 224.90–583.80 kg/ha

Limitation: These are observed soil nutrient ranges, not crop-specific optimal thresholds. They must not be used directly to replace the project's soybean reference ranges.

Project status: Relevant regional scientific evidence found. Optimal threshold verification remains pending.

Source URL: https://epubs.icar.org.in/index.php/Agropedology/article/view/128797


10. Cotton – Nanded District Soil Research (2020)

Reference: Ghode, M. K. et al. (2020). Vertical Distribution of Available Macro and Micronutrients in Cotton Growing Soils of Nanded District, Maharashtra, India. International Journal of Current Microbiology and Applied Sciences, 9(2), 3059–3064.

Study sample: Seven representative soil profiles.

Reported available soil nutrient ranges:

- Available N: 75.26–225.79 kg/ha
- Available P: 3.5–17.92 kg/ha
- Available K: 197.6–535.3 kg/ha

Source URL: https://doi.org/10.20546/ijcmas.2020.902.352

Limitation: These are observed nutrient ranges in cotton-growing soils, not crop-specific optimal thresholds. The abstract does not provide a pH range.

Project status: Regional soil research identified. Optimal threshold verification remains pending.


11. Moong (Green Gram) – Latur Research (2023)

Reference: Boradkar, S. G. et al. (2023). Effect of iron and zinc application on growth, yield and quality of green gram (Vigna radiata L.) in Inceptisol. The Pharma Innovation Journal, 12(3), 1663–1669.

Study location: Research Farm, Department of Soil Science and Agricultural Chemistry, College of Agriculture, Latur. Kharif 2021.

Reported initial soil values:

- Available N: 232.55 kg/ha
- Available P: 13.98 kg/ha
- Available K: 416.45 kg/ha
- Soil reaction: Moderately alkaline (exact pH value not reported)

Source URL: https://www.thepharmajournal.com/archives/2023/vol12issue3/PartP/12-3-30-518.pdf

Limitation: These values describe one experimental field, not a crop-wide observed range or optimal threshold.

Project status: Regional Moong soil research identified. Independent optimal-threshold verification remains pending.


12. Urad (Black Gram) – Latur Research (2022)

Reference: Use of Growth Regulators & Foliar Spray of Nutrients in Black Gram (Vigna mungo L.), field experiment conducted at College of Agriculture, Latur, Maharashtra, during Kharif 2022.

Reported initial soil values:

- Available N: 125.3 kg/ha
- Available P: 18.2 kg/ha
- Available K: 498.58 kg/ha
- pH: 7.8

Source URL: https://www.scinovex.com/articles/W4407750847

Limitation: These values describe one experimental field, not a crop-wide observed range or optimal threshold.

Project status: Regional Urad soil research identified. Independent optimal-threshold verification remains pending.


13. Tur (Pigeon Pea) – Latur District Soil Survey (2025)

Reference: Mendke, S. G. et al. (2025). Assessment of the Nutritional Status of Pigeon Pea Growing Soils of Latur and its Adjacent Tahsil by Soil and Plant Analysis. International Journal of Research in Agronomy, 8(9S), 10–17.

Study period: 2024–2025 growing season.

Study coverage: Soil and leaf samples collected from 20 villages across four tahsils of Latur district.

Reported values for Ausa Tahsil:

- Available N: 146–348 kg/ha
- Available P: 2.38–19.72 kg/ha
- Available K: 44–936.8 kg/ha
- Soil pH: 7.0–8.1

Source URL: https://doi.org/10.33545/2618060X.2025.v8.i9Sa.3708

Limitation: These are observed regional soil ranges, not crop-specific optimal thresholds. The listed values are specifically for Ausa Tahsil.

Project status: Regional Tur soil research identified. Independent optimal-threshold verification remains pending.



14. Bajra (Pearl Millet) – Latur Research (2018)

Reference: Arshewar, S. P. et al. (2018). Effect of Nitrogen and Zinc on Growth, Yield and Economics of Pearl Millet (Pennisetum glaucum L.). International Journal of Current Microbiology and Applied Sciences, Special Issue-6, 2246–2253.

Study location: Experimental Farm, Agronomy Section, College of Agriculture, Latur, Maharashtra.

Reported initial soil characteristics:

- Available N: 118.86 kg/ha
- Available P: Medium (exact numerical value not reported)
- Available K: 485.89 kg/ha
- Soil pH: 7.8 (slightly alkaline)

Source URL: https://www.ijcmas.com/special/6/Sunil%20P.%20Arshewar%2C%20et%20al.pdf

Limitation: These values describe one experimental field, not a crop-wide observed range or optimal threshold. Exact available phosphorus value is not reported in the abstract.

Project status: Regional Bajra soil research identified. Independent optimal-threshold verification remains pending.



15. Jowar (Sorghum) – Latur Research (2025)

Reference: Yewale, R. D. et al. (2025). Growth and Yield of Fodder Sorghum (Sorghum bicolor L.) as Influenced by Nutrient Management Practices. International Journal of Research in Agronomy, 8(8), 1042–1044.

Study location: Experimental Farm, Agronomy Section, College of Agriculture, Latur, Maharashtra. Kharif 2024.

Reported initial soil values:

- Available N: 137.98 kg/ha
- Available P: 9.65 kg/ha
- Available K: 1045.60 kg/ha
- Soil pH: 7.35

Source URL: https://doi.org/10.33545/2618060X.2025.v8.i8o.3691

Limitation: These values describe one fodder sorghum experimental field, not a crop-wide observed range or optimal threshold. Fodder sorghum findings should not automatically be treated as grain Jowar thresholds.

Project status: Regional Sorghum soil research identified. Independent optimal-threshold verification remains pending.


16. Sugarcane – Ambajogai Soil Research (2014)

Reference 1: Bankar, R. T. et al. (2014). Status of Available Nutrients in Sugarcane Growing Soils from Ambajogai (Maharashtra State). BIOINFOLET, 11(4a), 1085–1086.

Reported available soil nutrient ranges:

- Available N: 56.44–487.16 kg/ha
- Available P: 1.14–30.55 kg/ha
- Available K: 110.88–842.60 kg/ha

Reference 2: Bankar, R. T. et al. (2014). Physico-chemical Properties of the Soils at Ambajogai from Sugarcane Growing Area. BIOINFOLET, 11(4b), 1128–1129.

Reported soil pH: 6.7–8.8.

Source URLs:

- https://indianjournals.com/article/bil-11-4a-027
- https://indianjournals.com/article/bil-11-4b-008

Limitation: These are observed regional soil ranges, not crop-specific optimal thresholds. NPK and pH values are taken from two separate studies.

Project status: Regional Sugarcane soil research identified. Independent optimal-threshold verification remains pending.


## 17. Official Soil Health Card Nutrient Classification Reference

The following nutrient categories are taken from the Government of India's Soil Sampling & Testing Manual for Class IX–X (2023).

| Parameter | Low | Medium | High |
|---|---:|---:|---:|
| Available Nitrogen (N) | <280 kg/ha | 280–560 kg/ha | >560 kg/ha |
| Available Phosphorus (P) | <10 kg/ha | 10–25 kg/ha | >25 kg/ha |
| Available Potassium (K) | <120 kg/ha | 120–280 kg/ha | >280 kg/ha |

The manual further divides phosphorus and potassium into High and Very High categories:
- Phosphorus: >25–50 kg/ha (High); >50 kg/ha (Very High).
- Potassium: >280–600 kg/ha (High); >600 kg/ha (Very High).

### Soil pH interpretation

The same manual presents the following pH categories:

| pH range | Classification |
|---|---|
| <4 | Extremely acid |
| 4–5 | Strongly acid |
| 5–6 | Moderately acid |
| 6–7 | Slightly acid |
| 7 | Neutral |
| 7–8 | Moderately alkaline |
| >8.5 | Strongly alkaline |

Note: The manual's displayed pH categories do not specify the 8–8.5 interval. No additional category has been inferred here.

### Official reference

Ministry of Agriculture and Farmers Welfare, Ministry of Education, and CBSE. (2023). *Soil Sampling & Testing Manual for Class IX–X Students*. Government of India.

Source: https://soilhealth.dac.gov.in/files/Manual/14072023Manual_Class_9_10.pdf

### Interpretation note

These are general nutrient and pH classification categories for soil-test interpretation. They are not crop-specific optimal nutrient ranges. Crop-specific ranges require separate agronomic evidence and verification.

## 18. Project pH Classification

For consistent project-level soil interpretation, the following classification is used:

- Below 6.5: Acidic
- 6.5 to 7.5 (inclusive): Neutral
- Above 7.5: Alkaline

**Note:** ICAR-IISS *Harit Dhara* uses a stricter chemical neutrality range of 6.5–7.0, whereas this project uses 6.5–7.5 for field interpretation aligned with the Soil Health Card portal aggregates.

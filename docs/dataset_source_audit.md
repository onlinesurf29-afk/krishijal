# Dataset Source Audit – KrishiJal

## 1. Purpose
To identify reliable real-world soil datasets for the
8 target crops in the KrishiJal project.

## 2. Required CSV Format

N,P,K,ph,crop_id

## 3. Target Crops
- bajra
- jowar
- moong
- urad
- tur
- soybean
- cotton
- sugarcane

## 4. Dataset Acceptance Checklist
- Original source identified
- N, P, K and pH available
- Units verified
- Records are real observations
- Crop labels verified
- Missing values checked

## 5. Sources Under Review
- India Soil Health Card datasets
- IndSoilSpec-Lab
- ICAR / NBSS&LUP publications
- Crop-specific research papers

## 6. Important Limitations
- Do not treat synthetic values as real observations.
- Do not assume units without verification.
- Fertilizer application rates are not soil nutrient concentrations.
- Observed soil ranges are not crop-optimal thresholds.

## 7. Current Status
Source verification is in progress.
Final dataset records have not yet been approved.


## 8. Kaggle Crop Recommendation Dataset Audit

- Records: 2,200
- Crop classes: 22
- Relevant labels: mungbean, blackgram, pigeonpeas, cotton
- Available fields: N, P, K, ph
- Unit verification: Pending
- Original field-data provenance: Insufficiently documented
- Production acceptance: NOT APPROVED
- Permitted use: Exploratory comparison only

Reason:
NPK units are inconsistently reported across secondary sources.
Do not merge these records into the production dataset until
original units and data provenance are verified.


## 9. IndSoilSpec-Lab Dataset Audit

- Source: Government of India Soil Health Card Web Map Service
- Dataset size: 345,288 soil samples
- Coverage: 28 states and 5 UTs
- Available properties: pH, available N, P, K and other soil properties
- Maharashtra coverage: Included
- Crop-specific labels: Not listed in the dataset description
- NPK units: Pending column-dictionary verification
- Production acceptance: NOT APPROVED
- Potential use: Regional soil nutrient analysis

Limitations:
- Crop labels are not confirmed.
- NPK units must be checked from the original column dictionary.
- Spatial coordinates are approximate query-window centroids,
  not exact sampling locations.


### Additional Source Inspection

- Master CSV: Available in archive description
- Maharashtra state CSV: Listed in archive
- Column dictionary: Listed in archive
- Actual Maharashtra CSV inspected: Pending
- NPK units verified: No
- Crop-specific labels verified: No
- Production acceptance: NOT APPROVED


## 10. Maharashtra Soil Health Data Audit

- Source: Ministry of Agriculture and Farmers Welfare
- Dataset page: https://dataful.in/datasets/24076
- Records: 818,017
- Columns: 22
- N unit: kg/ha
- P unit: kg/ha
- K unit: kg/ha
- pH: Available
- Location fields: District, Village, Latitude, Longitude
- Crop-specific labels: Not available
- Data quality: Requires screening
- Production acceptance: NOT APPROVED
- Potential use: Regional soil analysis

Limitations:
- Crop labels are missing.
- Some records contain quality warnings.
- Actual crop association cannot be assumed from village names.


### Verified Column Metadata

- nitrogen_kg_per_hectare: 780,440 non-null
- phosphorous_kg_per_hectare: 784,730 non-null
- potassium_kg_per_hectare: 784,769 non-null
- ph: 817,479 non-null
- NPK units confirmed: kg/ha
- Crop labels: Not available
- Full CSV quality screening: Pending
- Final model training acceptance: NOT APPROVED

## A. Tier 1 OCR Extraction and Agronomic Unit Guards

Tier 1 converts scanned or photographed Soil Health Cards (SHCs) into a validated `SoilProfile` contract (`extra="forbid"`) for downstream crop recommendation. After image preprocessing, a bilingual EasyOCR reader (`en`, `mr`) extracts text bounding boxes with confidence scores. Extracted strings pass through normalization that maps Devanagari numerals (`०`–`९`) to ASCII digits (`0`–`9`), normalizes oxide subscripts (`₂`, `₅` to `2`, `5`), standardizes decimal commas, and groups detections into horizontal rows using y-axis proximity (`y_tolerance = 35` px).

Field values for nitrogen ($\text{N}$), phosphorus ($\text{P}$), potassium ($\text{K}$), $\text{pH}$, organic carbon ($\text{OC}$), and electrical conductivity ($\text{EC}$) are matched via label patterns and extracted while stripping reference ranges and stopping at adjacent column boundaries. Each parsed value is checked against domain bounds (`AGRONOMIC_BOUNDS`). Where oxide notation appears alongside implausibly high raw figures, a conservative guard converts oxide readings to elemental equivalents and records an audit entry in `raw_ocr_warnings`:

$$P_{\text{elem}} = \frac{P_2O_5}{2.29} \quad (\text{when } P_2O_5 > 20.0 \text{ with } \text{P}_2\text{O}_5 \text{ context})$$

$$K_{\text{elem}} = \frac{K_2O}{1.20} \quad (\text{when } K_2O > 60.0 \text{ with } \text{K}_2\text{O} \text{ context})$$

If OCR returns no detections or any core field ($\text{N}$, $\text{P}$, $\text{K}$, $\text{pH}$) remains unresolved, missing core values fall back to safe Latur medium-black reference defaults (`FALLBACK_DEFAULTS`), set `source="hybrid"` and `needs_manual_review=True`, and flag low confidence (less than `0.75`) for user verification.

## B. Tier 2 Random Forest Inference and Provenance Metadata Guard

Tier 2 maps validated soil inputs (`n`, `p`, `k`, `ph`) to crop recommendations across a frozen set of eight canonical crop slugs (`FROZEN_CROP_SLUGS`) calibrated for semi-arid rainfed and irrigated conditions. Input soil features are expanded into `[TBD: N_FEATURES]` domain-informed biochemical and deviation features (`build_feature_dataframe`) referencing optimal ICAR soil intervals (`latur_crops.json`), capturing both raw nutrient levels and relative departure from target ranges.

To prevent data leakage and spurious splits from dataset provenance tags, the `record_type` column—distinguishing weak-supervision or synthetic/reference entries from direct records—is logged for audit visibility during dataset loading but explicitly excluded from feature construction (`X`). Target crop labels are validated against `FROZEN_CROP_SLUGS` before model fitting.

Classification uses a `RandomForestClassifier` configured with `n_estimators=150`, `max_depth=12`, `min_samples_leaf=2`, and `class_weight="balanced"`, evaluated via out-of-fold predictions under 5-fold `StratifiedKFold` cross-validation using overall accuracy and macro-averaged F1. The trained estimator, feature column order, class list, and version metadata (`rf_icar_v1.0`) are saved together in a serialized bundle for inference.

## IV. Evaluation and Benchmark Setup

Evaluation is organized across two tiers corresponding to the pipeline stages: OCR field extraction accuracy and crop classification performance under cross-validation.

For Tier 1, extraction behavior is verified against `[TBD: N_SHC_CARDS]` Soil Health Card test cases (achieving `[TBD: OCR_PASS_RATE]` field extraction accuracy) and unit tests covering Devanagari numeral normalization, row grouping, agronomic range checks, oxide-to-elemental conversion ($\text{P}_2\text{O}_5 \to \text{P}$ via `/ 2.29` and $\text{K}_2\text{O} \to \text{K}$ via `/ 1.20`), audit warning emission, and fallback handling when core fields are missing or OCR confidence falls below `0.75`.

For Tier 2, model generalization is evaluated across `[TBD: N_SAMPLES]` records using 5-fold stratified cross-validation (`StratifiedKFold`), achieving `[TBD: CV_ACCURACY]` overall accuracy and `[TBD: CV_MACRO_F1]` macro-averaged F1 across the eight canonical crop classes (`FROZEN_CROP_SLUGS`). Diagnostic artifacts—including a cross-validation confusion matrix (`tier2_confusion_matrix.png`), top feature importances (`tier2_feature_importance.png`), and summary metrics (`tier2_cv_metrics.json`)—are generated upon retraining with the complete `icar_semi_arid_crops.csv` dataset.

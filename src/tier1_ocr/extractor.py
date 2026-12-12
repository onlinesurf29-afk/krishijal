from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
import easyocr

from src.contracts.schemas import SoilProfile
from src.tier1_ocr.preprocess import preprocess_shc_image

_READER: Optional[easyocr.Reader] = None

DEVANAGARI_TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")
OXIDE_SUBSCRIPTS_TO_ASCII = str.maketrans("₂₅", "25")

P2O5_TO_P_FACTOR = 2.29
K2O_TO_K_FACTOR = 1.20

AGRONOMIC_BOUNDS: Dict[str, Tuple[float, float]] = {
    "nitrogen_kg_ha": (0.0, 1000.0),
    "phosphorus_kg_ha": (0.0, 300.0),
    "potassium_kg_ha": (0.0, 1200.0),
    "ph": (3.5, 10.5),
    "organic_carbon_pct": (0.0, 5.0),
    "ec_ds_m": (0.0, 20.0),
}

FALLBACK_DEFAULTS: Dict[str, float] = {
    "nitrogen_kg_ha": 180.0,
    "phosphorus_kg_ha": 15.0,
    "potassium_kg_ha": 220.0,
    "ph": 7.5,
}

LABEL_PATTERNS: Dict[str, str] = {
    "ph": r"(?:\b[pdb]?\s*h\b|सामू|साम)(?:\s*\(\s*p\s*h\s*\))?",
    "nitrogen_kg_ha": r"(?:available\s+nitrogen|nitrog\w*|नत्र|(?<!\w)n(?!\w))(?:\s*\(\s*n\s*\))?",
    "phosphorus_kg_ha": r"(?:available\s+phosphorus|phosphor\w*|स्फुरद|p\s*_?\s*2\s*o\s*_?\s*5|(?<!\w)p(?!\s*h)(?!\w))(?:\s*\(\s*p(?:\s*_?\s*2\s*o\s*_?\s*5)?\s*\))?",
    "potassium_kg_ha": r"(?:available\s+potassium|potass\w*|पालाश|k\s*_?\s*2\s*o|(?<!\w)k(?!\w))(?:\s*\(\s*k(?:\s*_?\s*2\s*o)?\s*\))?",
    "organic_carbon_pct": r"(?:organic\s+carbon|सेंद्रिय\s+कर्ब|(?<!\w)oc(?!\w))(?:\s*\(\s*oc\s*\))?",
    "ec_ds_m": r"(?:electrical\s+conductivity|क्षारता|(?<!\w)ec(?!\w))(?:\s*\(\s*ec\s*\))?",
}

NEXT_COLUMN_BOUNDARY = (
    r"(?:available\s+(?:nitrogen|phosphor|potass|sulphur|zinc|iron|copper|manganese|boron)|"
    r"nitrog\w*|phosphor\w*|potass\w*|\b[pdb]?\s*h\b|\bec\b|organic\s+carbon|नत्र|स्फुरद|पालाश|सामू)"
)


def _get_reader() -> easyocr.Reader:
    global _READER
    if _READER is None:
        _READER = easyocr.Reader(["en", "mr"], gpu=False)
    return _READER


def _normalize_text(raw_text: str) -> str:
    text = raw_text.translate(DEVANAGARI_TO_ASCII).translate(OXIDE_SUBSCRIPTS_TO_ASCII).lower()
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    return re.sub(r"\s+", " ", text).strip()


def _group_into_rows(
    results: list, y_tolerance: int = 35
) -> List[Tuple[str, List[Tuple[str, float]]]]:
    items = []
    for bbox, text, conf in results:
        y_center = sum(pt[1] for pt in bbox) / 4.0
        x_left = min(pt[0] for pt in bbox)
        items.append((y_center, x_left, _normalize_text(text), float(conf)))

    items.sort(key=lambda t: (t[0], t[1]))

    rows: List[List[Tuple[float, float, str, float]]] = []
    for item in items:
        if not rows or abs(item[0] - rows[-1][0][0]) > y_tolerance:
            rows.append([item])
        else:
            rows[-1].append(item)

    grouped: List[Tuple[str, List[Tuple[str, float]]]] = []
    for row in rows:
        row.sort(key=lambda t: t[1])
        tokens = [(t[2], t[3]) for t in row if t[2]]
        row_text = " ".join(tok for tok, _ in tokens)
        grouped.append((row_text, tokens))
    return grouped


def _extract_value_from_segment(segment: str, bounds: Tuple[float, float]) -> Optional[Tuple[float, str]]:
    boundary = re.search(NEXT_COLUMN_BOUNDARY, segment, flags=re.IGNORECASE)
    if boundary and boundary.start() > 0:
        segment = segment[:boundary.start()]

    cleaned = re.sub(r"\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?", " ", segment)
    low, high = bounds
    for match in re.finditer(r"\d+(?:\.\d+)?", cleaned):
        raw_num = match.group(0)
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if low <= val <= high:
            return val, raw_num
    return None


def _lookup_token_conf(raw_num: str, tokens: List[Tuple[str, float]], fallback: float) -> float:
    for tok_text, tok_conf in tokens:
        if raw_num in tok_text:
            return tok_conf
    return fallback


def _apply_oxide_conversion(
    parsed: Dict[str, Optional[float]],
    rows_with_tokens: List[Tuple[str, List[Tuple[str, float]]]],
    full_text: str,
    warnings: List[str],
) -> None:
    """Convert explicit P2O5 and K2O readings to elemental P and K when warranted."""
    row_texts = [r_text for r_text, _ in rows_with_tokens]

    p_val = parsed.get("phosphorus_kg_ha")
    if p_val is not None and p_val > 20.0:
        p_oxide_context = any(
            re.search(r"(?:p\s*_?\s*2\s*o\s*_?\s*5|phosphor\w*\s*\(\s*p2o5\s*\))", ctx, flags=re.IGNORECASE)
            for ctx in row_texts + [full_text]
        )
        if p_oxide_context:
            converted_p = round(p_val / P2O5_TO_P_FACTOR, 2)
            low, high = AGRONOMIC_BOUNDS["phosphorus_kg_ha"]
            if low <= converted_p <= high:
                parsed["phosphorus_kg_ha"] = converted_p
                warnings.append(
                    f"Converted P2O5 ({p_val:.2f}) -> elemental P ({converted_p:.2f}) using /{P2O5_TO_P_FACTOR}."
                )

    k_val = parsed.get("potassium_kg_ha")
    if k_val is not None and k_val > 60.0:
        k_oxide_context = any(
            re.search(r"(?:k\s*_?\s*2\s*o|potass\w*\s*\(\s*k2o\s*\))", ctx, flags=re.IGNORECASE)
            for ctx in row_texts + [full_text]
        )
        if k_oxide_context:
            converted_k = round(k_val / K2O_TO_K_FACTOR, 2)
            low, high = AGRONOMIC_BOUNDS["potassium_kg_ha"]
            if low <= converted_k <= high:
                parsed["potassium_kg_ha"] = converted_k
                warnings.append(
                    f"Converted K2O ({k_val:.2f}) -> elemental K ({converted_k:.2f}) using /{K2O_TO_K_FACTOR}."
                )


def _parse_fields(
    rows_with_tokens: List[Tuple[str, List[Tuple[str, float]]]], full_text: str
) -> Tuple[Dict[str, Optional[float]], List[float]]:
    parsed: Dict[str, Optional[float]] = {k: None for k in AGRONOMIC_BOUNDS}
    core_value_confs: List[float] = []
    core_keys = {"nitrogen_kg_ha", "phosphorus_kg_ha", "potassium_kg_ha", "ph"}

    for row_text, tokens in rows_with_tokens:
        row_mean_conf = sum(c for _, c in tokens) / len(tokens) if tokens else 0.0
        for key, label_pat in LABEL_PATTERNS.items():
            if parsed[key] is not None:
                continue
            m = re.search(label_pat, row_text, flags=re.IGNORECASE)
            if m:
                tail = row_text[m.end():]
                extracted = _extract_value_from_segment(tail, AGRONOMIC_BOUNDS[key])
                if extracted is not None:
                    val, raw_num = extracted
                    parsed[key] = val
                    if key in core_keys:
                        core_value_confs.append(_lookup_token_conf(raw_num, tokens, row_mean_conf))

    for key, label_pat in LABEL_PATTERNS.items():
        if parsed[key] is not None:
            continue
        m = re.search(label_pat, full_text, flags=re.IGNORECASE)
        if m:
            tail = full_text[m.end(): m.end() + 50]
            extracted = _extract_value_from_segment(tail, AGRONOMIC_BOUNDS[key])
            if extracted is not None:
                parsed[key] = extracted[0]

    return parsed, core_value_confs


def extract_soil_profile(image_bytes: bytes, debug: bool = False) -> SoilProfile:
    """Extract SoilProfile matching frozen src/contracts/schemas.py from SHC image or PDF bytes."""
    processed_img = preprocess_shc_image(image_bytes)
    reader = _get_reader()
    results = reader.readtext(processed_img, detail=1)

    warnings: List[str] = []
    if not results:
        warnings.append("No OCR text detected; populated default soil values for manual review.")
        return SoilProfile(
            nitrogen_kg_ha=FALLBACK_DEFAULTS["nitrogen_kg_ha"],
            phosphorus_kg_ha=FALLBACK_DEFAULTS["phosphorus_kg_ha"],
            potassium_kg_ha=FALLBACK_DEFAULTS["potassium_kg_ha"],
            ph=FALLBACK_DEFAULTS["ph"],
            source="hybrid",
            ocr_confidence=0.0,
            needs_manual_review=True,
            raw_ocr_warnings=warnings,
        )

    rows_with_tokens = _group_into_rows(results)
    full_text = " ".join(r[0] for r in rows_with_tokens)

    if debug:
        print("\n--- Detected OCR Rows ---")
        for idx, (r_text, tokens) in enumerate(rows_with_tokens, 1):
            r_conf = sum(c for _, c in tokens) / len(tokens) if tokens else 0.0
            print(f"Row {idx:02d} (conf={r_conf:.2f}): {r_text}")
        print("-------------------------\n")

    parsed, value_confs = _parse_fields(rows_with_tokens, full_text)
    _apply_oxide_conversion(parsed, rows_with_tokens, full_text, warnings)

    missing_core = False
    for field_name, default_val in FALLBACK_DEFAULTS.items():
        if parsed[field_name] is None:
            parsed[field_name] = default_val
            missing_core = True
            warnings.append(f"Could not parse '{field_name}' from card; defaulted to {default_val}.")

    overall_conf = sum(float(conf) for _, _, conf in results) / len(results)
    effective_conf = (sum(value_confs) / len(value_confs)) if value_confs else overall_conf
    effective_conf = round(min(max(effective_conf, 0.0), 1.0), 4)

    if effective_conf < 0.75:
        warnings.append(f"Low OCR confidence ({effective_conf:.2f} < 0.75); please verify sliders.")

    needs_review = (effective_conf < 0.75) or missing_core

    return SoilProfile(
        nitrogen_kg_ha=parsed["nitrogen_kg_ha"],
        phosphorus_kg_ha=parsed["phosphorus_kg_ha"],
        potassium_kg_ha=parsed["potassium_kg_ha"],
        ph=parsed["ph"],
        organic_carbon_pct=parsed["organic_carbon_pct"],
        ec_ds_m=parsed["ec_ds_m"],
        source="hybrid" if missing_core else "ocr",
        ocr_confidence=effective_conf,
        needs_manual_review=needs_review,
        raw_ocr_warnings=warnings,
    )

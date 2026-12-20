import cv2
import numpy as np
from src.tier1_ocr.extractor import extract_soil_profile


def make_synthetic_shc_bytes() -> bytes:
    rng = np.random.default_rng(42)
    img = rng.integers(230, 248, size=(420, 720, 3), dtype=np.uint8)

    lines = [
        "SOIL HEALTH CARD - LATUR DISTRICT",
        "Available Nitrogen (N): 245.0 kg/ha",
        "Available Phosphorus (P): 18.5 kg/ha",
        "Available Potassium (K): 310.0 kg/ha",
        "Soil pH: 7.4",
    ]
    y = 70
    for idx, text in enumerate(lines):
        scale = 0.85 if idx == 0 else 0.75
        thickness = 2 if idx == 0 else 1
        cv2.putText(img, text, (45, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (25, 25, 25), thickness, cv2.LINE_AA)
        y += 68

    h, w = img.shape[:2]
    rot = cv2.getRotationMatrix2D((w // 2, h // 2), 4.0, 1.0)
    tilted = cv2.warpAffine(img, rot, (w, h), borderMode=cv2.BORDER_REPLICATE)

    ok, buf = cv2.imencode(".png", tilted)
    assert ok, "Failed to encode synthetic card"
    return buf.tobytes()


if __name__ == "__main__":
    profile = extract_soil_profile(make_synthetic_shc_bytes())
    print("Extracted SoilProfile:", profile.model_dump())

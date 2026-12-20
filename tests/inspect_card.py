import sys
from pathlib import Path
from src.tier1_ocr.extractor import extract_soil_profile

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m tests.inspect_card <path_to_shc_image_or_pdf>")
        sys.exit(1)

    card_path = Path(sys.argv[1])
    profile = extract_soil_profile(card_path.read_bytes(), debug=True)
    print("Extracted SoilProfile:", profile.model_dump())

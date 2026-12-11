import csv
from pathlib import Path

# Locate the dataset
BASE_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = BASE_DIR / "data" / "raw" / "icar_semi_arid_crops.csv"

REQUIRED_COLUMNS = ["N", "P", "K", "ph", "crop_id"]

VALID_CROPS = {
    "bajra", "jowar", "moong", "urad",
    "tur", "soybean", "cotton", "sugarcane"
}

def validate_dataset():
    if not CSV_FILE.exists():
        print("ERROR: Dataset file not found.")
        return

    with open(CSV_FILE, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != REQUIRED_COLUMNS:
            print("ERROR: Column names or order are incorrect.")
            print("Expected:", REQUIRED_COLUMNS)
            print("Found:", reader.fieldnames)
            return

        rows = list(reader)

    print("Total records:", len(rows))

    if not rows:
        print("WARNING: Dataset contains only headers. No records to validate.")
        return

    errors = []
    crop_counts = {crop: 0 for crop in VALID_CROPS}

    for row_number, row in enumerate(rows, start=2):
        for column in REQUIRED_COLUMNS:
            if not row[column] or not row[column].strip():
                errors.append(f"Row {row_number}: Missing {column}")

        crop = row["crop_id"].strip()

        if crop not in VALID_CROPS:
            errors.append(f"Row {row_number}: Invalid crop_id: {crop}")
        else:
            crop_counts[crop] += 1

        for column in ["N", "P", "K", "ph"]:
            try:
                value = float(row[column])

                if value < 0:
                    errors.append(
                        f"Row {row_number}: Negative value in {column}"
                    )

                if column == "ph" and value > 14:
                    errors.append(
                        f"Row {row_number}: Invalid pH value"
                    )

            except (ValueError, TypeError):
                errors.append(
                    f"Row {row_number}: Non-numeric value in {column}"
                )

    print("\nCrop-wise record counts:")
    for crop, count in crop_counts.items():
        print(f"{crop}: {count}")

    if errors:
        print("\nValidation FAILED:")
        for error in errors:
            print(error)
    else:
        print("\nValidation PASSED!")

if __name__ == "__main__":
    validate_dataset()

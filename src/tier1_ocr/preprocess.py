import cv2
import numpy as np
import pymupdf


def _deskew(gray: np.ndarray) -> np.ndarray:
    """Estimate document tilt from dilated horizontal text lines, ignoring background noise."""
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 3))
    dilated = cv2.dilate(thresh, kernel, iterations=1)

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    angles = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w > 80 and w > h * 3:
            rect = cv2.minAreaRect(cnt)
            ang = rect[-1]
            if ang < -45.0:
                ang = 90.0 + ang
            elif ang > 45.0:
                ang = ang - 90.0
            if abs(ang) <= 15.0:
                angles.append(ang)

    if not angles:
        return gray

    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.5:
        return gray

    h, w = gray.shape[:2]
    rot_mat = cv2.getRotationMatrix2D((w // 2, h // 2), median_angle, 1.0)
    return cv2.warpAffine(
        gray,
        rot_mat,
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _decode_to_grayscale(file_bytes: bytes) -> np.ndarray:
    """Decode either a PDF (page 1 at 250 DPI) or standard image bytes to grayscale."""
    if file_bytes.lstrip().startswith(b"%PDF"):
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        if len(doc) == 0:
            raise ValueError("Empty PDF: no pages found in Soil Health Card document.")
        pix = doc[0].get_pixmap(dpi=250, colorspace=pymupdf.csGRAY)
        return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy()

    buffer = np.frombuffer(file_bytes, dtype=np.uint8)
    img = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Invalid file bytes: unable to decode Soil Health Card image or PDF.")
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def preprocess_shc_image(image_bytes: bytes) -> np.ndarray:
    """Sanitize raw Soil Health Card bytes (image or PDF) into a high-contrast grayscale array."""
    gray = _decode_to_grayscale(image_bytes)

    h, w = gray.shape[:2]
    if max(h, w) < 1200:
        scale = 1200.0 / max(h, w)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    deskewed = _deskew(gray)
    denoised = cv2.bilateralFilter(deskewed, d=5, sigmaColor=50, sigmaSpace=50)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(denoised)

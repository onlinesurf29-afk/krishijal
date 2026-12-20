"""Schema-compatible Marathi audio and IVR artifacts for the Tier 4 UI."""
from __future__ import annotations

from functools import lru_cache
import hashlib
from pathlib import Path
import tempfile

from src.contracts.schemas import CropRecommendationCard, LocationContext, VernacularArtifacts


def _build_text(rec_cards: list[CropRecommendationCard], elim_cards: list[CropRecommendationCard], location: LocationContext) -> str:
    if rec_cards:
        first = rec_cards[0]
        text = first.decision_explanation_mr.strip()
        if first.recommended_intercrop:
            pair = f"{first.crop_name_mr} आणि {first.recommended_intercrop.companion_name_mr} ({first.recommended_intercrop.row_ratio})"
            if pair not in text:
                text = f"{pair} हा आंतरपीक पर्याय विचारात घ्या. " + text
    elif elim_cards:
        first = elim_cards[0]
        text = first.decision_explanation_mr.strip()
    else:
        text = "सध्या पीक सल्ला उपलब्ध नाही."
    return text


@lru_cache(maxsize=16)
def synthesize_marathi_audio(text: str) -> str | None:
    """Write a cached Marathi MP3 and return its path; fail cleanly offline."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]
    audio_dir = Path(tempfile.gettempdir()) / "krishijal_audio"
    audio_path = audio_dir / f"{digest}.mp3"
    if audio_path.exists() and audio_path.stat().st_size:
        return str(audio_path)
    try:
        from gtts import gTTS
        audio_dir.mkdir(parents=True, exist_ok=True)
        gTTS(text=text, lang="mr", slow=False, timeout=4).save(str(audio_path))
        return str(audio_path) if audio_path.exists() and audio_path.stat().st_size else None
    except Exception:
        audio_path.unlink(missing_ok=True)
        return None


def _ivr_script(rec_cards: list[CropRecommendationCard], location: LocationContext) -> list[str]:
    district = location.district
    mode = getattr(location.irrigation_mode, "value", location.irrigation_mode)
    mode_line = "एक संरक्षक पाणी उपलब्ध असल्याचे नोंदवले आहे." if mode == "protective_1_irrigation" else "तुमची शेती पावसावर अवलंबून असल्याचे नोंदवले आहे."
    crop_line = "पिकाचा सल्ला ऐका आणि पेरणीपूर्वी स्थानिक परिस्थिती तपासा."
    if rec_cards:
        first = rec_cards[0]
        crop_line = f"{first.crop_name_mr} पिकाचा सल्ला विचारात घ्या. {first.decision_explanation_mr}"
    return [
        f"नमस्कार, कृषी-जल मध्ये आपले स्वागत आहे. {district} जिल्हा निवडला आहे.",
        crop_line,
        f"{mode_line} पावसाचा अंदाज आणि जमिनीतील ओलावा तपासा.",
        "जिल्हा शोधण्यासाठी सहा अंकी पिन कोड द्या.",
    ]


def build_vernacular_artifacts(
    rec_cards: list[CropRecommendationCard],
    elim_cards: list[CropRecommendationCard],
    location: LocationContext,
    generate_audio: bool = True,
) -> VernacularArtifacts:
    """Create the frozen VernacularArtifacts contract from portfolio cards."""
    text = _build_text(rec_cards or [], elim_cards or [], location)
    audio_path = synthesize_marathi_audio(text) if generate_audio else None
    return VernacularArtifacts(
        summary_text_mr=text,
        audio_file_path=audio_path,
        ivr_menu_script_mr=_ivr_script(rec_cards or [], location),
    )

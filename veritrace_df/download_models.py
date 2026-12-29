"""One-command pretrained AI model downloader for VeriTrace DF."""

from __future__ import annotations

from typing import List

from .engines.audio_aasist import AASIST_WEIGHTS_PATH, HF_AUDIO_MODEL_ID
from .engines.visual_detector import VISUAL_MODEL_IDS


def main() -> None:
    from transformers import (
        AutoFeatureExtractor,
        AutoImageProcessor,
        AutoModelForAudioClassification,
        AutoModelForImageClassification,
    )

    print("=== VeriTrace DF Model Downloader ===")
    print(f"[AASIST-L] Local weights present: {AASIST_WEIGHTS_PATH.is_file()} ({AASIST_WEIGHTS_PATH})")

    print(f"\n[Audio] Downloading {HF_AUDIO_MODEL_ID} ...")
    try:
        AutoFeatureExtractor.from_pretrained(HF_AUDIO_MODEL_ID)
        AutoModelForAudioClassification.from_pretrained(HF_AUDIO_MODEL_ID)
        print(f"  OK: {HF_AUDIO_MODEL_ID}")
    except Exception as exc:
        print(f"  WARN: {HF_AUDIO_MODEL_ID} failed -> {exc}")

    failed: List[str] = []
    for mid in VISUAL_MODEL_IDS:
        print(f"\n[Visual] Downloading {mid} ...")
        try:
            AutoImageProcessor.from_pretrained(mid)
            AutoModelForImageClassification.from_pretrained(mid)
            print(f"  OK: {mid}")
        except Exception as exc:
            print(f"  WARN: {mid} failed -> {exc}")
            failed.append(mid)

    print("\n=== Download complete ===")
    if failed:
        print(f"Skipped/failed models ({len(failed)}): {failed}")


if __name__ == "__main__":
    main()

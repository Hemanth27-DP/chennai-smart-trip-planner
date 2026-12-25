"""Record narration once per place and language, then store it: python -m scripts.generate_audio

Reads the scripts already loaded from data/cities/*/guide.json. A recording is skipped when it exists; editing a
script and re-seeding clears the old one. Needs AZURE_SPEECH_KEY and AZURE_SPEECH_REGION in .env."""
import argparse
import hashlib
import sys
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.base import TtsClient
from app.clients.factory import tts_client
from app.config import get_settings
from app.db import SessionLocal
from app.models import POI, PlaceAudio, utcnow
from app.services.audio import AudioStore, audio_store


def generate(db: Session, tts: TtsClient, store: AudioStore) -> tuple[int, int]:
    """Return (recorded, failed). Each success is saved at once, so a re-run picks up where it stopped."""
    rows = db.execute(select(PlaceAudio, POI.slug).join(POI, POI.id == PlaceAudio.poi_id)
                      .where(PlaceAudio.blob_url.is_(None)).order_by(PlaceAudio.id)).all()
    recorded = failed = 0
    for row, slug in rows:
        version = hashlib.sha256(row.script_text.encode()).hexdigest()[:10]
        try:
            data = tts.synthesize(row.script_text, row.language)
            row.blob_url = store.save(f"{slug}-{row.language}-{version}.{tts.extension}", data, tts.content_type)
        except Exception as e:  # one bad script or a network blip should not lose the rest
            db.rollback()
            failed += 1
            print(f"  failed {slug} [{row.language}]: {type(e).__name__}")
            continue
        row.generated_at = utcnow()
        db.commit()
        recorded += 1
        print(f"  recorded {slug} [{row.language}]")
    return recorded, failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-silent-test-audio", action="store_true",
                        help="store one second of silence per script, to try the pipeline without a key (dev only)")
    args = parser.parse_args(argv)
    tts = tts_client()
    if tts.source == "fixture" and (not args.allow_silent_test_audio or get_settings().app_env == "prod"):
        print("Nothing recorded: no speech service is set up.\n"
              "Fill in AZURE_SPEECH_KEY and AZURE_SPEECH_REGION in .env, then run this again.")
        return 1
    start = time.monotonic()
    with SessionLocal() as db:
        recorded, failed = generate(db, tts, audio_store())
    print(f"Recorded {recorded}, failed {failed}, in {time.monotonic() - start:.1f} s.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

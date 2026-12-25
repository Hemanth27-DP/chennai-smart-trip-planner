"""Place Guide content. A tab appears only when there is something to show, or a reason that is about the place."""
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clients.factory import places_client
from ..config import get_settings
from ..models import POI, PlaceAudio
from ..schemas import AudioTrack, GuideEmbed, GuideListen, GuideOut, GuidePhotos, PhotoOut, PlaceOut

LANGUAGES = {"en": "English", "ta": "தமிழ்", "hi": "हिन्दी"}
STREET_VIEW = "https://www.google.com/maps/embed/v1/streetview"


def street_view(poi: POI) -> GuideEmbed | None:
    key = get_settings().google_maps_browser_key
    if not key:
        return None
    if poi.street_view_ok is False:
        return GuideEmbed(embed_url=None, reason="360° view isn't available for this place. Showing photos instead.")
    if poi.street_view_ok is None:
        return GuideEmbed(embed_url=None, reason="We haven't checked yet whether this place has a 360° view.")
    query = urlencode({"key": key, "location": f"{poi.lat},{poi.lng}", "source": "outdoor"})
    return GuideEmbed(embed_url=f"{STREET_VIEW}?{query}", reason=None)


def video(poi: POI) -> GuideEmbed | None:
    if not poi.youtube_embed_id:
        return None
    return GuideEmbed(embed_url=f"https://www.youtube-nocookie.com/embed/{poi.youtube_embed_id}", reason=None)


def listen(db: Session, poi: POI) -> GuideListen | None:
    rows = db.scalars(select(PlaceAudio).where(PlaceAudio.poi_id == poi.id, PlaceAudio.blob_url.is_not(None))).all()
    rows = sorted((r for r in rows if r.language in LANGUAGES), key=lambda r: list(LANGUAGES).index(r.language))
    tracks = [AudioTrack(language=r.language, language_label=LANGUAGES[r.language], url=r.blob_url,
                         script_text=r.script_text, script_source=r.script_source) for r in rows]
    return GuideListen(tracks=tracks) if tracks else None


def guide(db: Session, poi: POI) -> GuideOut:
    client = places_client(db)
    photos = [PhotoOut.model_validate(p) for p in client.photos(poi) or poi.photo_refs]
    if photos:
        reason = None
    elif client.source == "fixture":
        reason = "We don't have a photo of this place yet."
    else:
        reason = "There are no photos to show for this place right now."
    text, source = poi.description_text, poi.description_source
    if not text:
        text = client.facts(poi).editorial_summary
        source = "Google Maps" if text else None
    on = get_settings().feature_video_listen
    hours = client.facts(poi).opening_hours or poi.opening_hours
    return GuideOut(place=PlaceOut.model_validate(poi), opening_hours=hours, description=text, description_source=source,
                    photos=GuidePhotos(items=photos, reason=reason), street_view=street_view(poi),
                    video=video(poi) if on else None, listen=listen(db, poi) if on else None)

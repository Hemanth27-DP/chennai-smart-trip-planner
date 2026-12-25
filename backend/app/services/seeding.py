"""Load every folder in data/cities into the database. Safe to re-run: rows are matched and updated."""
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import BACKEND, get_settings
from ..models import POI, City, Hotel, LocalRate, PlaceAudio, TransportOption

DATA = BACKEND / "data" / "cities"
MARKED = ["name", "category", "area", "lat", "lng", "rating", "opening_hours", "visit_min", "visit_max", "entry_fee"]
PLAIN = ["place_id", "description_text", "description_source", "street_view_ok", "youtube_embed_id"]


def _read(folder: Path, name: str) -> dict:
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))


def _upsert(db: Session, model, match: dict, values: dict):
    row = db.scalar(select(model).filter_by(**match))
    if row is None:
        row = model(**match)
        db.add(row)
    for k, v in values.items():
        setattr(row, k, v)
    db.flush()
    return row


def _without(d: dict, *keys: str) -> dict:
    return {k: v for k, v in d.items() if k not in keys}


def _photos(folder: Path) -> dict[str, list[dict]]:
    """Photos are optional for a city. Each keeps its credit next to its address."""
    if not (folder / "photos.json").exists():
        return {}
    base = f"/media/cities/{folder.name}/photos"
    return {slug: [{"url": f"{base}/{p['file']}.webp", "thumb_url": f"{base}/{p['file']}-small.webp",
                    "caption": p["caption"], "author": p["author"], "author_url": p["source_url"],
                    "source": "Wikimedia Commons", "licence": p["licence"], "licence_url": p["licence_url"]} for p in photos]
            for slug, photos in _read(folder, "photos")["photos"].items()}


def seed_city(db: Session, folder: Path) -> City:
    transport = _read(folder, "transport")["origins"]
    city = _upsert(db, City, {"slug": folder.name}, _without(_read(folder, "city"), "slug", "status", "_note")
                   | {"origins": [{"name": o["name"], "codes": o["codes"]} for o in transport]})
    photos = _photos(folder)
    for p in _read(folder, "pois")["pois"]:
        values = {f: p[f]["value"] for f in MARKED} | {f: p[f] for f in PLAIN}
        values["photo_refs"] = photos.get(p["slug"], [])
        values["verified"] = all(p[f]["status"] == "verified" for f in MARKED)
        _upsert(db, POI, {"slug": p["slug"]}, values | {"city_id": city.id})
    for h in _read(folder, "hotels")["hotels"]:
        _upsert(db, Hotel, {"city_id": city.id, "name": h["name"]}, _without(h, "name", "status"))
    for o in transport:
        for t in o["options"]:
            key = {k: t[k] for k in ("mode", "direction", "dep")} | {"city_id": city.id, "origin": o["name"]}
            _upsert(db, TransportOption, key, _without(t, "mode", "direction", "dep", "status"))
    for r in _read(folder, "local_rates")["rates"]:
        _upsert(db, LocalRate, {"city_id": city.id, "mode": r["mode"]}, _without(r, "mode", "status"))
    for slug, guide in _read(folder, "guide")["places"].items():
        poi = db.scalar(select(POI).filter_by(slug=slug))
        video = guide.get("youtube_embed_id")
        if video and (video["status"] == "verified" or get_settings().app_env != "prod"):
            poi.youtube_embed_id = video["value"]  # an unwatched video may refuse to embed, so never in production
        for lang, s in guide.get("scripts", {}).items():
            row = db.scalar(select(PlaceAudio).filter_by(poi_id=poi.id, language=lang))
            if row and row.script_text != s["text"]:  # the old recording no longer matches the script
                row.blob_url = row.generated_at = None
            _upsert(db, PlaceAudio, {"poi_id": poi.id, "language": lang},
                    {"script_text": s["text"], "script_source": s["source"], "verified": s["status"] == "verified"})
    return city


def seed_all(db: Session, data: Path = DATA) -> list[str]:
    done = [seed_city(db, f).slug for f in sorted(data.iterdir()) if (f / "city.json").exists()]
    db.commit()
    return done

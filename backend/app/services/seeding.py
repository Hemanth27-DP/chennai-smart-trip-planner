"""Load every folder in data/cities into the database. Safe to re-run: rows are matched and updated."""
import hashlib
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import BACKEND, get_settings
from ..models import POI, City, Hotel, LocalRate, PlaceAudio, Plan, SeedState, TransportOption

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


def _clips(folder: Path) -> dict[str, dict]:
    """Short videos are optional too, and are credited like the photos."""
    if not (folder / "clips.json").exists():
        return {}
    return {slug: {"kind": "file", "src": f"/media/cities/{folder.name}/clips/{c['file']}.mp4", "title": c["title"],
                   "author": c["author"], "source": "Wikimedia Commons", "source_url": c["source_url"],
                   "licence": c["licence"], "licence_url": c["licence_url"]}
            for slug, c in _read(folder, "clips")["clips"].items()}


def _transport(db: Session, city: City, origins: list[dict]) -> None:
    """Thousands of rows, so compare with what is stored in one go. Services no longer listed go, unless a plan uses them."""
    old = {(t.origin, t.mode, t.direction, t.dep): t for t in db.scalars(select(TransportOption).filter_by(city_id=city.id))}
    for o in origins:
        for t in o["options"]:
            values = {"name": "", "source": "sample"} | _without(t, "status")
            row = old.pop((o["name"], t["mode"], t["direction"], t["dep"]), None)
            if row is None:
                db.add(TransportOption(city_id=city.id, origin=o["name"], **values))
                continue
            for k, v in values.items():
                setattr(row, k, v)
    used = set(db.scalars(select(Plan.outbound_option_id))) | set(db.scalars(select(Plan.return_option_id)))
    for row in old.values():
        if row.id not in used:
            db.delete(row)
    db.flush()


def seed_city(db: Session, folder: Path) -> City:
    transport = _read(folder, "transport")["origins"]
    city = _upsert(db, City, {"slug": folder.name}, _without(_read(folder, "city"), "slug", "status", "_note")
                   | {"origins": [{"name": o["name"], "state": o["state"], "codes": o["codes"]} for o in transport]})
    photos, clips = _photos(folder), _clips(folder)
    for p in _read(folder, "pois")["pois"]:
        values = {f: p[f]["value"] for f in MARKED} | {f: p[f] for f in PLAIN}
        values["photo_refs"] = photos.get(p["slug"], [])
        values["clip_ref"] = clips.get(p["slug"])
        values["verified"] = all(p[f]["status"] == "verified" for f in MARKED)
        _upsert(db, POI, {"slug": p["slug"]}, values | {"city_id": city.id})
    for h in _read(folder, "hotels")["hotels"]:
        _upsert(db, Hotel, {"city_id": city.id, "name": h["name"]}, _without(h, "name", "status"))
    _transport(db, city, transport)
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
    db.merge(SeedState(id=1, digest=fingerprint(data)))
    db.commit()
    return done


def fingerprint(data: Path = DATA) -> str:
    """Changes when any data file, or this code, changes."""
    h = hashlib.sha256(Path(__file__).read_bytes())
    for f in sorted(data.glob("*/*.json")):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def seed_if_changed(db: Session) -> None:
    state = db.get(SeedState, 1)
    if state is None or state.digest != fingerprint():
        seed_all(db)

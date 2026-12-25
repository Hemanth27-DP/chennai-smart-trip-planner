import re
import shutil
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.clients.base import Photo, PlaceFacts
from app.clients.fixtures import FixtureTtsClient
from app.clients.live import LiveTtsClient
from app.config import BACKEND, get_settings
from app.models import POI, PlaceAudio
from app.services import guide as guide_service
from app.services.audio import AzureAudioStore, LocalAudioStore
from app.services.seeding import DATA, seed_city
from scripts import check_street_view, fetch_wikipedia, generate_audio
from scripts.datafiles import load, render


@pytest.fixture
def poi(db):
    return db.query(POI).filter_by(slug="marina-beach").one()


def read(client, auth, poi):
    r = client.get(f"/api/places/{poi.id}/guide", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def test_without_keys_or_content_every_tab_explains_itself(client, auth, db, poi):
    poi.youtube_embed_id = poi.description_text = None
    poi.photo_refs = []
    db.query(PlaceAudio).delete()
    db.commit()
    g = read(client, auth, poi)
    assert g["photos"]["items"] == [] and g["photos"]["reason"]
    assert g["street_view"]["embed_url"] is None and g["street_view"]["reason"]
    assert g["video"]["embed_url"] is None and g["video"]["reason"]
    assert g["listen"]["tracks"] == [] and g["listen"]["reason"]
    assert g["description"] is None and g["description_source"] is None
    assert client.get("/api/places/99999/guide", headers=auth).status_code == 404
    assert client.get(f"/api/places/{poi.id}/guide").status_code == 401


def test_seeded_photos_are_served_with_their_credit(client, auth, poi):
    for p in client.get("/api/places").json():
        if p["photo"] is None:
            continue
        assert p["photo"]["author"] and p["photo"]["licence"] and p["photo"]["author_url"].startswith("https://commons.")
        assert client.get(p["photo"]["url"]).headers["content-type"] == "image/webp"
        assert client.get(p["photo"]["thumb_url"]).status_code == 200
    photos = read(client, auth, poi)["photos"]
    assert len(photos["items"]) == 2 and photos["reason"] is None and photos["items"][0]["caption"]


def test_street_view_only_embeds_when_checked(client, auth, db, poi, monkeypatch):
    reasons = {read(client, auth, poi)["street_view"]["reason"]}
    monkeypatch.setattr(get_settings(), "google_maps_browser_key", "browser-key")
    for value in (None, False):
        poi.street_view_ok = value
        db.commit()
        sv = read(client, auth, poi)["street_view"]
        assert sv["embed_url"] is None
        reasons.add(sv["reason"])
    assert len(reasons) == 3
    poi.street_view_ok = True
    db.commit()
    url = urlparse(read(client, auth, poi)["street_view"]["embed_url"])
    assert url.path == "/maps/embed/v1/streetview"
    assert parse_qs(url.query) | {} == {"key": ["browser-key"], "location": [f"{poi.lat},{poi.lng}"], "source": ["outdoor"]}


def test_server_key_never_reaches_the_browser(client, auth, db, poi, monkeypatch):
    class Live:
        source = "google"

        def facts(self, p):
            return PlaceFacts(editorial_summary="A long city beach.")

        def photos(self, p, limit=6):
            return [Photo("https://lh3.example/1", "Ravi", None, "Google Maps")]
    monkeypatch.setattr(get_settings(), "google_maps_server_key", "SERVER-SECRET")
    monkeypatch.setattr(guide_service, "places_client", lambda db: Live())
    poi.description_text = None
    db.commit()
    g = read(client, auth, poi)
    assert (g["description"], g["description_source"]) == ("A long city beach.", "Google Maps")
    assert g["photos"]["items"][0]["author"] == "Ravi" and g["photos"]["reason"] is None
    assert "SERVER-SECRET" not in str(g) and "SERVER-SECRET" not in client.get("/api/meta").text


def test_feature_flag_hides_video_and_listen(client, auth, poi, monkeypatch):
    monkeypatch.setattr(get_settings(), "feature_video_listen", False)
    g = read(client, auth, poi)
    assert g["video"] is None and g["listen"] is None


def add_script(db, poi, text="Hello.", language="en"):
    db.query(PlaceAudio).delete()
    db.add(PlaceAudio(poi_id=poi.id, language=language, script_text=text, script_source="Owner"))
    db.commit()


def test_audio_is_recorded_once_and_then_served(client, auth, db, poi):
    add_script(db, poi)
    assert read(client, auth, poi)["listen"]["tracks"] == []  # a script alone is not a recording
    store = LocalAudioStore(get_settings().audio_dir)
    assert generate_audio.generate(db, FixtureTtsClient(), store) == (1, 0)
    assert generate_audio.generate(db, FixtureTtsClient(), store) == (0, 0)
    track = read(client, auth, poi)["listen"]["tracks"][0]
    assert (track["language"], track["script_text"]) == ("en", "Hello.")
    r = client.get(track["url"])
    assert r.status_code == 200 and r.content[:4] == b"RIFF"


def test_one_failed_recording_does_not_stop_the_rest(db, poi, tmp_path):
    add_script(db, poi)
    db.add(PlaceAudio(poi_id=poi.id, language="ta", script_text="x", script_source="Owner"))
    db.commit()

    class Flaky(FixtureTtsClient):
        def synthesize(self, text, language):
            if language == "en":
                raise httpx.ConnectError("down")
            return super().synthesize(text, language)
    assert generate_audio.generate(db, Flaky(), LocalAudioStore(tmp_path)) == (1, 1)


def test_silence_is_not_published_as_narration(db, poi, capsys):
    add_script(db, poi)
    assert generate_audio.main([]) == 1
    assert "AZURE_SPEECH_KEY" in capsys.readouterr().out
    db.expire_all()
    assert db.query(PlaceAudio).one().blob_url is None
    assert generate_audio.main(["--allow-silent-test-audio"]) == 0


def test_no_web_request_can_reach_tts(client, auth, db, poi, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("TTS called from a web request")
    monkeypatch.setattr(FixtureTtsClient, "synthesize", boom)
    monkeypatch.setattr(LiveTtsClient, "synthesize", boom)
    add_script(db, poi)
    read(client, auth, poi)
    for f in (BACKEND / "app").rglob("*.py"):
        if f.parent.name != "clients":
            assert not re.search(r"tts_client|synthesize", f.read_text(encoding="utf-8")), f


def test_azure_store_uploads_with_the_right_type():
    seen = {}

    class Container:
        def upload_blob(self, name, data, overwrite, content_settings):
            seen.update(name=name, type=content_settings.content_type)
            return SimpleNamespace(url=f"https://acct.blob.example/{name}")
    service = SimpleNamespace(get_container_client=lambda name: Container())
    assert AzureAudioStore("", "c", service).save("a.mp3", b"x", "audio/mpeg") == "https://acct.blob.example/a.mp3"
    assert seen == {"name": "a.mp3", "type": "audio/mpeg"}


@pytest.fixture
def folder(tmp_path):
    return shutil.copytree(DATA / "chennai", tmp_path / "chennai")


def test_data_files_survive_a_rewrite():
    import json
    for f in (DATA / "chennai").glob("*.json"):
        assert json.loads(render(load(f))) == load(f)


def test_street_view_check_updates_the_data_file(folder):
    def handle(req):
        north = float(req.url.params["location"].split(",")[0]) > 13
        return httpx.Response(200, json={"status": "OK" if north else "ZERO_RESULTS"})
    found = check_street_view.check(folder, "k", httpx.Client(transport=httpx.MockTransport(handle)))
    rows = {p["slug"]: p["street_view_ok"] for p in load(folder / "pois.json")["pois"]}
    assert rows == found and rows["marina-beach"] is True and rows["shore-temple"] is False
    denied = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"status": "REQUEST_DENIED"})))
    with pytest.raises(SystemExit):
        check_street_view.check(folder, "k", denied)


def test_wikipedia_text_is_copied_word_for_word(folder, db):
    def handle(req):
        lang, q = req.url.host.split(".")[0], req.url.params
        pages = []
        for title in q["titles"].split("|"):
            page = {"title": "Marina" if title == "Marina Beach" else title}
            if title == "Express Avenue":
                page["missing"] = True
            elif title == "St. Thomas Mount":
                page["pageprops"] = {"disambiguation": ""}
            elif "langlinks" in q["prop"]:
                if title == "Marina Beach" and q["lllang"] == "ta":
                    page["langlinks"] = [{"title": "மெரீனா"}]
            else:
                page["extract"] = f"{lang} text about {title}.\nSecond paragraph."
            pages.append(page)
        assert len(pages) <= 20
        return httpx.Response(200, json={"query": {
            "redirects": [{"from": "Marina Beach", "to": "Marina"}], "pages": pages}})
    # start from empty files, so this test does not depend on what has been fetched already
    from scripts.datafiles import save
    pois, guide = load(folder / "pois.json"), load(folder / "guide.json")
    for p in pois["pois"]:
        p["description_text"] = p["description_source"] = None
    save(folder / "pois.json", pois)
    save(folder / "guide.json", guide | {"places": {"shore-temple": {"scripts": {
        "en": {"text": "Mine", "source": "Owner", "status": "verified"}}}}})
    http = httpx.Client(transport=httpx.MockTransport(handle))
    missing = fetch_wikipedia.fetch(folder, http, refresh=True)
    scripts = load(folder / "guide.json")["places"]
    assert scripts["marina-beach"]["scripts"]["ta"]["text"] == "ta text about மெரீனா."
    assert "hi" not in scripts["marina-beach"]["scripts"]
    assert scripts["shore-temple"]["scripts"]["en"]["text"] == "Mine"
    assert scripts["marina-beach"]["scripts"]["en"]["status"] == "unverified"
    assert "st-thomas-mount" not in scripts and "express-avenue" not in scripts
    assert {"st-thomas-mount: no en article", "express-avenue: no en article"} <= set(missing)
    seed_city(db, folder)
    row = db.query(POI).filter_by(slug="marina-beach").one()
    assert row.description_text == "en text about Marina Beach." and "CC BY-SA" in row.description_source


def test_unverified_videos_are_never_seeded_in_production(db, monkeypatch):
    from app.config import get_settings
    from app.services.seeding import DATA, seed_city
    assert db.query(POI).filter(POI.youtube_embed_id.is_not(None)).count() > 0
    monkeypatch.setattr(get_settings(), "app_env", "prod")
    city = seed_city(db, DATA / "chennai")
    assert db.query(POI).filter(POI.city_id == city.id, POI.youtube_embed_id.is_not(None)).count() == 0

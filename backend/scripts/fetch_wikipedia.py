"""Copy place descriptions and narration scripts from Wikipedia: python -m scripts.fetch_wikipedia [--city chennai]

Takes the opening paragraph of each article word for word, with its link and licence, and marks it unverified. Titles
come from data/cities/<city>/wikipedia_titles.json (null = no suitable article). Tamil and Hindi use the linked article
in that language. Existing text is kept unless --refresh is given, and text marked verified is never replaced.
Afterwards run: python -m scripts.seed"""
import argparse
import sys
import time
from pathlib import Path
from urllib.parse import quote

import httpx

from scripts.datafiles import city_folder, load, save

LANGUAGES = ["en", "ta", "hi"]
BATCH = 20  # the most articles Wikipedia returns opening text for in one request


def query(http: httpx.Client, language: str, titles: list[str], **params) -> dict[str, dict]:
    """Pages by the title we asked for, following redirects. Missing and disambiguation pages are left out."""
    out = {}
    for i in range(0, len(titles), BATCH):
        batch = titles[i:i + BATCH]
        for attempt in range(5):
            r = http.get(f"https://{language}.wikipedia.org/w/api.php", params={
                "action": "query", "titles": "|".join(batch), "redirects": 1, "ppprop": "disambiguation",
                "format": "json", "formatversion": 2} | params)
            if r.status_code != 429:
                break
            wait = r.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 60) if wait.isdigit() else 5 * (attempt + 1))
        r.raise_for_status()
        q = r.json()["query"]
        moved = {m["from"]: m["to"] for m in [*q.get("normalized", []), *q.get("redirects", [])]}
        pages = {p["title"]: p for p in q["pages"] if not p.get("missing") and "pageprops" not in p}
        for title in batch:
            final = title
            for _ in range(3):  # normalised, then redirected
                final = moved.get(final, final)
            if final in pages:
                out[title] = pages[final]
    return out


def openings(http: httpx.Client, language: str, titles: list[str]) -> dict[str, tuple[str, str]]:
    """{title: (first paragraph, source)}"""
    pages = query(http, language, titles, prop="extracts|pageprops", exintro=1, explaintext=1, exlimit=BATCH)
    out = {}
    for asked, page in pages.items():
        text = (page.get("extract") or "").strip().split("\n")[0].strip()
        if text:
            url = f"https://{language}.wikipedia.org/wiki/{quote(page['title'].replace(' ', '_'), safe='(),')}"
            out[asked] = text, f"Wikipedia, CC BY-SA 4.0: {url}"
    return out


def linked_titles(http: httpx.Client, titles: list[str], language: str) -> dict[str, str]:
    pages = query(http, "en", titles, prop="langlinks|pageprops", lllang=language, lllimit="max")
    return {t: p["langlinks"][0]["title"] for t, p in pages.items() if p.get("langlinks")}


def fetch(folder: Path, http: httpx.Client, refresh: bool = False) -> list[str]:
    titles = {s: t for s, t in load(folder / "wikipedia_titles.json")["titles"].items() if t}
    pois, guide = load(folder / "pois.json"), load(folder / "guide.json")
    found: dict[str, dict[str, tuple[str, str]]] = {}
    for language in LANGUAGES:
        local = {t: t for t in titles.values()} if language == "en" else linked_titles(http, list(titles.values()), language)
        texts = openings(http, language, list(local.values()))
        found[language] = {t: texts[name] for t, name in local.items() if name in texts}
    missing = []
    for p in pois["pois"]:
        slug, title = p["slug"], titles.get(p["slug"])
        if not title:
            missing.append(f"{slug}: no title listed")
            continue
        scripts = guide["places"].get(slug, {}).get("scripts", {})
        for language in LANGUAGES:
            old = scripts.get(language)
            if old and (not refresh or old["status"] == "verified"):
                continue
            if title not in found[language]:
                missing.append(f"{slug}: no {language} article")
                continue
            text, source = found[language][title]
            scripts[language] = {"text": text, "source": source, "status": "unverified"}
        if scripts:
            guide["places"].setdefault(slug, {})["scripts"] = scripts
        if "en" in scripts and (refresh or not p["description_text"]):
            p["description_text"], p["description_source"] = scripts["en"]["text"], scripts["en"]["source"]
    save(folder / "pois.json", pois)
    save(folder / "guide.json", guide)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", default="chennai")
    parser.add_argument("--refresh", action="store_true", help="replace text that is still marked unverified")
    args = parser.parse_args()
    with httpx.Client(timeout=30, headers={"User-Agent": "trip-planner-prototype/1.0"}) as http:
        missing = fetch(city_folder(args.city), http, args.refresh)
    print("\n".join(missing) or "Every place has all three languages.")
    print("Check each text is about the right place, then run: python -m scripts.seed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Copy place descriptions and narration scripts from Wikipedia: python -m scripts.fetch_wikipedia [--city chennai]

Text is stored word for word, with its article link and licence, and marked unverified. Titles come from
data/cities/<city>/wikipedia_titles.json (null = no suitable article). Tamil and Hindi use the linked article in that
language. Existing text is kept unless --refresh is given, and text marked verified is never replaced.
Afterwards run: python -m scripts.seed"""
import argparse
import sys
from pathlib import Path
from urllib.parse import quote, unquote

import httpx

from scripts.datafiles import city_folder, load, save

LANGUAGES = ["en", "ta", "hi"]


def summary(http: httpx.Client, language: str, title: str) -> tuple[str, str] | None:
    """(text, source), or None when there is no article or it is a disambiguation page."""
    r = http.get(f"https://{language}.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'), safe='')}")
    if r.status_code == 404:
        return None
    r.raise_for_status()
    page = r.json()
    text = (page.get("extract") or "").strip()
    if page.get("type") != "standard" or not text:
        return None
    return text, f"Wikipedia, CC BY-SA 4.0: {unquote(page['content_urls']['desktop']['page'])}"


def linked_title(http: httpx.Client, title: str, language: str) -> str | None:
    r = http.get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "prop": "langlinks", "titles": title, "lllang": language, "redirects": 1,
        "format": "json", "formatversion": 2})
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", [])
    links = pages[0].get("langlinks", []) if pages else []
    return links[0]["title"] if links else None


def fetch(folder: Path, http: httpx.Client, refresh: bool = False) -> list[str]:
    titles = load(folder / "wikipedia_titles.json")["titles"]
    pois, guide = load(folder / "pois.json"), load(folder / "guide.json")
    missing = []
    for p in pois["pois"]:
        title = titles.get(p["slug"])
        if not title:
            missing.append(f"{p['slug']}: no title listed")
            continue
        scripts = guide["places"].get(p["slug"], {}).get("scripts", {})
        for language in LANGUAGES:
            old = scripts.get(language)
            if old and (not refresh or old["status"] == "verified"):
                continue
            local = title if language == "en" else linked_title(http, title, language)
            found = summary(http, language, local) if local else None
            if found is None:
                missing.append(f"{p['slug']}: no {language} article")
                continue
            scripts[language] = {"text": found[0], "source": found[1], "status": "unverified"}
        if scripts:
            guide["places"].setdefault(p["slug"], {})["scripts"] = scripts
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
    with httpx.Client(timeout=15, follow_redirects=True, headers={"User-Agent": "trip-planner-prototype/1.0"}) as http:
        missing = fetch(city_folder(args.city), http, args.refresh)
    print("\n".join(missing) or "Every place has all three languages.")
    print("Check each text is about the right place, then run: python -m scripts.seed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

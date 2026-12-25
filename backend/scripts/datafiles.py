"""Read and write the city data files, keeping short values on one line so they are easy to review."""
import json
from pathlib import Path

from app.services.seeding import DATA

WIDTH = 130


def city_folder(slug: str) -> Path:
    folder = DATA / slug
    if not (folder / "city.json").exists():
        raise SystemExit(f"No city data in {folder}")
    return folder


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def render(value, level: int = 0) -> str:
    short = json.dumps(value, ensure_ascii=False)
    nested = isinstance(value, dict) and any(isinstance(v, dict) and v for v in value.values())
    if not isinstance(value, dict | list) or not value or (level and not nested and len(short) + level <= WIDTH):
        return short
    pad, end = " " * (level + 1), " " * level
    if isinstance(value, dict):
        body = [f"{pad}{json.dumps(k, ensure_ascii=False)}: {render(v, level + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(body) + f"\n{end}}}"
    return "[\n" + ",\n".join(pad + render(v, level + 1) for v in value) + f"\n{end}]"


def save(path: Path, value: dict) -> None:
    path.write_text(render(value) + "\n", encoding="utf-8")

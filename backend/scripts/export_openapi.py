"""Rewrite the frozen contract: python -m scripts.export_openapi"""
import json

from app.config import BACKEND
from app.main import app

TARGET = BACKEND.parent / "docs" / "openapi.json"


def render() -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    TARGET.write_text(render(), encoding="utf-8")
    print("Wrote", TARGET)

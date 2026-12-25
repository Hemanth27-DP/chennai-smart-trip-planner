from pathlib import Path

from scripts.export_openapi import TARGET, render


def test_api_matches_the_frozen_contract():
    assert Path(TARGET).read_text(encoding="utf-8") == render(), \
        "The API changed. If that is intended, run: python -m scripts.export_openapi"

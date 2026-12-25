"""Save the user study answers as CSV: python -m scripts.export_feedback [--out feedback.csv]

Names, emails and account numbers are left out. Rows are in random order, so they cannot be matched to sign-ups.
Read the comments before sharing the file: people may write personal details in them."""
import argparse
import csv
import random
from pathlib import Path
from statistics import fmean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Feedback

RATINGS = ["easy", "interests", "realistic", "costs", "reuse"]


def export(db: Session, path: Path) -> list[Feedback]:
    rows = list(db.scalars(select(Feedback)))
    random.shuffle(rows)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([*RATINGS, "comment"])
        for r in rows:
            comment = f"'{r.comment}" if r.comment[:1] in ("=", "+", "-", "@") else r.comment  # never run as a formula
            w.writerow([*(getattr(r, k) for k in RATINGS), comment])
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("feedback.csv"))
    args = parser.parse_args()
    with SessionLocal() as db:
        rows = export(db, args.out)
        print(f"{len(rows)} answers saved to {args.out}")
        for k in RATINGS if rows else []:
            print(f"  {k}: mean {fmean(getattr(r, k) for r in rows):.2f} of 5")


if __name__ == "__main__":
    main()

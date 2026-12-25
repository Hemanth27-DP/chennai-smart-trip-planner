from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.schema import CreateColumn

from .config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    if url.startswith("sqlite"):
        path = url.removeprefix("sqlite:///")
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False})
        event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        return engine
    return create_engine(url, pool_pre_ping=True)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def create_tables() -> None:
    """Create missing tables, and add newer columns to an older database so accounts and trips are kept."""
    Base.metadata.create_all(engine)
    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        missing = {c.name for c in table.columns} - {c["name"] for c in found.get_columns(table.name)}
        addable = [c for c in table.columns if c.name in missing and (c.nullable or c.server_default is not None)]
        with engine.begin() as conn:
            for c in addable:
                conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {CreateColumn(c).compile(engine)}"))
                missing.remove(c.name)
        if missing:
            names = ", ".join(sorted(missing))
            raise RuntimeError(f"The database is from an older version ({table.name} has no {names}). For "
                               "local work, stop the app, delete backend/var/app.db and start again. That also deletes "
                               "the accounts and trips saved in it.")


def get_db():
    with SessionLocal() as db:
        yield db


__all__ = ["Base", "Session", "SessionLocal", "create_tables", "engine", "get_db", "make_engine"]

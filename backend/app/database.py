"""SQLAlchemy database engine and session management."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for ORM models."""


settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session for request scope."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_sqlite_schema() -> None:
    """Apply lightweight schema updates for existing SQLite databases."""
    if not settings.database_url.startswith("sqlite"):
        return

    from sqlalchemy import inspect, text

    inspector = inspect(engine)
    table_names = inspector.get_table_names()

    if "log_entries" in table_names:
        columns = {col["name"] for col in inspector.get_columns("log_entries")}
        if "source_format" not in columns:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE log_entries "
                        "ADD COLUMN source_format VARCHAR(20) DEFAULT 'generic' NOT NULL"
                    )
                )

    if "incidents" in table_names:
        columns = {col["name"] for col in inspector.get_columns("incidents")}
        with engine.begin() as conn:
            if "analysis_source" not in columns:
                conn.execute(
                    text(
                        "ALTER TABLE incidents "
                        "ADD COLUMN analysis_source VARCHAR(20) DEFAULT 'rule' NOT NULL"
                    )
                )
            if "agent_trace" not in columns:
                conn.execute(
                    text(
                        "ALTER TABLE incidents "
                        "ADD COLUMN agent_trace TEXT DEFAULT '[]' NOT NULL"
                    )
                )


def init_db() -> None:
    """Create all database tables."""
    from backend.app.models import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_schema()

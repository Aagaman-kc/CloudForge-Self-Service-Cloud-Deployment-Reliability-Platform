from sqlalchemy import Engine, create_engine

from app.config import settings

_engine: Engine | None = None


def get_engine() -> Engine | None:
    """Return the shared engine, creating it on first call.

    Returns None when no database URL is configured (unit-test mode).
    """
    global _engine
    if _engine is None and settings.database_url is not None:
        _engine = create_engine(settings.database_url, pool_pre_ping=True)
    return _engine

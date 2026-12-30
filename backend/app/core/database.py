import json
from collections.abc import Generator
from typing import Any

from sqlalchemy import JSON, TypeDecorator, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class EmbeddingVector(TypeDecorator):
    """Stores embedding vectors using pgvector on PostgreSQL and JSON on SQLite.

    When `dim` is None, PostgreSQL uses an unconstrained `vector` column so
    embeddings from different model versions (e.g., 128d demo vs 1536d OpenAI)
    can coexist cleanly when strictly filtered by `model_name` and `dimensions`.
    """

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int | None = None, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(self.dim) if self.dim else Vector())
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: list[float] | None, dialect):
        if value is None:
            return None
        vec = [float(x) for x in value]
        if self.dim is not None and len(vec) != self.dim:
            raise ValueError(f"Expected embedding dimension {self.dim}, got {len(vec)}.")
        if dialect.name == "postgresql":
            return vec
        return json.loads(json.dumps(vec))

    def process_result_value(self, value: Any, dialect) -> list[float] | None:
        if value is None:
            return None
        if isinstance(value, str):
            return [float(x) for x in json.loads(value)]
        return [float(x) for x in value]


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    eng = create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )
    if settings.database_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _enable_sqlite_fk(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables (and pgvector extension when on PostgreSQL)."""
    import app.models  # noqa: F401

    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)


def check_db_ready() -> tuple[bool, str]:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            if engine.dialect.name == "postgresql":
                res = conn.execute(
                    text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
                ).first()
                if not res:
                    return False, "pgvector extension not installed"
        return True, f"ok ({engine.dialect.name})"
    except Exception as exc:  # pragma: no cover - defensive
        return False, f"database error: {type(exc).__name__}"

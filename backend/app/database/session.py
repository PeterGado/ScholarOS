from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.database.rls_context import current_user_id


def normalize_database_url(database_url: str) -> str:
    """A bare "postgresql://" resolves to SQLAlchemy's default driver, psycopg2 - not installed
    here (only psycopg/v3 is, per pyproject.toml). Normalized so DATABASE_URL can be written
    the plain, standard way (what every Postgres host's own connection-string docs show)
    without every caller needing to remember this project's specific driver choice. Used by
    both `build_engine` (real app runtime) and `alembic/env.py` (migrations) - the two must
    never resolve a given DATABASE_URL to different drivers.
    """
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return database_url


def build_engine(
    database_url: str, *, pool_size: int | None = None, max_overflow: int | None = None
) -> Engine:
    """Create an engine for the given URL. SQLite gets thread-sharing and foreign-key
    enforcement (off by default in SQLite); other dialects (PostgreSQL, per ADR-004's
    migration path) get their normal driver defaults.

    `pool_size`/`max_overflow` default to `None` (SQLAlchemy's own defaults - 5 and 10 - apply,
    unchanged from before this parameter existed) everywhere except the two production engines
    below, which pass explicit values (2026-09-30, concurrent-load planning) - every test
    fixture and Alembic's own `build_engine` call are intentionally left alone.
    """
    database_url = normalize_database_url(database_url)
    is_sqlite = database_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    # SQLite's own pool classes don't accept pool_size/max_overflow (local dev's DATABASE_URL
    # defaults to SQLite, so these production-only settings must never reach create_engine()
    # here regardless of what a caller passes) - only meaningful for Postgres anyway.
    engine_kwargs = {}
    if not is_sqlite:
        if pool_size is not None:
            engine_kwargs["pool_size"] = pool_size
        if max_overflow is not None:
            engine_kwargs["max_overflow"] = max_overflow
    engine = create_engine(database_url, connect_args=connect_args, **engine_kwargs)

    if is_sqlite:

        is_memory_sqlite = ":memory:" in database_url

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            # SQLite allows only one writer at a time; without a busy timeout, a writer that
            # finds the database locked (e.g. the background Work Item executor committing at
            # the same moment as an incoming HTTP request's own commit - a real, expected
            # occurrence once transactions are correctly demarcated, see the explicit-BEGIN fix
            # below) fails immediately with "database is locked" instead of waiting briefly for
            # the other writer to finish. Found via the Frontend milestone's real manual
            # workflow the moment the explicit-BEGIN fix made this app's first genuine
            # concurrent-writer scenario possible; 30s comfortably covers a single Work Item
            # commit, which is never AI-call-bound (the AI call happens before persistence
            # begins - see ExtractDocumentKnowledgeUseCase's own docstring).
            cursor.execute("PRAGMA busy_timeout=30000")
            if not is_memory_sqlite:
                # busy_timeout alone was not enough: every authenticated request also writes
                # (AuthService.verify_token's session-activity "touch", committed on every
                # request - app/auth/service.py), so two genuinely concurrent authenticated
                # requests (the frontend routinely fires several in parallel, e.g.
                # DraftDetailPage's two simultaneous queries) are two real, concurrent writers.
                # In SQLite's default rollback-journal mode that can surface as "database is
                # locked" (SQLITE_LOCKED) even with a busy_timeout set - that PRAGMA only backs
                # off SQLITE_BUSY, a different condition, so it does not reliably help here.
                # WAL mode is the standard, documented fix for exactly this "many small
                # concurrent writers" pattern: readers never block writers and vice versa, and
                # writer-vs-writer contention becomes genuine SQLITE_BUSY, which busy_timeout
                # does correctly resolve. Skipped for `:memory:` databases (tests only), which
                # cannot use WAL at all (it requires a real file for the separate -wal file).
                cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

        # pysqlite's own implicit transaction handling is well-documented to interfere with
        # SQLAlchemy's transaction demarcation (see SQLAlchemy's SQLite dialect docs, "Serializable
        # isolation / Savepoints / Transactional DDL"): left at its default, a pooled connection
        # that previously only read can keep an old implicit transaction open indefinitely, so a
        # later query on that same connection can miss a write another connection already
        # committed - found via the Frontend milestone's real manual workflow (real AI processing
        # completing and committing, immediately followed by a real search on a different pooled
        # connection returning stale/empty results; never surfaced by any fake-provider automated
        # test, which never has enough real wall-clock time between the write and the read for two
        # different pooled connections to be involved). Disabling pysqlite's own isolation_level
        # and issuing BEGIN explicitly on SQLAlchemy's own "begin" hook makes every new
        # SQLAlchemy-level transaction start a fresh read view, eliminating the staleness.
        @event.listens_for(engine, "connect")
        def _disable_pysqlite_implicit_transactions(dbapi_connection, connection_record):
            dbapi_connection.isolation_level = None

        @event.listens_for(engine, "begin")
        def _emit_explicit_sqlite_begin(conn):
            conn.exec_driver_sql("BEGIN")

    else:
        # Row-Level Security (2026-09-21): every RLS policy (see the "add row level security
        # policies" migration) reads a `app.current_user_id` Postgres session variable, scoped
        # per-transaction via `set_config(..., true)` - the function form of `SET LOCAL`, which
        # takes a normal parameterized value so there's never any string-escaping to get right.
        # Fires on every new transaction, not once per request/connection: a single request
        # routinely does 2-3+ commits on the same pooled connection (e.g. AuthService.
        # verify_token's own commit at request start, then a use case's own commit(s)), and
        # `SET LOCAL`'s scope ends with each commit - re-issuing it on every "begin" is what
        # makes that safe rather than something to special-case per commit site. Also required
        # because Neon's own connection string routes through its pooler (transaction-mode
        # PgBouncer) - a session-level SET would leak across unrelated requests that happen to
        # share a pooled physical connection at that layer, on top of SQLAlchemy's own pool.
        # When no user is authenticated yet (e.g. the token-lookup transaction inside
        # verify_token itself, before the user id is known), this simply does nothing - every
        # policy resolves the missing session variable to NULL (`current_setting(..., true)`),
        # and `column = NULL` is always false in SQL, so RLS fails closed with no special-casing
        # needed anywhere for the pre-authentication case.
        @event.listens_for(engine, "begin")
        def _set_rls_user_context(conn):
            user_id = current_user_id.get()
            if user_id is not None:
                conn.exec_driver_sql(
                    "SELECT set_config('app.current_user_id', %s, true)", (str(user_id),)
                )

    return engine


def build_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


# Row-Level Security cutover (2026-09-21, step 4 of the rollout): the running app connects as
# `app_database_url` when set (the restricted, non-owner `scholaros_app` role - RLS policies
# from the "add row level security policies" migration only actually restrict this role, since
# the owner role they were dormant under has `rolbypassrls`, confirmed live against
# production). Falls back to `database_url` when unset (local SQLite dev/test, and any
# not-yet-cut-over Postgres deploy) - Alembic (alembic/env.py) is unaffected and keeps reading
# `database_url` directly, so migrations always run with the owner role's DDL rights regardless
# of this setting.
engine = build_engine(
    get_settings().app_database_url or get_settings().database_url,
    pool_size=get_settings().web_engine_pool_size,
    max_overflow=get_settings().web_engine_max_overflow,
)
SessionLocal = build_sessionmaker(engine)

# Background executor connection (2026-09-30, found via a production outage this session): the
# executor runs its own DB sessions completely outside any HTTP request, so `get_current_user_id`
# never runs for it and `current_user_id` (above) is always None on its connections - every RLS
# policy then fails closed (NULL never equals a user_id), making every RLS-protected table
# invisible to it, for every row, not just ones it shouldn't see (this is what actually broke
# chat replies, not just the poisoned-work-item bug fixed alongside this). RLS's own purpose -
# catching a *request-scoped* query that forgot a WHERE clause - doesn't apply to a trusted
# background process that legitimately processes work queued by many different users; threading
# a user_id through every Work Item payload just to satisfy RLS for a process that was never
# request-scoped to begin with would be a large, invasive change for no real security benefit.
# Connects with the unrestricted owner role instead (the same one Alembic always uses via
# `database_url`, `rolbypassrls`) - a second, explicit engine, never `engine`/`SessionLocal`
# above, so the web-facing restricted role is completely unaffected by this.
worker_engine = build_engine(
    get_settings().database_url,
    pool_size=get_settings().worker_engine_pool_size,
    max_overflow=get_settings().worker_engine_max_overflow,
)
WorkerSessionLocal = build_sessionmaker(worker_engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        # Row-Level Security (2026-09-21): reset so this request's user id never leaks into
        # whatever request a worker task handles next - piggybacks on this dependency's own
        # existing per-request `finally`, no separate middleware needed.
        current_user_id.set(None)


def _register_all_models() -> None:
    """Import every module's models so they are registered on the shared `Base.metadata`
    before anything reads it - the model registration mechanism for this modular-monolith
    structure (ADR-003). Shared by `init_db` (which needs the full table set to create it) and
    `find_schema_drift` (which needs it to know what the schema should contain), so the two can
    never disagree about which models exist.
    """
    from app.ai.models import AiUsageRecord  # noqa: F401
    from app.auth.models import AuthSession  # noqa: F401
    from app.core.rate_limit_models import RateLimitCounter  # noqa: F401
    from app.database.shared_models import User  # noqa: F401
    from app.modules.agent.infrastructure.models import Agent  # noqa: F401
    from app.modules.chapter.infrastructure.models import (  # noqa: F401
        ChapterSection,
        ProjectChapter,
    )
    from app.modules.document.infrastructure.models import (
        ResearchDocument,  # noqa: F401
    )
    from app.modules.guide.infrastructure.models import (  # noqa: F401
        Guide,
        GuideVersion,
    )
    from app.modules.knowledge.infrastructure.models import (  # noqa: F401
        ChunkEvidenceLink,
        KnowledgeChunk,
        KnowledgeElement,
    )
    from app.modules.knowledge.infrastructure.vector_models import (
        KnowledgeChunkEmbedding,  # noqa: F401
    )
    from app.modules.project.infrastructure.models import Project  # noqa: F401
    from app.modules.writing.infrastructure.models import (  # noqa: F401
        MemoryProvenanceLink,
        MemoryRecord,
        ProfileCharacteristic,
        ProfileCharacteristicSource,
        WritingProfile,
        WritingSegment,
    )
    from app.workers.models import WorkItem  # noqa: F401


def find_schema_drift(target_engine: Engine | None = None) -> dict[str, list[str]]:
    """Report every ORM table that is absent from, or missing columns in, the live database.

    Returns `{table_name: [missing column names]}` - empty when the database matches what the
    models expect. Only the models -> database direction is checked: tables and columns that
    exist in the database but not on the models are deliberately ignored, since the SQLite FTS5
    virtual table, Postgres' generated `search_vector` column, and the RLS policies are all
    created outside `Base.metadata` and are expected to be invisible here.

    `target_engine` defaults to this module's current `engine`, read at call time for the same
    patchability reason `init_db` documents.
    """
    from app.database.base import Base

    _register_all_models()
    active_engine = target_engine if target_engine is not None else engine
    inspector = inspect(active_engine)
    existing_tables = set(inspector.get_table_names())

    drift: dict[str, list[str]] = {}
    for table_name, table in Base.metadata.tables.items():
        if table_name not in existing_tables:
            drift[table_name] = sorted(column.name for column in table.columns)
            continue
        present = {column["name"] for column in inspector.get_columns(table_name)}
        missing = sorted(column.name for column in table.columns if column.name not in present)
        if missing:
            drift[table_name] = missing
    return drift


def verify_schema(target_engine: Engine | None = None) -> None:
    """Fail startup loudly when the database predates a column-adding migration.

    2026-11-06: a local `backend/scholaros.db` bootstrapped by `create_all()` before the
    google-signin/email-verification migrations had no `users.email`. Nothing complained - the
    app started, and the first query touching that column died with SQLite's
    `no such column: users.email` buried inside an unrelated SELECT from
    `sync_configured_user`, surfacing as "Application startup failed" with no hint about the
    real cause. This check names every missing table/column up front and says how to fix it.

    Deliberately checks rather than repairs in place: silently guessing column types for an
    ALTER TABLE on a populated database is not something startup should do on its own, and the
    real repair path (`alembic upgrade head`) is explicit, reviewed, and preserves data. Since
    2026-11-06 the migration chain is idempotent - see app.database.migration_helpers - so
    running it against a database in this state adopts what already exists and adds only what
    is missing, rather than aborting with "table users already exists" as it used to.
    """
    drift = find_schema_drift(target_engine)
    if not drift:
        return

    details = "; ".join(
        f"{table} ({', '.join(columns)})" for table, columns in sorted(drift.items())
    )
    raise RuntimeError(
        f"Database schema is out of date with the ORM models - missing: {details}. "
        "create_all() only creates tables that don't exist yet and never adds columns to an "
        "existing table, so a database bootstrapped that way before a column-adding migration "
        "stays stale indefinitely. Fix: run `alembic upgrade head` against this database - it "
        "adopts the tables that already exist and adds only what is missing, preserving rows. "
        "For a throwaway local SQLite file you can alternatively delete the file and rebuild "
        "it with `alembic upgrade head`."
    )


def init_db(target_engine: Engine | None = None) -> None:
    """Create every table registered on Base.metadata, against `target_engine` or (if not
    given) this module's current `engine` - read at call time, not bound as a stale default
    parameter, so tests can point the app at an isolated database by patching this module's
    `engine`/`SessionLocal` attributes and still have a bare `init_db()` call (e.g. from the
    app's startup lifespan) follow the patch. Imports each module's models first so they are
    registered on the shared metadata before create_all runs - the model registration
    mechanism for this modular-monolith structure (ADR-003).
    """
    from app.database.base import Base

    _register_all_models()
    Base.metadata.create_all(bind=target_engine if target_engine is not None else engine)

    # ADR-005 Decision 1's lexical branch: on SQLite, an FTS5 virtual table, not representable
    # as an ORM model (no Python-side row class - the real Knowledge Chunk row is the source of
    # truth, this is a derived index kept in sync on write, see SqlAlchemyKnowledgeChunkRepository.
    # add). `rowid` is explicitly set to `chunk_id` on insert (not FTS5's own auto-rowid) so a
    # search hit maps straight back to its Knowledge Chunk with no join table. IF NOT EXISTS
    # mirrors create_all's own idempotency. On Postgres, a generated `search_vector` tsvector
    # column + GIN index (maintained automatically by Postgres itself on every write - no
    # application-side sync needed, unlike the FTS5 branch). This mirrors, and is deliberately
    # kept parallel to (not DRY against), the equivalent DDL in the baseline Alembic migration -
    # this path exists for ephemeral test/dev databases that bootstrap via create_all() rather
    # than a real migration; see that migration's own comment for why both exist.
    active_engine = target_engine if target_engine is not None else engine
    if active_engine.dialect.name == "sqlite":
        with active_engine.connect() as connection:
            connection.execute(
                text(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunk_fts "
                    "USING fts5(content, agent_id UNINDEXED)"
                )
            )
            connection.commit()
    elif active_engine.dialect.name == "postgresql":
        with active_engine.connect() as connection:
            has_column = connection.execute(
                text(
                    "SELECT 1 FROM information_schema.columns "
                    "WHERE table_name = 'knowledge_chunks' AND column_name = 'search_vector'"
                )
            ).first()
            if has_column is None:
                connection.execute(
                    text(
                        "ALTER TABLE knowledge_chunks ADD COLUMN search_vector tsvector "
                        "GENERATED ALWAYS AS (to_tsvector('english', content)) STORED"
                    )
                )
                connection.execute(
                    text("CREATE INDEX knowledge_chunks_search_vector_idx ON knowledge_chunks USING GIN (search_vector)")
                )
            connection.commit()

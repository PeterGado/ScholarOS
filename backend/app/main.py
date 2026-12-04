from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import sentry_sdk
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from slowapi.middleware import SlowAPIMiddleware

from app.ai.providers.factory import create_provider
from app.ai.providers.unavailable import UnavailableAIProvider
from app.api.exception_handlers import register_exception_handlers
from app.api.router import api_router
from app.auth.provisioning import sync_configured_user
from app.core.config import get_settings
from app.core.dependencies import get_content_store
from app.core.middleware import MaxBodySizeMiddleware
from app.core.rate_limit import limiter
from app.database import session as db_session_module
from app.database.session import init_db, verify_schema
from app.database.unit_of_work import SqlAlchemyUnitOfWork
from app.modules.guide.application.guides import SeedGuidesUseCase
from app.modules.guide.infrastructure.repositories import SqlAlchemyGuideRepository
from app.workers.executor import WorkItemExecutorLoop
from app.workers.health import QueueHealthMonitor
from app.workers.retention import DataRetentionJob


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()

    # Schema bootstrap (ADR-004), narrowed to ephemeral test databases only (2026-11-06).
    # Alembic has owned this app's schema in every real deployment since the Postgres cutover,
    # run via `alembic upgrade head` before the process starts (fly.toml's release_command).
    # create_all() used to also run here for local SQLite dev, on the theory that it was
    # "harmless and idempotent". It is neither: it is additive at *table* level only, so any
    # database it bootstrapped before a column-adding migration silently kept the old column
    # set forever - which is exactly how this app ended up unable to start against its own
    # local database (`no such column: users.email`, thrown from sync_configured_user below).
    # Local development now bootstraps through `alembic upgrade head` like production does
    # (see backend/README.md), leaving create_all() for the throwaway per-test databases that
    # have no migration history at all.
    if settings.environment == "test":
        init_db()

    # Schema drift guard (2026-11-06): whatever created the schema, verify it actually matches
    # the models before serving. Without this the failure above stays opaque - the first query
    # naming a missing column dies with a bare `no such column`, attributed to whichever
    # unrelated feature happened to run it first. This names the drift and the fix instead.
    verify_schema()

    # Guide catalogue (Build Plan Slice 4): the five Nigerian formats and the FELC example,
    # loaded once per version. Idempotent and additive, so a restart can never change what a
    # project already generated with; a seed failure is a configuration problem worth seeing,
    # not something to swallow here.
    guide_db = db_session_module.SessionLocal()
    try:
        SeedGuidesUseCase(
            SqlAlchemyGuideRepository(guide_db), SqlAlchemyUnitOfWork(guide_db)
        ).execute()
    finally:
        guide_db.close()

    # Single-user credential provisioning (ADR-010 Decision item 1; Stage 4). A no-op if
    # AUTH_USERNAME/AUTH_PASSWORD_HASH aren't configured yet - acceptable before Stage 6 makes
    # authentication mandatory. Uses its own session, not a request-scoped one. Looked up via
    # the module (not `from ... import SessionLocal`) so tests that monkeypatch
    # app.database.session.SessionLocal are honored here too - the same reason init_db()
    # resolves its default engine at call time rather than via a stale bound default.
    db = db_session_module.SessionLocal()
    try:
        sync_configured_user(db, username=settings.auth_username, password_hash=settings.auth_password_hash)
    finally:
        db.close()

    # Work Item executor (ADR-006; Stage 6). Keep it running without a configured provider so
    # queued documents reach a visible terminal failure instead of remaining pending forever.
    # session_factory is a closure over the module, not a bound SessionLocal reference, for
    # the same stale-binding reason init_db()/sync_configured_user's db access already avoid it.
    #
    # Settings.disable_work_item_executor (2026-10-09) is the one exception, and only ever set
    # by a specific test process that doesn't need background processing at all - see that
    # setting's own docstring. Every other caller, including every other test, is unaffected.
    executor_loop: WorkItemExecutorLoop | None = None
    if settings.disable_work_item_executor:
        yield
        return

    if settings.ai_api_key or settings.ai_provider == "fake":
        text_provider = create_provider(settings)
    else:
        text_provider = UnavailableAIProvider()
    # get_content_store() (not a hardcoded FilesystemStorage) - a real bug found live
    # during the S3-compatible storage rollout (2026-09-18): the executor previously always
    # wrote/read against local disk regardless of STORAGE_BACKEND, while the upload route
    # (already wired through this same factory) correctly used S3 - a document uploaded
    # under STORAGE_BACKEND=s3 would upload fine, then fail processing with "stored content
    # not found" the moment the executor tried to read it back from the wrong backend.
    #
    # Consult app.dependency_overrides first (2026-09-23): a raw `get_content_store()` call
    # bypasses FastAPI's override mechanism entirely - overrides only apply when a route
    # resolves `Depends(get_content_store)`, never a direct function call like this one. Before
    # this fix, e2e tests overrode get_content_store to an isolated per-test tmp_path store (so
    # requests read/write the right place), but the executor - now always started below,
    # regardless of whether an AI key is configured - still resolved the real, non-test-scoped
    # store. The two disagreeing meant the executor could pick up a real Work Item and fail to
    # find its content, logged as "Malformed chat reply payload reference", and the resulting
    # extra background DB activity during tests produced real "database is locked" errors on
    # SQLite. Falls back to the real factory when nothing overrides it, so production behavior
    # is unchanged.
    storage = app.dependency_overrides.get(get_content_store, get_content_store)()
    # WorkerSessionLocal, not SessionLocal (2026-09-30): the executor runs outside any HTTP
    # request, so it never sets the RLS `current_user_id` session variable SessionLocal's
    # connection requires - every RLS-protected table (conversations, documents, memory, ...)
    # was invisible to it as a result, the actual cause of a "stuck on Thinking" production
    # outage this session. See db_session_module.WorkerSessionLocal's own docstring/comment.
    executor_loop = WorkItemExecutorLoop(
        lambda: db_session_module.WorkerSessionLocal(),
        text_provider,
        text_provider,  # every concrete provider satisfies both provider Protocols
        settings.ai_embedding_model,
        storage,
        worker_count=settings.work_item_worker_count,
        enable_multi_pass_generation=settings.ai_enable_multi_pass_generation,
    )
    executor_loop.start()

    # Started alongside the executor, stopped alongside it (2026-10-10) - see
    # QueueHealthMonitor's own docstring for what this does and does not catch.
    health_monitor = QueueHealthMonitor(
        lambda: db_session_module.WorkerSessionLocal(),
        stale_threshold_seconds=settings.queue_stale_threshold_seconds,
    )
    health_monitor.start()

    # Started alongside the executor and health monitor (2026-10-10) - see DataRetentionJob's
    # own docstring for exactly which tables this touches (never knowledge/memory/conversation
    # content, only operational bookkeeping).
    retention_job = DataRetentionJob(
        lambda: db_session_module.WorkerSessionLocal(),
        usage_retention=timedelta(days=settings.data_retention_usage_days),
        work_item_retention=timedelta(days=settings.data_retention_work_item_days),
        check_interval_seconds=settings.data_retention_check_interval_seconds,
    )
    retention_job.start()

    yield

    if executor_loop is not None:
        await executor_loop.stop()
    await health_monitor.stop()
    await retention_job.stop()


# Sentry (2026-09-21): a no-op if SENTRY_DSN isn't configured - init() is simply never called,
# and sentry_sdk.capture_exception (app.api.exception_handlers._handle_unexpected_error) is
# always a safe no-op before init(), by the SDK's own design. traces_sample_rate=0.0: error
# tracking only, no performance tracing - not what was asked for, and a separate cost/quota
# concern. Every exception in this app is already caught by our own registered handlers before
# Starlette would ever see one as truly "unhandled" - the integrations below add request context
# to captured events, they don't provide auto-capture on their own; the explicit
# capture_exception call in _handle_unexpected_error is what actually reports anything.
if get_settings().sentry_dsn:
    sentry_sdk.init(
        dsn=get_settings().sentry_dsn,
        environment=get_settings().environment,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        traces_sample_rate=0.0,
    )

# 2026-10-11, production-readiness pass: FastAPI's auto-generated /docs, /redoc, and
# /openapi.json were reachable with no gating at all - low severity (reveals endpoint/field
# shapes, not secrets) but unnecessary reconnaissance surface for zero real cost, since the
# frontend never calls these routes. Disabled only in production; still available locally/in
# dev for real use (manual API exploration, generating a client, etc.).
_is_production = get_settings().environment == "production"
app = FastAPI(
    title="ScholarOS Backend",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_allowed_origins,
    allow_credentials=False,  # bearer tokens (Authorization header), never cookies - ADR-010
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)
register_exception_handlers(app)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """2026-09-21 production security pass: FastAPI adds none of these by default. This is a
    pure JSON API - it never intends to serve active content or be framed by anything - so the
    CSP is deliberately the strictest possible ('default-src none') rather than an allowlist,
    which only a real HTML-serving app (the separate Vercel frontend) would need.
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    # 2026-10-06: fly.toml's force_https redirects at the edge, but that's a one-time redirect
    # per request, not a standing instruction to the browser - without HSTS, a single
    # intercepted plain-HTTP request (e.g. a stale bookmark, a downgrade attempt) still reaches
    # the edge before being redirected. max-age=1yr + includeSubDomains is the standard
    # production baseline; preload is left off since that requires a one-time submission to
    # browsers' hardcoded preload lists and is hard to reverse if ever needed.
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# Registered last (2026-10-10, production-readiness pass) - Starlette's middleware stack runs
# the most-recently-added middleware outermost, so this must be added after every other
# add_middleware/@app.middleware call to actually run first, rejecting an oversized request
# before CORS, rate limiting, or any route sees it. See MaxBodySizeMiddleware's own docstring
# for what it does and does not catch.
app.add_middleware(MaxBodySizeMiddleware, max_bytes=get_settings().max_request_body_bytes)

from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.ai.openalex import get_openalex_work_by_id, search_openalex_works
from app.ai.providers.base import EmbeddingProvider, TextGenerationProvider
from app.ai.providers.factory import create_provider
from app.ai.tavily import search_web
from app.ai.usage_guard import AiUsageGuard
from app.ai.usage_infrastructure import SqlAlchemyAiUsageRepository
from app.ai.usage_snapshot import GetAiUsageSnapshotUseCase
from app.ai.web_fetch import fetch_web_source
from app.auth.account import UpdateEmailUseCase
from app.auth.account_linking import ConnectGoogleAccountUseCase, SetPasswordUseCase
from app.auth.dependencies import extract_bearer_token
from app.auth.email_verification import (
    ConfirmEmailVerificationUseCase,
    RequestEmailVerificationUseCase,
)
from app.auth.email_verification_guard import EmailVerificationGuard
from app.auth.google_oauth import verify_google_id_token
from app.auth.google_sign_in import GoogleSignInUseCase
from app.auth.infrastructure import (
    SqlAlchemyAuthSessionRepository,
    SqlAlchemyEmailVerificationTokenRepository,
    SqlAlchemyPasswordResetTokenRepository,
    SqlAlchemyUserAccountRepository,
    SqlAlchemyUserCredentialLookup,
    SqlAlchemyUserRegistrationRepository,
)
from app.auth.password_reset import (
    ConfirmPasswordResetUseCase,
    RequestPasswordResetUseCase,
)
from app.auth.password_strength import is_breached_password
from app.auth.registration import RegisterUserUseCase
from app.auth.service import AuthService
from app.core.config import get_settings
from app.database.rls_context import current_user_id
from app.database.session import get_db
from app.database.unit_of_work import SqlAlchemyUnitOfWork
from app.modules.agent.application.reset_workspace import ResetAgentWorkspaceUseCase
from app.modules.agent.application.use_cases import (
    CreateAgentWorkspaceUseCase,
    GetAgentWorkspaceUseCase,
)
from app.modules.agent.infrastructure.repositories import SqlAlchemyAgentRepository
from app.modules.chapter.application.chapters import (
    ListProjectChaptersUseCase,
    SaveSectionContentUseCase,
    StartProjectChaptersUseCase,
)
from app.modules.chapter.infrastructure.repositories import (
    SqlAlchemyProjectChapterRepository,
)
from app.modules.document.application.use_cases import (
    DeleteResearchDocumentUseCase,
    ImportExternalSourceUseCase,
    ImportWebSearchResultUseCase,
    ListProjectDocumentsUseCase,
    RetryDocumentProcessingUseCase,
    SearchExternalSourcesUseCase,
    SearchWebUseCase,
    UploadResearchDocumentUseCase,
)
from app.modules.document.domain.ports import ContentStore
from app.modules.document.infrastructure.repositories import (
    SqlAlchemyDocumentRepository,
)
from app.modules.guide.application.guides import (
    ImportGuideUseCase,
    ListGuidesUseCase,
    PreviewGuideUseCase,
    SeedGuidesUseCase,
)
from app.modules.guide.infrastructure.repositories import SqlAlchemyGuideRepository
from app.modules.knowledge.application.retrieval import SearchKnowledgeUseCase
from app.modules.knowledge.infrastructure.repositories import (
    SqlAlchemyChunkEvidenceLinkRepository,
    SqlAlchemyKnowledgeChunkEmbeddingRepository,
    SqlAlchemyKnowledgeChunkRepository,
    SqlAlchemyLexicalSearchRepository,
)
from app.modules.project.application.use_cases import CreateProjectUseCase
from app.modules.project.infrastructure.repositories import SqlAlchemyProjectRepository
from app.modules.writing.application.chat import (
    DeleteConversationUseCase,
    GetChatReplyStatusUseCase,
    ListConversationMessagesUseCase,
    ListConversationsUseCase,
    RetryChatReplyUseCase,
    SendChatMessageUseCase,
    StartConversationUseCase,
)
from app.modules.writing.application.memory_inspection import (
    ListMemoryUseCase,
    SupersedeMemoryRecordUseCase,
)
from app.modules.writing.application.profile_view import (
    GetWritingProfileUseCase,
    ResetWritingProfileUseCase,
)
from app.modules.writing.application.segment_templates import (
    ApplySegmentTemplateUseCase,
    ListSegmentTemplatesUseCase,
)
from app.modules.writing.application.segments import (
    CreateWritingSegmentUseCase,
    DeleteWritingSegmentUseCase,
    ListWritingSegmentsUseCase,
    UpdateWritingSegmentUseCase,
)
from app.modules.writing.application.style_extraction import (
    ExtractWritingStyleProfileUseCase,
)
from app.modules.writing.application.style_ingestion import (
    ListWritingStyleDocumentsUseCase,
    UploadWritingStyleDocumentUseCase,
)
from app.modules.writing.infrastructure.repositories import (
    SqlAlchemyConversationRepository,
    SqlAlchemyMemoryProvenanceLinkRepository,
    SqlAlchemyMemoryRecordRepository,
    SqlAlchemyMessageRepository,
    SqlAlchemyProfileCharacteristicRepository,
    SqlAlchemyProfileCharacteristicSourceRepository,
    SqlAlchemyWritingProfileRepository,
    SqlAlchemyWritingSegmentRepository,
)
from app.storage.exceptions import InvalidStorageConfigurationError
from app.storage.filesystem import FilesystemStorage
from app.storage.s3_compatible import S3CompatibleStorage
from app.workers.repository import WorkItemRepository


def get_content_store() -> ContentStore:
    settings = get_settings()
    if settings.storage_backend == "s3":
        if not settings.s3_bucket:
            raise InvalidStorageConfigurationError("storage_backend is 's3' but s3_bucket is not configured.")
        return S3CompatibleStorage(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    return FilesystemStorage(settings.storage_root)


def get_agent_repository(db: Session = Depends(get_db)) -> SqlAlchemyAgentRepository:
    return SqlAlchemyAgentRepository(db)


def get_project_repository(db: Session = Depends(get_db)) -> SqlAlchemyProjectRepository:
    return SqlAlchemyProjectRepository(db)


def get_document_repository(db: Session = Depends(get_db)) -> SqlAlchemyDocumentRepository:
    return SqlAlchemyDocumentRepository(db)


def get_unit_of_work(db: Session = Depends(get_db)) -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork(db)


def get_ai_usage_repository(db: Session = Depends(get_db)) -> SqlAlchemyAiUsageRepository:
    return SqlAlchemyAiUsageRepository(db)


def get_ai_usage_guard(
    repository: SqlAlchemyAiUsageRepository = Depends(get_ai_usage_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> AiUsageGuard:
    return AiUsageGuard(repository, unit_of_work, daily_token_cap=get_settings().ai_daily_token_cap_per_user)


def get_ai_usage_snapshot_use_case(
    repository: SqlAlchemyAiUsageRepository = Depends(get_ai_usage_repository),
) -> GetAiUsageSnapshotUseCase:
    """Read-only counterpart of get_ai_usage_guard - same repository, same configured cap, so
    what GET /ai/usage reports is exactly what the guard would accept.
    """
    return GetAiUsageSnapshotUseCase(repository, daily_token_cap=get_settings().ai_daily_token_cap_per_user)


def get_create_project_use_case(
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
) -> CreateProjectUseCase:
    return CreateProjectUseCase(project_repository)


def get_create_agent_workspace_use_case(
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    create_project: CreateProjectUseCase = Depends(get_create_project_use_case),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> CreateAgentWorkspaceUseCase:
    return CreateAgentWorkspaceUseCase(agent_repository, create_project, unit_of_work)


def get_get_agent_workspace_use_case(
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
) -> GetAgentWorkspaceUseCase:
    return GetAgentWorkspaceUseCase(agent_repository, project_repository)


def get_reset_agent_workspace_use_case(
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    db: Session = Depends(get_db),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> ResetAgentWorkspaceUseCase:
    return ResetAgentWorkspaceUseCase(agent_repository, db, unit_of_work)


def get_work_item_repository(db: Session = Depends(get_db)) -> WorkItemRepository:
    return WorkItemRepository(db)


def get_user_credential_lookup(db: Session = Depends(get_db)) -> SqlAlchemyUserCredentialLookup:
    return SqlAlchemyUserCredentialLookup(db)


def get_email_verification_guard(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
) -> EmailVerificationGuard:
    return EmailVerificationGuard(user_lookup)


def get_upload_research_document_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    content_store: ContentStore = Depends(get_content_store),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
    email_verification_guard: EmailVerificationGuard = Depends(get_email_verification_guard),
) -> UploadResearchDocumentUseCase:
    return UploadResearchDocumentUseCase(
        document_repository,
        project_repository,
        agent_repository,
        content_store,
        unit_of_work,
        work_item_repository,
        ai_usage_guard,
        email_verification_guard,
    )


def get_list_project_documents_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
) -> ListProjectDocumentsUseCase:
    return ListProjectDocumentsUseCase(document_repository, project_repository, agent_repository, work_item_repository)


def get_delete_research_document_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> DeleteResearchDocumentUseCase:
    return DeleteResearchDocumentUseCase(
        document_repository, project_repository, agent_repository, work_item_repository, unit_of_work
    )


def get_retry_document_processing_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> RetryDocumentProcessingUseCase:
    return RetryDocumentProcessingUseCase(
        document_repository, project_repository, agent_repository, work_item_repository, unit_of_work
    )


def get_openalex_search_provider():
    """A dependency-injected seam around the one function that actually calls OpenAlex's search
    endpoint (app.ai.openalex.search_openalex_works) - overridden in e2e tests with a fake, the
    same pattern get_google_token_verifier/get_content_store already use, so no test ever needs
    a real OpenAlex API key or hits OpenAlex's real network.
    """
    return search_openalex_works


def get_openalex_work_lookup_provider():
    """Same seam as get_openalex_search_provider, for the single-work lookup
    (app.ai.openalex.get_openalex_work_by_id) ImportExternalSourceUseCase uses to re-resolve a
    work server-side at import time."""
    return get_openalex_work_by_id


def get_import_content_fetch_provider():
    """Same seam again, for the real-page fetch (app.ai.web_fetch.fetch_web_source)
    ImportExternalSourceUseCase uses to pull a work's open-access full text when one exists."""
    return fetch_web_source


def get_search_external_sources_use_case(
    search_provider=Depends(get_openalex_search_provider),
) -> SearchExternalSourcesUseCase:
    return SearchExternalSourcesUseCase(openalex_api_key=get_settings().openalex_api_key, search_provider=search_provider)


def get_import_external_source_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    content_store: ContentStore = Depends(get_content_store),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
    email_verification_guard: EmailVerificationGuard = Depends(get_email_verification_guard),
    work_lookup_provider=Depends(get_openalex_work_lookup_provider),
    content_fetch_provider=Depends(get_import_content_fetch_provider),
) -> ImportExternalSourceUseCase:
    return ImportExternalSourceUseCase(
        document_repository,
        project_repository,
        agent_repository,
        content_store,
        unit_of_work,
        work_item_repository,
        ai_usage_guard,
        email_verification_guard,
        openalex_api_key=get_settings().openalex_api_key,
        work_lookup_provider=work_lookup_provider,
        content_fetch_provider=content_fetch_provider,
    )


def get_tavily_search_provider():
    """Same seam as get_openalex_search_provider, around the one function that actually calls
    Tavily's search endpoint (app.ai.tavily.search_web) - overridden in e2e tests with a fake so
    no test ever needs a real Tavily API key or hits Tavily's real network."""
    return search_web


def get_search_web_use_case(search_provider=Depends(get_tavily_search_provider)) -> SearchWebUseCase:
    return SearchWebUseCase(tavily_api_key=get_settings().tavily_api_key, search_provider=search_provider)


def get_import_web_search_result_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    content_store: ContentStore = Depends(get_content_store),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
    email_verification_guard: EmailVerificationGuard = Depends(get_email_verification_guard),
    # Same fetch-provider seam ImportExternalSourceUseCase already uses - it is the same
    # underlying function (app.ai.web_fetch.fetch_web_source), so no second seam is needed.
    content_fetch_provider=Depends(get_import_content_fetch_provider),
) -> ImportWebSearchResultUseCase:
    return ImportWebSearchResultUseCase(
        document_repository,
        project_repository,
        agent_repository,
        content_store,
        unit_of_work,
        work_item_repository,
        ai_usage_guard,
        email_verification_guard,
        content_fetch_provider=content_fetch_provider,
    )


def get_auth_session_repository(db: Session = Depends(get_db)) -> SqlAlchemyAuthSessionRepository:
    return SqlAlchemyAuthSessionRepository(db)


def get_auth_service(
    session_repository: SqlAlchemyAuthSessionRepository = Depends(get_auth_session_repository),
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> AuthService:
    return AuthService(session_repository, user_lookup, unit_of_work)


def get_user_registration_repository(db: Session = Depends(get_db)) -> SqlAlchemyUserRegistrationRepository:
    return SqlAlchemyUserRegistrationRepository(db)


def get_password_breach_checker():
    """A dependency-injected seam around the one function that actually calls HIBP's network
    (app.auth.password_strength.is_breached_password) - overridden in e2e tests with a fake,
    the same pattern get_google_token_verifier already uses, so no test ever needs a real
    network call to Pwned Passwords.
    """
    return is_breached_password


def get_email_verification_token_repository(
    db: Session = Depends(get_db),
) -> SqlAlchemyEmailVerificationTokenRepository:
    return SqlAlchemyEmailVerificationTokenRepository(db)


def get_request_email_verification_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    verification_tokens: SqlAlchemyEmailVerificationTokenRepository = Depends(
        get_email_verification_token_repository
    ),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> RequestEmailVerificationUseCase:
    settings = get_settings()
    return RequestEmailVerificationUseCase(
        user_lookup,
        verification_tokens,
        unit_of_work,
        token_ttl_minutes=settings.email_verification_token_ttl_minutes,
        frontend_base_url=settings.frontend_base_url,
        resend_api_key=settings.resend_api_key,
        from_address=settings.password_reset_from_address,
    )


def get_user_account_repository(db: Session = Depends(get_db)) -> SqlAlchemyUserAccountRepository:
    return SqlAlchemyUserAccountRepository(db)


def get_register_user_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    user_registration: SqlAlchemyUserRegistrationRepository = Depends(get_user_registration_repository),
    auth_service: AuthService = Depends(get_auth_service),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    is_breached=Depends(get_password_breach_checker),
    email_verification: RequestEmailVerificationUseCase = Depends(get_request_email_verification_use_case),
    user_accounts: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
) -> RegisterUserUseCase:
    return RegisterUserUseCase(
        user_lookup,
        user_registration,
        auth_service,
        unit_of_work,
        required_invite_code=get_settings().registration_invite_code,
        is_breached=is_breached,
        email_verification=email_verification,
        user_accounts=user_accounts,
        unverified_email_reap_after_hours=get_settings().unverified_email_reap_after_hours,
        turnstile_secret_key=get_settings().turnstile_secret_key,
    )


def get_google_token_verifier():
    """A dependency-injected seam around the one function that actually calls Google's network
    (app.auth.google_oauth.verify_google_id_token) - overridden in e2e tests with a fake, the
    same pattern get_content_store/get_embedding_provider already use, so no test ever needs a
    real Google ID token or hits Google's real cert-fetching endpoint.
    """
    return verify_google_id_token


def get_google_sign_in_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    user_registration: SqlAlchemyUserRegistrationRepository = Depends(get_user_registration_repository),
    auth_service: AuthService = Depends(get_auth_service),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    verify_id_token=Depends(get_google_token_verifier),
    user_accounts: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
) -> GoogleSignInUseCase:
    return GoogleSignInUseCase(
        user_lookup,
        user_registration,
        auth_service,
        unit_of_work,
        verify_id_token,
        required_invite_code=get_settings().registration_invite_code,
        google_client_id=get_settings().google_oauth_client_id,
        user_accounts=user_accounts,
        unverified_email_reap_after_hours=get_settings().unverified_email_reap_after_hours,
    )


def get_confirm_email_verification_use_case(
    verification_tokens: SqlAlchemyEmailVerificationTokenRepository = Depends(
        get_email_verification_token_repository
    ),
    user_account: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> ConfirmEmailVerificationUseCase:
    return ConfirmEmailVerificationUseCase(verification_tokens, user_account, unit_of_work)


def get_password_reset_token_repository(db: Session = Depends(get_db)) -> SqlAlchemyPasswordResetTokenRepository:
    return SqlAlchemyPasswordResetTokenRepository(db)


def get_update_email_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    user_account: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> UpdateEmailUseCase:
    return UpdateEmailUseCase(user_lookup, user_account, unit_of_work)


def get_connect_google_account_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    user_account: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    verify_id_token=Depends(get_google_token_verifier),
) -> ConnectGoogleAccountUseCase:
    return ConnectGoogleAccountUseCase(
        user_lookup,
        user_account,
        unit_of_work,
        verify_id_token,
        google_client_id=get_settings().google_oauth_client_id,
    )


def get_set_password_use_case(
    user_account: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    is_breached=Depends(get_password_breach_checker),
) -> SetPasswordUseCase:
    return SetPasswordUseCase(user_account, unit_of_work, is_breached=is_breached)


def get_request_password_reset_use_case(
    user_lookup: SqlAlchemyUserCredentialLookup = Depends(get_user_credential_lookup),
    reset_tokens: SqlAlchemyPasswordResetTokenRepository = Depends(get_password_reset_token_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> RequestPasswordResetUseCase:
    settings = get_settings()
    return RequestPasswordResetUseCase(
        user_lookup,
        reset_tokens,
        unit_of_work,
        token_ttl_minutes=settings.password_reset_token_ttl_minutes,
        frontend_base_url=settings.frontend_base_url,
        resend_api_key=settings.resend_api_key,
        from_address=settings.password_reset_from_address,
    )


def get_confirm_password_reset_use_case(
    reset_tokens: SqlAlchemyPasswordResetTokenRepository = Depends(get_password_reset_token_repository),
    user_account: SqlAlchemyUserAccountRepository = Depends(get_user_account_repository),
    session_repository: SqlAlchemyAuthSessionRepository = Depends(get_auth_session_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    is_breached=Depends(get_password_breach_checker),
) -> ConfirmPasswordResetUseCase:
    return ConfirmPasswordResetUseCase(
        reset_tokens, user_account, session_repository, unit_of_work, is_breached=is_breached
    )


async def get_current_user_id(
    raw_token: str = Depends(extract_bearer_token),
    auth_service: AuthService = Depends(get_auth_service),
) -> int:
    """The Authentication Boundary's identity dependency (ADR-010, Milestone 7 Stage 6).

    Composes the existing bearer-token extraction and AuthService.verify_token - no
    SQLAlchemy, no token/session logic of its own. Every rejection (missing/malformed
    Authorization, wrong scheme, empty/unknown token, ended session) is raised by those
    composed pieces as InvalidSessionError, translated to 401 by the handler already
    registered in app.api.exception_handlers. There is exactly one identity source: the
    authenticated session. No bootstrap fallback, no client-supplied user_id.

    Row-Level Security (2026-09-21) made this `async def` instead of a plain `def` -
    deliberately, not cosmetically: FastAPI/Starlette runs every sync (`def`) dependency via
    `run_in_threadpool`, which copies the current context into a new thread to run it - any
    `ContextVar.set()` made *inside* that copy is silently lost the moment the thread call
    returns, never reaching the context the rest of the request continues in. This was a real
    bug, caught by a genuine end-to-end smoke test (register -> login -> create workspace
    through the actual running app, not a unit test) before this ever reached production: the
    RLS session variable stayed unset for every write, and every INSERT failed its `WITH CHECK`
    clause. Awaiting the blocking `verify_token` call via `run_in_threadpool` still keeps the
    actual DB I/O off the event loop; the difference is that `current_user_id.set(...)` below
    now runs after that `await` returns, back in this coroutine's own (un-copied) task context -
    which is exactly the context every later sync dependency's threadpool copy is taken *from*,
    so the value set here is correctly visible to them.
    """
    identity = await run_in_threadpool(auth_service.verify_token, raw_token)
    user_id = identity.user_id
    # Row-Level Security (2026-09-21): sets app.database.rls_context.current_user_id, the
    # ContextVar the Postgres-only "begin" listener in app.database.session reads to populate
    # every RLS policy's session variable for the rest of this request - set here because this
    # is the exact moment identity becomes known (verify_token's own commit, immediately
    # above, necessarily runs with no user context yet - see the RLS migration's docstring for
    # why that's fine).
    current_user_id.set(user_id)
    return user_id


def get_embedding_provider() -> EmbeddingProvider:
    """Constructed fresh per request, mirroring `get_content_store`'s own pattern - no
    caching. Raises `ProviderConfigurationError` (mapped to 503) if `AI_API_KEY` is not
    configured, the first time an AI provider exception becomes reachable through a route.
    """
    return create_provider(get_settings())


def get_text_generation_provider() -> TextGenerationProvider:
    """Same factory call as `get_embedding_provider` - `create_provider` returns one object
    satisfying both Protocols (ADR-002) - given its own typed accessor because callers that
    only generate text (e.g. style extraction) should depend on the narrower Protocol.
    """
    return create_provider(get_settings())


def get_knowledge_chunk_repository(db: Session = Depends(get_db)) -> SqlAlchemyKnowledgeChunkRepository:
    return SqlAlchemyKnowledgeChunkRepository(db)


def get_chunk_evidence_link_repository(db: Session = Depends(get_db)) -> SqlAlchemyChunkEvidenceLinkRepository:
    return SqlAlchemyChunkEvidenceLinkRepository(db)


def get_knowledge_chunk_embedding_repository(db: Session = Depends(get_db)) -> SqlAlchemyKnowledgeChunkEmbeddingRepository:
    return SqlAlchemyKnowledgeChunkEmbeddingRepository(db)


def get_lexical_search_repository(db: Session = Depends(get_db)) -> SqlAlchemyLexicalSearchRepository:
    return SqlAlchemyLexicalSearchRepository(db)


def get_writing_profile_repository(db: Session = Depends(get_db)) -> SqlAlchemyWritingProfileRepository:
    return SqlAlchemyWritingProfileRepository(db)


def get_writing_segment_repository(db: Session = Depends(get_db)) -> SqlAlchemyWritingSegmentRepository:
    return SqlAlchemyWritingSegmentRepository(db)


def get_create_writing_segment_use_case(
    segment_repository: SqlAlchemyWritingSegmentRepository = Depends(get_writing_segment_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> CreateWritingSegmentUseCase:
    return CreateWritingSegmentUseCase(segment_repository, agent_repository, unit_of_work)


def get_guide_repository(db: Session = Depends(get_db)) -> SqlAlchemyGuideRepository:
    return SqlAlchemyGuideRepository(db)


def get_list_guides_use_case(
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
) -> ListGuidesUseCase:
    return ListGuidesUseCase(guide_repository)


def get_preview_guide_use_case(
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
) -> PreviewGuideUseCase:
    return PreviewGuideUseCase(guide_repository)


def get_import_guide_use_case(
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> ImportGuideUseCase:
    return ImportGuideUseCase(guide_repository, unit_of_work)


def get_seed_guides_use_case(
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> SeedGuidesUseCase:
    return SeedGuidesUseCase(guide_repository, unit_of_work)


def get_list_segment_templates_use_case(
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
) -> ListSegmentTemplatesUseCase:
    return ListSegmentTemplatesUseCase(guide_repository)


def get_apply_segment_template_use_case(
    create_segment_use_case: CreateWritingSegmentUseCase = Depends(get_create_writing_segment_use_case),
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
) -> ApplySegmentTemplateUseCase:
    return ApplySegmentTemplateUseCase(create_segment_use_case, guide_repository)


def get_project_chapter_repository(
    db: Session = Depends(get_db),
) -> SqlAlchemyProjectChapterRepository:
    return SqlAlchemyProjectChapterRepository(db)


def get_start_project_chapters_use_case(
    chapter_repository: SqlAlchemyProjectChapterRepository = Depends(get_project_chapter_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    guide_repository: SqlAlchemyGuideRepository = Depends(get_guide_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> StartProjectChaptersUseCase:
    return StartProjectChaptersUseCase(
        chapter_repository, agent_repository, guide_repository, unit_of_work
    )


def get_list_project_chapters_use_case(
    chapter_repository: SqlAlchemyProjectChapterRepository = Depends(get_project_chapter_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListProjectChaptersUseCase:
    return ListProjectChaptersUseCase(chapter_repository, agent_repository)


def get_save_section_content_use_case(
    chapter_repository: SqlAlchemyProjectChapterRepository = Depends(get_project_chapter_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> SaveSectionContentUseCase:
    return SaveSectionContentUseCase(chapter_repository, agent_repository, unit_of_work)


def get_list_writing_segments_use_case(
    segment_repository: SqlAlchemyWritingSegmentRepository = Depends(get_writing_segment_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListWritingSegmentsUseCase:
    return ListWritingSegmentsUseCase(segment_repository, agent_repository)


def get_update_writing_segment_use_case(
    segment_repository: SqlAlchemyWritingSegmentRepository = Depends(get_writing_segment_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> UpdateWritingSegmentUseCase:
    return UpdateWritingSegmentUseCase(segment_repository, agent_repository, unit_of_work)


def get_delete_writing_segment_use_case(
    segment_repository: SqlAlchemyWritingSegmentRepository = Depends(get_writing_segment_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> DeleteWritingSegmentUseCase:
    return DeleteWritingSegmentUseCase(segment_repository, agent_repository, unit_of_work)


def get_upload_writing_style_document_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    writing_profile_repository: SqlAlchemyWritingProfileRepository = Depends(get_writing_profile_repository),
    content_store: ContentStore = Depends(get_content_store),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> UploadWritingStyleDocumentUseCase:
    return UploadWritingStyleDocumentUseCase(
        document_repository, project_repository, agent_repository, writing_profile_repository, content_store, unit_of_work
    )


def get_list_writing_style_documents_use_case(
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListWritingStyleDocumentsUseCase:
    return ListWritingStyleDocumentsUseCase(document_repository, project_repository, agent_repository)


def get_profile_characteristic_repository(db: Session = Depends(get_db)) -> SqlAlchemyProfileCharacteristicRepository:
    return SqlAlchemyProfileCharacteristicRepository(db)


def get_profile_characteristic_source_repository(
    db: Session = Depends(get_db),
) -> SqlAlchemyProfileCharacteristicSourceRepository:
    return SqlAlchemyProfileCharacteristicSourceRepository(db)


def get_extract_writing_style_profile_use_case(
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    content_store: ContentStore = Depends(get_content_store),
    writing_profile_repository: SqlAlchemyWritingProfileRepository = Depends(get_writing_profile_repository),
    profile_characteristic_repository: SqlAlchemyProfileCharacteristicRepository = Depends(
        get_profile_characteristic_repository
    ),
    profile_characteristic_source_repository: SqlAlchemyProfileCharacteristicSourceRepository = Depends(
        get_profile_characteristic_source_repository
    ),
    text_provider: TextGenerationProvider = Depends(get_text_generation_provider),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
) -> ExtractWritingStyleProfileUseCase:
    return ExtractWritingStyleProfileUseCase(
        agent_repository,
        project_repository,
        document_repository,
        content_store,
        writing_profile_repository,
        profile_characteristic_repository,
        profile_characteristic_source_repository,
        text_provider,
        unit_of_work,
        ai_usage_guard,
    )


def get_search_knowledge_use_case(
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    embedding_repository: SqlAlchemyKnowledgeChunkEmbeddingRepository = Depends(get_knowledge_chunk_embedding_repository),
    chunk_repository: SqlAlchemyKnowledgeChunkRepository = Depends(get_knowledge_chunk_repository),
    evidence_link_repository: SqlAlchemyChunkEvidenceLinkRepository = Depends(get_chunk_evidence_link_repository),
    document_repository: SqlAlchemyDocumentRepository = Depends(get_document_repository),
    lexical_search_repository: SqlAlchemyLexicalSearchRepository = Depends(get_lexical_search_repository),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
) -> SearchKnowledgeUseCase:
    return SearchKnowledgeUseCase(
        agent_repository,
        embedding_provider,
        embedding_repository,
        chunk_repository,
        evidence_link_repository,
        document_repository,
        lexical_search_repository,
        ai_usage_guard,
    )


# --- Stage 7: Writing API -------------------------------------------------------------------


def get_memory_record_repository(db: Session = Depends(get_db)) -> SqlAlchemyMemoryRecordRepository:
    return SqlAlchemyMemoryRecordRepository(db)


def get_conversation_repository(db: Session = Depends(get_db)) -> SqlAlchemyConversationRepository:
    return SqlAlchemyConversationRepository(db)


def get_memory_provenance_link_repository(db: Session = Depends(get_db)) -> SqlAlchemyMemoryProvenanceLinkRepository:
    return SqlAlchemyMemoryProvenanceLinkRepository(db)


def get_message_repository(db: Session = Depends(get_db)) -> SqlAlchemyMessageRepository:
    return SqlAlchemyMessageRepository(db)


def get_start_conversation_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> StartConversationUseCase:
    return StartConversationUseCase(conversation_repository, agent_repository, unit_of_work)


def get_list_conversations_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListConversationsUseCase:
    return ListConversationsUseCase(conversation_repository, agent_repository)


def get_delete_conversation_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> DeleteConversationUseCase:
    return DeleteConversationUseCase(
        conversation_repository, agent_repository, work_item_repository, unit_of_work
    )


def get_list_conversation_messages_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    message_repository: SqlAlchemyMessageRepository = Depends(get_message_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListConversationMessagesUseCase:
    return ListConversationMessagesUseCase(conversation_repository, message_repository, agent_repository)


def get_send_chat_message_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    message_repository: SqlAlchemyMessageRepository = Depends(get_message_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    project_repository: SqlAlchemyProjectRepository = Depends(get_project_repository),
    writing_profile_repository: SqlAlchemyWritingProfileRepository = Depends(get_writing_profile_repository),
    profile_characteristic_repository: SqlAlchemyProfileCharacteristicRepository = Depends(
        get_profile_characteristic_repository
    ),
    memory_record_repository: SqlAlchemyMemoryRecordRepository = Depends(get_memory_record_repository),
    search_knowledge_use_case: SearchKnowledgeUseCase = Depends(get_search_knowledge_use_case),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    content_store: ContentStore = Depends(get_content_store),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
    ai_usage_guard: AiUsageGuard = Depends(get_ai_usage_guard),
    email_verification_guard: EmailVerificationGuard = Depends(get_email_verification_guard),
    writing_segment_repository: SqlAlchemyWritingSegmentRepository = Depends(get_writing_segment_repository),
) -> SendChatMessageUseCase:
    return SendChatMessageUseCase(
        conversation_repository,
        message_repository,
        agent_repository,
        project_repository,
        writing_profile_repository,
        profile_characteristic_repository,
        memory_record_repository,
        search_knowledge_use_case,
        work_item_repository,
        content_store,
        unit_of_work,
        ai_usage_guard,
        email_verification_guard,
        writing_segment_repository=writing_segment_repository,
    )


def get_get_chat_reply_status_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
) -> GetChatReplyStatusUseCase:
    return GetChatReplyStatusUseCase(conversation_repository, agent_repository, work_item_repository)


def get_retry_chat_reply_use_case(
    conversation_repository: SqlAlchemyConversationRepository = Depends(get_conversation_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    work_item_repository: WorkItemRepository = Depends(get_work_item_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> RetryChatReplyUseCase:
    return RetryChatReplyUseCase(conversation_repository, agent_repository, work_item_repository, unit_of_work)


def get_list_memory_use_case(
    memory_record_repository: SqlAlchemyMemoryRecordRepository = Depends(get_memory_record_repository),
    memory_provenance_link_repository: SqlAlchemyMemoryProvenanceLinkRepository = Depends(
        get_memory_provenance_link_repository
    ),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> ListMemoryUseCase:
    return ListMemoryUseCase(memory_record_repository, memory_provenance_link_repository, agent_repository)


def get_supersede_memory_record_use_case(
    memory_record_repository: SqlAlchemyMemoryRecordRepository = Depends(get_memory_record_repository),
    memory_provenance_link_repository: SqlAlchemyMemoryProvenanceLinkRepository = Depends(
        get_memory_provenance_link_repository
    ),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> SupersedeMemoryRecordUseCase:
    return SupersedeMemoryRecordUseCase(
        memory_record_repository, memory_provenance_link_repository, agent_repository, unit_of_work
    )


def get_get_writing_profile_use_case(
    writing_profile_repository: SqlAlchemyWritingProfileRepository = Depends(get_writing_profile_repository),
    profile_characteristic_repository: SqlAlchemyProfileCharacteristicRepository = Depends(
        get_profile_characteristic_repository
    ),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
) -> GetWritingProfileUseCase:
    return GetWritingProfileUseCase(writing_profile_repository, profile_characteristic_repository, agent_repository)


def get_reset_writing_profile_use_case(
    writing_profile_repository: SqlAlchemyWritingProfileRepository = Depends(get_writing_profile_repository),
    agent_repository: SqlAlchemyAgentRepository = Depends(get_agent_repository),
    unit_of_work: SqlAlchemyUnitOfWork = Depends(get_unit_of_work),
) -> ResetWritingProfileUseCase:
    return ResetWritingProfileUseCase(writing_profile_repository, agent_repository, unit_of_work)

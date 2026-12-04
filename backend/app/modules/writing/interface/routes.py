from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status

from app.api.exception_handlers import ErrorResponse
from app.core.config import get_settings
from app.core.dependencies import (
    get_apply_segment_template_use_case,
    get_create_writing_segment_use_case,
    get_current_user_id,
    get_delete_conversation_use_case,
    get_delete_writing_segment_use_case,
    get_extract_writing_style_profile_use_case,
    get_get_chat_reply_status_use_case,
    get_get_writing_profile_use_case,
    get_list_conversation_messages_use_case,
    get_list_conversations_use_case,
    get_list_memory_use_case,
    get_list_segment_templates_use_case,
    get_list_writing_segments_use_case,
    get_list_writing_style_documents_use_case,
    get_reset_writing_profile_use_case,
    get_retry_chat_reply_use_case,
    get_send_chat_message_use_case,
    get_start_conversation_use_case,
    get_supersede_memory_record_use_case,
    get_update_writing_segment_use_case,
    get_upload_writing_style_document_use_case,
)
from app.core.document_formats import looks_like_a_supported_document
from app.core.exceptions import MaliciousUploadError, UnsupportedUploadFormatError
from app.core.pagination import DEFAULT_LIST_LIMIT, MAX_LIST_LIMIT
from app.core.rate_limit import limiter
from app.core.uploads import read_upload_within_limit
from app.core.virus_scan import is_known_malicious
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
    MemoryRecordWithProvenance,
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
from app.modules.writing.interface.schemas import (
    ApplySegmentTemplateResponse,
    ChatMessageListResponse,
    ChatReplyStatusResponse,
    ConversationListResponse,
    ConversationResponse,
    CreateWritingSegmentRequest,
    ExtractWritingStyleProfileRequest,
    MemoryRecordListResponse,
    MemoryRecordResponse,
    SegmentTemplateListResponse,
    SendChatMessageRequest,
    StartConversationRequest,
    SupersedeMemoryRecordRequest,
    UpdateWritingSegmentRequest,
    WritingProfileViewResponse,
    WritingSegmentListResponse,
    WritingSegmentResponse,
    WritingStyleDocumentListResponse,
    WritingStyleDocumentResponse,
    WritingStyleProfileExtractionResponse,
)

router = APIRouter(prefix="/writing", tags=["writing"])


@router.post(
    "/style-profile/documents",
    response_model=WritingStyleDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
        413: {"model": ErrorResponse, "description": "The uploaded file exceeds the server's maximum allowed size."},
        422: {
            "model": ErrorResponse,
            "description": "Invalid title/format/content, a file that isn't plain text/.docx/PDF, or (only when VirusTotal scanning is configured) a known-malicious file. Malformed request bodies use FastAPI's own validation error shape instead.",
        },
        429: {"model": ErrorResponse, "description": "Too many uploads from this client."},
        500: {"model": ErrorResponse, "description": "Storage failure or unexpected internal failure."},
    },
)
# 2026-09-19 production security pass: same cost profile as /projects/{id}/documents uploads.
@limiter.limit("20/minute")
async def upload_writing_style_document(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(...),
    format: str = Form(...),
    author: str | None = Form(None),
    source: str | None = Form(None),
    user_id: int = Depends(get_current_user_id),
    use_case: UploadWritingStyleDocumentUseCase = Depends(get_upload_writing_style_document_use_case),
) -> WritingStyleDocumentResponse:
    """Accept a writing-style source document for the authenticated user's own Writing
    Profile (Stage 3 of Project Writing; SRS WR-010). No `agent_id`/`project_id`/`profile_id`
    is accepted from the client - the Agent, its one Project, and its Writing Profile
    (created on first upload if none exists yet) are all resolved server-side from the
    authenticated identity (ADR-010), the same ownership principle already established for
    `POST /projects/{project_id}/documents`.

    No AI call, no retrieval, no Work Item, and no semantic style extraction happens here -
    this endpoint only accepts and persists source material for a later stage.
    """
    content = await read_upload_within_limit(file, max_bytes=get_settings().max_upload_size_bytes)
    if not looks_like_a_supported_document(content):
        raise UnsupportedUploadFormatError()
    settings = get_settings()
    if settings.virustotal_api_key and is_known_malicious(content, api_key=settings.virustotal_api_key):
        raise MaliciousUploadError()
    extension = Path(file.filename).suffix.lstrip(".") if file.filename else ""

    upload = use_case.execute(
        user_id=user_id,
        title=title,
        format=format,
        content=content,
        author=author,
        source=source,
        extension=extension,
    )
    return WritingStyleDocumentResponse.from_domain(upload)


@router.get(
    "/style-profile/documents",
    response_model=WritingStyleDocumentListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def list_writing_style_documents(
    limit: int = Query(DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(get_current_user_id),
    use_case: ListWritingStyleDocumentsUseCase = Depends(get_list_writing_style_documents_use_case),
) -> WritingStyleDocumentListResponse:
    """List the authenticated user's own already-uploaded writing-style samples (see
    `ListWritingStyleDocumentsUseCase`'s own docstring for the bug this closes). An Agent with
    none uploaded yet returns an empty list (200), not a 404.
    """
    documents, has_more = use_case.execute(user_id=user_id, limit=limit, offset=offset)
    return WritingStyleDocumentListResponse.from_domain(documents, has_more=has_more)


@router.post(
    "/style-profile/extract",
    response_model=WritingStyleProfileExtractionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "The authenticated user has no Agent yet, or a referenced document_id is not a usable sample for this Agent.",
        },
        409: {"model": ErrorResponse, "description": "This Writing Profile already has extracted characteristics."},
        422: {"model": ErrorResponse, "description": "No document_ids supplied, or a sample's content could not be used."},
        429: {"model": ErrorResponse, "description": "Too many extraction requests from this client."},
        502: {"model": ErrorResponse, "description": "The AI provider request failed."},
        503: {"model": ErrorResponse, "description": "The AI provider is not configured."},
    },
)
# 2026-09-19 production security pass: this makes a real AI provider call - the most directly
# cost-bearing route in the app alongside chat replies. 10/minute per user (not per IP, since
# 2026-10-23 - see app.core.rate_limit.rate_limit_key).
@limiter.limit("10/minute")
async def extract_writing_style_profile(
    request: Request,
    payload: ExtractWritingStyleProfileRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: ExtractWritingStyleProfileUseCase = Depends(get_extract_writing_style_profile_use_case),
) -> WritingStyleProfileExtractionResponse:
    """Stage 4 of Project Writing: derive real Profile Characteristics from already-uploaded
    writing-style samples via the existing TextGenerationProvider (SRS WR-010/WR-011). The
    caller names exactly which of their own previously-uploaded document_ids to analyze - no
    field on Research Document distinguishes a style sample otherwise (Stage 4 report §4).
    Ownership is resolved entirely from the authenticated identity, never from the request
    body. Running this twice against a profile that already has characteristics is refused
    (409) - the frozen model specifies no regeneration semantics for Profile Characteristic
    yet (Stage 4 report, Deviations).
    """
    result = use_case.execute(user_id=user_id, document_ids=payload.document_ids)
    return WritingStyleProfileExtractionResponse.from_domain(result)


@router.get(
    "/style-profile",
    response_model=WritingProfileViewResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "The authenticated user has no Agent yet, or their Agent has no active Writing Profile yet.",
        },
    },
)
def get_writing_profile(
    user_id: int = Depends(get_current_user_id),
    use_case: GetWritingProfileUseCase = Depends(get_get_writing_profile_use_case),
) -> WritingProfileViewResponse:
    """Fetch the authenticated user's own Agent's active Writing Profile and its
    characteristics."""
    return WritingProfileViewResponse.from_domain(use_case.execute(user_id=user_id))


@router.delete(
    "/style-profile",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "The authenticated user has no Agent yet, or their Agent has no active Writing Profile.",
        },
    },
)
def reset_writing_profile(
    user_id: int = Depends(get_current_user_id),
    use_case: ResetWritingProfileUseCase = Depends(get_reset_writing_profile_use_case),
) -> None:
    """Deactivates the active Writing Profile (2026-09-30) so `POST /writing/style-profile/
    extract` can run again from scratch - recovery for a bad extraction (e.g. one that leaked a
    sample's actual content instead of describing its style) without wiping the whole workspace
    the way `DELETE /agents/me` would. The old profile and its characteristics are preserved,
    simply no longer active - see ResetWritingProfileUseCase's own docstring.
    """
    use_case.execute(user_id=user_id)


# --- Writing Segments (2026-10-02) ----------------------------------------------------------


@router.post(
    "/segments",
    response_model=WritingSegmentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
        409: {
            "model": ErrorResponse,
            "description": "A segment with this name already exists, or the maximum number of segments was reached.",
        },
        422: {"model": ErrorResponse, "description": "Blank name/instructions, or too long."},
    },
)
def create_writing_segment(
    payload: CreateWritingSegmentRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: CreateWritingSegmentUseCase = Depends(get_create_writing_segment_use_case),
) -> WritingSegmentResponse:
    """Creates a named project segment (e.g. "Background of the Study") with its own saved
    writing instructions - requested directly: "extra instructions for different segments of
    the project". Selecting this segment on a later `POST .../messages` call
    (`segment_id`) applies its instructions to that specific message's generation.
    """
    segment = use_case.execute(user_id=user_id, name=payload.name, instructions=payload.instructions)
    return WritingSegmentResponse.from_domain(segment)


@router.get(
    "/segments",
    response_model=WritingSegmentListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def list_writing_segments(
    user_id: int = Depends(get_current_user_id),
    use_case: ListWritingSegmentsUseCase = Depends(get_list_writing_segments_use_case),
) -> WritingSegmentListResponse:
    """Lists every Writing Segment the authenticated user's own Agent has defined, alphabetical
    by name - the set a client offers as a selector before sending a chat message.
    """
    return WritingSegmentListResponse.from_domain(use_case.execute(user_id=user_id))


@router.patch(
    "/segments/{segment_id}",
    response_model=WritingSegmentResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Writing Segment, or it does not belong to the authenticated user.",
        },
        409: {"model": ErrorResponse, "description": "Another segment already has this name."},
        422: {"model": ErrorResponse, "description": "Blank name/instructions, or too long."},
    },
)
def update_writing_segment(
    segment_id: int,
    payload: UpdateWritingSegmentRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: UpdateWritingSegmentUseCase = Depends(get_update_writing_segment_use_case),
) -> WritingSegmentResponse:
    """Edits a Writing Segment's name and/or instructions in place - no versioning or history,
    see WritingSegment's own docstring for why that's the right semantics here.
    """
    segment = use_case.execute(
        user_id=user_id, segment_id=segment_id, name=payload.name, instructions=payload.instructions
    )
    return WritingSegmentResponse.from_domain(segment)


@router.delete(
    "/segments/{segment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Writing Segment, or it does not belong to the authenticated user.",
        },
    },
)
def delete_writing_segment(
    segment_id: int,
    user_id: int = Depends(get_current_user_id),
    use_case: DeleteWritingSegmentUseCase = Depends(get_delete_writing_segment_use_case),
) -> None:
    """Permanently removes a Writing Segment (a hard delete - see WritingSegmentRepository's
    own docstring for why no soft-delete/history is needed here). A conversation that already
    used this segment keeps whatever was generated; only future messages lose the option to
    select it.
    """
    use_case.execute(user_id=user_id, segment_id=segment_id)


@router.get(
    "/segment-templates",
    response_model=SegmentTemplateListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
    },
)
def list_segment_templates(
    user_id: int = Depends(get_current_user_id),
    use_case: ListSegmentTemplatesUseCase = Depends(get_list_segment_templates_use_case),
) -> SegmentTemplateListResponse:
    """Lists the guide catalogue as Segment Templates (2026-12-04): the seeded formats plus
    this account's own imports, never another account's. Not scoped to an Agent - a template is
    only ever applied, never created, through this API.
    """
    return SegmentTemplateListResponse.from_domain(use_case.execute(user_id=user_id))


@router.post(
    "/segment-templates/{template_id}/apply",
    response_model=ApplySegmentTemplateResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Segment Template, or the authenticated user has no Agent yet.",
        },
    },
)
def apply_segment_template(
    template_id: str,
    user_id: int = Depends(get_current_user_id),
    use_case: ApplySegmentTemplateUseCase = Depends(get_apply_segment_template_use_case),
) -> ApplySegmentTemplateResponse:
    """Creates the Writing Segments a built-in template defines, on the caller's own Agent -
    safe to call more than once (e.g. after a workspace reset): anything that already exists by
    name is reported under `skipped_existing` rather than failing the whole call. 200, not 201:
    a partial/no-op application (everything already existed) is still a successful response,
    not a creation in the REST sense.
    """
    result = use_case.execute(user_id=user_id, template_id=template_id)
    return ApplySegmentTemplateResponse.from_domain(result)


# --- Persistent Brain v2: Memory inspection -------------------------------------------------


@router.get(
    "/memory",
    response_model=MemoryRecordListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def list_memory(
    limit: int = Query(DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(get_current_user_id),
    use_case: ListMemoryUseCase = Depends(get_list_memory_use_case),
) -> MemoryRecordListResponse:
    """Lists the authenticated user's own Agent's current Memory Records with provenance
    (Persistent Brain v2: "let the user see what the brain remembers, show provenance"). An
    Agent with no memory yet returns an empty list (200), not a 404.
    """
    records, has_more = use_case.execute(user_id=user_id, limit=limit, offset=offset)
    return MemoryRecordListResponse.from_domain(records, has_more=has_more)


@router.post(
    "/memory/{record_id}/supersede",
    response_model=MemoryRecordResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Memory Record, or it does not belong to the authenticated user.",
        },
        409: {"model": ErrorResponse, "description": "The Memory Record has already been superseded."},
        422: {"model": ErrorResponse, "description": "Blank content."},
    },
)
def supersede_memory_record(
    record_id: int,
    request: SupersedeMemoryRecordRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: SupersedeMemoryRecordUseCase = Depends(get_supersede_memory_record_use_case),
) -> MemoryRecordResponse:
    """User-initiated correction: replaces a current Memory Record's content with a new one the
    user asserts, and marks the old one superseded (Persistent Brain v2 - "eventually allow
    correction... according to the frozen rules"). The new record's provenance is the user's
    own input, not an AI call.
    """
    new_record = use_case.execute(
        user_id=user_id, record_id=record_id, content=request.content, rationale=request.rationale
    )
    # The new record's own provenance link (source_type=user_input) was just created by the use
    # case but isn't returned to avoid an extra repository round trip here - the response shows
    # an empty provenance list for it; a subsequent GET /memory reflects it in full.
    return MemoryRecordResponse.from_domain(MemoryRecordWithProvenance(record=new_record, provenance=[]))


# --- Persistent Brain Decision 3: Agent Workspace chat -------------------------------------


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def start_conversation(
    request: StartConversationRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: StartConversationUseCase = Depends(get_start_conversation_use_case),
) -> ConversationResponse:
    """Opens a new Agent Workspace conversation (Persistent Brain Decision 3). No agent_id is
    accepted from the client.
    """
    conversation = use_case.execute(user_id=user_id, title=request.title)
    return ConversationResponse.from_domain(conversation)


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def list_conversations(
    limit: int = Query(DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(get_current_user_id),
    use_case: ListConversationsUseCase = Depends(get_list_conversations_use_case),
) -> ConversationListResponse:
    """Lists every Conversation owned by the authenticated user's own Agent."""
    conversations, has_more = use_case.execute(user_id=user_id, limit=limit, offset=offset)
    return ConversationListResponse.from_domain(conversations, has_more=has_more)


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Conversation, or it does not belong to the authenticated user, or it was already deleted.",
        },
    },
)
def delete_conversation(
    conversation_id: int,
    user_id: int = Depends(get_current_user_id),
    use_case: DeleteConversationUseCase = Depends(get_delete_conversation_use_case),
) -> None:
    """Soft-deletes a Conversation - its Messages are preserved, but it disappears from
    `GET /writing/conversations` and can no longer be read from or sent to.
    """
    use_case.execute(user_id=user_id, conversation_id=conversation_id)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=ChatMessageListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Conversation, or it does not belong to the authenticated user.",
        },
    },
)
def list_conversation_messages(
    conversation_id: int,
    limit: int = Query(DEFAULT_LIST_LIMIT, ge=1, le=MAX_LIST_LIMIT),
    offset: int = Query(0, ge=0),
    user_id: int = Depends(get_current_user_id),
    use_case: ListConversationMessagesUseCase = Depends(get_list_conversation_messages_use_case),
) -> ChatMessageListResponse:
    """Lists a Conversation's Messages, oldest first - the client's own chat history view."""
    messages, has_more = use_case.execute(
        user_id=user_id, conversation_id=conversation_id, limit=limit, offset=offset
    )
    return ChatMessageListResponse.from_domain(messages, has_more=has_more)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ChatReplyStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Conversation, or it does not belong to the authenticated user. Also "
            "returned when segment_id is set but does not reference a Writing Segment owned by this Agent.",
        },
        422: {"model": ErrorResponse, "description": "Blank content."},
        429: {"model": ErrorResponse, "description": "Too many messages sent from this client."},
    },
)
# 2026-09-19 production security pass: each message enqueues a real AI provider call (via the
# Work Item executor) - the other most directly cost-bearing route alongside style extraction.
@limiter.limit("20/minute")
def send_chat_message(
    request: Request,
    conversation_id: int,
    payload: SendChatMessageRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: SendChatMessageUseCase = Depends(get_send_chat_message_use_case),
) -> ChatReplyStatusResponse:
    """Sends one chat message and enqueues its reply through the existing Work Item mechanism
    (Persistent Brain Decision 3) - the same asynchronous pattern `POST /writing/drafts/
    {draft_id}/generate` already uses. The message itself is persisted synchronously here;
    the AI reply is generated later, in the Work Item executor, and appears as a new Message
    once `GET /writing/conversations/{conversation_id}/messages` is polled again.

    `segment_id` (2026-10-02), when set, applies that Writing Segment's saved instructions to
    this specific message's generation - see SendChatMessageUseCase's own docstring.
    """
    work_item = use_case.execute(
        user_id=user_id, conversation_id=conversation_id, content=payload.content, segment_id=payload.segment_id
    )
    return ChatReplyStatusResponse.from_domain(conversation_id=conversation_id, work_item=work_item)


@router.get(
    "/conversations/{conversation_id}/reply-status/{work_item_id}",
    response_model=ChatReplyStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Conversation, or no such Work Item belonging to it.",
        },
    },
)
def get_chat_reply_status(
    conversation_id: int,
    work_item_id: int,
    user_id: int = Depends(get_current_user_id),
    use_case: GetChatReplyStatusUseCase = Depends(get_get_chat_reply_status_use_case),
) -> ChatReplyStatusResponse:
    """Lets the client poll a specific reply's real state (`queued`/`running`/`succeeded`/
    `failed`) and, once `failed`, the real reason - instead of only ever inferring completion
    from a new Message appearing (still the fast path on success; this is what closes the gap
    once it doesn't).
    """
    work_item = use_case.execute(user_id=user_id, conversation_id=conversation_id, work_item_id=work_item_id)
    return ChatReplyStatusResponse.from_domain(conversation_id=conversation_id, work_item=work_item)


@router.post(
    "/conversations/{conversation_id}/reply-status/{work_item_id}/retry",
    response_model=ChatReplyStatusResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "No such Conversation, or no such Work Item belonging to it.",
        },
        409: {
            "model": ErrorResponse,
            "description": "The reply has not failed - only a failed reply can be retried.",
        },
    },
)
def retry_chat_reply(
    conversation_id: int,
    work_item_id: int,
    user_id: int = Depends(get_current_user_id),
    use_case: RetryChatReplyUseCase = Depends(get_retry_chat_reply_use_case),
) -> ChatReplyStatusResponse:
    """Re-enqueues a `failed` chat reply generation, mirroring `POST /projects/{project_id}/
    documents/{document_id}/retry`'s established pattern exactly."""
    work_item = use_case.execute(user_id=user_id, conversation_id=conversation_id, work_item_id=work_item_id)
    return ChatReplyStatusResponse.from_domain(conversation_id=conversation_id, work_item=work_item)

from fastapi import APIRouter, Depends, status

from app.api.exception_handlers import ErrorResponse
from app.core.dependencies import (
    get_current_user_id,
    get_list_project_chapters_use_case,
    get_save_section_content_use_case,
    get_start_project_chapters_use_case,
)
from app.modules.chapter.application.chapters import (
    ListProjectChaptersUseCase,
    SaveSectionContentUseCase,
    StartProjectChaptersUseCase,
)
from app.modules.chapter.interface.schemas import (
    ChapterListResponse,
    ChapterSectionResponse,
    SaveSectionContentRequest,
    StartProjectChaptersRequest,
)

router = APIRouter(prefix="/chapters", tags=["chapters"])


@router.get(
    "",
    response_model=ChapterListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "The authenticated user has no Agent yet."},
    },
)
def list_project_chapters(
    user_id: int = Depends(get_current_user_id),
    use_case: ListProjectChaptersUseCase = Depends(get_list_project_chapters_use_case),
) -> ChapterListResponse:
    """The account's Chapter 1-3 outline, each section with its stored text and word count.
    Empty until the project is started - an account with no chapters is not an error.
    """
    return ChapterListResponse.from_domain(use_case.execute(user_id=user_id))


@router.post(
    "",
    response_model=ChapterListResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "The authenticated user has no Agent yet, or the guide is not visible.",
        },
        409: {
            "model": ErrorResponse,
            "description": "This project already has chapters, pinned to a guide.",
        },
    },
)
def start_project_chapters(
    payload: StartProjectChaptersRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: StartProjectChaptersUseCase = Depends(get_start_project_chapters_use_case),
) -> ChapterListResponse:
    """Creates Chapters 1-3 with every section the chosen guide defines, pinned to its current
    version. Refuses when the project already has chapters: re-shaping written work is the
    student's decision, not a side effect of choosing another format.
    """
    return ChapterListResponse.from_domain(
        use_case.execute(user_id=user_id, guide_slug=payload.guide_slug)
    )


@router.put(
    "/sections/{section_id}",
    response_model=ChapterSectionResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {
            "model": ErrorResponse,
            "description": "The authenticated user has no Agent yet, or no such section for this account.",
        },
        422: {"model": ErrorResponse, "description": "The content is blank or too long."},
    },
)
def save_chapter_section_content(
    section_id: int,
    payload: SaveSectionContentRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: SaveSectionContentUseCase = Depends(get_save_section_content_use_case),
) -> ChapterSectionResponse:
    """Stores the text written for one section under its chapter, and returns it with its word
    count. A section belonging to another account is reported as not found.
    """
    return ChapterSectionResponse.from_domain(
        use_case.execute(user_id=user_id, section_id=section_id, content=payload.content)
    )

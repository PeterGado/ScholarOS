from fastapi import APIRouter, Depends, status

from app.api.exception_handlers import ErrorResponse
from app.core.dependencies import (
    get_current_user_id,
    get_import_guide_use_case,
    get_list_guides_use_case,
    get_preview_guide_use_case,
)
from app.modules.guide.application.guides import (
    ImportGuideUseCase,
    ListGuidesUseCase,
    PreviewGuideUseCase,
)
from app.modules.guide.interface.schemas import (
    GuideListResponse,
    GuidePreviewResponse,
    GuideSummaryResponse,
    ImportGuideRequest,
)

router = APIRouter(prefix="/guides", tags=["guides"])


@router.get(
    "",
    response_model=GuideListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
    },
)
def list_guides(
    user_id: int = Depends(get_current_user_id),
    use_case: ListGuidesUseCase = Depends(get_list_guides_use_case),
) -> GuideListResponse:
    """Every guide this account can choose: the seeded Nigerian formats, the FELC example, and
    this account's own imports. A guide from another account is never listed.
    """
    return GuideListResponse.from_domain(use_case.execute(user_id=user_id))


@router.get(
    "/{slug}",
    response_model=GuidePreviewResponse,
    status_code=status.HTTP_200_OK,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        404: {"model": ErrorResponse, "description": "No visible guide with this slug."},
    },
)
def preview_guide(
    slug: str,
    user_id: int = Depends(get_current_user_id),
    use_case: PreviewGuideUseCase = Depends(get_preview_guide_use_case),
) -> GuidePreviewResponse:
    """Shows the chapters and ordered rules a guide would apply, with the note that this is
    ScholarOS's interpretation of a department format, before anyone generates with it.
    """
    return GuidePreviewResponse.from_domain(use_case.execute(user_id=user_id, slug=slug))


@router.post(
    "/import",
    response_model=GuideSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        401: {"model": ErrorResponse, "description": "Missing, malformed, unknown, or ended session."},
        409: {
            "model": ErrorResponse,
            "description": "That guide slug and version already exist, or belong to another account.",
        },
        422: {"model": ErrorResponse, "description": "The guide document is invalid; the message names the field."},
    },
)
def import_guide(
    payload: ImportGuideRequest,
    user_id: int = Depends(get_current_user_id),
    use_case: ImportGuideUseCase = Depends(get_import_guide_use_case),
) -> GuideSummaryResponse:
    """Validates a guide document and stores it as one new version - never overwriting a
    version a project may already have generated with. A failed validation changes nothing.
    """
    guide = use_case.execute(user_id=user_id, payload=payload.guide)
    return GuideSummaryResponse.from_domain(guide)

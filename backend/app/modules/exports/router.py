"""Export endpoint (DE-API-09, FR-EXP-01…04)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import STAFF, Principal, require_roles
from app.modules.exports import service
from app.modules.exports.render import MEDIA_TYPES
from app.modules.reporting.filters import ReportFilters, report_filters

router = APIRouter(tags=["exports"])


@router.get(
    "/exports/{report}",
    response_class=Response,
    responses={200: {"content": {t: {} for t in MEDIA_TYPES.values()}, "description": "File"}},
)
def export(
    report: service.ReportKind,
    format: service.Format = "xlsx",
    f: ReportFilters = Depends(report_filters),
    p: Principal = Depends(require_roles(*STAFF)),
    db: Session = Depends(get_db),
) -> Response:
    """Daily report (one row per employee-day) or monthly report (one row per employee and
    month), as PDF, XLSX or CSV. Respects the filters and the caller's scope; the period
    (`date_from`, `date_to`) is required. Audited."""
    content, media_type, filename = service.export(db, p, report, format, f)
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

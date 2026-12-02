"""Routes for downloading approved change reports."""

from flask import Blueprint, Response, jsonify

from app.models import AnnualRound
from app.services.excel_service import create_approved_changes_excel
from database import get_database_manager

api = Blueprint("review", __name__, url_prefix="/api")

EXCEL_MIMETYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


@api.get(
    "/annual-rounds/<int:annual_round_id>/approved-changes.xlsx",
)
def download_approved_changes(annual_round_id: int) -> Response:
    """Download the approved changes Excel file for a given annual round."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        try:
            excel_bytes = create_approved_changes_excel(
                session=session,
                annual_round_id=annual_round_id,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422

    return Response(
        excel_bytes,
        mimetype=EXCEL_MIMETYPE,
        headers={
            "Content-Disposition": (
                f'attachment; filename="godkendte-aendringer-'
                f'{annual_round_id}.xlsx"'
            ),
        },
    )
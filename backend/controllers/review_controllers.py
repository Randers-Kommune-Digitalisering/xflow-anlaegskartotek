"""Handle downloading approved change reports."""

from flask import Response, jsonify
from sqlalchemy import select

from models import (
    AnnualRound,
    Department,
    ReportedChange,
    RoundDepartment,
    Submission,
)
from services.excel_service import create_approved_changes_excel
from database import get_database_manager

EXCEL_MIMETYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


def list_round_changes(
        annual_round_id: int,
) -> tuple[Response, int]:
    """List all reported changes for an annual round."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        statement = (
            select(ReportedChange, Submission, RoundDepartment, Department)
            .join(
                Submission,
                ReportedChange.submission_id == Submission.id,
            )
            .join(
                RoundDepartment,
                Submission.round_department_id == RoundDepartment.id,
            )
            .join(
                Department,
                RoundDepartment.department_id == Department.id,
            )
            .where(RoundDepartment.annual_round_id == annual_round_id)
            .order_by(Department.profit_center_text, ReportedChange.id)
        )

        rows = session.execute(statement).all()

        changes = [
            {
                "id": change.id,
                "submission_id": submission.id,
                "round_department_id": round_department.id,
                "department": department.profit_center_text,
                "source": submission.source.value,
                "change_type": change.change_type.value,
                "description": change.description,
                "voucher_number": change.voucher_number,
                "change_date": (
                    change.change_date.isoformat()
                    if change.change_date
                    else None
                ),
                "amount": (
                    str(change.amount)
                    if change.amount is not None
                    else None
                ),
                "notes": change.notes,
                "approval_status": change.approval_status.value,
            }
            for change, submission, round_department, department in rows
        ]

        return jsonify({"changes": changes}), 200


def download_approved_changes(
    annual_round_id: int,
) -> Response | tuple[Response, int]:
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

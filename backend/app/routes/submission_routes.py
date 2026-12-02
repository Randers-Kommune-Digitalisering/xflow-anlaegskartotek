"""Confirm incoming reports and create submissions."""

import logging

from flask import Blueprint, Response, jsonify, request

from app.models import IncomingXflowReport
from app.services.confirm_xflow_report import confirm_xflow_report
from database import get_database_manager


api = Blueprint("submissions", __name__, url_prefix="/api")
logger = logging.getLogger(__name__)


@api.post("/xflow-reports/<int:report_id>/confirm")
def confirm_report(report_id: int) -> Response:
    """Attach an incoming report to a selected department and create a submission."""
    if not request.is_json:
        return jsonify({"error": "Expected JSON"}), 415

    payload = request.get_json()
    round_department_id = (
        payload.get("round_department_id")
        if isinstance(payload, dict)
        else None
    )

    if (
        isinstance(round_department_id, bool)
        or not isinstance(round_department_id, int)
    ):
        return jsonify({"error": "Invalid round_department_id"}), 400

    with get_database_manager().get_session() as session:
        if session.get(IncomingXflowReport, report_id) is None:
            return jsonify({"error": "Report not found"}), 404

        try:
            submission = confirm_xflow_report(
                session=session,
                report_id=report_id,
                round_department_id=round_department_id,
            )
        except ValueError as exc:
            session.rollback()
            return jsonify({"error": str(exc)}), 400

        session.commit()

        logger.info(
            "XFlow report confirmed: report=%s, submission=%s",
            report_id,
            submission.id,
        )
        return jsonify({
            "report_id": report_id,
            "submission_id": submission.id,
            "round_department_id": round_department_id
        }), 201
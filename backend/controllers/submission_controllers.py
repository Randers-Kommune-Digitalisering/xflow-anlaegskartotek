"""Handle confirmation of incoming reports and creation of submissions."""

import logging

from flask import Response, jsonify, request
from sqlalchemy import func, select

from database import get_database_manager
from models import AnnualRound, IncomingXflowReport, RoundStatus
from services.confirm_xflow_report import confirm_xflow_report
from services.department_matching import (
    department_choices_for_round,
    mark_suggested_departments,
)


logger = logging.getLogger(__name__)


def count_unmatched_submissions(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Count incoming XFlow submissions that have not been confirmed."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        count = session.scalar(
            select(func.count(IncomingXflowReport.id)).where(
                IncomingXflowReport.annual_round_id == annual_round_id,
                IncomingXflowReport.submission_id.is_(None),
            ),
        )
        return jsonify({"count": count}), 200


def list_unmatched_submissions(
        annual_round_id: int,
) -> tuple[Response, int]:
    """List incoming XFlow submissions that have not been confirmed."""
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        reports = session.scalars(
            select(IncomingXflowReport)
            .where(
                IncomingXflowReport.annual_round_id == annual_round_id,
                IncomingXflowReport.submission_id.is_(None),
            )
            .order_by(
                IncomingXflowReport.received_at,
                IncomingXflowReport.id,
            ),
        ).all()
        departments = department_choices_for_round(
            session=session,
            annual_round_id=annual_round_id,
        )

        return jsonify({
            "reports": [
                {
                    "id": report.id,
                    "institution_name": report.institution_name,
                    "contact_name": report.contact_name,
                    "received_at": report.received_at.isoformat(),
                    "departments": mark_suggested_departments(
                        departments=departments,
                        submitted_name=report.institution_name,
                    ),
                }
                for report in reports
            ],
        }), 200


def confirm_report(report_id: int) -> tuple[Response, int]:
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
        incoming_report = session.get(IncomingXflowReport, report_id)
        if incoming_report is None:
            return jsonify({"error": "Report not found"}), 404

        annual_round = session.get(
            AnnualRound,
            incoming_report.annual_round_id,
        )
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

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
            "round_department_id": round_department_id,
        }), 201

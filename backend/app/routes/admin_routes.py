"""Admin routes for sending mails."""

import datetime
import select

from flask import Blueprint, Response, jsonify

from app.models import (
    AnnualRound,
    AssetImport,
    ContactPerson,
    DepartmentContact,
    EmailLog,
    EmailStatus,
    EmailType,
    HandlingMethod,
    ImportedAsset,
    ImportStatus,
    RoundDepartment,
)
from app.services.email_service import AssetEmailService

import logging

from backend.database import get_database_manager


api = Blueprint("admin_api", __name__, url_prefix="/api")
logger = logging.getLogger(__name__)


@api.post("/annual-rounds/<int:annual_round_id>/xflow-invitations")
def send_xflow_invitations(annual_round_id: int) -> Response:
    """Send invitation email to departments, that have not received one yet."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.deadline is None:
            return jsonify({"error": "Annual round deadline not set"}), 409

        if annual_round.active_import_id is None:
            return jsonify({
                "error": "Annual round has no active asset import",
            }), 409

        asset_import = session.get(
            AssetImport,
            annual_round.active_import_id,
        )
        if (
            asset_import is None
            or asset_import.status != ImportStatus.COMPLETED
        ):
            return jsonify({
                "error": "Annual round has no completed active import",
            }), 409

        round_departments = session.scalars(
            select(RoundDepartment).where(
                RoundDepartment.annual_round_id == annual_round_id,
                RoundDepartment.handling_method == HandlingMethod.XFLOW,
            ),
        ).all()

        email_service = AssetEmailService()
        results = []
        sent_count = 0
        failed_count = 0

        for round_department in round_departments:
            department = round_department.department

            contacts = session.scalars(
                select(ContactPerson)
                .join(
                    DepartmentContact,
                    DepartmentContact.contact_person_id == ContactPerson.id,
                )
                .where(
                    DepartmentContact.department_id == department.id,
                    DepartmentContact.is_active.is_(True),
                    ContactPerson.is_active.is_(True),
                ),
            ).all()

            sent_recipients = {
                recipient.strip().lower()
                for recipient in session.scalars(
                    select(EmailLog.recipient).where(
                        EmailLog.round_department_id == round_department.id,
                        EmailLog.email_type == EmailType.INVITATION,
                        EmailLog.status == EmailStatus.SENT,
                    ),
                )
            }

            assets = session.scalars(
                select(ImportedAsset).where(
                    ImportedAsset.asset_import_id == annual_round.active_import_id,
                    ImportedAsset.department_id == department.id,
                ),
            ).all()

            department_sent = 0
            department_failed = 0

            if not contacts:
                department_failed = 1
                failed_count += 1
                results.append({
                    "round_department_id": round_department.id,
                    "status": "failed",
                    "error": "No active contacts for department",
                })
                continue

            for contact in contacts:
                recipient = contact.email.strip().lower()
                if recipient in sent_recipients:
                    continue

                email_log = EmailLog(
                    round_department_id=round_department.id,
                    recipient=recipient,
                    email_type=EmailType.INVITATION,
                    status=EmailStatus.CREATED,
                )
                session.add(email_log)
                session.flush()

                try:
                    email_service.send_report_email(
                        recipient=recipient,
                        recipient_name=contact.name,
                        profit_center=department.profit_center_text,
                        fiscal_year=annual_round.fiscal_year,
                        deadline=annual_round.deadline,
                        assets=assets,
                    )
                except Exception as exc:
                    email_log.status = EmailStatus.FAILED
                    email_log.error_description = type(exc).__name__
                    department_failed += 1
                    failed_count += 1
                    logger.warning(
                        "XFlow invitation failed: round_department=%s "
                        "error_type=%s",
                        round_department.id,
                        type(exc).__name__,
                    )
                else:
                    email_log.status = EmailStatus.SENT
                    email_log.sent_at = datetime.datetime.now(datetime.timezone.utc)
                    department_sent += 1
                    sent_count += 1

            if department_sent and department_failed:
                status = "partial failure"
            elif department_sent:
                status = "sent"
            elif department_failed:
                status = "failed"
            else:
                status = "already_sent"

            results.append({
                "round_department_id": round_department.id,
                "status": status,
                "sent": department_sent,
                "failed": department_failed,
            })

        session.commit()

        logger.info(
            "Xflow invitation processed: round=%s sent=% failed=%s",
            annual_round_id,
            sent_count,
            failed_count,
        )
        return jsonify({
            "annual_round_id": annual_round_id,
            "sent": sent_count,
            "failed": failed_count,
            "departments": results,
        }), 200

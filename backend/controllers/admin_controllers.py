"""Handle administration of XFlow invitation emails."""

import datetime
import logging
from dataclasses import dataclass

from flask import Response, jsonify, request
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    AnnualRound,
    AssetImport,
    ContactPerson,
    DepartmentContact,
    DepartmentStatus,
    EmailLog,
    EmailStatus,
    EmailType,
    HandlingMethod,
    ImportedAsset,
    ImportStatus,
    IncomingXflowReport,
    RoundDepartment,
    RoundStatus,
)
from services.email_service import AssetEmailService
from database import get_database_manager


logger = logging.getLogger(__name__)


def create_annual_round() -> tuple[Response, int]:
    """Create a draft annual round."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    fiscal_year = payload.get("fiscal_year")
    if not isinstance(fiscal_year, int):
        return jsonify({"error": "Invalid fiscal_year"}), 400

    with get_database_manager().get_session() as session:
        existing_round = session.scalar(
            select(AnnualRound.id).where(
                AnnualRound.fiscal_year == fiscal_year,
            ),
        )
        if existing_round is not None:
            return jsonify({"error": "Annual round already exists"}), 409

        annual_round = AnnualRound(
            fiscal_year=fiscal_year,
            name=f"Regnskabsår {fiscal_year}",
            status=RoundStatus.DRAFT,
        )
        session.add(annual_round)
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "fiscal_year": annual_round.fiscal_year,
            "name": annual_round.name,
            "status": annual_round.status.value,
        }), 201


def update_annual_round_dates(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Update an annual round's start date and submission deadline."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    if "start_date" not in payload or "deadline" not in payload:
        return jsonify({
            "error": "Both start_date and deadline are required",
        }), 400

    dates: dict[str, datetime.date | None] = {}
    for field in ("start_date", "deadline"):
        value = payload[field]
        if value is None or value == "":
            dates[field] = None
            continue

        if not isinstance(value, str):
            return jsonify({"error": f"Invalid {field}"}), 400

        try:
            parsed_date = datetime.date.fromisoformat(value)
        except ValueError:
            return jsonify({"error": f"Invalid {field}"}), 400

        if parsed_date.isoformat() != value:
            return jsonify({"error": f"Invalid {field}"}), 400

        dates[field] = parsed_date

    if (
        dates["start_date"] is not None
        and dates["deadline"] is not None
        and dates["start_date"] > dates["deadline"]
    ):
        return jsonify({
            "error": "The deadline cannot be before the start date",
        }), 400

    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status == RoundStatus.COMPLETED:
            return jsonify({
                "error": "Completed annual rounds cannot be changed",
            }), 409

        annual_round.start_date = dates["start_date"]
        annual_round.deadline = dates["deadline"]
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "start_date": (
                annual_round.start_date.isoformat()
                if annual_round.start_date
                else None
            ),
            "deadline": (
                annual_round.deadline.isoformat()
                if annual_round.deadline
                else None
            ),
        }), 200


def activate_annual_round(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Activate a draft annual round after its dates and import are ready."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status != RoundStatus.DRAFT:
            return jsonify({
                "error": "Only draft annual rounds can be activated",
            }), 409

        if (
            annual_round.start_date is None
            or annual_round.deadline is None
        ):
            return jsonify({
                "error": "Set both the start date and deadline first",
            }), 409

        if annual_round.start_date > annual_round.deadline:
            return jsonify({
                "error": "The deadline cannot be before the start date",
            }), 409

        if annual_round.active_import_id is None:
            return jsonify({
                "error": "Activate a completed asset import first",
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
                "error": "Activate a completed asset import first",
            }), 409

        annual_round.status = RoundStatus.ACTIVE
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "status": annual_round.status.value,
        }), 200


def pause_annual_round(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Pause an active annual round."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status != RoundStatus.ACTIVE:
            return jsonify({
                "error": "Only active annual rounds can be paused",
            }), 409

        annual_round.status = RoundStatus.PAUSED
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "status": annual_round.status.value,
        }), 200


def resume_annual_round(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Resume a paused annual round."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status != RoundStatus.PAUSED:
            return jsonify({
                "error": "Only paused annual rounds can be resumed",
            }), 409

        if (
            annual_round.start_date is None
            or annual_round.deadline is None
            or annual_round.start_date > annual_round.deadline
        ):
            return jsonify({
                "error": "Valid dates are required before resuming",
            }), 409

        if annual_round.active_import_id is None:
            return jsonify({
                "error": "Activate a completed asset import before resuming",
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
                "error": "Acitvate a completed asset import before resuming",
            }), 409

        annual_round.status = RoundStatus.ACTIVE
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "status": annual_round.status.value,
        }), 200


def complete_annual_round(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Complete an active or paused annual round."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(
            AnnualRound, annual_round_id, with_for_update=True,
        )
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        if annual_round.status not in (
            RoundStatus.ACTIVE,
            RoundStatus.PAUSED,
        ):
            return jsonify({
                "error": "Only active or paused annual rounds can be completed",
                }), 409

        department_statuses = session.scalars(
            select(RoundDepartment.status).where(
                RoundDepartment.annual_round_id == annual_round_id,
            ),
        ).all()

        if not department_statuses:
            return jsonify({"error": "Annual round has no departments"}), 409

        if any(
            status != DepartmentStatus.COMPLETED
            for status in department_statuses
        ):
            return jsonify({
                "error": (
                    "All departments must be completed before "
                    "the annual round can be completed"
                ),
            }), 409

        unmatched_report = session.scalar(
            select(IncomingXflowReport.id)
            .where(
                IncomingXflowReport.annual_round_id == annual_round_id,
                IncomingXflowReport.submission_id.is_(None),
            )
            .limit(1),
        )
        if unmatched_report is not None:
            return jsonify({
                "error": (
                    "Unmatched XFlow reports must be handled before "
                    "the annual round can be completed"
                ),
            }), 409

        annual_round.status = RoundStatus.COMPLETED
        session.commit()

        return jsonify({
            "id": annual_round.id,
            "status": annual_round.status.value,
        }), 200


def preview_xflow_invitations(
        annual_round_id: int,
) -> tuple[Response, int]:
    """Return invitation readiness, recipients and a rendered email preview."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        asset_import, blockers = _invitation_blockers(session, annual_round)
        targets = _invitation_targets(session, annual_round_id)

        departments = [
            {
                "round_department_id": target.round_department.id,
                "name": target.round_department.department.profit_center_text,
                "recipients": [
                    {
                        "name": contact.name,
                        "email": contact.email.strip().lower(),
                    }
                    for contact in target.recipients
                ],
                "already_sent": target.already_sent_count,
                "status": (
                    "ready"
                    if target.recipients
                    else "already_sent"
                    if target.contacts
                    else "no_contacts"
                ),
                "sent_contacts": [
                    {
                        "name": contact.name,
                        "email": contact.email.strip().lower(),
                    }
                    for contact in target.contacts
                ] if target.contacts and not target.recipients else [],
            }
            for target in targets
        ]
        department_count = sum(bool(target.recipients) for target in targets)
        recipient_count = sum(len(target.recipients) for target in targets)
        requested_department_id = request.args.get(
            "round_department_id",
            type=int,
        )
        if (
            "round_department_id" in request.args
            and requested_department_id is None
        ):
            return jsonify({"error": "Invalid round_department_id"}), 400

        preview = None
        if (
            not blockers
            and asset_import is not None
            and annual_round.deadline is not None
        ):
            if requested_department_id is None:
                target = next(
                    (target for target in targets if target.contacts),
                    None,
                )
            else:
                target = next(
                    (
                        target
                        for target in targets
                        if (
                            target.round_department.id
                            == requested_department_id
                        )
                    ),
                    None,
                )

            if requested_department_id is not None and target is None:
                return jsonify({
                    "error": "Department is not included in this invitation",
                }), 404

            if target is not None and target.contacts:
                contact = (
                    target.recipients[0]
                    if target.recipients
                    else target.contacts[0]
                )
                assets = session.scalars(
                    select(ImportedAsset).where(
                        ImportedAsset.asset_import_id == asset_import.id,
                        ImportedAsset.department_id
                        == target.round_department.department_id,
                    ),
                ).all()
                subject, body = AssetEmailService().build_email(
                    recipient_name=contact.name,
                    profit_center=(
                        target.round_department.department.profit_center_text
                    ),
                    fiscal_year=annual_round.fiscal_year,
                    deadline=annual_round.deadline,
                    assets=assets,
                )
                preview = {
                    "round_department_id": target.round_department.id,
                    "department": (
                        target.round_department.department.profit_center_text
                    ),
                    "recipient_name": contact.name,
                    "recipient_email": contact.email.strip().lower(),
                    "subject": subject,
                    "html": body,
                }
            elif requested_department_id is not None:
                return jsonify({
                    "error": (
                        "Department has no active contacts for invitation"
                    ),
                }), 409

        return jsonify({
            "annual_round_id": annual_round_id,
            "ready": not blockers,
            "blockers": blockers,
            "departments": departments,
            "department_count": department_count,
            "recipient_count": recipient_count,
            "preview": preview,
        }), 200


def send_xflow_invitations(annual_round_id: int) -> tuple[Response, int]:
    """Send invitation email to departments, that have not received one yet."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        _, blockers = _invitation_blockers(session, annual_round)
        if blockers:
            return jsonify({"error": blockers[0]}), 409

        targets = _invitation_targets(session, annual_round_id)
        email_service = AssetEmailService()
        results = []
        sent_count = 0
        failed_count = 0

        for target in targets:
            round_department = target.round_department
            department = round_department.department
            assets = session.scalars(
                select(ImportedAsset).where(
                    ImportedAsset.asset_import_id
                    == annual_round.active_import_id,
                    ImportedAsset.department_id == department.id,
                ),
            ).all()

            department_sent = 0
            department_failed = 0

            if not target.contacts:
                department_failed = 1
                failed_count += 1
                results.append({
                    "round_department_id": round_department.id,
                    "status": "failed",
                    "error": "No active contacts for department",
                })
                continue

            for contact in target.recipients:
                recipient = contact.email.strip().lower()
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
            "Xflow invitation processed: round=%s sent=%s failed=%s",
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


@dataclass
class _InvitationTarget:
    """Active contacts and unsent recipients for one department."""

    round_department: RoundDepartment
    contacts: list[ContactPerson]
    recipients: list[ContactPerson]
    already_sent_count: int


def _invitation_blockers(
        session: Session,
        annual_round: AnnualRound,
) -> tuple[AssetImport | None, list[str]]:
    """Return unmet send requirements and the completed active import."""
    blockers = []
    if annual_round.status != RoundStatus.ACTIVE:
        blockers.append("Annual round is not active")

    if annual_round.start_date is None:
        blockers.append("Annual round start date not set")

    if annual_round.deadline is None:
        blockers.append("Annual round deadline not set")

    if annual_round.active_import_id is None:
        blockers.append("Annual round has no active asset import")
        return None, blockers

    asset_import = session.get(AssetImport, annual_round.active_import_id)
    if (
        asset_import is None
        or asset_import.status != ImportStatus.COMPLETED
    ):
        blockers.append("Annual round has no completed active import")
        return None, blockers

    return asset_import, blockers


def _invitation_targets(
        session: Session,
        annual_round_id: int,
) -> list[_InvitationTarget]:
    """Select XFlow contacts who have not received an invitation yet."""
    round_departments = session.scalars(
        select(RoundDepartment)
        .where(
            RoundDepartment.annual_round_id == annual_round_id,
            RoundDepartment.handling_method == HandlingMethod.XFLOW,
        )
        .order_by(RoundDepartment.id),
    ).all()
    targets = []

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
            )
            .order_by(ContactPerson.name, ContactPerson.id),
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

        recipients = []
        seen_recipients = set()
        for contact in contacts:
            recipient = contact.email.strip().lower()
            if recipient not in sent_recipients and recipient not in seen_recipients:
                recipients.append(contact)
                seen_recipients.add(recipient)

        already_sent_count = sum(
            contact.email.strip().lower() in sent_recipients
            for contact in contacts
        )
        targets.append(_InvitationTarget(
            round_department=round_department,
            contacts=contacts,
            recipients=recipients,
            already_sent_count=already_sent_count,
        ))

    return targets

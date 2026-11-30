"""Receive XFlow asset reports for later review and processing."""

import logging
from hmac import compare_digest

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
    Response,
)
from sqlalchemy import select

from app.models import (
    AnnualRound,
    AssetImport,
    IncomingXflowReport,
    RoundStatus,
)

from app.services.import_service import activate_asset_import
from database import get_database_manager

api = Blueprint("xflow_anlaeg", __name__, url_prefix="/api")
logger = logging.getLogger(__name__)

SECTIONS = (
    "grunde_og_bygninger",
    "tekniske_anlaeg",
    "inventar",
    "leasingaftaler",
)

LIST_FIELDS = {
    "grunde_og_bygninger": (
        "nyanskaffet_ejendom",
        "nyafhaendet_ejendom",
        "forbedringer",
    ),
    "tekniske_anlaeg": (
        "nyanskaffet_anlaeg",
        "nyafhaendet_anlaeg",
    ),
    "inventar": (
        "nyanskaffet_inventar",
        "nyafhaendet_inventar",
    ),
    "leasingaftaler": (
        "indgaaede_leasingaftaler",
        "opsagte_leasingaftaler",
    ),
}


@api.get("/annual-rounds")
def list_annual_rounds() -> Response:
    """Return annual rounds for the application."""
    with get_database_manager().get_session() as session:
        rounds = session.scalars(
            select(AnnualRound).order_by(AnnualRound.fiscal_year.desc()),
        ).all()

        return jsonify({
            "annual_rounds": [
                {
                    "id": annual_round.id,
                    "fiscal_year": annual_round.fiscal_year,
                    "name": annual_round.name,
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
                    "status": annual_round.status.value,
                }
                for annual_round in rounds
            ],
        }), 200


@api.get("/annual-rounds/<int:annual_round_id>/imports")
def list_asset_imports(annual_round_id: int) -> Response:
    """Return asset imports for an annual round, newest first."""
    with get_database_manager().get_session() as session:
        annual_round = session.get(AnnualRound, annual_round_id)
        if annual_round is None:
            return jsonify({"error": "Annual round not found"}), 404

        imports = session.scalars(
            select(AssetImport)
            .where(AssetImport.annual_round_id == annual_round_id)
            .order_by(AssetImport.imported_at.desc(), AssetImport.id.desc()),
        ).all()

        return jsonify({
            "active_import_id": annual_round.active_import_id,
            "imports": [
                {
                    "id": asset_import.id,
                    "filename": asset_import.filename,
                    "status": asset_import.status.value,
                    "total_rows": asset_import.total_rows,
                    "imported_rows": asset_import.imported_rows,
                    "unmatched_rows": asset_import.unmatched_rows,
                    "error_count": asset_import.error_count,
                    "error_description": asset_import.error_description,
                    "imported_at": (
                        asset_import.imported_at.isoformat()
                        if asset_import.imported_at
                        else None
                    ),
                }
                for asset_import in imports
            ],
        }), 200


@api.post(
        "/annual-rounds/<int:annual_round_id>/imports/<int:asset_import_id>/activate",
)
def activate_import(annual_round_id: int, asset_import_id: int) -> Response:
    """Set a completed import as the active import for an annual round."""
    with get_database_manager().get_session() as session:
        try:
            asset_import = activate_asset_import(
                session=session,
                annual_round_id=annual_round_id,
                asset_import_id=asset_import_id,
            )
        except ValueError as exc:
            session.rollback()
            return jsonify({"error": str(exc)}), 400

        session.commit()

        logger.info(
            "Asset import activated: round=%s, import=%s",
            annual_round_id,
            asset_import.id,
        )
        return jsonify({
            "annual_round_id": annual_round_id,
            "active_import_id": asset_import.id
        }), 200

@api.post("/xflow-anlaeg")
def receive_xflow_report() -> Response:
    """Store an incoming report without guessing its department."""
    expected_token = current_app.config.get("XFLOW_WEBHOOK_TOKEN")
    if not expected_token:
        logger.error("XFlow webhook token is not configured")
        return jsonify({"error": "Service unavailable"}), 503

    authorization = request.headers.get("Authorization", "")
    supplied_token = (
        authorization.removeprefix("Bearer ")
        if authorization.startswith("Bearer ")
        else ""
    )

    if not compare_digest(supplied_token, expected_token):
        return jsonify({"error": "Unauthorized"}), 401

    if not request.is_json:
        return jsonify({"error": "Expected JSON"}), 415

    payload = request.get_json()
    report_data, error = validate_payload(payload)
    if error is not None:
        return jsonify({"error": error}), 400

    year = int(payload["regnskabsaar"])

    with get_database_manager().get_session() as session:
        annual_round = session.execute(
            select(AnnualRound).where(
                AnnualRound.fiscal_year == year,
                AnnualRound.status == RoundStatus.ACTIVE,
            ),
        ).scalar_one_or_none()

        if annual_round is None:
            return jsonify({"error": "No active round for this year"}), 422

        report = IncomingXflowReport(
            annual_round_id=annual_round.id,
            institution_name=payload["institution/afdeling"].strip(),
            contact_name=payload["kontaktperson"].strip(),
            contact_phone=payload["telefon"].strip(),
            report_data=report_data,
        )
        session.add(report)
        session.commit()
        report_id = report.id

    logger.info("XFlow report stored: id=%s, year=%s", report_id, year)
    return jsonify({"id": report_id, "status": "received"}), 201


def validate_payload(payload: object) -> tuple[dict | None, str | None]:
    """Validate the structure needed to store an incoming XFlow report.

    :param payload: The incoming XFlow report payload to validate.
    :return: A tuple containing the validated payload as a dictionary (or None if invalid) and an error message (or None if valid).
    """
    if not isinstance(payload, dict):
        return None, "Expected a JSON object"

    year = payload.get("regnskabsaar")
    if (
        isinstance(year, bool)
        or not isinstance(year, (str, int))
        or not str(year).isdigit()
        or len(str(year)) != 4
    ):
        return None, "Invalid regnskabsaar"

    for field in ("institution/afdeling", "kontaktperson", "telefon"):
        value = payload.get(field)
        if not isinstance(value, str) or not value.strip():
            return None, f"Missing or invalid {field}"

    report_data = {}

    for section_name in SECTIONS:
        section = payload.get(section_name)
        if not isinstance(section, dict):
            return None, f"Invalid {section_name}"

        for field in LIST_FIELDS[section_name]:
            rows = section.get(field)
            if not isinstance(rows, list) or not all(
                isinstance(row, dict) for row in rows
            ):
                return None, f"Invalid {section_name}.{field}"

        # Contracts are handled manually and not saved
        report_data[section_name] = {
            key: value
            for key, value in section.items()
            if key != "aftalekontrakter"
        }

    return report_data, None
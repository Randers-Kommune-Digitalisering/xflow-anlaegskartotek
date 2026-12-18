"""Handle XFlow asset reports and annual-round lookups."""

import logging
import os

from flask import (
    current_app,
    jsonify,
    request,
    Response,
)
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from models import (
    AnnualRound,
    IncomingXflowReport,
    RoundStatus,
)

from services.department_matching import department_choices
from database import get_database_manager

logger = logging.getLogger(__name__)

_SECTIONS = (
    "grunde_og_bygninger",
    "tekniske_anlaeg",
    "inventar",
    "leasingaftaler",
)

_LIST_FIELDS = {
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


def list_annual_rounds() -> tuple[Response, int]:
    """Return annual rounds for the application."""
    with get_database_manager().get_session() as session:
        rounds = session.scalars(
            select(AnnualRound)
            .options(selectinload(AnnualRound.active_import))
            .order_by(AnnualRound.fiscal_year.desc()),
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
                    "active_import": (
                        {
                            "id": annual_round.active_import.id,
                            "filename": annual_round.active_import.filename,
                            "status": annual_round.active_import.status.value,
                        }
                        if annual_round.active_import
                        else None
                    ),
                }
                for annual_round in rounds
            ],
        }), 200


def list_department_choices(report_id: int) -> tuple[Response, int]:
    """Return the departments a report can be attached to."""
    with get_database_manager().get_session() as session:
        try:
            choices = department_choices(
                session=session,
                report_id=report_id,
            )
        except ValueError:
            return jsonify({"error": "Report not found"}), 404

        return jsonify({"departments": choices}), 200


def receive_xflow_report() -> tuple[Response, int]:
    """Store an incoming report without guessing its department."""
    if current_app.debug and os.getenv("XFLOW_ANLAEG_MOCK") == "1":
        payload = _mock_xflow_payload()
        logger.debug("Using XFlow asset mock payload")
    else:
        if not request.is_json:
            return jsonify({"error": "Expected JSON"}), 415

        payload = request.get_json()

    report_data, error = _validate_payload(payload=payload)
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


def _mock_xflow_payload() -> dict:
    """Provide a sample XFlow report for development."""
    return {
        "regnskabsaar": "2026",
        "institution/afdeling": "TEST",
        "kontaktperson": "TEST",
        "telefon": "12345678",
        "dato": "11-12-2026",
        "grunde_og_bygninger": {
            "anskaffet_fast_ejendom": "Ja",
            "nyanskaffet_ejendom": [
                {
                    "anskaffet_e_beskrivelse": "Erhvervelse af naboejendom til udvidelse af institutionen",
                    "anskaffet_e_bilagsnr": "1000000001",
                    "anskaffet_e_dato": "15-03-2026",
                    "anskaffet_e_pris": "2500000",
                },
            ],
            "afhaendet_fast_ejendom": "Ja",
            "nyafhaendet_ejendom": [
                {
                    "afhaendet_e_beskrivelse": "Salg af tidligere administrationsbygning",
                    "afhaendet_e_bilagsnr": "1000000002",
                    "afhaendet_e_dato": "20-08-2026",
                    "afhaendet_e_pris": "1800000",
                },
            ],
            "foretaget_forbedringer": "Ja",
            "forbedringer": [
                {
                    "forbedring_beskrivelse": "Gennemgribende renovering af institutionens tag og facade",
                    "forbedring_bilagsnr": "1000000003",
                    "forbedring_dato": "01-06-2026",
                    "forbedring_pris": "450000",
                },
            ],
        },
        "tekniske_anlaeg": {
            "anskaffet_anlaeg": "Ja",
            "nyanskaffet_anlaeg": [
                {
                    "anskaffet_a_beskrivelse": "Udskiftning af cirkulationspumpe i idrætshal",
                    "anskaffet_a_bilagsnr": "2000000001",
                    "anskaffet_a_pris": "32500",
                    "anskaffet_a_aargang": "2026",
                },
                {
                    "anskaffet_a_beskrivelse": "Ny ventilationsmaskine til skolebygning",
                    "anskaffet_a_bilagsnr": "2000000002",
                    "anskaffet_a_pris": "175000",
                    "anskaffet_a_aargang": "2026",
                },
            ],
            "afhaendet_anlaeg": "Ja",
            "nyafhaendet_anlaeg": [
                {
                    "afhaendet_a_beskrivelse": "Afhændelse af ældre traktor",
                    "afhaendet_a_bilagsnr": "2000000003",
                    "afhaendet_a_pris": "45000",
                    "afhaendet_a_aargang": "2026",
                },
            ],
        },
        "inventar": {
            "anskaffet_inventar": "Ja",
            "nyanskaffet_inventar": [
                {
                    "anskaffet_i_beskrivelse": "Nye omklædningsskabe",
                    "anskaffet_i_bilagsnr": "3000000001",
                    "anskaffet_i_pris": "18500",
                    "anskaffet_i_aargang": "2026",
                },
                {
                    "anskaffet_i_beskrivelse": "Nye bærbare computere",
                    "anskaffet_i_bilagsnr": "3000000002",
                    "anskaffet_i_pris": "125000",
                    "anskaffet_i_aargang": "2026",
                },
            ],
            "afhaendet_inventar": "Ja",
            "nyafhaendet_inventar": [
                {
                    "afhaendet_i_beskrivelse": "Afhændelse af ældre computere",
                    "afhaendet_i_bilagsnr": "3000000003",
                    "afhaendet_i_pris": "5000",
                    "afhaendet_i_aargang": "2026",
                },
            ],
        },
        "leasingaftaler": {
            "indgaaet_leasingaftaler": "Ja",
            "indgaaede_leasingaftaler": [
                {
                    "indgaaet_beskrivelse": "Leasing af ny kopimaskine",
                    "indgaaet_bemaerkninger": "Leasingaftalen løber over 48 måneder.",
                },
            ],
            "opsagt_leasingaftaler": "Ja",
            "opsagte_leasingaftaler": [
                {
                    "opsagt_beskrivelse": "Opsigelse af leasingaftale på tidligere printere",
                    "opsagt_bemaerkninger": "Aftalen ophørte pr. 30-09-2026.",
                },
            ],
            "andre_bemaerkninger": "Der er både indgået en ny leasingaftale og opsagt en eksisterende leasingaftale i regnskabsåret.",
        },
    }


def _validate_payload(payload: object) -> tuple[dict | None, str | None]:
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

    for section_name in _SECTIONS:
        section = payload.get(section_name)
        if not isinstance(section, dict):
            return None, f"Invalid {section_name}"

        for field in _LIST_FIELDS[section_name]:
            rows = section.get(field)
            if not isinstance(rows, list) or not all(
                isinstance(row, dict) for row in rows
            ):
                return None, f"Invalid {section_name}.{field}"

        report_data[section_name] = section

    return report_data, None

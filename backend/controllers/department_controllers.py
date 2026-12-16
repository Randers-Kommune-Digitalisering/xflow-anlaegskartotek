"""Manage department handling methods for annual rounds."""

from flask import Response, jsonify, request
from sqlalchemy import select

from database import get_database_manager
from models import AnnualRound, Department, HandlingMethod, RoundDepartment


def list_round_departments(annual_round_id: int) -> tuple[Response, int]:
    """List departments and their handling method for an annual round.

    :param annual_round_id: ID of the annual round.
    :return: Tuple containing the response and HTTP status code.
    """
    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        rows = session.execute(
            select(RoundDepartment, Department.profit_center_text)
            .join(
                Department,
                Department.id == RoundDepartment.department_id,
            )
            .where(RoundDepartment.annual_round_id == annual_round_id)
            .order_by(Department.profit_center_text),
        ).all()

        return jsonify({
            "departments": [
                {
                    "round_department_id": round_department.id,
                    "department_id": round_department.department_id,
                    "name": center_name,
                    "handling_method": round_department.handling_method.value,
                }
                for round_department, center_name in rows
            ],
        }), 200


def update_round_department_handling_method(
        annual_round_id: int,
        round_department_id: int,
) -> tuple[Response, int]:
    """
    Update a center's handling method for an annual round.

    :param annual_round_id: ID of the annual round.
    :param round_department_id: ID of the round department.
    :return: Tuple containing the response and HTTP status code.
    """
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return jsonify({"error": "Expected a JSON object"}), 400

    method_value = payload.get("handling_method")
    if not isinstance(method_value, str):
        return jsonify({"error": "Missing handling_method"}), 400

    try:
        handling_method = HandlingMethod(method_value)
    except ValueError:
        return jsonify({"error": "Invalid handling_method"}), 400

    with get_database_manager().get_session() as session:
        round_department = session.get(RoundDepartment, round_department_id)

        if (
            round_department is None
            or round_department.annual_round_id != annual_round_id
        ):
            return jsonify({"error": "Center not found for annual round"}), 404

        round_department.handling_method = handling_method
        session.commit()

        return jsonify({
            "round_department_id": round_department.id,
            "handling_method": round_department.handling_method.value,
        }), 200

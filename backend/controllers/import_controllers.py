"""Handle upload, listing and activation of Excel imports."""

import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Response, jsonify, request
from sqlalchemy import select
from werkzeug.utils import secure_filename

from models import AnnualRound, AssetImport
from services.import_service import (
    activate_asset_import,
    import_asset_register,
)
from database import get_database_manager


logger = logging.getLogger(__name__)


def upload_asset_import(annual_round_id: int) -> tuple[Response, int]:
    """Upload and import an asset register for the given annual round."""
    upload = request.files.get("file")
    if upload is None:
        return jsonify({"error": "Missing file field 'file'"}), 400

    filename = secure_filename(upload.filename or "")
    if not filename:
        return jsonify({"error": "Missing filename"}), 400

    if Path(filename).suffix.lower() != ".xlsx":
        return jsonify({"error": "Only .xlsx files are supported"}), 400

    with get_database_manager().get_session() as session:
        if session.get(AnnualRound, annual_round_id) is None:
            return jsonify({"error": "Annual round not found"}), 404

        with TemporaryDirectory() as temporary_directory:
            file_path = Path(temporary_directory) / filename
            upload.save(file_path)

            try:
                asset_import = import_asset_register(
                    session=session,
                    annual_round_id=annual_round_id,
                    file_path=str(file_path),
                )
            except ValueError as exc:
                session.rollback()
                return jsonify({"error": str(exc)}), 400

            session.commit()

            logger.info(
                "Asset register imported: round=%s, import=%s",
                annual_round_id,
                asset_import.id,
            )
            return jsonify({
                "id": asset_import.id,
                "filename": asset_import.filename,
                "status": asset_import.status.value,
                "total_rows": asset_import.total_rows,
                "imported_rows": asset_import.imported_rows,
                "unmatched_rows": asset_import.unmatched_rows,
                "error_count": asset_import.error_count,
                "error_description": asset_import.error_description,
            }), 201


def list_asset_imports(annual_round_id: int) -> tuple[Response, int]:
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
            "round_status": annual_round.status.value,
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


def activate_import(
    annual_round_id: int,
    asset_import_id: int,
) -> tuple[Response, int]:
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
            "active_import_id": asset_import.id,
        }), 200

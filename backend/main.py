"""
Main entry point for the Flask application.
"""

from flask import (
    Flask,
    Response,
    got_request_exception,
    jsonify,
    request,
)
from prometheus_client import generate_latest
from rkdigi import DatabaseManager

from app.models import Base
from utils.config import get_config_class_path
from utils.logging import (
    count_error,
    http_error_counter,
    set_logging_configuration,
)

from app.routes.import_routes import api as import_api
from app.routes.xflow_routes import api as xflow_api
from app.routes.review_routes import api as review_api
from app.routes.admin_routes import api as admin_api
from app.routes.submission_routes import api as submission_api


def create_app(
    config_object: str = "utils.config.DevConfig",
) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_object)

    debug = bool(app.config.get("DEBUG", False))
    set_logging_configuration(debug=debug)

    try:
        db_port = app.config["ASSET_DB_PORT"]

        database_manager = DatabaseManager(
            profile_name="asset_db",
            db_type=app.config["ASSET_DB_TYPE"],
            database=app.config["ASSET_DB_NAME"],
            username=app.config["ASSET_DB_USERNAME"],
            password=app.config["ASSET_DB_PASSWORD"],
            host=app.config["ASSET_DB_HOST"],
            port=int(db_port) if db_port else None,
            base_model=Base,
        )

        app.extensions["database_manager"] = database_manager

    except Exception as error:
        count_error(error)
        raise

    got_request_exception.connect(_on_request_exception, app)

    app.register_blueprint(xflow_api)
    app.register_blueprint(review_api)
    app.register_blueprint(import_api)
    app.register_blueprint(submission_api)
    app.register_blueprint(admin_api)

    @app.after_request
    def count_server_errors(response: Response) -> Response:
        if 500 <= response.status_code <= 599:
            http_error_counter.labels(
                endpoint=request.path,
                status=str(response.status_code),
            ).inc()

        return response

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(
            generate_latest(),
            mimetype="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.get("/healthz")
    def healthz() -> tuple[dict, int]:
        return jsonify({"status": "ok"}), 200

    return app


def _on_request_exception(
    sender: Flask,
    exception: Exception,
    **extra: object,
) -> None:
    count_error(exception)


app = create_app(config_object=get_config_class_path())


if __name__ == "__main__":  # pragma: no cover
    app.run(
        debug=app.config["DEBUG"],
        host="0.0.0.0",
        port=int(app.config["PORT"]),
    )

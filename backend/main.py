"""
Main entry point for the Flask application.
"""

from pathlib import Path

from flask import (
    Flask,
    Response,
    got_request_exception,
    jsonify,
    request,
)
from prometheus_client import generate_latest
from rkdigi import DatabaseManager
from werkzeug.exceptions import NotFound

from models import Base
from utils.config import get_config_class_path
from utils.logging import (
    count_error,
    http_error_counter,
    set_logging_configuration,
)

from api_endpoints import api


def create_app(
    config_object: str = "utils.config.DevConfig",
) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, static_folder="../dist", static_url_path="")
    app.config.from_object(config_object)

    debug = bool(app.config.get("DEBUG", False))
    set_logging_configuration(debug=debug)

    try:
        db_port = app.config["XFLOW_ANLAEGSKARTOTEK_DB_PORT"]

        database_manager = DatabaseManager(
            profile_name=app.config["XFLOW_ANLAEGSKARTOTEK_DB_NAME"],
            db_type=app.config["XFLOW_ANLAEGSKARTOTEK_DB_TYPE"],
            database=app.config["XFLOW_ANLAEGSKARTOTEK_DB_NAME"],
            username=app.config["XFLOW_ANLAEGSKARTOTEK_DB_USERNAME"],
            password=app.config["XFLOW_ANLAEGSKARTOTEK_DB_PASSWORD"],
            host=app.config["XFLOW_ANLAEGSKARTOTEK_DB_HOST"],
            port=int(db_port) if db_port else None,
            base_model=Base,
        )

        app.extensions["database_manager"] = database_manager

    except Exception as error:
        count_error(error)
        raise

    got_request_exception.connect(_on_request_exception, app)

    app.register_blueprint(api)

    @app.get("/")
    def index() -> Response:
        """Serve the built Vue application."""
        return app.send_static_file("index.html")

    @app.errorhandler(404)
    def serve_frontend_routes(error: NotFound) -> Response | NotFound:
        """Serve the frontend for non-API routes."""
        static_folder = app.static_folder
        if (
            request.method == "GET"
            and request.accept_mimetypes.accept_html
            and request.path != "/api"
            and not request.path.startswith("/api/")
            and not Path(request.path).suffix
            and static_folder is not None
            and (Path(static_folder) / "index.html").is_file()
        ):
            return app.send_static_file("index.html")

        return error

    @app.after_request
    def count_server_errors(response: Response) -> Response:
        """Count server errors for monitoring."""
        if 500 <= response.status_code <= 599:
            http_error_counter.labels(
                endpoint=request.path,
                status=str(response.status_code),
            ).inc()

        return response

    @app.get("/metrics")
    def metrics() -> Response:
        """Expose Prometheus metrics."""
        return Response(
            generate_latest(),
            mimetype="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.get("/healthz")
    def healthz() -> tuple[dict, int]:
        """Health check endpoint."""
        return jsonify({"status": "ok"}), 200

    return app


def _on_request_exception(
    _sender: Flask,
    exception: Exception,
) -> None:
    """Handle request exceptions and count errors."""
    count_error(exception)


app = create_app(config_object=get_config_class_path())


if __name__ == "__main__":  # pragma: no cover
    app.run(
        debug=app.config["DEBUG"],
        host="0.0.0.0",
        port=int(app.config["PORT"]),
    )

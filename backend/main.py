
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


def create_app(
    config_object: str = "utils.config.DevConfig",
) -> Flask:
    """
    Create and configure the Flask application.

    :param config_object: The configuration object to use.
    :return: The Flask application instance.
    :raises Exception: Re-raises any startup error after counting it.
    """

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

    # Register exception handler.
    got_request_exception.connect(
        _on_request_exception,
        app,
        weak=False,
    )

    # Register API blueprints.
    # from app.routes.api_endpoints import api
    # app.register_blueprint(api)

    @app.after_request
    def count_server_errors(response: Response) -> Response:
        """
        Count server-side (5xx) HTTP responses.

        :param response: The outgoing Flask response object.
        :return: The unmodified response.
        """

        if 500 <= response.status_code <= 599:
            http_error_counter.labels(
                endpoint=request.path,
                status=str(response.status_code),
            ).inc()

        return response

    @app.get("/metrics")
    def metrics() -> Response:
        """
        Expose Prometheus metrics.

        :return: Prometheus metrics in text format.
        """

        return Response(
            generate_latest(),
            mimetype="text/plain; version=0.0.4; charset=utf-8",
        )

    @app.get("/healthz")
    def healthz() -> tuple[dict, int]:
        """
        Check whether the application is running.

        :return: A JSON response indicating application status.
        """

        return jsonify({"status": "ok"}), 200

    return app


def _on_request_exception(
    sender: Flask,
    exception: Exception,
    **extra: object,
) -> None:
    """
    Count unhandled exceptions raised during request handling.

    :param sender: The Flask application that sent the exception.
    :param exception: The unhandled exception.
    :param **extra: Additional signal arguments (unused).
    """

    count_error(exception)


# WSGI entrypoint
app = create_app(config_object=get_config_class_path())


if __name__ == "__main__":  # pragma: no cover
    app.run(
        debug=app.config["DEBUG"],
        host="0.0.0.0",
        port=int(app.config["PORT"]),
    )

"""Database access helpers for the asset register."""

from flask import current_app
from rkdigi import DatabaseManager


def get_database_manager() -> DatabaseManager:
    """Return the application's database manager."""
    return current_app.extensions["database_manager"]

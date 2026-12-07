import os
from dotenv import load_dotenv


# loads .env file, will not overide already set enviroment variables (will do nothing when testing, building and deploying)
load_dotenv()


class Config:
    """
    Base configuration class. All other configuration classes should inherit from this.
    """

    SECRET_KEY = os.getenv('SECRET_KEY', '').strip()
    PORT = os.getenv('PORT', '8080')
    POD_NAME = os.getenv('POD_NAME', 'pod_name_not_set')

    # SMTP configuration
    SMTP_SERVER = os.getenv('SMTP_SERVER', '').strip()
    SMTP_PORT = os.getenv('SMTP_PORT', '25').strip()
    SMTP_SENDER = os.getenv('SMTP_SENDER', '').strip()
    RECIPIENTS = os.getenv('RECIPIENTS', '').strip()

    # Database configuration
    XFLOW_ANLAEGSKARTOTEK_DB_TYPE = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_TYPE", "postgres").strip()
    XFLOW_ANLAEGSKARTOTEK_DB_HOST = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_HOST", "").strip()
    XFLOW_ANLAEGSKARTOTEK_DB_NAME = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_NAME", "").strip()
    XFLOW_ANLAEGSKARTOTEK_DB_USERNAME = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_USERNAME", "").strip()
    XFLOW_ANLAEGSKARTOTEK_DB_PASSWORD = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_PASSWORD", "").strip()
    XFLOW_ANLAEGSKARTOTEK_DB_PORT = os.getenv("XFLOW_ANLAEGSKARTOTEK_DB_PORT", "").strip() or None

    # Email signature
    EMAIL_SENDER_NAME = os.getenv("EMAIL_SENDER_NAME", "").strip()
    EMAIL_TITLE = os.getenv("EMAIL_TITLE", "").strip()
    EMAIL_DEPARTMENT = os.getenv("EMAIL_DEPARTMENT", "").strip()
    EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "").strip()
    EMAIL_POSTAL_CODE = os.getenv("EMAIL_POSTAL_CODE", "").strip()
    EMAIL_PHONE = os.getenv("EMAIL_PHONE", "").strip()
    EMAIL_CONTACT_EMAIL = os.getenv("EMAIL_CONTACT_EMAIL", "").strip()
    EMAIL_WEBSITE = os.getenv("EMAIL_WEBSITE", "").strip()

    # XFlow 
    XFLOW_URL = os.getenv("XFLOW_URL", "").strip()


class DevConfig(Config):
    """
    Development configuration class.
    """

    DEBUG = os.getenv('DEBUG', 'False') in ['True', 'true']


class ProdConfig(Config):
    """
    Production configuration class.
    """

    DEBUG = os.getenv('DEBUG', 'False') in ['True', 'true']


def get_config_class_path() -> str:
    """
    Get the full class path of the configuration class
    based on the FLASK_ENV environment variable.

    :return: The configuration class path.
    :raises ValueError: If FLASK_ENV is not set or has an invalid value.
    """

    name = _get_config_name()

    if name == "prod":
        return "utils.config.ProdConfig"

    if name == "dev":
        return "utils.config.DevConfig"

    raise ValueError(f"Invalid FLASK_ENV value: {name}. Expected 'dev' or 'prod'.")


def _get_config_name() -> str:
    """
    Get the name of the configuration based on the FLASK_ENV environment variable.
    """

    return os.getenv("FLASK_ENV", "dev").lower()

"""Application configuration profiles for DependencyWatch."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
EXPORTS_DIR = BASE_DIR / "exports"
EXPORT_REPORTS_DIR = EXPORTS_DIR / "reports"
EXPORT_CHARTS_DIR = EXPORTS_DIR / "charts"


class BaseConfig:
    """Shared baseline settings across all environments."""

    SECRET_KEY = os.environ.get("DEPENDENCYWATCH_SECRET_KEY", "dw-dev-warm-pine-key-change-in-prod")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'dependencywatch.db').as_posix()}",
    )

    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    INSTANCE_DIR = str(INSTANCE_DIR)
    EXPORT_REPORTS_DIR = str(EXPORT_REPORTS_DIR)
    EXPORT_CHARTS_DIR = str(EXPORT_CHARTS_DIR)

    APP_NAME = "DependencyWatch"
    APP_TAGLINE = "Project Dependency Risk Detector"
    SEED_DEMO_DATA = os.environ.get("DEPENDENCYWATCH_SEED", "1") == "1"


class DevelopmentConfig(BaseConfig):
    """Local development settings."""

    DEBUG = True


class TestingConfig(BaseConfig):
    """Isolated automated test suite settings."""

    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SEED_DEMO_DATA = False


class ProductionConfig(BaseConfig):
    """Production deployment settings."""

    DEBUG = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}



def audit_environment_config(app_config: dict) -> list[str]:
    """Return security configuration warnings for non-testing runtime profiles."""
    warnings: list[str] = []
    if app_config.get("TESTING"):
        return warnings
    secret = str(app_config.get("SECRET_KEY") or "")
    if len(secret) < 16 or "change-in-prod" in secret:
        warnings.append("SECRET_KEY is using a development default.")
    if app_config.get("DEBUG"):
        warnings.append("DEBUG mode should be disabled in production deployments.")
    if not app_config.get("WTF_CSRF_ENABLED", True):
        warnings.append("WTF_CSRF_ENABLED is disabled outside testing.")
    return warnings



def is_production_hardened(app_config: dict) -> bool:
    """Return True when audit_environment_config finds zero issues and debug is off."""
    return len(audit_environment_config(app_config)) == 0 and not bool(app_config.get("DEBUG"))

"""Tests for config.audit_environment_config and is_production_hardened helpers."""

from __future__ import annotations

from config import audit_environment_config, is_production_hardened


def test_audit_environment_config_detects_weak_dev_settings():
    warnings = audit_environment_config({"SECRET_KEY": "dw-dev-warm-pine-key-change-in-prod", "DEBUG": True})
    assert len(warnings) >= 2
    assert is_production_hardened({"SECRET_KEY": "dw-dev-warm-pine-key-change-in-prod", "DEBUG": True}) is False



def test_audit_environment_config_passes_hardened_prod():
    prod = {"TESTING": False, "DEBUG": False, "WTF_CSRF_ENABLED": True, "SECRET_KEY": "x" * 32}
    assert audit_environment_config(prod) == []
    assert is_production_hardened(prod) is True


def test_audit_flags_disabled_csrf_in_non_test():
    res = audit_environment_config({'TESTING': False, 'DEBUG': False, 'WTF_CSRF_ENABLED': False, 'SECRET_KEY': 'z' * 24})
    assert any('CSRF' in w for w in res)

# Verification & Testing Guide

Run the full quality and test verification suite locally before merging:

```bash
python scripts/check_quality.py
python scripts/verify_platform.py
pytest -v
```
- Covered `feat/report-filename-helper-tests` in `tests/test_report_exports.py`.
- Covered `test/security-headers-and-post-logout` in `tests/test_security_hardening.py`.
- Covered `test/validators-email-and-dates` in `tests/test_validators_boundaries.py`.
- Covered `test/helpers-safe-int-edges` in `tests/test_helpers_extended.py`.
- Covered `test/task-status-transition-validation` in `tests/test_tasks.py`.
- Covered `test/dependency-cycle-precheck-validation` in `tests/test_dependencies.py`.
- Covered `test/portfolio-api-empty-filter` in `tests/test_api_endpoints.py`.
- Covered `test/notifications-summary-structure` in `tests/test_milestones_and_notifications.py`.
- Covered `test/models-overdue-logic` in `tests/test_models_extended.py`.
- Covered `test/e2e-project-edit-persistence` in `tests/test_e2e_lifecycle.py`.
- Covered `test/impact-delay-nonnegative-clamp` in `tests/test_impact_extensions.py`.
- Covered `test/config-hardened-csrf-check` in `tests/test_config_audit.py`.
- Covered `test/templates-macro-isolation` in `tests/test_templates_render.py`.
- Covered `test/rbac-manager-projects-access` in `tests/test_rbac_and_ownership.py`.
- Covered `test/schedule-float-empty-cpm` in `tests/test_schedule_and_cpm.py`.
- Covered `test/portfolio-ranking-cap` in `tests/test_portfolio_ranking.py`.
- Covered `test/dep-engine-empty-summary` in `tests/test_dependency_engine_extra.py`.
- Covered `test/frontend-csrf-meta-present` in `tests/test_frontend_safety.py`.

Automated CI executes `check_quality.py`, `verify_platform.py`, and the complete pytest suite.

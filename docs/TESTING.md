# Verification & Testing Guide

Run the full quality and test verification suite locally before merging:

```bash
python scripts/check_quality.py
python scripts/verify_platform.py
pytest -v
```
- Covered `feat/report-filename-helper-tests` in `tests/test_report_exports.py`.

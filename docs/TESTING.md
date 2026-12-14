# Verification & Testing Guide

Run the full quality and test verification suite locally before merging:

```bash
python scripts/check_quality.py
python scripts/verify_platform.py
pytest -v
```

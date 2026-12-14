# Security Architecture & Hardening

- **HTTP Response Headers**: Enforces `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, and `Cross-Origin-Opener-Policy`.
- **Open Redirect Protection**: `is_safe_redirect_url` restricts `next=` targets to single-slash relative in-app URLs.
- **Export Sanitization**: `sanitize_csv_cell` neutralizes leading formula tokens (`=`, `+`, `-`, `@`); `sanitize_pdf_text` XML-escapes dynamic strings rendered via ReportLab `Paragraph`.
- **DOM Safety**: Client-side toast alerts, task selects, SVG status messages, and timeline messages avoid unescaped `innerHTML`.

## Environment Auditing
Run `config.audit_environment_config(app.config)` during startup verification to detect debug or default key drift.

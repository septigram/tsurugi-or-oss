# Security Policy

## Supported versions

Security fixes are published via tagged releases on [septigram/tsurugi-or-oss](https://github.com/septigram/tsurugi-or-oss). Use the latest release when deploying.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Report issues privately via GitHub Security Advisories:

https://github.com/septigram/tsurugi-or-oss/security/advisories/new

If Advisories are unavailable, open a minimal GitHub issue asking for a private contact channel without disclosing exploit details.

We aim to acknowledge reports within a reasonable timeframe.

## Deployment notes

- Do not commit `.env` with API keys or secrets
- Restrict network access to Tsurugi (port 12345) in production deployments
- This evaluation build does not include user authentication; do not expose it to untrusted networks without additional controls

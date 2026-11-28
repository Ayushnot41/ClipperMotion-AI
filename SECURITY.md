# Security Policy

## Reporting a Vulnerability
If you discover a security vulnerability in ClipperMotion AI (authentication handling, XSS, file upload validation, or API exposure):
1. Please do **not** open a public GitHub issue with exploit details.
2. Open a private security advisory on GitHub or contact the maintainer directly.
3. Never commit API tokens, OAuth client secrets, or `.env` files into any branch.

## Built-In Safety Hygiene
- Environment configuration belongs strictly in git-ignored `.env.local` (see `.env.example` for safe placeholder keys).
- Auth bearer tokens are kept client-side in browser storage and cleared on sign-out.

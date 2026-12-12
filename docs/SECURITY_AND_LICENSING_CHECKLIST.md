# Security and licensing checklist

Status words: **done+tested** (an automated test exercises it), **done** (implemented, not covered by an automated test), **open** (not done). The application is **not claimed to be secure or production-ready**; the open items below must be handled before any public deployment.

## A. Application security

| Item | Status | Notes |
|---|---|---|
| CSRF protection (Flask-WTF) on all POST forms and `fetch()` calls | done+tested (enforcement, token on login page) | Hidden token fields were added to 10 templates by script and a `fetch` wrapper sends `X-CSRFToken`; the individual forms and the browser flows were **not** exercised end to end |
| Rate limiting (Flask-Limiter) | done+tested (login only) | login 10/min and 60/h, register 10/h, forgot password 5/h, reset 20/h, tickets and newsletter sign-up 10/h, prediction 30/min, chatbot 60/min. Storage is in memory (per process); use Redis (`RATELIMIT_STORAGE_URI`) with several workers, and set a proxy fix when behind a reverse proxy |
| Password policy and hashing | done+tested (length) | minimum 8 characters, maximum 128; hashing is Werkzeug's default (unchanged). No complexity or breached-password check |
| Password reset | done+tested | signed, 1 hour, **single use** (token is bound to the current password hash); the response does not reveal whether an account exists; reset by SMS removed (it was never implemented) |
| Registration | partly | message "user already exists" still reveals existing accounts; no email verification |
| Upload validation | done+tested | prediction: extension list, 8 MB limit, decoded as an image, at most 50 megapixels, failed uploads deleted; profile photo: extension and image content verified |
| Error handling | done+tested (prediction) | generic messages, stack traces and exception text are logged server-side only; handlers for 400, 403, 404, 413, 429, 500 |
| Security headers | done+tested | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`. **No Content-Security-Policy, no HSTS** |
| Sessions | done | HttpOnly, SameSite=Lax; `Secure` flag via `SESSION_COOKIE_SECURE=1` (needs HTTPS). Logout is still a GET request |
| Authorization | done+tested | admin routes return 403 for normal users and redirect anonymous users; an admin cannot block or delete themselves or the main admin |
| XSS | partly | Jinja autoescape; the chatbot no longer inserts text as HTML. The other templates and scripts were not audited for DOM XSS |
| Secrets | done | no real secrets found in the repository files (pattern scan, see C); the secret key, admin password and mail password come from the environment; `.env` is git-ignored |
| Password-reset links | done+tested | built from `PUBLIC_BASE_URL` when set. **Without it the link uses the Host header** (verified: a request with `Host: evil.example` produced a link to that host), so set `PUBLIC_BASE_URL` (and optionally `TRUSTED_HOSTS`) in production |
| Mail server that does not answer | done+tested | reset e-mails are sent in a background thread, so the request returns at once. Newsletter and ticket-reply e-mails (admin only) are still sent inside the request, without a timeout |
| Account e-mail case | done+tested | e-mails are stored lower-case and matched case-insensitively (before: `A@x` and `a@x` could both register) |
| Third-party requests | partly | the visitor-IP lookup (ipapi.co) was removed. Pages still load Bootstrap, icons, jQuery, phone-input scripts, Chart.js, html2canvas and html2pdf from public CDNs **without Subresource Integrity hashes**, and the language switch loads the **Google Translate widget** (`translate.google.com`) on every page; these hosts see visitor IPs and page content. Self-host the libraries and add integrity hashes, or remove the translate widget, if that matters |
| Uploaded photos | partly | stored under `static/uploads/<random>_<name>` and reachable by **anyone who knows the URL** (verified on a real server: no login needed, no expiry). Since the final audit the stored photo is deleted when a record, a history, a user or old logs are deleted (before, the files stayed on disk forever). A retention policy, access control and a privacy notice are still open |
| Admin database backup | open | `GET /admin/manual-backup` lets the **admin download the complete SQLite file** (users, password hashes, tickets); it is not e-mailed. Restrict, encrypt or remove it before any public deployment. Since the final audit it follows the configured `DATABASE_URL` |
| Deployment | open | needs HTTPS, a reverse proxy, a production WSGI server (the built-in Flask server is for local use), a backup plan, log monitoring |
| Dependency vulnerabilities | partly | `pip-audit` was run on the **test environment** (not on your machine): it flagged Pillow 12.1.1 (many advisories, fixed in 12.2 / 12.3 / 13.0) and Werkzeug 3.1.7 (fixed in 3.1.9), and nothing else among the project's direct dependencies. `requirements.txt` requires Pillow >= 12.3, Werkzeug >= 3.1.9 and Flask >= 3.1 (tests pass with Pillow 12.3.0 and 13.0.0). The final audit scanned a clean environment built from `requirements-dev.txt`: **no known vulnerabilities** (versions in `constraints-tested.txt`). Pillow 13 does not install on Python 3.10; use Python 3.11 or 3.12. The scan also listed advisories in unrelated tools of the test machine (setuptools, urllib3, ...). Advisories change daily: run `pip-audit` in your own environment before publishing |
| Penetration test / external review | open | none |

## B. Licensing and permissions

| Item | Status |
|---|---|
| Code licence | **MIT**, decided by the author; `LICENSE` (copyright 2026 Muhammad Rizwan) and `license: MIT` in `CITATION.cff`. It covers the original code only |
| Dataset MangoLeafBD | Mendeley record: **CC BY-NC 3.0** (attribution, non-commercial). The licence of the Kaggle copy was **not verified**. The dataset is not in the repository; keep the attribution |
| Trained weights | redistribution and commercial use **not legally confirmed**; the weights were trained on non-commercial data. Do not imply that commercial use is allowed |
| Pre-trained MobileNetV2 (ImageNet) weights | terms **not checked** |
| Third-party libraries and CDN assets | not audited (`docs/THIRD_PARTY_NOTICES.md`) |
| Images in `static/images/`, README screenshots, dataset-photo figures | several unconfirmed; the review list and recommended actions are in `docs/ASSET_REVIEW.md` |
| Public contact details | the author confirmed email `rizwan01107@gmail.com` and phone `+92 3137033662` as public; they appear on the help page, README, model card and presentation texts |

## C. Scans actually run on the release files
* Pattern scan for passwords, keys and tokens in `.py`, `.html`, `.md`, `.json`, `.txt`, `.ini`, `.cff`: only form-field names, UI text and placeholders matched; no credential values.
* Personal data: the author's email and phone number are public by the author's decision and appear on the help page and in the documents. The application code itself contains no personal email or phone number (the defaults are `admin@example.com`). The default avatar is a copy of the author's portrait (`docs/ASSET_REVIEW.md`).
* Largest files: `model/mango_model_v3.keras` 23.3 MB (below GitHub's 50 MB warning and 100 MB limit); `static/images/hero.png` 2.7 MB; `docs/figures/` about 12 MB in total. No file is near the 100 MB limit, so Git LFS is not required. The 165 MB Colab bundle and the five other model files are **not** part of the repository.
* **Not scanned:** your existing GitHub history (not accessible). Commands to scan it are in `docs/GITHUB_PUBLISHING.md`.

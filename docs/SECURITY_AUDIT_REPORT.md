# Security audit report

Scope: the supplied ZIP and this release, on a local isolated machine only. **Code inspection** and **executed tests** are marked separately. No external service, real e-mail or real user data was used. This is not a penetration test and not a claim of security; the application is a research prototype and is **not ready for public deployment** (see "Open items").

## Executed security tests

| Area | Test | Result (supplied ZIP) | Result (this release) |
|---|---|---|---|
| CSRF | POST without token (register, login, delete, AJAX upload) refused; form token and `X-CSRFToken` header accepted | PASS | PASS |
| XSS | `<script>` in username, ticket name/subject/message, chat message: escaped in profile, dashboard, history, home, admin lists; chatbot output escaped in the browser (no script ran) | PASS | PASS |
| SQL injection | four injection strings in the login field; odd ids in URLs; tables intact | PASS | PASS |
| Path traversal / file exposure | 13 URLs (`/static/../app.py`, encoded variants, `/.env`, `/.git/config`, `/instance/*.db`, `/model/*.keras`, `/requirements.txt`, ...) all 404 | PASS | PASS |
| Upload names | 13 malicious names (`../../x`, `..\\x`, absolute paths, null byte, `.htaccess`, `<script>`, `CON`, unicode, `%2e%2e`): nothing written outside the upload folder | PASS except a 300-character name -> HTTP 500 | PASS (F3) |
| Upload content | wrong extension/MIME, HTML renamed `.jpg`, empty, corrupt, truncated, 9 MB (413), 81-megapixel image (refused) | PASS | PASS |
| Authentication | hashing (scrypt, no plaintext), wrong password and unknown user look alike, logout ends the session, blocked users cannot log in, `is_admin` cannot be set from the form | PASS | PASS |
| Authorization | admin routes: anonymous redirected, normal user 403; users cannot see, delete or export other users' records | PASS | PASS |
| Password reset | generic response, single use, old password stops working, weak password refused, expired and tampered tokens refused | PASS | PASS |
| **Reset link host** | request with `Host: evil.example` -> link pointed to `evil.example` | **FAIL** | PASS when `PUBLIC_BASE_URL`/`TRUSTED_HOSTS` is set (F5); default local behaviour unchanged |
| Rate limiting | login 10/min, register 10/h, forgot 5/h, ticket 10/h, subscribe 10/h, prediction 30/min all return 429 at the limit; spoofed `X-Forwarded-For` does not bypass | PASS | PASS |
| Error leakage | forced exceptions in prediction and in an admin route: generic message, no traceback or internal text; debugger console not exposed | PASS | PASS |
| Cookies (real server, http) | `session=...; HttpOnly; Path=/; SameSite=Lax`; no `Secure` unless `SESSION_COOKIE_SECURE=1` | PASS (as designed) | PASS |
| Headers (real server) | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy` present; **no Content-Security-Policy, no HSTS** | PASS / open | PASS / open |
| Uploaded photos | anonymous request for an uploaded photo returned the image (200, identical bytes) | **FAIL (privacy)** | still public by URL; files are now deleted with their records (F2) |
| Photo retention | photo kept after record, history, user or purge deletion | **FAIL** | PASS (F2) |
| SMTP | connection refused: handled, generic page; server that does not answer: request blocked > 20 s | PASS / **FAIL** | PASS / PASS for reset e-mails (F6); admin newsletter and ticket replies still synchronous |
| Admin CSV export | no e-mail addresses or hashes | PASS | PASS |
| Dependencies | `pip-audit` on a clean install | No known vulnerabilities | No known vulnerabilities |

**Re-run on this release:** the probes in the table (13 traversal URLs, XSS in 4 pages and the admin list, 4 SQL-injection strings, 13 malicious upload names, 8 wrong file types, 4 bad contents, 9 MB and 81-megapixel images, CSRF with and without token, rate limits for login, password reset and prediction, spoofed `X-Forwarded-For`, forced exceptions, debug console) were executed again against the final files: **56 checks passed, 0 failed**. The full automated suite (75 tests) and the browser run (16 flows, 0 console errors) were repeated as well. The decoder prints "Input file read error" for the deliberately corrupt images; the application answers with a safe error message.

## Findings

| ID | Severity | Finding | Status |
|---|---|---|---|
| S-01 | Medium | Password-reset links built from the Host header | Fixed by configuration (`PUBLIC_BASE_URL`, `TRUSTED_HOSTS`); **must be set in production** |
| S-02 | Medium (privacy) | Uploaded photos reachable without login; never deleted | Deletion fixed; public access by URL remains (random 128-bit prefix, no access control, no expiry) |
| S-03 | Low-Medium | No Content-Security-Policy, no HSTS | Open |
| S-04 | Low-Medium | CDN scripts without Subresource Integrity hashes; Chart.js was unpinned | Chart.js pinned to major 4; integrity hashes open |
| S-05 | Low (privacy) | Google Translate widget loaded on every page (`translate.google.com`) | Documented; open |
| S-06 | Low-Medium | SMTP without timeout blocks a request thread | Fixed for reset e-mails; admin e-mails open |
| S-07 | Info | Admin can download the whole database file (includes password hashes) | Admin only; documented; open |
| S-08 | Low | Logout is a GET request (forced logout by a link) | Open |
| S-09 | Low | Rate-limit store in memory; no proxy handling | Documented (`RATELIMIT_STORAGE_URI`) |
| S-10 | Low | Duplicate accounts by e-mail case | Fixed |
| S-11 | Low | HTTP 500 for very long file names | Fixed |
| S-12 | Info | Terms of use stated SHA-256 hashing and model retraining on uploads (both untrue) | Fixed |
| S-13 | Low | "User already exists" reveals registered e-mail/phone/username at registration | Open |
| S-14 | Info | Temporary admin password printed to the console when `ADMIN_PASSWORD` is unset | Documented |
| S-15 | Low | No account lockout, e-mail verification or two-factor authentication | Open |
| S-16 | Low | Tests could open an SMTP connection | Fixed |

## Open items before any public deployment
HTTPS and a production WSGI server behind a reverse proxy; `PUBLIC_BASE_URL`, `SECRET_KEY`, `SESSION_COOKIE_SECURE=1`; Content-Security-Policy and HSTS; self-hosted libraries with integrity hashes and a decision about the translate widget; access control, retention policy and privacy notice for uploaded photos; protection or removal of the database download; Redis for rate limits with several workers; browser testing on real browsers; an external security review. **Not done in this audit:** penetration testing, load testing, review of every script for DOM-XSS, tests over HTTPS, tests on Windows.

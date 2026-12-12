# Final end-to-end audit report: MangoLeafScan AI

## Decision: READY FOR GITHUB REVIEW

Meaning: the project installs, starts, passes its automated tests and the browser flows that could be run, the problems found were fixed and re-tested, and the documentation matches the files. It is **ready for you to review and put on GitHub**. It is **not** ready for public deployment and **not** a validated agricultural tool (see "Unresolved issues"). Nothing was pushed, published, merged or e-mailed.

## 1. What was audited
* Input: `MangoLeafScan-AI-Final-GitHub-Release.zip`, 36,603,306 bytes, SHA-256 beginning `8227cf5a3ae7a147`. It was kept unchanged; work was done on extracted copies. One root folder `MangoLeafScan-AI/`, 139 files in 24 folders (41.3 MB), no `.env`, database, uploads, caches, virtual environment, `.git`, raw dataset or extra checkpoint; exactly one model file.
* Environment: Linux, Python 3.12.3 (not 3.14), clean virtual environment from `requirements-dev.txt` (TensorFlow 2.21.0, Keras 3.15.1, NumPy 2.5.4, Flask 3.1.3, Werkzeug 3.1.9, Pillow 13.0.0, Flask-WTF 1.3.0, Flask-Limiter 4.1.1, SQLAlchemy 2.1.8; full list in `constraints-tested.txt`), 1 CPU, no GPU, headless Chromium 153 for browser tests (library files served from local copies because the test machine cannot reach the CDNs).
* Phases run: structure, dependencies, tests, routes, front end, model and inference, uploads, authentication and database, security, e-mail, documentation, notebooks, Windows/VS Code (static only), fixes, re-test, packaging. Details: `TEST_REPORT.md`, `SECURITY_AUDIT_REPORT.md`, `ASSET_AND_LICENSING_REPORT.md`, `CHANGELOG_FINAL.md`.

## 2. Result in numbers
* Tests: supplied ZIP **53 passed**; this release **75 passed**, 0 failed, 0 skipped (coverage `app.py` 75%, `inference.py` 89%).
* Browser: 36 page/viewport checks (375, 768, 1366 px) and 16 user flows: all passed, 0 console errors, no HTTP error responses (the broken-image detector flagged the empty preview placeholder `previewImg` on the dashboard, which has no source until a file is chosen: not a defect).
* Security probes on this release: 56 of 56 passed; `pip-audit`: no known vulnerabilities.
* Model: input `(None,224,224,3)`, 8 outputs, class order and MD5 as documented; preprocessing identical to the notebook; web endpoint equals direct inference on 40 held-out images (40/40); the documented evaluation command gives 99.07% (648 test images). These are re-computations of the documented result, not new scientific claims.

## 3. Findings and what happened (full list: `CHANGELOG_FINAL.md`, `SECURITY_AUDIT_REPORT.md`)
| ID | Severity | Finding in the supplied ZIP | Status |
|---|---|---|---|
| F1 | High (functional) | Help-page ticket form broken in the browser (script block never rendered) | Fixed, tested |
| F11 | High (honesty) | Interface and terms contained unsupported or false statements ("Trusted by 1000+ Farmers", "agronomists notified", "SHA-256", model retraining on uploads, "Production-ready", fake authentication hash) | Fixed, tested |
| F5 | Medium | Password-reset link built from the Host header | Fixed by `PUBLIC_BASE_URL`/`TRUSTED_HOSTS` (must be set in production) |
| F2 | Medium (privacy) | Uploaded photos never deleted; also reachable without login | Deletion fixed; public access by URL remains (open) |
| F6 | Low-Medium | Dead mail server blocked requests | Fixed for reset e-mails; admin e-mails open |
| F3, F4, F7, F8, F9, F10, F12, F13 | Low | long file names (HTTP 500), e-mail case, invalid threshold crash, 16-bit PNG mis-scaling, backup path, password rule mismatch, unpinned Chart.js, tests opening SMTP | Fixed, tested |
| F14 | Low | documentation errors (backup described as e-mailed, Google Translate widget and missing integrity hashes undocumented) | Fixed |
| S-03..S-05, S-07..S-09, S-13, S-15 | Low-Medium | no CSP/HSTS, no integrity hashes, Google Translate widget, admin database download, logout by GET, in-memory rate limits, "user already exists" message, no lockout/2FA | Open, documented |
| A-1..A-4 | Decision | default avatar is the author's portrait; `hero.png` origin unknown; dataset-photo figures; screenshots unverifiable | Open, `ASSET_AND_LICENSING_REPORT.md` |

No change was made to the model weights, class labels, architecture, reported metrics or experiment results.

## 4. Feature-by-feature status
Status of the **supplied ZIP** -> status of **this release**.

| Feature or check | Supplied | Release | Evidence |
|---|---|---|---|
| Archive structure, no secrets/caches/db/dataset, one model | PASS | PASS | extracted and scanned |
| Install in clean Python 3.12 environment, `pip check` | PASS | PASS | no broken requirements |
| Dependency vulnerability scan | PASS | PASS | no known vulnerabilities (scanner database of the audit date) |
| Automated tests | PASS (53) | PASS (75) | pytest |
| Start with the documented command (`python app.py` + `.env`) | PASS | PASS | real HTTP |
| Stop and restart, data persists, one admin | PASS | PASS | SIGTERM, restart |
| 8 public pages render, links and local assets resolve | PASS | PASS | browser + crawl |
| Layout at 375/768/1366 px, no overflow, no broken images | PASS | PASS | headless Chromium |
| Console errors in the browser | PASS | PASS | 0 (external hosts blocked) |
| Home/About/Help/Terms wording matches a research prototype | FAIL | PASS | F11 |
| Help page ticket form | FAIL | PASS | F1, browser |
| Registration (client rules agree with the server) | FAIL | PASS | F10 |
| Login, wrong password, logout, case of the e-mail | FAIL (case) | PASS | F4, browser |
| Valid leaf prediction with disclaimer | PASS | PASS | browser |
| Wrong type, renamed text, empty, corrupt, truncated, oversize, 81 MP uploads | PASS | PASS | probes |
| Very long file name | FAIL | PASS | F3 |
| 16-bit PNG decoded correctly | FAIL | PASS | F8 |
| Preprocessing and class mapping equal the notebook | PASS | PASS | max difference 0.0 |
| Threshold and "Other" rule; invalid threshold setting | FAIL (invalid) | PASS | F7 |
| History, CSV export, per-user isolation | PASS | PASS | tests, browser |
| Stored photo removed on every deletion path | FAIL | PASS | F2 |
| Profile update; fake image refused | PASS | PASS | browser |
| Admin panel, charts, authorization, block user | PASS | PASS | browser, tests |
| Admin database download | FAIL (fixed path) | PASS | F9 |
| Password reset (single use, expiry, weak password) | PASS | PASS | tests |
| Reset link host | FAIL | PASS if configured | F5 |
| CSRF, XSS, SQL injection, path traversal, error leakage | PASS | PASS | 56 probes |
| Rate limits | PASS | PASS | probes |
| SMTP refused / dead SMTP host | PASS / FAIL | PASS / PASS (reset e-mails) | F6 |
| Content-Security-Policy, HSTS | FAIL | FAIL (open) | not implemented |
| Uploaded photos not publicly reachable | FAIL | FAIL (open) | reachable by URL |
| Documentation consistent with files; links; metrics; licences | FAIL (backup text) | PASS | scripts + review |
| `CITATION.cff` valid, `LICENSE` present | PASS | PASS | cffconvert |
| Notebooks (3 runnable ones, dry run) | PASS | PASS | clean environment |
| Legacy notebook, full GPU training, Colab | NOT TESTED | NOT TESTED | needs Colab/GPU |
| Windows, VS Code F5, PowerShell commands | NOT TESTED | NOT TESTED | needs your Windows PC |
| Python 3.10 and 3.11, macOS | NOT TESTED | NOT TESTED | |
| Firefox, Safari, Edge, real phones | NOT TESTED | NOT TESTED | needs manual testing |
| Google Translate widget, real CDNs, README screenshots, GitHub/LinkedIn links | BLOCKED | BLOCKED | external hosts not reachable |
| Real e-mail delivery | NOT TESTED | NOT TESTED | by design |
| HTTPS, reverse proxy, production server, multi-worker, load, penetration test | NOT TESTED | NOT TESTED | |

## 5. Unresolved issues and risks
* **Not for public deployment** until the open security items are handled (`SECURITY_AUDIT_REPORT.md`): HTTPS and production server, `PUBLIC_BASE_URL`, CSP/HSTS, library integrity hashes, translate widget decision, public uploaded photos, database download, admin e-mails without timeout, logout by GET, in-memory rate limits.
* **Scientific limits (unchanged):** timestamp-based groups are a proxy, not verified leaf identities; leakage is reduced, not proven eliminated; disease class and capture date are confounded (a colour-statistics Random Forest reaches about 90% on the same split); 99.07% on this dataset is not proof of field performance; no external orchard validation has been done; the treatment text has not been reviewed by an agronomist.
* **Licences:** MIT covers original code only; dataset CC BY-NC 3.0; terms for the trained and pre-trained weights, several images and the Kaggle dataset copy are unconfirmed.
* **Decisions for the author:** default avatar, `hero.png`, dataset-photo figures, screenshots (`ASSET_AND_LICENSING_REPORT.md`).

## 6. Checks that need your own computer
1. Windows: follow `docs/RUN_IN_VSCODE.md` (Python 3.11 or 3.12, venv, `pip install -r requirements-dev.txt`, `python -m pytest` should show **75 passed**, then F5).
2. Open the running site in Chrome, Edge, Firefox and on a phone, with the real internet (language switch and Google Translate widget, fonts, icons).
3. Send a real password-reset e-mail with your own Gmail app password (`.env`), and check that the link opens the right address (`PUBLIC_BASE_URL`).
4. Re-take the README screenshots.

## 7. Commands that were run (summary)
`python3.12 -m venv venv`; `pip install -r requirements-dev.txt`; `pip check`; `python -m pytest` (53 passed on the ZIP, 75 passed on the release); `pytest --cov=app --cov=inference --cov=scripts`; `pip-audit --path <venv>`; `python app.py` with a `.env` file; `python scripts/evaluate_model.py --data-dir <dataset> --manifest results/split_manifest_seed42.csv --split-column group_split --splits test` (99.07%, 648 images); notebook dry runs in the clean environment; headless browser scripts; `cffconvert --validate -i CITATION.cff`.

## 8. Publishing
Follow `docs/GITHUB_PUBLISHING.md` (clone your existing repository, scan its history for secrets, branch `release-research-ready`, safe copy, tests, review, commit, push that branch only, Pull Request, merge yourself). Release folder: 145 files.

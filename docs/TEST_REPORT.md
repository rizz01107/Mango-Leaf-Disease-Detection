# Test report (final verified release)

Statuses: **PASS**, **FAIL**, **BLOCKED** (environment or missing input), **NOT TESTED**. Everything under "Executed" was run on the files of this release or on the supplied ZIP it was derived from; nothing is claimed for items under "Not tested".

## Automated test suite

| Run | Command | Result |
|---|---|---|
| Supplied ZIP (baseline), clean Python 3.12.3 environment | `python -m pytest` | **53 passed, 0 failed, 0 skipped, 0 errors** |
| **This release**, same environment | `python -m pytest` | **75 passed, 0 failed, 0 skipped, 0 errors** (22 new regression tests) |
| Coverage of this release (`pytest --cov`, tool installed in the audit environment only) | | `app.py` 75%, `inference.py` 89%, `scripts/common.py` 93%, `scripts/evaluate_model.py` 0%, `scripts/leakage_audit.py` 0% (the two scripts were run by hand instead, see below) |

Test files (75 tests): `tests/test_inference.py` 13, `tests/test_app.py` 13, `tests/test_security.py` 24, `tests/test_data_split.py` 3, `tests/test_audit_fixes.py` 22. Two existing test files were adjusted, with reasons: `test_inference.py` (a threshold of 1.01 is no longer accepted, see CHANGELOG_FINAL), `conftest.py` (e-mail sending is switched off for all tests; before, a test run on a computer with internet access opened an SMTP connection to Gmail).

## Other executed checks

| Check | Result |
|---|---|
| Clean virtual environment from `requirements-dev.txt` (Python 3.12.3), `pip check` | PASS, "No broken requirements found" |
| `pip-audit` on that environment | PASS, "No known vulnerabilities found" (scanner database of the audit date; advisories change) |
| Start with the documented command (`python app.py` with a `.env` file), real HTTP | PASS: ready in about 6 s; one restart took 73 s on the shared test machine (not explained) |
| Stop with SIGTERM, restart, data check | PASS: process exits; users, scans and tickets persist; still exactly one admin account |
| Headless Chromium 153 (real browser, CDN libraries served from local npm copies), all pages at 375, 768 and 1366 px wide | PASS: 36 page/viewport checks (24 public, 12 logged in), all HTTP 200, no horizontal overflow, **0 console errors**. My broken-image detector flagged the dashboard at all three sizes; the cause is the empty preview placeholder `<img id="previewImg">` (no source until a file is chosen), not a missing file |
| Browser user flows on this release (16 steps): register with the page's client-side rules, wrong and correct login (also with the e-mail in capitals), valid leaf upload with disclaimer, three bad uploads, non-leaf image, chatbot with HTML input, history/CSV/delete, profile change and fake image, help-page ticket, logout, admin panel, blocking a user | PASS 16/16 |
| Model: loads, input `(None,224,224,3)`, 8 outputs, class order, MD5 as documented, preprocessing identical to the notebook (max pixel difference 0.0) | PASS |
| Web endpoint versus direct inference on 40 held-out test images | PASS: 40/40 identical (and 40/40 equal to the true class; a small sample, not a new accuracy claim) |
| Documented evaluation command on the test split (run on the supplied ZIP; model and script unchanged) | PASS: 648 images, accuracy 99.07%, macro-F1 0.9907 |
| Notebooks, dry-run mode in the clean environment (not full training): training notebook 29 code cells (195 s), dataset shortcut check 11 cells (58 s), cross-dataset check 7 cells (7 s, on a simulated candidate) | PASS |
| Static checks: syntax of all Python files, `url_for` endpoints, referenced static files, documented environment variables, documentation links (118 paths), `CITATION.cff` (cffconvert), JSON of `.vscode/` | PASS |
| Package: one root folder, no `.env`, database, uploads, caches, virtual environment, `.git`, raw dataset or extra model checkpoint | PASS (re-checked on the extracted final ZIP) |

## Not tested / blocked
* **Windows** and **VS Code F5** execution: NOT TESTED (static review only; Linux testing is not evidence for Windows).
* Python 3.10 and 3.11: NOT TESTED. macOS: NOT TESTED.
* Browsers other than headless Chromium (Firefox, Safari, Edge, real phones): NOT TESTED.
* The Google Translate widget and the other external hosts as they behave on the real internet: BLOCKED (not reachable from the test machine; CDN libraries were served from local copies). README screenshot links and the GitHub/LinkedIn pages: BLOCKED.
* Sending real e-mail (SMTP): NOT TESTED by design (mock delivery and refused connections only).
* HTTPS, reverse proxy, production WSGI server, several worker processes, load or stress tests, penetration test: NOT TESTED.
* The legacy notebook (`notebooks/legacy/`, Colab and GPU, stored outputs): NOT TESTED (inspected statically only). Full training of the model: NOT TESTED here (done by the author in Colab; the saved models were re-evaluated, see `docs/experiments/colab_bundle/independent_verification.json`).
* Review of every template and script for DOM-based XSS, and a legal review of licences: NOT TESTED.

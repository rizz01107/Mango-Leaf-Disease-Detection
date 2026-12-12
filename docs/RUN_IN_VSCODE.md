# Run and check the project in VS Code (before uploading to GitHub)

Prepared on Linux; **not tested on Windows by the person who prepared this release**. If a step fails, the "Common problems" list at the end covers the usual causes.

## 1. Python
Install **Python 3.11 or 3.12** from python.org (tick "Add python.exe to PATH"). Python 3.10 also works, but the newest Pillow needs 3.11+. Other versions (3.13, 3.14) were not tested; when VS Code offers "Quick Create venv", do not pick a Python version you have not checked against this list.

## 2. Open the project
Unzip `MangoLeafScan-AI-Final-GitHub-Release.zip`, then in VS Code: **File, Open Folder**, choose the folder `MangoLeafScan-AI`. Install the recommended "Python" extension when VS Code asks.

## 3. Virtual environment (terminal: Ctrl + `)
Windows PowerShell:
```powershell
py -3.12 -m venv venv          # or: py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```
If activation is blocked, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again.
Linux / macOS:
```bash
python3 -m venv venv && source venv/bin/activate
python -m pip install --upgrade pip && pip install -r requirements-dev.txt
```
TensorFlow is a large download (several hundred MB); the first install takes several minutes.
Then press **Ctrl+Shift+P, "Python: Select Interpreter"** and choose the one inside `venv`.

## 4. Settings file
```powershell
copy .env.example .env         # Linux/macOS: cp .env.example .env
```
Open `.env` and set at least `SECRET_KEY` (for example the output of `python -c "import secrets; print(secrets.token_hex(32))"`) and `ADMIN_PASSWORD`. Leave the mail settings empty for a local test (reset emails will then not be sent). **Never commit `.env`** (it is in `.gitignore`).

## 5. Run the tests
```powershell
python -m pytest
```
Expected: **75 passed** (the first run takes about a minute because the model is loaded). You can also use the Testing panel of VS Code.

## 6. Run the web app
Press **F5** and choose "MangoLeafScan: run web app", or run `python app.py`, then open http://127.0.0.1:5000. The first start loads the model (some seconds) and prints TensorFlow messages (oneDNN, CPU instructions); these are normal.

## 7. What to check before uploading to GitHub
* Home, About, Help, Terms, Register, Login pages open; the help page shows the email and phone number you confirmed; the About page shows 99.07% (648 test images, this dataset only).
* Register a normal user, log in, upload a clear mango leaf photo on the Dashboard: a class, a confidence and the disclaimer appear. A non-leaf photo is usually reported as "Other" (a heuristic, not a guarantee).
* History and Profile pages work; a profile photo upload accepts a real image and rejects a text file renamed to `.png`.
* Log in as admin (`ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`) and open the admin panel; a normal user must get "no permission" there.
* The browser console (F12) shows no red errors while clicking through the pages.
* `git status` (after `git init` or in your clone) shows no `.env`, no `.db` file and nothing under `static/uploads`.
* Read `docs/ASSET_REVIEW.md` section E and `docs/SECURITY_AND_LICENSING_CHECKLIST.md`, then follow `docs/GITHUB_PUBLISHING.md`.

## Common problems
| Problem | Likely cause and fix |
|---|---|
| `ModuleNotFoundError` | the wrong interpreter is selected (step 3) or `pip install` did not finish |
| "The AI model is not available" in the app | `model/mango_model_v3.keras` is missing or the install is incomplete; check the terminal for a line starting with `CRITICAL` |
| Error about `quantization_config` | an old Keras is installed: run `pip install -U keras` (the app also repairs the file automatically when it can) |
| Port already in use | set `PORT=5001` in `.env` |
| Page asks for login again and again after a restart | you did not set `SECRET_KEY`; set it in `.env` |
| `ADMIN_PASSWORD` forgotten | delete the local file `instance/mangoleafscan.db` (test data only) and start again |

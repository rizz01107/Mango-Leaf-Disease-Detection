# Publishing guide for https://github.com/rizz01107/Mango-Leaf-Disease-Detection

**Nothing has been pushed, published or merged by the person or tool that prepared this release.** You run the commands below yourself. Read each command before running it. No command here needs a real password or token typed into it: sign in through the browser prompt, GitHub CLI (`gh auth login`) or your operating system's credential manager. Never paste a token into a command or a file.

Plan: clone your existing repository, create the branch `release-research-ready`, copy this project into it, test and review, commit, push **only that branch**, open a Pull Request, review it, and merge it yourself when you approve.

## 0. Decide first
Resolve the items in `docs/ASSET_REVIEW.md` section D (personal photo as default avatar, source of `hero.png`, dataset-photo figures) and `docs/SECURITY_AND_LICENSING_CHECKLIST.md`. The code is MIT-licensed (`LICENSE`); the dataset, the trained weights and several images are not covered by that licence (`docs/THIRD_PARTY_NOTICES.md`).

## 1. Back up and clone fresh
Work in a **new** clone. Keep a backup copy of anything you do not want to risk.

Linux / macOS:
```bash
mkdir -p ~/publish && cd ~/publish
git clone https://github.com/rizz01107/Mango-Leaf-Disease-Detection.git repo
cp -r repo repo-backup                      # a full copy of the clone, including history
cd repo
git branch -r                               # shows the default branch (main or master); used below as <default>
```
Windows PowerShell:
```powershell
mkdir $HOME\publish; cd $HOME\publish
git clone https://github.com/rizz01107/Mango-Leaf-Disease-Detection.git repo
Copy-Item -Recurse repo repo-backup
cd repo
git branch -r
```

## 2. Inspect the existing history for secrets (before adding anything)
Linux / macOS:
```bash
git log --all -p | grep -n -i -E "password|passwd|secret|api[_-]?key|token|BEGIN (RSA|OPENSSH|PRIVATE)" | head -50
git log --all --name-only --pretty=format: | sort -u | grep -i -E "\.env|\.db$|\.sqlite|\.pem|\.key|id_rsa|credentials" 
```
Windows PowerShell:
```powershell
git log --all -p | Select-String -Pattern "password|passwd|secret|api[_-]?key|token|BEGIN (RSA|OPENSSH|PRIVATE)" | Select-Object -First 50
git log --all --name-only --pretty=format: | Sort-Object -Unique | Select-String -Pattern "\.env|\.db$|\.sqlite|\.pem|\.key|id_rsa|credentials"
```
Optional, if you install [gitleaks](https://github.com/gitleaks/gitleaks): `gitleaks detect --source . --log-opts="--all"`.

Matches on words such as "password" in code or form fields are normal; look for **actual values**. If a real password, app password or key ever appeared in the history, **revoke it at the provider first** (for Gmail: delete the old app password and create a new one). Do not rewrite history unless you know how and have the backup.

## 3. Create the branch (the existing history stays untouched)
```bash
git checkout <default> && git pull
git checkout -b release-research-ready
```

## 4. Copy the final project into the clone
Unzip `MangoLeafScan-AI-Final-GitHub-Release.zip` somewhere outside the clone (it creates a folder `MangoLeafScan-AI`). **Never copy the `.git` folder in either direction.**

**Option A (recommended, safe): additive copy.** Files that exist only in the old repository stay; you review and remove them yourself with `git rm`.

Linux / macOS:
```bash
rsync -a --exclude ".git" /path/to/unzipped/MangoLeafScan-AI/ ./
```
Windows PowerShell (adjust the path):
```powershell
robocopy C:\path\to\unzipped\MangoLeafScan-AI . /E /XD .git
```
(`robocopy` exit codes 0-7 mean success.)

**Option B (exact mirror): destructive, read first.** `rsync --delete` and `robocopy /MIR` **delete every file in the destination that is not in the source**. Run them only in the fresh clone from step 1, **after** the backup, and only after checking the command twice. Preview first:
```bash
rsync -a --delete --dry-run --exclude ".git" /path/to/unzipped/MangoLeafScan-AI/ ./    # lists what would change; nothing is copied or deleted
```
```powershell
robocopy C:\path\to\unzipped\MangoLeafScan-AI . /MIR /XD .git /L      # /L only lists; remove /L to run for real
```
Never run either command with `.` pointing at a folder other than the disposable clone.

## 5. Review what changed
```bash
git status
git diff --stat | tail -5
git status --short | grep -v "^??" | head -40       # modified or deleted old files
git ls-files --others --exclude-standard | head -80  # new files
```
Check that you can account for every deleted file (`git status` shows them as "deleted").

## 6. Run tests and security checks (in the clone)
Linux / macOS:
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest                                   # expect: 75 passed
pip install pip-audit && pip-audit -r requirements.txt   # review any findings
find . -name ".env" -o -name "*.db" -o -name "*.sqlite" | grep -v "^./venv"     # expect: nothing
find . -type f -size +50M -not -path "./venv/*" -not -path "./.git/*"             # expect: nothing
grep -rIn -i -E "password\s*=|secret_key\s*=|api[_-]?key\s*=" --include="*.py" --include="*.md" --include="*.txt" . | grep -v -E "venv/|\.env\.example|tests/|environ|getenv"   # expect: no real values
```
Windows PowerShell:
```powershell
python -m venv venv; venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m pytest
pip install pip-audit; pip-audit -r requirements.txt
Get-ChildItem -Recurse -Force -Include .env,*.db,*.sqlite | Where-Object { $_.FullName -notmatch "\\venv\\" }
Get-ChildItem -Recurse -File | Where-Object { $_.Length -gt 50MB -and $_.FullName -notmatch "\\(venv|\.git)\\" }
```
Use Python 3.11 or 3.12 (Pillow 13 does not install on 3.10).

## 7. Stage and review exactly what will be committed
```bash
git add -A
git status
git diff --cached --stat | tail -3
git diff --cached --name-only | grep -i -E "\.env$|\.db$|\.sqlite$|uploads/|venv/|__pycache__" # expect: nothing
```
If something should not be there: `git restore --staged <path>` and add it to `.gitignore`.

## 8. Commit
```bash
git config user.name  "Muhammad Rizwan"
git config user.email "rizwan01107@gmail.com"      # or your GitHub noreply address if you prefer to keep the address private
git commit -m "Research-ready release: group-aware evaluation, hardened app, documentation and MIT licence"
```

## 9. Push only the new branch
```bash
git push -u origin release-research-ready
```
Do **not** use `--force`, do not push to `<default>`, and do not delete the repository.

## 10. Create and review the Pull Request
On GitHub, open the repository; use the "Compare & pull request" banner for `release-research-ready` (base: your default branch). Or with GitHub CLI:
```bash
gh pr create --base <default> --head release-research-ready --title "Research-ready release" --body "Group-aware evaluation, hardened app, tests, documentation, MIT licence. See docs/AUDIT_AND_FINAL_REPORT.md."
```
Read the **Files changed** tab completely (no secrets, no `.env`, no database, no uploads; images as agreed in `docs/ASSET_REVIEW.md`).

## 11. Merge only after your approval, then finish
1. When you have reviewed everything, merge the Pull Request yourself on GitHub (a normal merge or squash; never force).
2. Repository description and topics: `docs/PRESENTATION.md`.
3. Settings, Code security: enable Dependabot alerts and secret scanning.
4. Re-take the README screenshots from the final interface and commit them (`docs/ASSET_REVIEW.md`, section C).
5. Roll back if needed: `git checkout <default>` (nothing changed there until you merge). To discard the branch locally: `git branch -D release-research-ready`.

## Large files
The deployment model is 23 MB and no file in this release is near GitHub's 100 MB limit, so Git LFS is not needed. The original 165 MB Colab bundle and the five other models are **not** part of the repository; if you ever add models over 50 MB use Git LFS or GitHub Releases.

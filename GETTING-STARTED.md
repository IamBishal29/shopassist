# Getting started with ShopAssist (fresh Windows machine)

Delete this file and `setup-tools.ps1` in your first PR.

## 1. Install the tools (one command)
Open PowerShell and run:
```powershell
powershell -ExecutionPolicy Bypass -File C:\Workspace\Projects\ShopAssist\setup-tools.ps1
```
It installs Git, GitHub CLI, VS Code (+ extensions), uv, Python 3.12, Node.js LTS,
pnpm, WSL 2, Docker Desktop and Claude Code. Click **Yes** on any admin prompt.
Already-installed tools are skipped, so it is safe to run again.

## 2. Restart and finish
- Restart Windows if the script says WSL was installed.
- Open Docker Desktop once so the engine starts.
- Open a **new** PowerShell window and run `gh auth login`.
- Run the script again if any line said "not found yet"; it only installs what is missing.

## 3. Accounts and keys
- GitHub account (signed in with `gh auth login`).
- Free Gemini API key from Google AI Studio. Kickoff creates `backend/.env.example`;
  copy it to `backend/.env` and paste the key there (never commit it).

## 4. Create the repo and start
```powershell
cd C:\Workspace\Projects\ShopAssist
Rename-Item claude-kit .claude
git init -b main
git config user.name  "Syed Ahasan Habib"
git config user.email "<the email you use for GitHub>"
git add .
git commit -m "chore: add agent kit and PRD"
gh repo create shopassist --public --source . --remote origin --push
claude
```
Type `/kickoff`. After that: `/next-task` each session, `/wrap-up` before you stop.

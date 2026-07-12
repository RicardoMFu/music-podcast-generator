# Handoff

- Updated: 2026-07-12
- State: public baseline published and CI verified
- Immediate next action: choose the first product improvement and implement it on a feature branch

## What has been decided

- Publish first-party code, tests, documentation, and portable AI handoff state.
- Keep .env, personal data, generated drafts, caches, virtual environments, raw media, and the raw codex.md log out of Git.
- Treat the local Scrapling checkout as an external upstream reference fixed at a recorded commit.
- Use MIT for the first-party project; third-party materials retain their own terms.
- Use feature branches and pull requests for ongoing collaboration; never force-push main.

## Resume checklist

1. Read AGENTS.md, SOURCE_OF_TRUTH.md, and .ai-bridge/PROJECT_STATE.md.
2. Read the three most recent files under .ai-bridge/sessions/.
3. Read materials/manifest.csv and media/manifest.csv.
4. Run git status --short --branch and git lfs status.
5. Run the Windows public-repository gate before pushing.
6. Verify GitHub CLI identity separately from Git Credential Manager or any connector identity.

## Known boundary

Live crawler checks depend on third-party sites and can be slow or rate-limited. Do not turn a source outage into invented facts. Offline tests and live source verification are separate gates.

## Latest verification

- Python: 3.12.13 in .venv
- Unit tests: 86 passed
- Offline workflow: pass
- Streamlit smoke: HTTP 200
- Public repository gate: pass
- Public repository: https://github.com/RicardoMFu/music-podcast-generator
- Remote main: 0e66ac4aad9d928f1fe6d8fb7bb5a91dbf0d5da9
- GitHub Actions CI: success (run 29181604991)

# Device: muelsyse

- Role: Windows development and publication device
- Operating system: Windows build 26100
- Project path: local checkout; path is not a cross-device source of truth
- Remote: https://github.com/RicardoMFu/music-podcast-generator
- Python target: 3.12 in .venv
- GitHub CLI: C:/Program Files/GitHub CLI/gh.exe
- Last checked: 2026-07-12
- Current feature branch: `fix/mobile-search-script-quality`
- Current verification: 125 unit tests, offline workflow, public-repository gate, live 5/36 exact-search audit, mobile/desktop browser emulation
- Local-only evidence: `data/audits/` and `output/playwright/` are ignored and must not be copied into Git

## Start gate

    git status --short --branch
    git fetch origin --prune
    git pull --rebase
    git lfs pull
    powershell -ExecutionPolicy Bypass -File scripts/windows/check_public_repo.ps1

Do not reuse venv/ or .scrapling-venv/ copied from macOS.

After this feature lands, pull the merged `main` on other devices and rerun the public gate. A physical iPhone/Safari interaction pass is still required for final mobile acceptance.

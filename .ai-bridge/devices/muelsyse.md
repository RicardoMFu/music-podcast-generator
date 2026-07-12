# Device: muelsyse

- Role: Windows development and publication device
- Operating system: Windows build 26100
- Project path: local checkout; path is not a cross-device source of truth
- Remote: https://github.com/RicardoMFu/music-podcast-generator
- Python target: 3.12 in .venv
- GitHub CLI: C:/Program Files/GitHub CLI/gh.exe
- Last checked: 2026-07-12

## Start gate

    git status --short --branch
    git fetch origin --prune
    git pull --rebase
    git lfs pull
    powershell -ExecutionPolicy Bypass -File scripts/windows/check_public_repo.ps1

Do not reuse venv/ or .scrapling-venv/ copied from macOS.

# Music Podcast Generator / 音乐播客生成器

A local-first Streamlit workspace for researching albums, checking evidence across music sources, and turning a verified album dossier into a Chinese long-form podcast draft.

The project is an active prototype. Its strongest current path is data collection, source-bound completion, quality gates, script preparation, and a PRTS-inspired Streamlit interface. Personal taste distillation and direct model integration remain roadmap work.

## What is included

- Multi-source album metadata collection and normalization
- Generation-readiness checks and missing-field backfill
- Evidence-aware podcast briefs and script preparation
- Local file archive and undo safeguards
- Streamlit workflow UI
- Unit tests plus offline and live verification scripts
- Project-local AI handoff state under .ai-bridge/

## Repository boundary

This public repository contains first-party source code, tests, lightweight documentation, and reproducible project state.

It intentionally does not contain:

- Real .env values or access tokens
- Personal taste profiles, scraped caches, episode drafts, or exports under data/
- Raw audio, video, multitrack projects, or rendered media
- Local Python environments
- The local upstream Scrapling checkout
- The superseded raw Codex work log

See SOURCE_OF_TRUTH.md, data/README.md, media/README.md, and the manifests before adding data or binary assets.

## Requirements

- Python 3.12 recommended
- Git and Git LFS
- Windows PowerShell, macOS, or Linux
- Network access only for live crawler checks

The copied venv/ and .scrapling-venv/ directories found on the source machine were macOS environments. They are ignored and must never be reused on Windows.

## Quick start on Windows

From the repository root:

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    Copy-Item .env.example .env
    .\start.ps1

Optional browser runtime:

    python -m playwright install chromium

If uv is installed, Python 3.12 can be prepared with:

    uv python install 3.12
    uv venv --python 3.12 .venv
    uv pip install --python .venv\Scripts\python.exe -r requirements.txt

## Quick start on macOS or Linux

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    cp .env.example .env
    ./start.sh

The application opens on http://localhost:7860 by default.

## Configuration

Copy .env.example to .env and keep .env local. The public-access token protects a tunnel or other non-local host; it is not needed for a localhost-only session.

DATA_DIR may point to an external or private data directory. A relative value is resolved from the project root.

## Verification

Fast offline checks:

    python -m unittest discover -s tests
    python scripts/verify_podcast_workflow.py

Windows public-repository gate:

    powershell -ExecutionPolicy Bypass -File scripts/windows/check_public_repo.ps1 -RunTests

Network-dependent verification is intentionally separate:

    python scripts/audit_live_crawl_quality.py --case exact_midnight_boom_complete --timeout 180
    python scripts/verify_cross_source_matrix.py --timeout 300

External sites can change or throttle requests. A live failure is evidence to inspect, not permission to fabricate missing facts.

## Collaboration

1. Start from an up-to-date main branch.
2. Create a focused feature branch.
3. Keep generated/private data outside Git.
4. Run the relevant tests and the public-repository gate.
5. Open a pull request describing the evidence and remaining uncertainty.

Read CONTRIBUTING.md and AGENTS.md before making non-trivial changes.

## Project state and handoff

Current machine-verifiable facts live in:

- .ai-bridge/PROJECT_STATE.md
- .ai-bridge/HANDOFF.md
- .ai-bridge/sessions/
- .ai-bridge/devices/

Cross-project memory remains in the private CodexVault. The repository files above are the portable handoff source.

## License

First-party project code and documentation are released under the MIT License. Third-party projects and cited source material retain their own licenses and terms. The local Scrapling reference is documented separately and remains BSD-3-Clause upstream.


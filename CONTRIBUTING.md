# Contributing

Thanks for helping improve Music Podcast Generator.

## Before starting

- Read README.md, AGENTS.md, SOURCE_OF_TRUTH.md, and .ai-bridge/HANDOFF.md.
- Search existing issues and pull requests before duplicating work.
- Do not commit personal music data, scraped caches, episode drafts, credentials, or raw media.
- Respect source-site terms, robots rules, rate limits, copyright, and attribution requirements.

## Development setup

Use Python 3.12 and a fresh .venv. Install requirements from requirements.txt, then run:

    python -m unittest discover -s tests
    python scripts/verify_podcast_workflow.py

Windows contributors should also run:

    powershell -ExecutionPolicy Bypass -File scripts/windows/check_public_repo.ps1 -RunTests

## Branch and pull request workflow

- Branch from the latest main.
- Use a focused name such as feature/source-health or fix/track-dedupe.
- Keep each pull request small enough to review.
- Add or update tests for behavioral changes.
- Explain what changed, why, how it was verified, and what remains uncertain.
- Use live network results only when the exact command, date, and source boundary are recorded.

## Data and fixtures

Small, licensed, anonymized fixtures may be added under data/samples/. Every fixture must document its origin, license or permission, and whether it contains personal information.

Raw crawler output and user-authored drafts remain local unless the owner explicitly approves a specific public sample.

## Binary files

Do not add raw audio or video. Selected covers, office documents, PDFs, or archives may use Git LFS only after their rights and purpose are recorded in the appropriate manifest.

## AI-assisted contributions

AI-generated code or prose must be reviewed by a human contributor. Do not claim a source was checked unless the source was actually accessed and the result is reproducible.


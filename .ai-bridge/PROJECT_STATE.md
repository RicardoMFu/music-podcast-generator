# Project State

- Updated: 2026-07-12
- Lifecycle: PUBLISHED
- Project: Music Podcast Generator
- Working model: public first-party code repository plus private/external data and media
- Default branch: main
- Repository: RicardoMFu/music-podcast-generator
- Remote: https://github.com/RicardoMFu/music-podcast-generator

## Current facts

- The application is a local-first Streamlit music research and podcast drafting workflow.
- The portable first-party project is small; the original 880 MiB tree was dominated by two copied macOS virtual environments.
- Real credentials remain only in the ignored local .env.
- Personal data, crawler output, episode drafts, and caches under data/ are ignored by default.
- No raw audio or video assets were found in the source tree.
- The local D4Vinci/Scrapling checkout is an upstream reference, not an application runtime dependency or part of this repository.
- The previous raw codex.md work log has been distilled into the project handoff files and remains ignored.
- The reviewed public baseline is published from the Windows checkout; local/private layers remain outside Git.

## Storage map

| Content | Location |
| --- | --- |
| Code, tests, docs, lightweight project memory | Git |
| Selected PDFs, Office files, covers, and archives | Git LFS after review |
| Personal data and generated application state | Local or encrypted external storage |
| Raw media and multitrack projects | External storage with media/manifest.csv |
| Cross-project memory | Private CodexVault |

## Verified on this Windows device

- Git and Git LFS are installed.
- Git was initialized on main with a reviewed public payload and no unexpected gitlinks.
- Python 3.12.13 and all declared dependencies were installed into the ignored .venv.
- All 86 unit tests passed in the rebuilt Windows environment.
- scripts/verify_podcast_workflow.py passed in offline mode.
- A headless Streamlit smoke test returned HTTP 200 from localhost:7860.
- scripts/windows/check_public_repo.ps1 -RunTests passed all path, secret, size, Git LFS, unit-test, and offline-workflow gates.
- GitHub CLI 2.96.0 is authenticated as RicardoMFu with repo and workflow scopes.
- Initial public commit 0e66ac4aad9d928f1fe6d8fb7bb5a91dbf0d5da9 was pushed to origin/main and matched the remote branch exactly.
- GitHub confirmed the repository is PUBLIC and main is the default branch.
- GitHub Actions CI run 29181604991 completed successfully.

## Historical evidence, not current verification

The ignored codex.md records a prior macOS run with 84 unit tests passing and successful workflow verification. Treat that as routing context only until the Windows .venv reproduces it.

## Collaboration workflow

1. Start work from an up-to-date main branch.
2. Use a short-lived feature branch for each change.
3. Run the public-repository gate before pushing.
4. Open a pull request and wait for CI before merging.
5. Keep private data, credentials, generated drafts, and raw media outside Git.

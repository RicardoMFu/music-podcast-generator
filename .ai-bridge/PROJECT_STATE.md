# Project State

- Updated: 2026-07-12
- Lifecycle: PREPARED
- Project: Music Podcast Generator
- Working model: public first-party code repository plus private/external data and media
- Planned default branch: main
- Planned repository name: music-podcast-generator
- Remote: pending verified GitHub CLI authentication

## Current facts

- The application is a local-first Streamlit music research and podcast drafting workflow.
- The portable first-party project is small; the original 880 MiB tree was dominated by two copied macOS virtual environments.
- Real credentials remain only in the ignored local .env.
- Personal data, crawler output, episode drafts, and caches under data/ are ignored by default.
- No raw audio or video assets were found in the source tree.
- The local D4Vinci/Scrapling checkout is an upstream reference, not an application runtime dependency or part of this repository.
- The previous raw codex.md work log has been distilled into the project handoff files and remains ignored.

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
- GitHub CLI 2.96.0 is installed at C:/Program Files/GitHub CLI/gh.exe but was not authenticated at inventory time.

## Historical evidence, not current verification

The ignored codex.md records a prior macOS run with 84 unit tests passing and successful workflow verification. Treat that as routing context only until the Windows .venv reproduces it.

## Next gates

1. Verify gh auth status and the authenticated login.
2. Configure repository-local commit identity from the verified GitHub account.
3. Commit the reviewed baseline.
4. Create or connect the public remote, push main, and verify the remote default branch.
5. Update this file to PUBLISHED with the exact remote and commit.

# Source of Truth

This file defines which system owns each class of project state.

| Fact domain | Canonical source | Sync policy |
| --- | --- | --- |
| First-party code, tests, configuration templates, and docs | This Git repository | Branch, review, commit, pull, and push |
| Current project status and AI handoff | .ai-bridge/ in this repository | Update at the end of meaningful work |
| Personal taste data, raw crawler output, drafts, and exports | Local or encrypted external storage | Never publish by default; record only a manifest |
| Raw audio, video, and multitrack projects | External asset storage | Restore by media/manifest.csv |
| Selected small binary collaboration assets | Git LFS | Track and lock when necessary |
| Scrapling source | Upstream D4Vinci/Scrapling repository | Record URL and commit; do not embed the local clone |
| Cross-project workflows and durable lessons | Private CodexVault | Keep separate from the public project repository |
| Credentials and tokens | Password manager or local .env | Never enter Git |

## Daily synchronization

Before work:

    git status --short --branch
    git fetch origin --prune
    git pull --rebase
    git lfs pull

After work:

    git status --short
    git diff --check
    python -m unittest discover -s tests
    git push

Never use a cloud-drive client to synchronize the live .git working directory. Do not force-push main. Resolve conflicts by checking the owning fact domain, recent session summaries, and verification evidence.


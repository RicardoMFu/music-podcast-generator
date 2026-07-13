# Project Inventory

- Captured: 2026-07-12
- Root Git repository at capture: none
- Full local tree: approximately 19,000 files and 880 MiB
- Portable reviewed source: approximately 51 files and 701 KiB before initialization documents
- Largest portable first-party file: src/main.py, under 100 KiB
- Git LFS: 3.7.1 installed
- GitHub CLI: 2.96.0 installed; authentication initially absent

## Dominant local-only directories

| Path | Approximate size | Decision |
| --- | ---: | --- |
| venv/ | 516.8 MiB | Ignore; copied macOS Python 3.9 environment |
| .scrapling-venv/ | 349.7 MiB | Ignore; copied macOS Python 3.12 environment |
| 爬虫知识蒸馏/D4Vinci scrapling/ | 13.2 MiB | Ignore; reference upstream URL and commit |

## Sensitive and private candidates

| Path | Finding | Decision |
| --- | --- | --- |
| .env | Non-placeholder APP_ACCESS_TOKEN present | Ignore; never print or stage |
| data/taste/ | Personal taste profile | Ignore by default |
| data/episodes/ | User/generated drafts | Ignore by default |
| data/raw/ | Scraped source content | Ignore by default |
| data/cache/ | Generated audit output | Ignore |
| codex.md | Raw multi-round internal work log | Distill and ignore |
| .claude/settings.local.json | Machine-local permissions | Ignore |

## Nested Git

The only nested .git directory belonged to the local Scrapling checkout. The parent repository must contain neither a gitlink nor a copied .git directory.

## Media

No raw audio or video assets were found outside the copied environments. Git LFS is configured only for selected document/image collaboration assets; raw media remains external.


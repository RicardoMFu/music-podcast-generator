# External and upstream repositories

## Scrapling

- Purpose: local research reference and optional crawler dependency
- Upstream: https://github.com/D4Vinci/Scrapling.git
- Branch observed: main
- Commit observed: 149050685e2c0d8f511bfc042b5da247f9942afd
- Upstream license: BSD-3-Clause
- Local path: 爬虫知识蒸馏/D4Vinci scrapling
- Strategy: external reference; the entire local clone is ignored by the parent repository
- Local-only state: scrapling/.scrapling_dependencies_installed was untracked during inventory

The application installs Scrapling from requirements.txt when supported. It does not import source from the local checkout.


# Security Policy

## Supported branch

Security fixes target the current main branch.

## Reporting

Do not post secrets, private data, access tokens, or exploitable details in a public issue. Contact the repository owner through their GitHub profile until private vulnerability reporting is enabled.

Include the affected version or commit, reproduction steps, impact, and a minimal proof of concept without real credentials.

## Local data boundary

The application is local-first. Treat .env, data/, raw media, browser profiles, cookies, and exported dossiers as private unless explicitly reviewed for publication.

If a credential is ever committed, removing the file is not sufficient. Revoke or rotate the credential and clean the Git history before publishing.


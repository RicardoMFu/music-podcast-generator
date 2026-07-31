# Session Summary

- Date: 2026-07-12
- Device: muelsyse
- Branch: `fix/mobile-search-script-quality`
- Goal: generalize twelve mobile test findings into safe search, provenance and Chinese script-quality rules for every album

## Implemented

- Reworked coarse-pointer sliders so the track and group pass vertical gestures through, while a 44×44 thumb hit target remains draggable and keyboard accessible.
- Normalized compact/case/dash variants, separated artist/title cache identities, fixed canonical title restoration and made exact recall independent of the UI result limit.
- Prevented RYM fallback samples from re-entering an exact search after identity filtering rejected them.
- Bound Discogs ratings to a single release identity and centralized score usability across display, generation, ranking, completeness, readiness and Markdown exports.
- Added explicit unavailable states for RYM and charts instead of synthesizing missing facts.
- Replaced case-specific script copy with evidence allocation, Chinese action phrasing, duplicate/near-duplicate checks, section-similarity limits, banned meta language and sentence-length gates.
- Added an ignored private revision corpus; only explicit final-save actions learn exact before/after corrections, including sentence deletions.
- Made the editor authoritative, bound scripts to album identities and cleared stale shownotes when continuing an archived draft.

## Verification

- Unit tests: 125 passed.
- Offline workflow: pass; quality 100, duplicate occurrence count 0, max section similarity 0.109, P95 sentence length 41.
- Public repository gate: pass.
- Live complete audit at limits 5 and 36: pass; one stable target, stable Discogs master 65346 / release 1308403, RYM unavailable with canonical URL, 16 chart records.
- Official Discogs release API snapshot on 2026-07-12: release 1308403 reported 4.45/5 from 159 ratings; the product labels this as a release-version score, not an album-wide master score.
- Mobile browser emulation: track tap unchanged, vertical track swipe scrolled without value change, thumb-origin horizontal drag changed value, exact query hid the candidate-count slider.
- Desktop browser: no horizontal overflow at a 980 px main viewport and keyboard adjustment passed.

## Review findings closed

- Unicode dash and colon parsing, joined-identity false positives, Discogs search truncation, cross-release merges, unbound-score leakage, lookalike Discogs domains, invalid numeric scores, sparse-evidence overclaiming, repeated templates and archive/editor state collisions.

## Remaining boundary

- Repeat the slider test once on the user's physical iPhone/Safari or actual mobile browser after deployment.
- Treat RYM as unavailable until an authorized, site-compliant structured path exists.
- Keep crawler output, browser artifacts, episode drafts and style revisions local and ignored.

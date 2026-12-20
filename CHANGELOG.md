# Changelog

All notable user-facing changes to Mnemosyne OS are recorded here.
Older releases (before 9.0) are available on the [GitHub Releases page](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases).

## [9.1.3] — 2026-11-08 — Documentation alignment and graph-layer freeze

**Documentation-only release; no behavior change.**

- Corrected where the semantic channel (**S**) runs: it has been on the server by default since 9.0.21.
- Replaced outdated demo numbers with reproducible measurements: demo card set **94%** recall@10; real non-card corpus **38% → 74%** with S enabled.
- Clarified that `/api/v1/memory-os/recall` no longer only returns catalog cards (since 9.1.2).
- **Apache AGE / graph database support is frozen**: graph endpoints are marked deprecated and the project uses plain `entities` / `memory_entities` tables. Historical notes are kept for reference.
- Fixed stale references in README, INSTALL, and verification docs.

## [9.1.2] — 2026-11-08 — Recall scoring fixes

- Keyword channel (C): single regex pre-filter instead of one full scan per keyword; scoring by term specificity instead of raw hit count.
- Removed the archive-number penalty so non-card memories are not systematically down-ranked.
- Semantic channel (S): candidate pool expanded from 30 to 200; keyword window threshold tuned.
- Fixed temporal-weighting bug (`recency` was applied twice), conflict-report cleanup after adjudication, eval `--strict` inverted gate, and `/label` validation.
- Recall@10 on a real non-card corpus improved from **62% → 74%**; demo card set stayed at **94%**.

## [9.1.1] — 2026-11-08 — Measurable · Answerable · Pre-releasable

- **Measurable**: eval suite with negative cases and a discrimination self-check; `make eval-live` turns human verdicts into new test cases.
- **Answerable**: ambiguous recalls return candidates plus a confirmation question; verdicts reweight memories.
- **Pre-releasable**: isolated staging instance; production deploys must match a commit already validated on staging.
- Fixed several silent failures found by independent audits, including a keyword/time filter that hid most non-card memories and duplicate-empty results from missing embeddings.

## [9.0.0] — 2026-11-03 — Memory OS

- Layered write path (L0/L1) with per-layer idempotency keys.
- Catalog cards with archive numbers, entities, evidence lines, and `sid` transcript pointers.
- Four recall channels in one server call: exact (E), keyword (C), time (T), semantic (S).
- Two-hop trace from archive number back to the original transcript.
- Server-side maintenance jobs: polish, dedupe, diary, gap sweep.

## Earlier releases

See [Releases](https://github.com/gymaira1990-jpg/Mnemosyne-OS/releases) for the full history (v5.0 → v9.0.x).

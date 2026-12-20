# Staging environment (English companion)

See the full guide in Chinese: [../STAGING.md](../STAGING.md).

## Summary

- Run a second isolated instance (`127.0.0.1:8020`, database `mnemosyne_staging`, separate venv and
  service unit) for every release candidate.
- Deploy only a clean git commit to staging; then run the smoke test against staging:
  ```bash
  MEMOS_DB_LOCAL=1 MEMOS_DB=mnemosyne_staging python3 scripts/prod_smoke.py http://127.0.0.1:8020
  ```
- Verify isolation (a write in staging must not appear in production) and that
  `GET /api/v1/capabilities` reports the expected version.
- Promote to production only after staging passes, and repeat the smoke test on production.
- Staging data is a snapshot and shares hardware/keys on a single host; keep promotion manual.

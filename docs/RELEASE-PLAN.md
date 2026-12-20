# Versioning and release policy

> This is the public release policy for Mnemosyne OS. Environment-specific deployment steps are kept
> outside the product repository.

## Versioning

Mnemosyne OS follows **Semantic Versioning** in a stage-based cadence:

| Change | Level | Notes |
|---|---|---|
| Breaking API / schema change | **MAJOR** | Requires migration notes and an upgrade guide |
| One milestone feature set | **MINOR** | Milestone goals and acceptance criteria must be green before release |
| Bug / security / performance fix | **PATCH** | Small, focused; may ship between milestones |

### Rules

1. **One stage = one version.** During a stage, changes land on `main` and are deployed to production for
   validation, but **no tag and no GitHub Release** is created until the stage is complete.
2. Release freeze: `VERSION` stays at the last released version during the stage; `CHANGELOG.md` for the
   next version is prepared with the release commit.
3. A release is complete only when all three are true:
   - stage goals and acceptance criteria are green;
   - local tests, lint, privacy check, version consistency, and CI (on the release commit) are green;
   - the maintainer explicitly approves the public release.
4. Production deployment and public release are separate operations:
   deployment is an operational action; a GitHub tag + Release is a **public commitment**.
5. Version number appears in a fixed set of public places (checked by
   `python3 scripts/release_checks.py version-consistency`): `VERSION`, bilingual README badges and
   version-table top rows, `CHANGELOG.md`, `ROADMAP.md`, `AGENTS.md`, `PROGRESS.md`, `INSTALL.md`,
   `requirements.txt` header, `SECURITY.md`, `.github/SECURITY.md`, `PROJECT.md`, `DEPLOY-FOR-AI.md`,
   `docs/VERIFICATION.md`.

## Public release checklist

1. `python3 -m pytest tests/ -q` — full test suite green.
2. `python3 scripts/release_checks.py version-consistency` — all version locations aligned.
3. `python3 scripts/release_checks.py privacy` — zero sensitive hits.
4. `python3 scripts/docs_audit.py` — links, referenced files, internal-term blacklist, duplicate headings all clean.
5. `bash scripts/verify.sh --local` — syntax check green.
6. Clean-room install smoke: fresh clone in an empty environment follows `INSTALL.md` / `DEPLOY-FOR-AI.md`,
   runs `bash scripts/smoke_install.sh` against an empty database (offline embedding stub: schema + API +
   40 demo cards + recall), and passes `scripts/doctor.py` where model keys are configured.
7. Update `CHANGELOG.md` with user-facing notes (Added / Changed / Fixed / Security / Upgrade).
8. Commit the release, update `VERSION` and aligned documents, tag `vX.Y.Z`, push `main` and the tag,
   create the GitHub Release, then verify CI on the tagged commit.
9. Never rewrite history of a published tag; fixes go into the next patch release.

## Documentation freshness

- Active docs are indexed in [docs/README.md](README.md); superseded docs move to `docs/archive/`
  with a clear banner instead of being silently deleted.
- Numeric claims must be reproducible from the repository (demo/eval scripts or SQL in
  [docs/VERIFICATION.md](VERIFICATION.md)); avoid private deployment statistics in product docs.
- English/Chinese README provide the same top-level sections; translation status for deeper docs is tracked
  in [docs/en/README.md](en/README.md).

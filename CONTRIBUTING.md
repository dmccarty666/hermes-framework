# Contributing to Hermes Framework

Thank you for contributing! This repo is the shared foundation for all Hermes workspace projects — changes here affect every project that depends on it.

## What lives here

- `schema/` — YAML schemas for project documents (PRD, TDD, PLAN, EPICS, TASKLIST, etc.)
- `souls-template/` — SOUL role templates (planner, architect, developer, qa, docs, auditor, orchestrator)
- `scripts/` — shared rendering and bootstrap scripts
- `docs/` — framework documentation

## How to propose changes

1. **Bug fixes** — open a PR against `develop` with the fix
2. **Schema changes** — discuss first via issue; schema changes affect all downstream projects
3. **New SOUL templates** — open a Feature issue first to align on the role's scope
4. **Script changes** — test against at least one consuming project before merging

## Standards

- All YAML files must validate against `schema/project.schema.yaml`
- SOUL templates use Markdown with YAML frontmatter
- Scripts should be POSIX-compliant (bash) or Python 3.11+
- No secrets or credentials in any file in this repo

## Verification

```bash
# Validate all YAML schemas
python3 scripts/render-soul.py --validate

# Check SOUL template equivalence
./scripts/check-equivalence.sh
```

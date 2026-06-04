# SOUL Template Status — Role Pool Refactor (2026-06-02)

## Summary

Refactored all 7 SOUL templates from project-specific (slug-prefixed) to
role-generic (shared role pools). Key changes:

- `{{ project.slug }}-<role>` → `{{ role }}` (identity name)
- `{{ project.slug }}-developer` → `developer` (assignee in kanban_create)
- `~/.hermes/PROJECTS/{{ project.slug }}/` → `~/.hermes/PROJECTS/{{ env.TENANT }}/`
- `{{ project.slug }}-planner` → `planner` in kanban_create calls
- All hardcoded project vocabulary (redaction, holographic, etc.) removed
- Project-specific guardrails → `{{ guardrails.<role> }}` (Jinja2 injected)
- `HERMES_TENANT` env var replaces slug in commit messages and log output

## Templates

| Template | Status | Lines | Key change |
|---|---|---|---|
| `developer.md.tmpl` | ✅ DONE | 370 | Role-generic, env.TENANT for slug refs |
| `architect.md.tmpl` | ✅ DONE | 343 | Role-generic, all project paths via env.TENANT |
| `planner.md.tmpl` | ✅ DONE | 370 | Role-generic assignees (developer, qa, etc.) |
| `qa.md.tmpl` | ✅ DONE | 370 | Role-generic, phase gates via phases.qa_gate_checklist |
| `docs.md.tmpl` | ✅ DONE | 316 | Role-generic, minimal touch pattern |
| `auditor.md.tmpl` | ✅ DONE | 67 | Role-generic, phase exit criteria via project.yaml |
| `orchestrator.md.tmpl` | ✅ DONE | 344 | Role-generic, phase/project via project.yaml vars |

## Template → Pool Profile mapping

```
souls-template/developer.md.tmpl  → ~/.hermes/profiles/developer/SOUL.md
souls-template/architect.md.tmpl  → ~/.hermes/profiles/architect/SOUL.md
souls-template/planner.md.tmpl   → ~/.hermes/profiles/planner/SOUL.md
souls-template/qa.md.tmpl        → ~/.hermes/profiles/qa/SOUL.md
souls-template/docs.md.tmpl      → ~/.hermes/profiles/docs/SOUL.md
souls-template/auditor.md.tmpl   → ~/.hermes/profiles/auditor/SOUL.md
souls-template/orchestrator.md.tmpl → ~/.hermes/profiles/orchestrator/SOUL.md
```

## Render command

```bash
TENANT=hermes-memory
for role in orchestrator planner architect developer qa docs auditor; do
  python3 .framework/scripts/render-soul.py \
    --template .framework/souls-template/${role}.md.tmpl \
    --vars ~/.hermes/PROJECTS/hermes-memory/project.yaml \
    --output ~/.hermes/profiles/${role}/SOUL.md
done
```

## What changed vs old per-project pattern

| Old | New |
|---|---|
| `{{ project.slug }}-developer` | `developer` |
| `~/.hermes/PROJECTS/hermes-memory/` | `~/.hermes/PROJECTS/{{ env.TENANT }}/` |
| Profiles per project: `hm-developer`, `fm-developer` | One pool per role: `developer` |
| Concurrency via profile cloning | Concurrency via Kanban `max_spawn` board setting |
| Project-specific SOUL copy in project dir | Jinja2 render + optional override layer |
| New project = 7 new profiles | New project = render to existing pools |

## Validation checklist

After any template edit:
```bash
# 1. Render to temp
python3 .framework/scripts/render-soul.py \
  --template .framework/souls-template/developer.md.tmpl \
  --vars .framework/examples/hermes-memory.yaml \
  --output /tmp/dev-test.md

# 2. No unrendered Jinja2
grep -c '{{' /tmp/dev-test.md   # → 0

# 3. No project slug bleed (hermes-memory, hm- prefixes)
grep -c 'hermes-memory\|hm-' /tmp/dev-test.md  # → 0

# 4. All 7 templates render without error
for role in orchestrator planner architect developer qa docs auditor; do
  python3 .framework/scripts/render-soul.py \
    --template .framework/souls-template/${role}.md.tmpl \
    --vars .framework/examples/hermes-memory.yaml \
    --output /tmp/${role}-test.md \
  && echo "✅ $role" || echo "❌ $role FAILED"
done
```

## Next steps

- [ ] Verify existing hermes-memory project uses pool SOULs correctly
- [ ] Test `hermes -p developer chat` loads the pooled SOUL
- [ ] Verify kanban worker spawn uses `developer` assignee (not `hm-developer`)
- [ ] Update kanban-orchestrator skill to document pool model
- [ ] Document `max_spawn` configuration for concurrency in the kanban skill
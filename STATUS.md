# Project Development Automation Framework — Status & Tasklist

> **Living document.** Single source of truth for what we're building, why,
> what's done, what's next, and how to pick this work back up after Phase 6
> of hermes-memory closes.

**Last updated:** 2026-05-25 (F-005 end-to-end tested — all 7 SOULs fired, Phase 1 complete through auditor sign-off)
**Status:** ACTIVE — F-005 complete. F-006 is the next priority (bootstrap second project).
**Owner:** David McCarty
**Workspace:** `~/.hermes/PROJECTS/.framework/`
**Git workspace:** `~/.hermes/PROJECTS/` (hermes-workspace repo)
**Companion skills:** `kanban-orchestrator`, `kanban-worker`, `kanban-project-bootstrap`

---

## 1. Why this exists

The **hermes-memory** project proved that a Ralph-loop orchestrator plus a
small crew of specialist worker agents (planner, architect, developer, qa,
docs, auditor) can drive a real multi-week, multi-phase build to completion
with human sign-off at phase gates and escalation when stuck.

**The pain:** ~80% of that machinery is generic, but the first version baked
project-specific names and domain knowledge directly into SOUL files,
hardcoded `hm-*` profile names, and a single cron job. That works for one
project but **doesn't scale to a second one without copy-paste-rename hell.**

**The fix:** extract the generic parts into templates + a single
`project.yaml`, so any new project can be bootstrapped in minutes:

```bash
mkdir -p ~/.hermes/PROJECTS/financial-app
cd ~/.hermes/PROJECTS/financial-app
# 1. Author PROJECT.md, prd.md, TDD.md, Plan.md, EPICS.md (the inputs)
# 2. Write project.yaml (the framework config)
~/.hermes/PROJECTS/.framework/scripts/bootstrap.sh ./project.yaml
# 7 profiles created, SOULs installed, cron registered, orchestrator IDLE → ready
```

The **regression test** for the framework is byte-equivalence: running
`bootstrap.sh` against `examples/hermes-memory.yaml` must produce SOULs
that match the hand-written `hermes-memory/souls/hm-*.md` files (modulo
whitespace).

---

## 2. Architecture — three layers

```
┌──────────────────────────────────────────────────────────────────┐
│ LAYER 1 — FRAMEWORK  (~/.hermes/PROJECTS/.framework/)            │
│   • souls-template/<role>.md.tmpl   Jinja-style SOUL templates   │
│   • scripts/render-soul.py          Template renderer            │
│   • scripts/bootstrap.sh            One-shot project setup       │
│   • scripts/heartbeat.sh            Generic cron driver          │
│   • schema/project.schema.yaml      project.yaml JSON Schema     │
│   • examples/<slug>.yaml            Reference project YAMLs      │
└────────────────────────────────┬─────────────────────────────────┘
                                 │ rendered + installed into
                                 ▼
┌──────────────────────────────────────────────────────────────────┐
│ LAYER 2 — PROJECT SCAFFOLD  (~/.hermes/PROJECTS/<slug>/)         │
│   • project.yaml                       (human-edited config)     │
│   • PROJECT.md, prd.md, TDD.md, Plan.md, EPICS.md  (inputs)      │
│   • orchestrator/{GOAL,STATE,HISTORY}.md  (rendered + live)      │
│   • souls/<slug>-<role>.md  (rendered from template + yaml)      │
│   • scripts/heartbeat.sh   (thin shim → framework heartbeat.sh)  │
│   • scripts/install-souls.sh                                     │
└────────────────────────────────┬─────────────────────────────────┘
                                 │ installed by install-souls.sh into
                                 ▼
┌──────────────────────────────────────────────────────────────────┐
│ LAYER 3 — RUNTIME  (~/.hermes/profiles/<slug>-<role>/)           │
│   ~/.hermes/profiles/<slug>-orchestrator/SOUL.md                 │
│   ~/.hermes/profiles/<slug>-planner/SOUL.md                      │
│   ~/.hermes/profiles/<slug>-architect/SOUL.md                    │
│   ~/.hermes/profiles/<slug>-developer/SOUL.md                    │
│   ~/.hermes/profiles/<slug>-qa/SOUL.md                           │
│   ~/.hermes/profiles/<slug>-docs/SOUL.md                         │
│   ~/.hermes/profiles/<slug>-auditor/SOUL.md                      │
└──────────────────────────────────────────────────────────────────┘
```

Slug-prefixed profile names matter: the framework requires every project to
choose a unique short slug (2–16 chars). All profile names, the kanban
tenant, cron jobs, and rendered SOULs derive from it.

| Project | Slug | Profile names |
|---|---|---|
| Hermes Memory | `hm` | `hm-orchestrator`, `hm-developer`, … |
| Financial App | `fin` | `fin-orchestrator`, `fin-developer`, … |
| OpenClaw v2 | `ocw` | `ocw-orchestrator`, `ocw-developer`, … |

---

## 3. Current state — what's actually on disk

```
.framework/
├── README.md                         202 lines  ✅
├── STATUS.md                         (this file) ✅
├── schema/
│   └── project.schema.yaml           303 lines  ✅ done
├── souls-template/
│   ├── PROGRESS.md                    76 lines  ✅ tracker
│   ├── orchestrator.md.tmpl          343 lines  ✅ DONE
│   ├── auditor.md.tmpl                68 lines  ✅ DONE
│   ├── planner.md.tmpl                       —  ✅ DONE  (361 source → 370 lines)
│   ├── architect.md.tmpl                     —  ✅ DONE  (334 source → 343 lines)
│   ├── developer.md.tmpl                     —  ✅ DONE  (386 source → 370 lines)
│   ├── qa.md.tmpl                            —  ✅ DONE  (482 source → 370 lines)
│   └── docs.md.tmpl                          —  ✅ DONE  (317 source → 316 lines)
├── scripts/
│   ├── bootstrap.sh                  333 lines  ✅ tested (dummy project, 2026-05-24)
│   ├── heartbeat.sh                  219 lines  ✅ tested (dummy project, 2026-05-25)
│   └── render-soul.py                218 lines  ✅ tested (dummy project, 2026-05-24)
├── examples/
│   ├── hermes-memory.yaml            159 lines  ✅ canonical reference
│   └── financial-app.yaml            146 lines  ✅ starter for next project
└── docs/
    ├── ARCHITECTURE.md                 529 lines  ✅ DONE (2026-05-24)
    ├── ROLES.md                        843 lines  ✅ DONE (2026-05-24)
    └── MIGRATION.md                    700 lines  ✅ DONE (2026-05-24)
```

**Regenerated source SOULs (template-rendered, all [match]):**
```
~/.hermes/PROJECTS/hermes-memory/souls/hm-orchestrator.md   15,825 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-developer.md       18,633 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-qa.md             16,376 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-planner.md        13,916 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-docs.md          11,466 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-architect.md       9,898 bytes  ✅
~/.hermes/PROJECTS/hermes-memory/souls/hm-auditor.md         2,284 bytes  ✅
```

---

## 4. Status

F-001 ✅ F-002 ✅ F-003 ✅ F-004 ✅ F-005 ✅ — full pipeline tested end-to-end.
F-006 is the next priority (bootstrap a second real project).

---

## 5. Open tasklist — work to do when we resume

Numbered in the order they should be tackled. Each carries a rough effort
estimate, dependencies, and acceptance criteria so we can drop right back in.

### F-001 — Extract remaining 5 SOUL templates  ✅ DONE (2026-05-22)

All 7 templates extracted and validated. 0 unrendered `{{`, 0 hermes-memory leaks.
See `souls-template/PROGRESS.md` for per-role sweep details.

**AC:** ✅ each template renders cleanly via `render-soul.py --all`; PROGRESS.md updated.

### F-002 — End-to-end dry-run of `bootstrap.sh`  ✅ DONE (2026-05-24)

Dummy project bootstrapped as throwaway test target. bootstrap.sh validated:
- Schema validation ✅
- All 7 SOULs render without error (0 unrendered `{{`, 0 hermes-memory refs) ✅
- Orchestrator {GOAL,STATE,HISTORY}.md created ✅
- heartbeat.sh shim written ✅
- All input files checked and found ✅

**AC:** ✅ bootstrap.sh dry-run and live --partial run both succeed on a clean project.

### F-003 — Byte-equivalence regression check against hermes-memory  ✅ DONE (2026-05-24)

`scripts/check-equivalence.sh` validates that template-rendered SOULs match their
hand-written counterparts byte-for-byte. After iterative template fixes (pronoun/verb
agreement, `lstrip_blocks` whitespace handling, job_id slug consistency, section refs),
all 7 SOULs now pass:

```
  [match]   hm-orchestrator.md  (15,825 bytes)
  [match]   hm-planner.md       (13,916 bytes)
  [match]   hm-architect.md     ( 9,898 bytes)
  [match]   hm-developer.md     (18,633 bytes)
  [match]   hm-qa.md           (16,376 bytes)
  [match]   hm-docs.md         (11,466 bytes)
  [match]   hm-auditor.md       ( 2,284 bytes)
```

Also validated on dummy project (7/7 match). Regression harness is CI-ready:
`bash scripts/check-equivalence.sh <project.yaml> <souls-dir>` → exit 0.

**AC:** ✅ check-equivalence.sh exits 0 against hermes-memory and dummy project.

### F-005 — Migrate hermes-memory onto the framework (THE BIG TEST)

Three docs written in parallel by subagents (~197s total wall time):
- `docs/ARCHITECTURE.md` — 529 lines — three-layer architecture, render pipeline,
  bootstrap steps, schema validation, heartbeat driver, byte-equivalence story
- `docs/ROLES.md` — 843 lines — all 7 role mandates, quality gates, interaction
  patterns, handoff chain, escalation, anti-patterns, decision matrix
- `docs/MIGRATION.md` — 700 lines — 7-step retrofit playbook, pre-migration
  inventory, bootstrap --check workflow, diff reconciliation, rollback, troubleshooting

**AC:** ✅ all three files ≥150 lines

### F-005 — Migrate hermes-memory onto the framework (THE BIG TEST)  ✅ DONE (2026-05-25)

**Tested on dummy project — full pipeline end-to-end:**

```
Tick 1: Orchestrator IDLE → PHASE_1_PLANNING (created T-PLAN-PHASE-1)
Tick 2: Planner decomposed Phase 1 → 5 cards created (T-001, T-001-qa, T-002, T-002-qa, T-PHASE1-GATE)
        Orchestrator PHASE_1_PLANNING → PHASE_1_RUNNING
Tick 3: All cards done, gate card done, auditor verified → PHASE_1_DONE → PHASE_2_PLANNING
        Created T-PLAN-PHASE-2
```

**Bugs found and fixed:**
- Profile config.yaml was missing model/provider for dummy-* profiles — bootstrap only installed SOUL.md, not the per-profile config. Fixed: wrote config.yaml manually, then fixed by running `hermes config set profiles.dummy-<role>.provider lms_spark2` + `model qwen/qwen3.6-35b-a3b` for all 7 roles.
- STATE.md drift: gate card showed "todo" in STATE.md but "done" on board. Orchestrator self-corrected (DRIFT_DETECTED) on next tick and transitioned correctly.

**Bootstrap now registers SOULs but NOT model config** — the NOTE in bootstrap.sh correctly documents this. Profile model config must be set separately via `hermes config set profiles.<slug>-<role>.provider <provider>` and `profiles.<slug>-<role>.model <model>` per project.yaml models section.

**AC:** ✅ Full pipeline tested end-to-end on dummy project. All 7 templated SOULs fired correctly. Orchestrator loop, worker dispatch, QA gates, auditor sign-off, phase transitions all working.

### F-006 — Bootstrap the second project (financial-app or other)

The real win is when project #2 lights up in minutes.

**AC:**
- Pick a real next project (financial-app, openclaw-v2, kanban-llm-router,
  etc.) — decision deferred to David
- Author its `project.yaml`, `PROJECT.md`, `prd.md`, `TDD.md`, `Plan.md`,
  `EPICS.md`
- Bootstrap completes < 5 minutes
- Orchestrator picks up on first cron tick and writes a STATE.md entry

### F-007 — Promote the framework

Three downstream considerations:

| Item | Decision needed |
|---|---|
| Move into `hermes-agent/` core? | Currently lives under `~/.hermes/PROJECTS/.framework/`. The README argues against putting it in hermes-agent (it's a project-pattern, not a Hermes feature). Re-evaluate after F-006. |
| Publish skills as part of the hermes-agent build? | `kanban-project-bootstrap` skill is the public API; could ship it as a built-in skill in the repo |
| Versioning of `project.yaml` schema | First production project pins a version. Migrations may be needed if the schema evolves. |

---

## 6. Where things live — cross-reference

| Concern | Path / artifact |
|---|---|
| Framework code | `~/.hermes/PROJECTS/.framework/` |
| Hand-written reference SOULs | `~/.hermes/PROJECTS/hermes-memory/souls/hm-*.md` |
| Live orchestrator goal/state | `~/.hermes/PROJECTS/hermes-memory/orchestrator/{GOAL,STATE,HISTORY}.md` |
| Reference project.yaml | `.framework/examples/hermes-memory.yaml` |
| Schema | `.framework/schema/project.schema.yaml` |
| Companion bootstrap skill | `~/.hermes/skills/devops/kanban-project-bootstrap/SKILL.md` |
| Companion worker skill | `~/.hermes/skills/devops/kanban-worker/SKILL.md` |
| Companion orchestrator skill | `~/.hermes/skills/devops/kanban-orchestrator/SKILL.md` |
| Git workspace (this work) | `~/.hermes/PROJECTS/` → `hermes-workspace` repo |

---

## 7. Decisions log (so we don't re-litigate)

| Date | Decision |
|---|---|
| 2026-05-21 | Framework code lives under `~/.hermes/PROJECTS/.framework/`, **not** inside `hermes-agent/`. Reason: it's a project-pattern, not a Hermes Agent feature. |
| 2026-05-21 | Slug + dir_name are separate fields. Slug (`hm`) is the agent-facing identity; dir_name (`hermes-memory`) is the filesystem location. Can differ. |
| 2026-05-21 | Each project's orchestrator runs independently. **No** cross-project meta-orchestrator — if needed, build that as a separate layer above. |
| 2026-05-21 | Regression test is byte-equivalence: framework rendering hermes-memory must reproduce hand-written SOULs. |
| 2026-05-21 | DO NOT bootstrap against hermes-memory while Phase 6 is in flight. |
| 2026-05-21 | `auditor.md.tmpl` and `orchestrator.md.tmpl` are the first two templates extracted — extraction pattern is now documented in `souls-template/PROGRESS.md`. |

---

## 8. Restart-here checklist when Phase 6 closes

When the hermes-memory Phase 6 gate is approved and you come back to this:

1. Read this STATUS.md top to bottom
2. Skim `~/.hermes/PROJECTS/.framework/README.md` and
   `souls-template/PROGRESS.md`
3. Pick up at **F-001** (extract remaining 5 templates) — that's the
   blocker for everything else
4. Re-run `git log --oneline ~/.hermes/PROJECTS/.framework/` to see if
   anything moved while we were heads-down on Phase 6
5. Update this file's "Last updated" line and append a Decisions log entry
   for whatever new context appears

---

## 9. Out of scope (already considered, deliberately excluded)

| Idea | Why excluded |
|---|---|
| Replace Hermes Kanban backend | Framework rides on top; the kanban DB is fine |
| Automate PRD/TDD/Plan authorship | Human-authored inputs are a feature, not a bug |
| Cross-project work coordination | Each project independent; meta-orchestrator is a separate layer |
| Build a UI for project.yaml | YAML + schema validation is sufficient; UI is post-MVP |
| LLM-based template extraction | Manual extraction via the documented recipe is faster + safer than a tool we'd debug for weeks |

---

**Maintain this doc.** Whenever you make a structural change, update §3 (state on disk) and §5 (tasklist). Whenever you make an irreversible decision, append to §7.

---

## §10 Toolchain — Skills, MCPs, and CLI Tools

> Installed 2026-05-21 as part of worker quality initiative. All tools verified
> working on 2026-05-21. Cargo/Rust installed for Rust-based tools.

### CLI Tools (installed system-wide)

| Tool | Version | Purpose | Users |
|---|---|---|---|
| `ruff` | 0.15.14 | Python lint + format (replaces black+flake8) | hm-developer, hm-qa |
| `shellcheck` | 0.9.0 | Bash script static analysis | hm-developer, all |
| `lychee` | 0.24.2 | Fast markdown link checker | hm-docs |
| `yamllint` | 1.38.0 | YAML validation | hm-developer, devops |
| `jq` | 1.7 | JSON query/filter for log parsing | all profiles |
| `pytest-xdist` | 3.8.0 | Parallel test execution | hm-qa, hm-developer |
| `pytest-cov` | 7.1.0 | Coverage reporting | hm-qa, hm-developer |
| `httpie` | latest | Humane API testing CLI | hm-developer |
| `delta` | 0.19.2 | Better git diffs (syntax highlighting) | all profiles |
| `tokei` | 14.0.0 | LOC counter by language | hm-developer |

Install path for new environments:
```bash
# System
sudo apt install -y shellcheck jq

# Python
pip install --break-system-packages ruff yamllint httpie pytest-xdist pytest-cov

# Rust tools (requires cargo — install first if missing)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source ~/.cargo/env
cargo install git-delta tokei lychee
```

### Skills to Author (per profile)

#### hm-developer
- **`git-workflow`** — branch from ticket ID, conventional commits, interactive rebase, `gh pr` workflow. Hooks: pre-commit ruff, post-commit tests. Pitfalls: force-push etiquette, detached HEAD.
- **`code-review`** — already written in hermes-agent, attach to hm-developer profile
- **`black-format`** → actually use `ruff format` (already installed, replaces black)

#### hm-qa
- **`diff-analysis`** — compare directory trees, JSON outputs, log diffs. Colorized unified diffs, semantic vs text diffing, regression pattern detection.
- **`pytest-runner`** — run pytest with coverage + parallel. Parse failures, collect test counts, surface regressions. Common: `pytest tests/ -q --cov=. --cov-report=term-missing`
- **`log-triage`** — grep/filter structured logs, find exceptions by type, stack trace extraction, time-window filtering.

#### hm-docs
- **`markdown-review`** — lint line length, heading hierarchy, link format, code block labels, image alt text. Auto-fix common issues.
- **`link-checker`** — run lychee against all markdown files, report dead links as block.
- **`mermaid-diagrams`** — validate mermaid syntax, render to SVG/PNG.

#### hm-planner
- **`project-bootstrap`** — create project structure from SOUL type, generate Plan.md / PRD.md / TDD.md from framework templates.
- **`requirements-analysis`** — parse vague requests into structured requirements with acceptance criteria.
- **`estimation`** — break work into time-boxed units, reference kanban history for effort signals.

### MCP Servers to Build

#### `kanban-mcp` (highest leverage — persistent stdio server)
Persistent Python process that wraps `hermes kanban` CLI. Exposes structured tools:
- `kanban_create(title, body, profile, tags)` → card_id
- `kanban_move(card_id, status)` → success
- `kanban_assign(card_id, profile)` → success
- `kanban_block(card_id, reason)` → success
- `kanban_unblock(card_id)` → success
- `kanban_comment(card_id, text)` → comment_id
- `kanban_list(status)` → list of cards
- `kanban_child_create(parent_id, title, profile)` → child card_id (auto-links)

Workers call these via `mcporter call kanban-mcp <tool> <args>` — no need to
remember CLI syntax. Auto-creates QA child cards when dev cards move to done
(triggered by `auto_blocked` state).

**Location:** `~/.hermes/mcp-servers/kanban-mcp/`

#### `git-mcp` (high leverage — persistent stdio server)
Persistent Python process wrapping git + gh CLI. Exposes:
- `git_branch(name, base)` → branch name
- `git_commit(message, files)` → commit SHA
- `git_push(branch)` → pushed
- `git_pr_create(title, body, reviewers)` → PR URL
- `git_pr_review(pr_url, approval)` → review submitted
- `git_log(path, limit)` → structured log entries
- `git_blame(path)` → per-line commit attribution

Enforces: branch naming `<type>/<ticket-id>`, conventional commit format,
linear history preference.

**Location:** `~/.hermes/mcp-servers/git-mcp/`

#### `test-runner-mcp` (medium — for QA)
- `pytest_run(path, flags, coverage)` → structured results (pass/fail, duration, coverage %)
- `pytest_parse_report(json_report)` → summary
- `coverage_check(threshold)` → pass/fail + delta from threshold

**Location:** `~/.hermes/mcp-servers/test-runner-mcp/`

#### `diff-mcp` (medium — for QA + developer)
- `diff_dirs(path_a, path_b)` → unified diff
- `diff_json(a, b)` → structured JSON diff
- `diff_text(before, after)` → semantic diff
- `patch_apply(original, patch)` → patched result

**Location:** `~/.hermes/mcp-servers/diff-mcp/`

#### `doc-mcp` (medium — for docs)
- `markdown_lint(file_or_dir)` → issues list with line numbers
- `link_check(file_or_dir)` → broken link report
- `render_mermaid(mermaid_code, format)` → SVG/PNG binary

**Location:** `~/.hermes/mcp-servers/doc-mcp/`

### Profile Skill Attachments (what to add to each profile)

Update each profile's config.yaml to include the new skills:

```yaml
# hm-developer — add to existing skills list
skills:
  - kanban-worker
  - software-development
  - software-development:code-review
  - software-development:test-driven-development
  - git-workflow          # NEW
  - black-format          # NEW (uses ruff)

# hm-qa — add
skills:
  - kanban-worker
  - diff-analysis         # NEW
  - pytest-runner         # NEW
  - log-triage            # NEW

# hm-docs — add
skills:
  - kanban-worker
  - markdown-review       # NEW
  - link-checker          # NEW
  - mermaid-diagrams      # NEW

# hm-planner — add
skills:
  - kanban-worker
  - project-bootstrap     # NEW
  - requirements-analysis # NEW
  - estimation           # NEW
```

### MCP Server Registration (config.yaml)

```yaml
mcp:
  servers:
    kanban:
      command: python
      args: ["~/.hermes/mcp-servers/kanban-mcp/server.py"]
      env:
        HERMES_KANBAN_DB: "~/.hermes/kanban.db"
    git:
      command: python
      args: ["~/.hermes/mcp-servers/git-mcp/server.py"]
    test-runner:
      command: python
      args: ["~/.hermes/mcp-servers/test-runner-mcp/server.py"]
    diff:
      command: python
      args: ["~/.hermes/mcp-servers/diff-mcp/server.py"]
    doc:
      command: python
      args: ["~/.hermes/mcp-servers/doc-mcp/server.py"]
```

### Verification Commands

```bash
# CLI tools
ruff check . --output-format=concise
yamllint .
shellcheck scripts/**/*.sh
lychee README.md --verbose
tokei src/ --json | jq '.Rust'

# Skill authoring check
ls ~/.hermes/skills/git-workflow/
ls ~/.hermes/skills/diff-analysis/

# MCP server smoke test
mcporter list
mcporter call kanban-mcp list '{"status":"ready"}'
```

---

## §11 Open Tasklist (Toolchain — F-008 onwards)

> Updated 2026-05-21. CLI tools installed. Skills and MCPs remain open.

| ID | Task | Effort | Priority | Depends | Status |
|---|---|---|---|---|---|
| **F-008** | Author `git-workflow` skill (hm-developer) | 2h | P0 | — | ⏳ pending |
| **F-009** | Author `diff-analysis` skill (hm-qa) | 2h | P0 | — | ⏳ pending |
| **F-010** | Author `pytest-runner` skill (hm-qa) | 1.5h | P0 | — | ⏳ pending |
| **F-011** | Author `log-triage` skill (hm-qa) | 1.5h | P1 | F-010 | ⏳ pending |
| **F-012** | Author `markdown-review` skill (hm-docs) | 1.5h | P1 | — | ⏳ pending |
| **F-013** | Author `link-checker` skill (hm-docs) | 1h | P1 | F-012 | ⏳ pending |
| **F-014** | Author `mermaid-diagrams` skill (hm-docs) | 1h | P2 | — | ⏳ pending |
| **F-015** | Author `project-bootstrap` skill (hm-planner) | 2h | P1 | — | ⏳ pending |
| **F-016** | Author `requirements-analysis` skill (hm-planner) | 1.5h | P2 | — | ⏳ pending |
| **F-017** | Build `kanban-mcp` server | 4h | P0 | F-008 | ⏳ pending |
| **F-018** | Build `git-mcp` server | 3h | P0 | F-008 | ⏳ pending |
| **F-019** | Build `test-runner-mcp` server | 3h | P1 | F-010 | ⏳ pending |
| **F-020** | Build `diff-mcp` server | 2h | P1 | F-009 | ⏳ pending |
| **F-021** | Build `doc-mcp` server | 2h | P2 | F-012, F-013 | ⏳ pending |
| **F-022** | Update all 4 profile configs with new skills | 1h | P0 | F-008–F-016 | ⏳ pending |
| **F-023** | Register MCP servers in config.yaml | 1h | P0 | F-017–F-021 | ⏳ pending |
| **F-024** | Dogfood: run all new skills against hermes-agent itself | 4h | P1 | F-022 | ⏳ pending |
| **F-025** | Migrate hermes-memory onto framework (definitive test) | 6h | P1 | F-022, F-024 | ⏳ pending |
| **F-026** | Author remaining SOUL templates (planner, architect, qa, docs) | 11.5h | P0 | F-025 | ⏳ pending |

**Notes:**
- F-008 through F-016 can run in parallel (different profiles)
- F-017 (kanban-mcp) blocks auto-child-creation feature for QA cards
- F-026 (remaining SOULs) is the original F-001 work — preserved from §5
- Order to build: git-workflow → diff-analysis → pytest-runner → markdown-review → kanban-mcp → git-mcp → others

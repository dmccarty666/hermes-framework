# Framework Architecture

> Deep design documentation for the kanban-orchestrated multi-agent development framework.
> Read this document to understand *why* the framework is built the way it is,
> how the pieces fit together, and what assumptions were made.

---

## 1. Overview and Design Philosophy

The framework is a **project-scaffolding system** for multi-agent software development. It provisions a complete, self-contained development environment — orchestrator loop, role-specific agent profiles, kanban board, and all wiring — from a single human-edited `project.yaml` file.

The core insight driving the design: **the machinery for running a multi-agent project is 80 % generic, but the first iteration baked project-specific values directly into SOUL files**. The framework extracts that generic machinery into templates, leaving only genuinely project-specific values (paths, language, skill packages, guardrails, escalation contact) in `project.yaml`.

Three non-negotiable design principles:

1. **Single source of truth** — one file (`project.yaml`) drives everything. Templates read it; scripts read it; the orchestrator reads it. No duplicating project-specific values across multiple files.
2. **Safe regeneration** — running `bootstrap.sh` again on an existing project re-renders SOULs from templates. If a project has hand-edited its SOULs, `--check` mode diffs rendered vs existing so drift is visible before it causes bugs.
3. **No magic** — every behavioral rule is either in a SOUL template (rendered per-project) or in `project.yaml` (validated at bootstrap). No hidden state, no implicit conventions that only live in code comments.

---

## 2. Three-Layer Architecture

The framework operates across three distinct layers, each with different update frequencies and mutation rules.

```
Layer 1: FRAMEWORK
  ~/.hermes/PROJECTS/.framework/
  • souls-template/*.md.tmpl   (generic prose; changes rarely)
  • scripts/render-soul.py      (Jinja2 renderer; changes rarely)
  • scripts/bootstrap.sh        (project init; changes rarely)
  • scripts/heartbeat.sh       (cron driver; changes rarely)
  • schema/project.schema.yaml  (JSON-Schema validator; stable)

Layer 2: PROJECT SCAFFOLD
  ~/.hermes/PROJECTS/<slug>/
  • project.yaml                (human-edited config; changes on project config)
  • souls/<slug>-*.md           (rendered from Layer 1 + project.yaml; regenerated)
  • orchestrator/{GOAL,STATE,HISTORY}.md  (live state; mutated by orchestrator)

Layer 3: RUNTIME PROFILES
  ~/.hermes/profiles/<slug>-<role>/SOUL.md  (installed from Layer 2; worker reads)
```

### Layer 1 — Framework (immutable during a project sprint)

All files in `.framework/` are shared infrastructure. They ship with the Hermes agent and are not modified by any single project. Any change to a framework file is a **framework upgrade** that should be evaluated against all active projects before being deployed.

### Layer 2 — Project Scaffold (regenerated on config change)

`project.yaml` is the only human-authored file at this layer. The SOUL files in `souls/` are **generated artifacts** — they are deleted and re-created by `render-soul.py` every time the templates change or the project config changes. Hand-editing a rendered SOUL is allowed but creates drift that `--check` mode will surface.

The `orchestrator/` subdirectory holds live state mutated by the running orchestrator:
- `GOAL.md` — human-edited goal definition; the orchestrator reads it but never writes it
- `STATE.md` — the orchestrator's state machine position; it reads and writes this every tick
- `HISTORY.md` — append-only audit log; the orchestrator only appends

### Layer 3 — Runtime Profiles (read-only during task execution)

Each worker agent runs with a SOUL installed in its Hermes profile home. The worker reads the SOUL but the framework does not require workers to write to it. Profile homes are `.hermes/profiles/<slug>-<role>/SOUL.md` and are populated by `install-souls.sh` from Layer 2.

---

## 3. The Orchestrator State Machine

The orchestrator is the central driver. It runs on a cron schedule and implements a finite state machine that advances the project through phases.

### States

| State | Meaning | Entry condition |
|---|---|---|
| `IDLE` | No goal set | `GOAL.md` missing or empty |
| `BOOTSTRAP` | No planning task exists | GOAL present but no T-PLAN-PHASE-1 on board |
| `PHASE_N_PLANNING` | Planner working | T-PLAN-PHASE-N exists, status not done |
| `PHASE_N_RUNNING` | Workers building | All Phase N cards exist on board, gate not done |
| `PHASE_N_DONE` | Gate closed, auditor verified | Gate card done AND auditor returned PASS |
| `GOAL_ACHIEVED` | All phases complete | Phase N = phases.count, auditor verified |

Side states overlay the main state and are tracked independently: `BLOCKED_ON_REVIEW`, `BLOCKED_ON_DECISION`, `STUCK_WORKER`, `HALLUCINATION_FLAG`, `DRIFT_DETECTED`.

### Tick Protocol

Every heartbeat tick executes this sequence:

```
1. Read GOAL.md + STATE.md
2. Check cooldown guard (last_heartbeat > orchestrator.heartbeat_cooldown_minutes)
3. Acquire lock file
4. Inspect kanban board (ls, diagnostics)
5. Decide ONE primary action (state machine playbook)
6. Handle side-state issues (blocking, stuck workers, hallucinations)
7. Take at most max_actions_per_tick actions
8. Append one entry to HISTORY.md
9. Update STATE.md
10. Release lock file
11. Exit
```

The orchestrator never implements code, never modifies plan/prd/tdd/adr files, and never approves phase gates on behalf of the auditor. These hard blocks are encoded directly in the SOUL prose so they survive template rendering unchanged.

### Phase Gate Protocol

A phase is NOT closed until two conditions are both met:

1. The phase gate card hits `done` (qa approved it)
2. `auditor` independently ran the full N-point exit checklist and returned PASS

The orchestrator spawns a delegated `auditor` task for each gate. If the auditor returns FAIL, the gate stays open and the orchestrator logs the findings in STATE.md side issues. This two-authority requirement (qa + auditor) prevents either role from being a single point of failure.

---

## 4. Seven-Role Crew

Each role is a specialized Hermes agent profile with a rendered SOUL. The dispatcher routes kanban cards to profiles by name. Profiles are named `<slug>-<role>` so multiple projects coexist without collision.

### Orchestrator (`<slug>-orchestrator`)

The Ralph loop. Reads the board, advances the state machine, escalates to the human when stuck. Never does implementation work. Its value is predictability and reliability — the human must be able to walk away for days and trust the project won't drift silently.

**Tool surface:** kanban tools (ls, show, create, update, comment, block, complete), file read/write for GOAL/STATE/HISTORY, send_message for escalation.

### Planner (`<slug>-planner`)

Decomposes a phase goal into a task graph. Takes a planning task (e.g. T-PLAN-PHASE-1) and produces a set of kanban cards that map 1:1 to Plan.md stories, with correct parent links, Given/When/Then acceptance criteria, and DoD checklists.

The planner never implements, never runs tests. It reads Plan.md, EPICS.md, and TDD.md, then emits cards. Its output is the input to every other role.

**Anti-pattern it prevents:** emergent scope — agents inventing work that isn't in Plan.md. The planner is the only role with authority to create new kanban cards.

### Architect (`<slug>-architect`)

Produces technical specs, ADRs, and schema diffs from TDD.md + PRD inputs. Converts "what we need" into "how it works" — specific file paths, function signatures, data shapes, and trade-off analysis. Never implements. Never runs tests.

Its artifact is prose + pseudocode in markdown files. When a design decision is larger than one story, the architect produces a proper ADR and blocks for human approval before the decision is considered settled.

### Developer (`<slug>-developer`)

The builder. Takes a kanban card from the planner and produces committed code. Follows TDD (Red-Green-Refactor) strictly. Respects the anti-mock philosophy (real services in tests). Never pushes to remote. Never exceeds the baby-step commit limits (max N files/lines per commit).

The developer is the only role that writes to the source tree. It produces artifacts (committed code, new test files) that qa then verifies.

### QA (`<slug>-qa`)

The verifier. Takes a developer-completed card (which has a downstream qa card as a child) and runs the full Quality Gate checklist. Approves or rejects. Never writes feature code. Never approves without running the test suite.

QA is a binary gate: criteria are met or not met. "Close enough" is not in the vocabulary. Rejection requires a reproducible bug report with exact steps, expected vs actual, and a root-cause hypothesis.

### Docs (`<slug>-docs`)

Maintains living project documentation. Updates PROJECT.md, TASKLIST.md, EPICS.md, and any other project-level docs as work completes. Reads the git log and cross-references commits with kanban card history to keep docs current.

### Auditor (`<slug>-auditor`)

Independent verification role that runs after qa approves a card. It re-runs tests, checks the git log, and verifies that claims match evidence. For phase gates, it runs the full N-point exit checklist and writes a formal audit report.

The auditor is the second authority on phase gates. The two-authority design (qa approves individual stories; auditor approves phase closure) means a phase cannot be closed by a single buggy decision.

---

## 5. Template Rendering Pipeline

The `render-soul.py` script is the bridge between `project.yaml` and the rendered SOUL profiles.

### Render Modes

```bash
# Single template
python3 render-soul.py --template developer project.yaml --output souls/hm-developer.md

# All templates → project/souls/
python3 render-soul.py --all project.yaml

# Check rendered vs existing (regression test)
python3 render-soul.py --check project.yaml --against project/souls/ --show-diff
```

### Jinja2 Configuration

Templates use Jinja2 with `StrictUndefined` — any missing template variable causes a hard error at render time, not a silent empty string. This was a deliberate choice: missing project configuration should fail at bootstrap, not fail silently at runtime when an agent is mid-task.

Other settings:
- `trim_blocks=True, lstrip_blocks=True` — reduces whitespace noise in rendered SOULs
- `keep_trailing_newline=True` — POSIX convention for text files

### Schema Validation at Render Time

`load_project_yaml()` validates the input against `schema/project.schema.yaml` before any rendering occurs. This means a malformed `project.yaml` fails fast at bootstrap, not at 2 AM when the cron job fires.

### What Gets Rendered Per Role

Every template receives the full `project.yaml` dict as template context. Template authors can access any top-level key and its nested values. This means template logic can reference:

- `project.slug`, `project.name`, `project.domain`
- `phases.count`, `phases.acceptance_test_section`
- `goal.headline`, `goal.hard_constraints`, `goal.out_of_scope`
- `escalation.channel`, `escalation.contact`, `escalation.cooldown_hours`
- `orchestrator.cron_schedule`, `orchestrator.max_actions_per_tick`
- `models.<role>.provider`, `models.<role>.model`
- `paths.source_root`, `paths.test_root`, `paths.additional_source_roots`
- `guardrails.developer`, `guardrails.qa`, etc.
- `test_environment.services`
- `code_quality.max_function_lines`, etc.

Templates that reference a key that doesn't exist in the YAML (because the project author didn't provide it) will error at render time due to `StrictUndefined`, not produce silently wrong output. This enforces explicit configuration over silent defaults.

---

## 6. The Cron / Heartbeat Plumbing

### Two-Level Invocation

```
hermes cron job (system-level)
  → project/scripts/heartbeat.sh  (per-project shim)
    → .framework/scripts/heartbeat.sh  (generic driver)
      → hermes -p <slug>-orchestrator chat -q "..."
```

The project shim is a thin bash script that sets `PROJECT_DIR` and `exec`s the framework version. This allows:
- The framework heartbeat to be updated once and affect all projects
- Per-project customization (rare) to happen in the shim if absolutely needed
- The project to be completely self-contained under `~/.hermes/PROJECTS/<slug>/`

### Lock File and Cooldown Guards

The framework uses two independent loop-prevention mechanisms:

1. **Lock file** — `orchestrator/.lock` created at tick start, removed on exit. If a tick runs longer than the cron interval, the next tick sees the stale lock and takes over after 30 minutes. This prevents orphaned tick processes from running indefinitely.
2. **Cooldown** — `orchestrator.heartbeat_cooldown_minutes` in project.yaml (default: 10 min). If the last heartbeat was less than N minutes ago, the tick exits immediately. This handles manual re-runs colliding with cron.

### Hard Timeout

`orchestrator.hard_timeout_seconds` (default: 900s) wraps the hermes chat invocation in `timeout(1)`. If the orchestrator agent runs longer than this, the tick is killed and logged as TIMED OUT. Must be shorter than the cron interval; defaults to 15 minutes for a 30-minute cron.

### Symlink Strategy

The orchestrator agent runs as a subprocess spawned by `hermes chat`. Its `$HOME` is the subprocess HOME, not the heartbeat script's HOME. To ensure the orchestrator's SOUL can find the goal/state/history files, `heartbeat.sh` creates symlinks from the profile home into the orchestrator directory:

```
~/.hermes/profiles/<slug>-orchestrator/GOAL.md    → ~/.hermes/PROJECTS/<slug>/orchestrator/GOAL.md
~/.hermes/profiles/<slug>-orchestrator/STATE.md   → ~/.hermes/PROJECTS/<slug>/orchestrator/STATE.md
~/.hermes/profiles/<slug>-orchestrator/HISTORY.md → ~/.hermes/PROJECTS/<slug>/orchestrator/HISTORY.md
```

This sidesteps path assumptions in the SOUL without requiring environment-variable propagation.

---

## 7. Kanban Board Structure

The framework uses Hermes Kanban as its coordination substrate. Board topology is encoded in card titles, parent links, and assignee profiles.

### Card Naming Conventions

| Pattern | Role | Meaning |
|---|---|---|
| `T-PLAN-PHASE-N` | planner | Planning task for phase N |
| `T-PHASE{N}-GATE` | qa | Phase gate; all phase's qa cards are parents |
| `T-XXX` | developer | Implementation story from Plan.md |
| `T-XXX-qa` | qa | Verification task for T-XXX |
| `T-XXX-adr-*` | architect | Design task for specific ADR |

The orchestrator reads board state by title pattern (not card body), so naming conventions are load-bearing. The `planning_task_title_pattern` in project.yaml lets projects customize the title template if needed.

### Parent Link Rules

Every card with dependencies MUST express those dependencies via `parents=[...]` at create time. Prose references ("wait for T-XXX") in card bodies are forbidden — the dispatcher uses parent links to order card readiness, and prose is invisible to the scheduler.

The sole exception: the orchestrator may only create `T-PLAN-PHASE-N` cards. Implementation cards are always created by the planner.

### Phase Gate Pattern

Each phase has one gate card (e.g. `T-PHASE1-GATE`) that has all of the phase's qa cards as parents. When the gate card transitions to `done`, the phase is officially complete. Phase N+1 cards have the Phase N gate as a parent, so they cannot go ready until the prior phase is closed.

This pattern:
- **Enforces sequencing** — Phase 2 cards wait for Phase 1 gate
- **Provides a human checkpoint** — the gate card is where the human reviews delivered vs planned
- **Creates an audit record** — `kanban show <gate-id>` shows the entire phase's history

---

## 8. Quality Gates Architecture

Quality Gates are a layered defense. Each role has its own gate list; gates from different roles stack.

### Developer Gates (5 layers)

1. **Tests** — zero exceptions; `test_command` wrapper must pass
2. **Project-critical** — configurable per-project (e.g. redaction for hermes-memory)
3. **Anti-Mock** — real services only; mocks limited to external paid APIs
4. **Code Quality** — type hints, docstrings, function length limits
5. **Handoff Quality** — structured summary, commit enumeration, review-required usage

### QA Gates (6 layers)

1. **Test Suite** — 100 % pass; module-targeted run for changed files
2. **Acceptance Criteria** — each AC checked individually, pass/fail recorded
3. **Anti-Mock** — real services verified; internal module mocks rejected
4. **Project-Critical** — phase-specific checklist from project.yaml
5. **Guardrails** — hard constraints from goal.hard_constraints verified
6. **Handoff Quality** — developer summary structure checked

### Auditor Gates (independent verification)

- Re-runs tests without trusting developer claims
- Verifies git log matches metadata.changed_files
- Cross-checks hard constraint compliance
- For phase gates: runs full N-point exit checklist

The auditor is the only role that independently verifies previous-role output rather than card-specific work. This independence is what makes phase gates trustworthy.

---

## 9. Anti-Mock Philosophy

The framework requires real services in tests wherever services are available locally. This is not a stylistic preference — it is a deliberate bug-finding strategy.

**The argument for real services:**

When tests mock an internal module, they test the mock's assumptions, not the code's behavior against the real service. Real integration surfaces:
- Race conditions in SQLite write paths
- Encoding issues in payload serialization
- Schema mismatches between what the code produces and what the service expects
- FTS5 trigger behavior under concurrent load
- Indexer idempotency (running twice vs once)

**The argument for mocks (limited):**

Mocks are acceptable for:
- External paid APIs (cannot run them locally)
- Services unreachable in CI (network dependency)
- Time-based triggers (cannot wait 24h in a test)

The line is drawn at **internal module mocking**. If a developer mocks `memory_store.py` to test the redaction path, the test will pass even if the real service rejects the payload shape. This is the failure mode the anti-mock rule prevents.

**Project-specific real services** are declared in `project.yaml:test_environment.services[]`. This drives the anti-mock audit in both developer and QA SOULs. Projects without a test environment block fall back to the generic prose ("use real services where available").

---

## 10. Escalation and Human-in-the-Loop

The framework never fully automates decisions that require human judgment. Escalation is the mechanism.

### Escalation Triggers

The orchestrator escalates (pings the human) on these conditions:

| Trigger | Urgency | Channel |
|---|---|---|
| `review_required_24h` | attention | escalation.channel |
| `adr_needed` | high | escalation.channel |
| `worker_reclaimed_twice` | high | escalation.channel |
| `hallucination_warning` | critical | escalation.channel |
| `state_drift` | critical | escalation.channel |
| `phase_gate_failed` | critical | escalation.channel |
| `goal_achieved` | info | escalation.channel |
| `stale_lock_5h` | high | escalation.channel |
| `stale_qa_block` | high | escalation.channel |

### Cooldown on Escalation

Repeated pings for the same issue are rate-limited to one per `escalation.cooldown_hours` (default: 24h). The orchestrator tracks recent pings in HISTORY.md to enforce this. This prevents the human from being spammed during long-running issues.

### What the Orchestrator NEVER Does

- Never auto-approve a `review-required` block
- Never close a phase gate without auditor sign-off
- Never reclaim the same worker twice (first failure → reclaim; second failure → escalate)
- Never act on a hallucination diagnostic (escalate immediately)
- Never spawn parallel planner runs

These hard blocks are the framework's way of saying "some decisions are too important to automate."

---

## 11. Schema Design for `project.yaml`

The JSON-Schema in `schema/project.schema.yaml` serves two purposes: validation at bootstrap time and editor auto-complete in IDEs that support JSON-Schema (VS Code, JetBrains, etc.).

### Design Decisions in the Schema

**`$schema` URL** — points to the 2020-12 draft. Not `http://json-schema.org/draft-07/schema` because the framework is forward-looking and the 2020-12 dialect supports newer keywords (`$defs`, `prefixItems`) that make the schema cleaner.

**`pattern` on `project.slug`** — `^[a-z][a-z0-9-]{1,15}$` enforces lowercase, hyphen-allowed, 2-16 chars. The leading lowercase letter prevents collisions with profiles that use uppercase letters for a different purpose. The max length prevents grotesque profile names.

**`$id` for stable schema identity** — The schema has a `$id` so it can be referenced by URL. If the schema is served over HTTP (e.g. from a gist), validators can fetch it directly.

**No `additionalProperties: false` on escalation.notify_on** — The enum is explicit but a newer Hermes version might add new trigger types that aren't in this schema version. Rather than hard-fail on a valid newer config, the escalation block allows extra strings.

**`code_quality` block fully optional** — Every numeric limit has a default inline in the template so omitting the block produces sensible behavior. This avoids forcing projects to copy verbose numeric config when they don't care about the specific values.

**`phases.qa_gate_checklist` is optional** — Templates fall back to generic prose when absent. This means the framework works for projects that don't yet have phase-specific QA gates defined.

---

## 12. File Layout and Directory Conventions

```
~/.hermes/
├── PROJECTS/
│   ├── .framework/                        # shared framework
│   │   ├── README.md
│   │   ├── schema/project.schema.yaml
│   │   ├── souls-template/
│   │   │   ├── orchestrator.md.tmpl
│   │   │   ├── planner.md.tmpl
│   │   │   ├── architect.md.tmpl
│   │   │   ├── developer.md.tmpl
│   │   │   ├── qa.md.tmpl
│   │   │   ├── docs.md.tmpl
│   │   │   ├── auditor.md.tmpl
│   │   │   └── PROGRESS.md
│   │   ├── scripts/
│   │   │   ├── bootstrap.sh
│   │   │   ├── heartbeat.sh
│   │   │   ├── install-souls.sh
│   │   │   └── render-soul.py
│   │   ├── examples/
│   │   │   ├── hermes-memory.yaml
│   │   │   └── financial-app.yaml
│   │   └── docs/
│   │       ├── ARCHITECTURE.md
│   │       ├── ROLES.md
│   │       └── MIGRATION.md
│   └── <slug>/                            # one directory per project
│       ├── project.yaml
│       ├── PROJECT.md, prd.md, TDD.md, Plan.md, EPICS.md, TASKLIST.md
│       ├── docs/adr/                      # architectural decision records
│       ├── orchestrator/
│       │   ├── GOAL.md                    # human-authored
│       │   ├── STATE.md                   # orchestrator R/W
│       │   ├── HISTORY.md                 # orchestrator APPEND only
│       │   └── .lock                     # tick in-progress sentinel
│       ├── souls/                         # rendered from templates
│       │   ├── <slug>-orchestrator.md
│       │   ├── <slug>-planner.md
│       │   └── ...
│       └── scripts/
│           ├── heartbeat.sh              # thin shim
│           └── install-souls.sh          # thin shim
└── profiles/
    ├── default/                          # Hermes built-in
    └── <slug>-<role>/                    # one per role per project
        ├── SOUL.md                       # installed from souls/
        ├── GOAL.md  ← symlink to orchestrator/GOAL.md
        ├── STATE.md ← symlink
        └── HISTORY.md ← symlink
```

### Why `.framework/` lives inside `PROJECTS/`

The alternative — putting the framework in `~/.hermes/.framework/` or as a named skill package — would work technically but would obscure the conceptual relationship. The framework is not a Hermes built-in; it is a project-pattern library. It belongs alongside the projects it serves, under `PROJECTS/`, in a directory that starts with `.` so it is hidden from casual listing but accessible when needed.

---

## 13. Key Design Trade-offs

### Template Rendering vs. Hand-Written SOULs

Hand-written SOULs have the advantage of being tailored precisely to the project. Template rendering introduces a layer of abstraction that can miss project-specific nuances and produces output that must be validated.

**Resolution:** Template rendering is the default because it enables the bootstrap automation. Hand-written SOULs are allowed — `--check` mode detects drift between rendered and existing SOULs. Projects that need SOUL features not covered by templates can maintain hand-written SOULs, running `--check` as a regression guard.

### Slug Collision Risk

If two projects choose the same slug, their profile names collide and the dispatcher cannot route correctly.

**Resolution:** The schema requires slugs to be 2-16 lowercase alphanumeric characters, and the bootstrap script validates uniqueness before proceeding. The README documents slug selection guidance (2-3 letter slugs work best, must not collide with Hermes built-ins).

### State Machine vs. Explicit Card Transitions

The alternative to the state machine would be explicit card transitions — the orchestrator reads each card's status and decides what to do based on a rules engine rather than an internal state variable.

**Resolution:** The state machine was chosen because it is **auditable**. The current state is explicitly stored in `STATE.md`. A human can read the current state in one glance without having to inspect the kanban board. State drift (board vs STATE.md disagreement) is a detectable side state that triggers escalation.

### Cron-Based Orchestration vs. Event-Driven

The alternative to cron-based ticking would be an event-driven model — the kanban board fires events that the orchestrator responds to.

**Resolution:** Cron was chosen for simplicity and debuggability. Every tick produces a log entry in `heartbeat.log`. A human can read the log to understand exactly what happened on any past tick. Event-driven systems are harder to debug because the causal chain is implicit in event ordering. The 30-minute tick interval was deemed fine-grained enough for a multi-week project.

---

## 14. Security and Isolation Considerations

### Profile Isolation

Each role runs in its own Hermes profile. This means:
- Environment variables are isolated per role
- SOUL files are isolated per role (developer cannot accidentally read qa's working notes)
- Tool surface is controlled by the profile's loaded skills, not by filesystem permissions

### No Remote Push

The developer SOUL prohibits `git push`. This is enforced by the SOUL prose, not by filesystem permissions. A sufficiently motivated developer could edit their SOUL to remove the block, but the block is present in every rendered SOUL and requires deliberate removal to bypass.

### Secret Handling in Tests

The framework requires test fixtures to use fake secrets in `AKIAFA...FAKE` style. Production credentials must never appear in test code. The QA gate checks for this. If real credentials appear in test output, the developer SOUL's STOP-IMMEDIATELY rules trigger an escalation with urgency=critical.

---

## 15. Extending the Framework

### Adding a New Role

1. Create `souls-template/<newrole>.md.tmpl` — follows the same Jinja2 pattern as existing templates
2. Add `<newrole>` to the `ROLES` list in `render-soul.py`
3. Update `bootstrap.sh` to create the profile for the new role
4. Update `project.schema.yaml` to require the new role in `models` (if applicable)
5. Document the role in `docs/ROLES.md`

### Adding a New Template Variable

1. Add the key to `project.schema.yaml` with appropriate validation
2. Update `examples/hermes-memory.yaml` with a realistic value
3. Use `{{ variable.name }}` in the relevant template(s)
4. Add a test case in `render-soul.py --check` regression mode

### Adding a New Escalation Trigger

1. Add the trigger name to `escalation.notify_on` enum in `project.schema.yaml`
2. Add the trigger handling block to `orchestrator.md.tmpl` §4 (Side-state Handling)
3. Document the trigger in `docs/ROLES.md`
4. Add to the `notify_on` documentation in `hermes-memory.yaml` as a reference example

---

*This document is the canonical architectural reference. For operational descriptions of individual roles, see `ROLES.md`. For migration instructions from a single-project setup to the framework, see `MIGRATION.md`.*
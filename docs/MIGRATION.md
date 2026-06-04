# MIGRATION.md — Retrofitting an Existing Project to the Framework

> **Retrofitting** means taking a project that already has hand-written SOUL profiles and
> running `bootstrap.sh` to re-generate them from templates — producing output that is
> byte-equivalent to what you already have. This document covers every step of that
> process, from inventorying your current setup through decommissioning the legacy
> scripts.

---

## Table of Contents

1. [What "Retrofit" Means](#1-what-retrofit-means)
2. [Before You Start — Pre-Migration Inventory](#2-before-you-start--pre-migration-inventory)
3. [The Migration Playbook](#3-the-migration-playbook)
   - [Step 1 — Create the Project Directory and `project.yaml`](#step-1--create-the-project-directory-and-projectyaml)
   - [Step 2 — Audit Your Human-Authored Inputs](#step-2--audit-your-human-authored-inputs)
   - [Step 3 — Run Bootstrap in `--check` Mode](#step-3--run-bootstrap-in---check-mode)
   - [Step 4 — Reconcile Any Diff](#step-4--reconcile-any-diff)
   - [Step 5 — Switch the Cron Job to Framework Heartbeat](#step-5--switch-the-cron-job-to-framework-heartbeat)
   - [Step 6 — Symlink the Framework Scripts](#step-6--symlink-the-framework-scripts)
   - [Step 7 — Verify the Orchestrator Picks Up](#step-7--verify-the-orchestrator-picks-up)
4. [Post-Migration Day-to-Day](#4-post-migration-day-to-day)
   - [How SOUL Updates Work](#how-soul-updates-work)
   - [How to Add a Project-Specific Guardrail](#how-to-add-a-project-specific-guardrail)
   - [How to Bump the Model for One Role](#how-to-bump-the-model-for-one-role)
5. [Rolling Back](#5-rolling-back)
6. [Troubleshooting](#6-troubleshooting)
   - [Bootstrap Fails to Validate `project.yaml`](#bootstrap-fails-to-validate-projectyaml)
   - [Diff Shows Unexpected Template Output](#diff-shows-unexpected-template-output)
   - [Orchestrator Doesn't Pick Up After Cron Switch](#orchestrator-doesnt-pick-up-after-cron-switch)
   - [Hermes Profile Not Found](#hermes-profile-not-found)
7. [Migration Checklist (Copy-Paste)](#7-migration-checklist-copy-paste)

---

## 1. What "Retrofit" Means

Retrofitting is **not** a greenfield migration. Your project already works. The hand-written
SOUL profiles already drive real work. Retrofitting means:

- Authoring a `project.yaml` that captures everything project-specific from your SOULs
- Running `bootstrap.sh` to re-render all 7 SOULs from templates
- Getting output that is **byte-identical** to your hand-written originals (modulo
  whitespace and template-controlled comments)
- Switching the cron job to use the framework's `heartbeat.sh` instead of any custom
  orchestrator-heartbeat script
- Keeping everything else — your `PROJECT.md`, `Plan.md`, kanban cards, git history —
  exactly as-is

The goal is zero behavioral change for running projects. The framework is a
**rendering layer** on top of what you already have.

### When to Retrofit

Retrofit when:

- You want to adopt the multi-project kanban workflow (multiple `slug-*` profiles coexist cleanly)
- You want to add project-specific guardrails that are easy to maintain
- You want the bootstrap/render pipeline to manage SOUL consistency across phases
- You are setting up a **second** project and want both projects to share the same
  template-derived patterns

Do **not** retrofit when:

- Your project is mid-phase with open task cards — finish the phase first
- You have uncommitted work that hasn't been reviewed — lock it down before switching cron jobs
- The human-authored inputs (`PROJECT.md`, `prd.md`, `TDD.md`, `Plan.md`, `EPICS.md`) are stale
  or missing — those are required inputs to `bootstrap.sh`

---

## 2. Before You Start — Pre-Migration Inventory

Run through this inventory before touching anything. Capture the output of each
command so you can compare after migration.

### 2.1 — Inventory Existing Profiles

```bash
# List all Hermes profiles for this project (replace 'hm' with your actual slug)
ls ~/.hermes/profiles/ | grep '^hm-'

# Expected output:
# hm-orchestrator
# hm-planner
# hm-architect
# hm-developer
# hm-qa
# hm-docs
# hm-auditor
```

If any are missing or have non-standard names, note them. The framework creates all 7
standard names. If your project uses a custom role name, that is a migration conversation
before you begin.

### 2.2 — Inventory Existing SOUL Files

```bash
# Check what's in the souls directory (create if missing)
ls ~/.hermes/PROJECTS/<your-slug>/souls/

# Expected (all 7):
# <slug>-orchestrator.md
# <slug>-planner.md
# <slug>-architect.md
# <slug>-developer.md
# <slug>-qa.md
# <slug>-docs.md
# <slug>-auditor.md
```

If you have extra SOULs (e.g., a `reviewer` role that isn't in the standard 7), those
need to be handled separately — either as custom templates or as inline additions to
the generated SOULs.

### 2.3 — Inventory Existing Cron Jobs

```bash
# Show all cron jobs for the current user
crontab -l

# Or for a specific user:
sudo crontab -u <username> -l
```

Look for the orchestrator heartbeat entry. It may look like:
```
*/30 * * * * /home/dmccarty/.hermes/PROJECTS/hermes-memory/scripts/orchestrator-heartbeat.sh
```

Note the exact schedule and the path to the script. You will replace this with a
symlink to the framework's `heartbeat.sh`.

### 2.4 — Snapshot the Current `project.yaml` (If It Exists)

If `~/.hermes/PROJECTS/<your-slug>/project.yaml` already exists, copy it to a backup:
```bash
cp ~/.hermes/PROJECTS/<your-slug>/project.yaml \
   ~/.hermes/PROJECTS/<your-slug>/project.yaml.backup-$(date +%Y%m%d)
```

### 2.5 — Check Your Human-Authored Inputs

The framework requires these files to exist in the project directory:

```
~/.hermes/PROJECTS/<your-slug>/
  PROJECT.md
  prd.md
  TDD.md
  Plan.md
  EPICS.md
  TASKLIST.md      (optional but recommended)
```

If any are missing or in a different location, either move them or update `project.yaml`
`inputs` section to point to the correct paths. The template defaults assume the above
layout.

### 2.6 — Take a Git Snapshot (Optional but Recommended)

```bash
cd ~/.hermes/PROJECTS/<your-slug>
git add -A
git commit -m "WIP: pre-retrofit snapshot"
```

This gives you a clean rollback point if the migration introduces unexpected changes.

---

## 3. The Migration Playbook

Follow these steps in order. Do not skip steps — each step verifies the previous one.

### Step 1 — Create the Project Directory and `project.yaml`

If your project directory doesn't exist yet:

```bash
mkdir -p ~/.hermes/PROJECTS/<your-slug>
```

Copy the example `project.yaml` that most closely matches your project:

```bash
# For hermes-memory-style projects:
cp ~/.hermes/PROJECTS/.framework/examples/hermes-memory.yaml \
   ~/.hermes/PROJECTS/<your-slug>/project.yaml

# For new-style projects (no existing SOULs to match):
cp ~/.hermes/PROJECTS/.framework/examples/financial-app.yaml \
   ~/.hermes/PROJECTS/<your-slug>/project.yaml
```

Edit the values in `project.yaml`. The fields that must be changed for every project:

```yaml
project:
  slug: <unique-2-3-letter-id>       # must match profile prefix
  dir_name: <directory-name>         # may differ from slug
  name: "<full project name>"
  domain: "<one-line domain description>"
  description: |                     # 2-3 sentence description
    ...
  primary_language: python           # or typescript, rust, etc.
  primary_language_ext: py           # file extension without dot
  test_command: "<your test command>" # e.g. "pytest tests/"
  build_command: "<your build cmd>"  # empty string if N/A
```

Every field in `project.yaml` has a comment in the schema (`schema/project.schema.yaml`)
describing what it does and what values are valid. Read the schema before editing if
anything is unclear.

### Step 2 — Audit Your Human-Authored Inputs

Before running bootstrap, verify that all required inputs exist and are current:

```bash
for f in PROJECT.md prd.md TDD.md Plan.md EPICS.md; do
  if [ -f "~/.hermes/PROJECTS/<your-slug>/$f" ]; then
    echo "✅ $f exists"
  else
    echo "❌ MISSING: $f"
  fi
done
```

If `TASKLIST.md` is present, add it to the `inputs` section of `project.yaml`:

```yaml
inputs:
  tasklist_md: TASKLIST.md
```

Also verify that the paths in `paths:` section of `project.yaml` actually exist on disk:

```bash
# Replace these with values from your project.yaml
SOURCE_ROOT="~/.hermes/hermes-agent/plugins/memory/hermes-local"
TEST_ROOT="~/.hermes/hermes-agent/tests/integration/memory"

ls -d $SOURCE_ROOT $TEST_ROOT
```

If a path doesn't exist, update `project.yaml` to point to the correct location.
The bootstrap script will validate paths but it's faster to fix them now.

### Step 3 — Run Bootstrap in `--check` Mode

The `--check` mode is the core regression test for retrofitting. It renders the SOULs
from templates using your `project.yaml` and then compares each rendered file against
the corresponding hand-written SOUL in `~/.hermes/PROJECTS/<your-slug>/souls/`.

```bash
cd ~/.hermes/PROJECTS/.framework
./scripts/bootstrap.sh \
  --check \
  ~/.hermes/PROJECTS/<your-slug>/project.yaml
```

**What happens next:**

1. Schema validation — if `project.yaml` fails validation, fix the errors first
2. Template rendering — all 7 SOULs are rendered to a temp directory
3. Diff comparison — each rendered SOUL is compared against the existing hand-written SOUL
4. Output: a diff report showing any lines that differ

**Interpreting the output:**

- `No differences found` — your `project.yaml` produces byte-identical SOULs. Migration
  is safe to proceed to Step 5.
- `Differences found in <role>` — go to Step 4.
- `File not found: souls/<slug>-<role>.md` — the file doesn't exist yet. The framework
  will create it. This is expected for a brand-new project or a project that never had
  a certain role's SOUL.

### Step 4 — Reconcile Any Diff

When `--check` shows differences, you have two choices:

**Option A — Update the template (template is correct)**

If the rendered output represents the correct, updated behavior you want to standardize
on, update the hand-written SOUL to match. Copy the rendered file over the existing:

```bash
cp /tmp/bootstrap-render/<slug>-<role>.md \
   ~/.hermes/PROJECTS/<your-slug>/souls/<slug>-<role>.md
```

Then re-run `--check` to confirm the diff is gone.

**Option B — Update the template (hand-written version has correct project-specific nuance)**

If the hand-written SOUL contains project-specific content that the template doesn't
capture (e.g., a custom escalation procedure, a special workflow step), update the
template to add a new Jinja variable or conditional block. Then re-run `--check`.

Common template extension points:

```jinja2
{# In a template, add a new conditional block for project-specific behavior #}
{% if guardrails is defined and guardrails.developer is defined %}
{% for rule in guardrails.developer %}
- ❌ **{{ rule }}**
{% endfor %}
{% endif %}
```

Then add the value to `project.yaml`:

```yaml
guardrails:
  developer:
    - "NEVER touch the holographic schema — schema independence is non-negotiable"
```

**Drift detection:** If differences are numerous or appear in every SOUL, the template
may be at a different version than the original hand-written SOULs were written against.
Check the git history of `souls-template/` to see if templates have changed since the
hand-written SOULs were created. You may need to sync the template version first.

### Step 5 — Switch the Cron Job to Framework Heartbeat

Once `--check` passes (no diffs, or diffs are reconciled), switch the cron job.

**First, note the current cron entry:**
```bash
crontab -l | grep '<your-slug>'
```

You should see something like `*/30 * * * * /path/to/scripts/orchestrator-heartbeat.sh`.
Copy the schedule field (`*/30 * * * *`) — you'll use it in the new entry.

**Remove the old cron entry:**
```bash
crontab -l | grep -v 'orchestrator-heartbeat.sh' | crontab -
```

Or if it's the only entry:
```bash
crontab -r
```

**Create the new cron entry** pointing to the framework heartbeat shim:
```bash
# Add new entry (replace schedule with your actual schedule)
(crontab -l; echo "*/30 * * * * ~/.hermes/PROJECTS/<your-slug>/scripts/heartbeat.sh >> ~/.hermes/PROJECTS/<your-slug>/logs/heartbeat.log 2>&1") | crontab -
```

**Verify the new entry is installed:**
```bash
crontab -l | grep '<your-slug>'
```

The new entry points to the symlink in `<your-slug>/scripts/heartbeat.sh`, which
symlinks to the framework's `heartbeat.sh`. This indirection is intentional — it lets
you update the framework's heartbeat driver without touching project-level cron jobs.

### Step 6 — Symlink the Framework Scripts

The framework provides two scripts that every project needs:

- `scripts/heartbeat.sh` — the cron driver (you already pointed cron at this)
- `scripts/install-souls.sh` — pushes rendered SOULs into profile homes

Create the symlinks in your project directory:

```bash
PROJECT_DIR="$HOME/.hermes/PROJECTS/<your-slug>"
FRAMEWORK_DIR="$HOME/.hermes/PROJECTS/.framework"

mkdir -p "$PROJECT_DIR/scripts"
ln -sf "$FRAMEWORK_DIR/scripts/heartbeat.sh"     "$PROJECT_DIR/scripts/heartbeat.sh"
ln -sf "$FRAMEWORK_DIR/scripts/install-souls.sh"  "$PROJECT_DIR/scripts/install-souls.sh"
ln -sf "$FRAMEWORK_DIR/scripts/render-soul.py"    "$PROJECT_DIR/scripts/render-soul.py"
```

**Verify the symlinks:**
```bash
ls -la ~/.hermes/PROJECTS/<your-slug>/scripts/
# You should see:
# heartbeat.sh -> .../.framework/scripts/heartbeat.sh
# install-souls.sh -> .../.framework/scripts/install-souls.sh
# render-soul.py -> .../.framework/scripts/render-soul.py
```

### Step 7 — Verify the Orchestrator Picks Up

Now test that the orchestrator can start a cycle using the new setup:

```bash
hermes cron run <your-slug>-orchestrator --dry-run
```

If that command isn't available in your Hermes version, try a direct profile invocation:

```bash
hermes -p <your-slug>-orchestrator --print-soul
```

This should print the SOUL content from `~/.hermes/profiles/<your-slug>-orchestrator/SOUL.md`,
confirming the profile is installed correctly.

**Check the kanban tenant exists:**
```bash
hermes kanban tenants list | grep <your-slug>
```

If the tenant doesn't exist, the orchestrator will fail to poll. The bootstrap script
should have created it, but verify and create it manually if needed.

**Run one manual heartbeat** to confirm the cycle fires:
```bash
~/.hermes/PROJECTS/<your-slug>/scripts/heartbeat.sh
echo "Exit code: $?"
```

If the exit code is 0, the heartbeat ran successfully. Check the log file for details:
```bash
tail -50 ~/.hermes/PROJECTS/<your-slug>/logs/heartbeat.log
```

---

## 4. Post-Migration Day-to-Day

### How SOUL Updates Work

When you want to change a SOUL's behavior going forward:

1. **Do not edit the generated SOUL directly.** Any changes made directly to
   `~/.hermes/PROJECTS/<your-slug>/souls/<slug>-<role>.md` will be overwritten the
   next time bootstrap runs.

2. **Edit `project.yaml`** instead. The SOUL templates read from `project.yaml` at
   render time. Changes to `project.yaml` → re-render → new SOULs.

3. **Re-render after editing:**
   ```bash
   cd ~/.hermes/PROJECTS/.framework
   ./scripts/bootstrap.sh ~/.hermes/PROJECTS/<your-slug>/project.yaml
   ```

4. **Re-install the SOULs into profiles:**
   ```bash
   cd ~/.hermes/PROJECTS/<your-slug>
   ./scripts/install-souls.sh
   ```

5. **Restart the orchestrator** (or let the next cron tick pick up the changes):
   ```bash
   hermes cron stop <your-slug>-orchestrator
   hermes cron start <your-slug>-orchestrator
   ```

### How to Add a Project-Specific Guardrail

Open `project.yaml` and add to the `guardrails` section:

```yaml
guardrails:
  developer:
    - "NEVER use float for monetary values. Decimal is mandatory."
  qa:
    - "NEVER approve a card whose tests use float arithmetic for currency."
```

Re-render and re-install per the steps above. The new guardrail will appear in both
the developer SOUL (as a `❌ NEVER` block) and the QA SOUL.

### How to Bump the Model for One Role

Edit the `models` section of `project.yaml`:

```yaml
models:
  developer:
    provider: openrouter
    model: "anthropic/claude-sonnet-4-20250514"
```

Then re-bootstrap. The new model will be used on the next orchestrator cycle.

---

## 5. Rolling Back

If something goes wrong after migration:

**To roll back the cron job:**
```bash
# Remove the new framework-based entry
crontab -l | grep -v '<your-slug>' | crontab -

# Restore the original entry (use the schedule and path you noted in Step 5)
(crontab -l; echo "*/30 * * * * /path/to/original/scripts/orchestrator-heartbeat.sh") | crontab -
```

**To roll back the SOULs:**
```bash
# If you backed up the souls directory before bootstrap:
cp -r ~/.hermes/PROJECTS/<your-slug>/souls/ \
      ~/.hermes/PROJECTS/<your-slug>/souls.post-migration/
cp -r ~/.hermes/PROJECTS/<your-slug>/souls.backup-YYYYMMDD/* \
      ~/.hermes/PROJECTS/<your-slug>/souls/

# Then re-install:
cd ~/.hermes/PROJECTS/<your-slug>
./scripts/install-souls.sh
```

**To roll back the `project.yaml`:**
```bash
cp ~/.hermes/PROJECTS/<your-slug>/project.yaml.backup-YYYYMMDD \
   ~/.hermes/PROJECTS/<your-slug>/project.yaml
```

---

## 6. Troubleshooting

### Bootstrap Fails to Validate `project.yaml`

The schema validator will print the specific field that failed. Common causes:

- **Missing required field:** Read the error and the schema comments in
  `schema/project.schema.yaml` to find the field.
- **Wrong type:** e.g., a list where a string is expected. Check YAML indentation.
- **Unknown enum value:** e.g., a model provider not in the allowed list. Use the
  canonical provider names from the schema.

```bash
# Quick validation without running bootstrap:
python3 -c "
import yaml, json, sys
schema = json.load(open('schema/project.schema.yaml'))
# Use a YAML validator to check structure first
data = yaml.safe_load(open('../<your-slug>/project.yaml'))
print('YAML valid, keys:', list(data.keys()))
"
```

### Diff Shows Unexpected Template Output

Common causes:

1. **A Jinja variable is undefined.** The template uses `| default(...)` to handle this,
   but if you see `None` or an empty string in output, check that the variable name in
   the template matches the key in `project.yaml`.

2. **Conditional block not firing.** If a `{% if guardrails.developer %}` block is
   empty, verify that `guardrails.developer` is a non-empty list in `project.yaml`.

3. **Template version mismatch.** Run `git log souls-template/` to see if templates
   have changed recently. If the hand-written SOULs were created against an older
   template version, the rendered output may differ. Update the hand-written SOULs
   to match the new output (Option A in Step 4).

### Orchestrator Doesn't Pick Up After Cron Switch

Check in this order:

1. **Is the cron job actually installed?**
   ```bash
   crontab -l | grep heartbeat
   ```

2. **Does the heartbeat script run without errors?**
   ```bash
   bash -x ~/.hermes/PROJECTS/<your-slug>/scripts/heartbeat.sh
   ```

3. **Does the kanban tenant exist?**
   ```bash
   hermes kanban tenants list | grep <your-slug>
   ```

4. **Is the orchestrator profile installed?**
   ```bash
   ls ~/.hermes/profiles/<your-slug>-orchestrator/SOUL.md
   ```

5. **Check the heartbeat log:**
   ```bash
   tail -100 ~/.hermes/PROJECTS/<your-slug>/logs/heartbeat.log
   ```

### Hermes Profile Not Found

If `hermes -p <slug>-orchestrator` says the profile doesn't exist:

```bash
# List installed profiles:
ls ~/.hermes/profiles/ | grep <slug>

# If the profile directory exists but SOUL.md is missing:
# The install-souls.sh step didn't run.
cd ~/.hermes/PROJECTS/<your-slug>
./scripts/install-souls.sh
```

---

## 7. Migration Checklist (Copy-Paste)

Use this checklist when retrofitting any existing project.

```
PRE-MIGRATION
[ ] Run pre-migration inventory (Section 2)
[ ] Verify all 7 profiles exist: ls ~/.hermes/profiles/ | grep '^<slug>-'
[ ] Verify all 7 SOUL files exist: ls ~/.hermes/PROJECTS/<slug>/souls/
[ ] Note current cron entry: crontab -l | grep <slug>
[ ] Verify human-authored inputs exist (PROJECT.md, prd.md, TDD.md, Plan.md, EPICS.md)
[ ] Take git snapshot: git add -A && git commit -m "WIP: pre-retrofit snapshot"
[ ] Backup existing project.yaml (if any)

BOOTSTRAP
[ ] Copy example project.yaml to ~/.hermes/PROJECTS/<slug>/project.yaml
[ ] Edit all TODO/placeholder values in project.yaml
[ ] Validate project.yaml against schema: bootstrap.sh --check project.yaml
[ ] Reconcile any diff between rendered and hand-written SOULs (Step 4)
[ ] Re-run --check until no diffs remain

CRON SWITCH
[ ] Remove old orchestrator cron entry
[ ] Add new framework heartbeat cron entry (same schedule)
[ ] Verify new entry: crontab -l | grep <slug>

SYMLINKS
[ ] Create scripts/ directory in project dir
[ ] Symlink heartbeat.sh, install-souls.sh, render-soul.py from framework
[ ] Verify symlinks: ls -la ~/.hermes/PROJECTS/<slug>/scripts/

VERIFICATION
[ ] hermes -p <slug>-orchestrator --print-soul  (should show SOUL content)
[ ] hermes kanban tenants list | grep <slug>       (tenant exists)
[ ] Manual heartbeat: bash ~/.hermes/PROJECTS/<slug>/scripts/heartbeat.sh; echo $?
[ ] Check heartbeat log: tail -20 ~/.hermes/PROJECTS/<slug>/logs/heartbeat.log

POST-MIGRATION
[ ] Confirm orchestrator fires on next cron tick
[ ] Document any project-specific patterns that differ from template defaults
[ ] Add any new guardrails to project.yaml for future reference
```

---

## Appendix A — File Map After Migration

After a successful migration, the project directory looks like this:

```
~/.hermes/PROJECTS/<slug>/
├── project.yaml                  ← your project config (edit this to change SOULs)
├── PROJECT.md                    ← human-authored
├── prd.md                        ← human-authored
├── TDD.md                        ← human-authored
├── Plan.md                       ← human-authored
├── EPICS.md                      ← human-authored
├── TASKLIST.md                   ← optional, human-authored
├── souls/                        ← GENERATED — re-rendered on every bootstrap
│   ├── <slug>-orchestrator.md
│   ├── <slug>-planner.md
│   ├── <slug>-architect.md
│   ├── <slug>-developer.md
│   ├── <slug>-qa.md
│   ├── <slug>-docs.md
│   └── <slug>-auditor.md
├── scripts/                      ← symlinks to framework scripts
│   ├── heartbeat.sh      → ~/.hermes/PROJECTS/.framework/scripts/heartbeat.sh
│   ├── install-souls.sh  → ~/.hermes/PROJECTS/.framework/scripts/install-souls.sh
│   └── render-soul.py     → ~/.hermes/PROJECTS/.framework/scripts/render-soul.py
├── orchestrator/                 ← created by bootstrap
│   ├── GOAL.md
│   ├── STATE.md
│   └── HISTORY.md
└── logs/                         ← created on first heartbeat run
    └── heartbeat.log
```

---

## Appendix B — Bootstrap Modes Reference

| Mode | Flag | What It Does |
|------|------|-------------|
| Full bootstrap | `./bootstrap.sh project.yaml` | Render SOULs, create profiles, install SOULs, register cron |
| Check mode | `./bootstrap.sh --check project.yaml` | Render SOULs to temp, diff against existing SOULs, exit 0 if identical |
| Render only | `./bootstrap.sh --render-only project.yaml` | Render SOULs to `souls/` only, don't touch profiles or cron |
| Profile reinstall | `./install-souls.sh` | Re-push existing `souls/*.md` into profile homes (no render) |

---

**Questions or edge cases not covered here?** Check the framework README or open
an issue with the `projects-framework` label.
# MCP Infrastructure Design Spec

**Author:** Hermes (for David McCarty)
**Date:** 2026-06-02
**Status:** Implemented — Phase 1 complete (2026-06-02)
**Version:** 1.0 → 1.1

---

## 1. Problem Statement

Worker agents (developer, qa, architect, etc.) repeatedly call the same CLI operations — `hermes kanban`, `git`, `ruff`, `pytest`, `search_files`, `terminal` — with ad-hoc syntax that varies by agent and session. This creates:

- **Inconsistent behavior** — agents reinvent the same operation differently
- **Token overhead** — long CLI invocations waste context
- **Broken conventions** — git branch naming, commit messages, kanban card structure drift without enforcement
- **Poor observability** — no structured output from tool runs for downstream processing
- **Friction** — agents need to know exact CLI flags; abstractions leak

The solution: a thin, structured MCP layer that wraps every operation a worker might need — turning ad-hoc CLI calls into typed tools with enforced conventions and machine-readable output.

---

## 2. Design Principles

1. **One tool, one concern.** Each MCP owns one domain (kanban, git, files, tests). No god servers.
2. **Structured output or error.** Every tool returns JSON with a consistent shape: `{ ok, data, error }`. No stdout parsing, no grep for success.
3. **Convention enforcement at the boundary.** MCPs validate input before hitting the underlying tool. Bad branch names → rejection before git is called.
4. **Zero magic.** MCPs delegate, they don't reinvent. `git-mcp` wraps `git` and `gh`; it doesn't reimplement git in Python.
5. **Hermes-native.** Built as Python stdio servers, registered in `~/.hermes/config.yaml`, callable via `mcporter` from any agent.

---

## 3. Architecture

### 3.1 Server Inventory — Phase 1 (Implemented 2026-06-02)

| MCP Server | Domain | Priority | Complexity | Status |
|---|---|---|---|---|
| `file-mcp` | File read/write/search/diff | P0 | Low | ✅ Built — 25/25 tests |
| `kanban-mcp` | Task/board operations | P0 | Low | ✅ Built — 21/21 tests |
| `git-mcp` | Git + GitHub operations | P0 | Medium | ✅ Built — 14/14 tests |
| `code-quality-mcp` | lint, typecheck, format | P1 | Low | ⏳ Pending |
| `test-runner-mcp` | pytest execution + reporting | P1 | Medium | ⏳ Pending |
| `memory-mcp` | fact store + session memory | P2 | Low | ⏳ Pending |

**Built servers registered in `~/.hermes/config.yaml`** and visible via `hermes mcp list`.

### 3.2 MCP Server Template

Every server follows the same pattern:

```
~/.hermes/mcp-servers/<name>/
├── __init__.py           — server entry point
├── server.py             — main stdio loop
├── tools/
│   ├── __init__.py
│   ├── _tool1.py         — one file per tool
│   └── _tool2.py
├── conventions/
│   └── <name>_conventions.py  — validation rules for this domain
└── pyproject.toml
```

Servers are stdio-based: `server.py` reads JSON-RPC requests from stdin, writes responses to stdout. The Hermes MCP client (configured in `config.yaml`) connects to all registered servers at startup and exposes their tools to agents.

### 3.3 Tool Response Shape (all MCPs)

All tools return the same envelope:

```json
{
  "ok": true,
  "data": { ... },        // tool-specific payload on success
  "error": null           // null on success
}
{
  "ok": false,
  "data": null,
  "error": {
    "code": "INVALID_BRANCH_NAME",
    "message": "Branch name 'main' is not allowed. Use <type>/<ticket-id> format.",
    "context": { "provided": "main", "expected": "<type>/<ticket-id>" }
  }
}
```

### 3.4 Registration

In `~/.hermes/config.yaml` (registered via `hermes config set mcp_servers.<name>.command ...`):

```yaml
mcp_servers:
  file-mcp:
    command: python3
    args:
    - /home/dmccarty/.hermes/mcp-servers/file-mcp/server.py
    timeout: 30
  kanban:
    command: /home/dmccarty/.hermes/mcp-servers/kanban-mcp/server.py
    timeout: 30
  git:
    command: /home/dmccarty/.hermes/mcp-servers/git-mcp/server.py
    env:
      GIT_MCP_WORKSPACE: /home/dmccarty/.hermes/PROJECTS
    timeout: 30
```

Verify with `hermes mcp list`. All 3 servers appear with `✓ enabled` status.

---

## 4. Tool Inventory by Server

### 4.1 `kanban-mcp`

Wraps `hermes kanban` CLI with structured I/O. Enforces card body schema, parent/child linkage rules, and phase conventions.

#### `kanban_create`
```json
{
  "title": "T-XXX: short description",     // required, must match pattern
  "assignee": "developer | architect | qa | planner | docs | auditor",
  "body": "...",                             // markdown, required
  "phase": 1,                                // integer, required
  "size": "XS | S | M | L | XL",
  "parent_ids": [],                          // must be done-before cards
  "tags": ["security", "refactor"],
  "tenant": "auto (from HERMES_TENANT)"
}
→ { "ok": true, "data": { "task_id": "t_abc123", "created_at": "..." } }
```

**Convention enforcement:**
- Title must match `^(T-[0-9]+|T-PHASE[0-9]+-GATE|T-PLAN-PHASE-[0-9]+): .*`
- Assignee must be a known role (no arbitrary profile names)
- Body must include `## Acceptance Criteria` section (validated as non-empty)

#### `kanban_move`
```json
{
  "task_id": "t_abc123",
  "status": "todo | ready | running | done | blocked"
}
→ { "ok": true, "data": { "previous_status": "ready", "new_status": "running" } }
```

#### `kanban_block` / `kanban_unblock`
```json
{ "task_id": "t_abc123", "reason": "string" }
→ { "ok": true, "data": { "status": "blocked" } }
```

#### `kanban_show`
```json
{ "task_id": "t_abc123" }
→ { "ok": true, "data": { "title": "...", "status": "...", "assignee": "...", "body": "...", "comments": [...] } }
```

#### `kanban_list`
```json
{ "status": "running", "assignee": "developer", "limit": 20 }
→ { "ok": true, "data": { "tasks": [...] } }
```

#### `kanban_comment`
```json
{ "task_id": "t_abc123", "body": "markdown" }
→ { "ok": true, "data": { "comment_id": "...", "created_at": "..." } }
```

#### `kanban_find`
```json
{ "query": "redaction scanner", "status": "done", "assignee": "developer" }
→ { "ok": true, "data": { "tasks": [...] } }
```

#### `kanban_child_create`
```json
{
  "parent_id": "t_abc123",
  "title": "T-XXX: child task",
  "assignee": "qa",
  "body": "..."
}
→ { "ok": true, "data": { "task_id": "...", "parent_id": "t_abc123" } }
```

**Convention:** Automatically sets `parents=[parent_id]` — enforces that the child card depends on the parent before proceeding.

#### `kanban_diagnostics`
```json
{}
→ { "ok": true, "data": { "warnings": [...], "hallucination_flags": [...], "stuck_workers": [...] } }
```

### 4.2 `git-mcp`

Wraps `git` and `gh` CLI. Enforces branch naming, conventional commits, linear history.

#### `git_status`
```json
{}
→ { "ok": true, "data": { "cwd": "...", "branch": "main", "status": "clean", "staged": [], "modified": [], "untracked": [] } }
```

#### `git_branch_create`
```json
{ "name": "feat/T-007-redaction-scanner", "base": "main" }
```
- Name must match `<type>/<ticket-id>[-<description>]` where type ∈ {feat, fix, docs, refactor, test, chore}
- Rejects names like `main`, `master`, `HEAD`, `feature/redaction` (no ticket id)
- Runs `git checkout -b` under the repo root

→ `{ "ok": true, "data": { "branch": "feat/T-007-redaction-scanner", "sha": "..." } }`

#### `git_branch_delete`
```json
{ "name": "feat/T-007", "remote": false }
→ `{ "ok": true, "data": { "deleted": "feat/T-007" } }
```

#### `git_checkout`
```json
{ "branch": "feat/T-007-redaction-scanner" }
→ `{ "ok": true, "data": { "branch": "feat/T-007-redaction-scanner" } }`
```

#### `git_commit`
```json
{
  "message": "feat(T-007): add redaction scanner for PII detection",
  "files": ["src/redaction/scanner.py"]
}
```
- Message must match conventional commit format: `<type>(<scope>): <short description>`
- At least one file must be staged

→ `{ "ok": true, "data": { "sha": "abc1234", "message": "..." } }`

#### `git_push`
```json
{ "branch": "feat/T-007-redaction-scanner", "set_upstream": true }
→ `{ "ok": true, "data": { "remote": "origin", "pushed": 1 } }`

#### `git_pull`
```json
{ "branch": "main", "rebase": true }
→ `{ "ok": true, "data": { "pulled": 3 } }`

#### `gh_pr_create`
```json
{
  "title": "feat(T-007): add redaction scanner for PII detection",
  "body": "## What\n\n...\n\n## Testing\n\n...",
  "base": "main"
}
→ `{ "ok": true, "data": { "url": "https://github.com/...", "number": 42 } }`

**Convention:** Title must be conventional commit format.

#### `gh_pr_view`
```json
{ "number": 42 }
→ `{ "ok": true, "data": { "title": "...", "state": "open", "url": "...", "body": "..." } }`

#### `gh_pr_merge`
```json
{ "number": 42, "strategy": "squash" }
→ `{ "ok": true, "data": { "merged": true, "merge_commit": "..." } }`

#### `gh_pr_checks`
```json
{ "number": 42 }
→ `{ "ok": true, "data": { "all_passed": true, "checks": [...] } }`

#### `gh_repo_info`
```json
{ "repo": "dmccarty666/hermes-workspace" }
→ `{ "ok": true, "data": { "description": "...", "language": "Python", "stars": N } }`

#### `repo_info`
```json
{}
→ `{ "ok": true, "data": { "name": "...", "default_branch": "main", "root": "/path", "git_url": "..." } }`

**Note:** Spec included `git_log`, `git_diff`, `git_pr_list`, `git_pr_review` — these were deferred. Actual built tools are listed above (15 tools total).

### 4.3 `file-mcp`

Unified file operations replacing `read_file`, `write_file`, `search_files`, and terminal `grep/cat/find`.

#### `file_read`
```json
{ "path": "/path/to/file.py", "offset": 1, "limit": 500 }
→ `{ "ok": true, "data": { "content": "...", "total_lines": N, "truncated": false } }`
```

#### `file_write`
```json
{ "path": "/path/to/file.py", "content": "...", "create_dirs": true }
→ `{ "ok": true, "data": { "written": true, "size_bytes": N } }`
```

**Convention:** Fails if file exists and content differs — must use `file_overwrite` to replace.

#### `file_overwrite`
```json
{ "path": "/path/to/file.py", "content": "..." }
→ `{ "ok": true, "data": { "written": true } }`
```

#### `file_search`
```json
{ "query": "redaction scanner", "path": "src/", "file_glob": "*.py", "limit": 50 }
→ `{ "ok": true, "data": { "matches": [{ "path", "line_number", "line_content" }] } }`
```

- `query` is a regex
- `file_glob` optional (e.g. `*.py`, `*.md`)
- Returns up to `limit` results

#### `file_diff`
```json
{ "path_a": "/path/a.py", "path_b": "/path/b.py" }
→ `{ "ok": true, "data": { "unified_diff": "...", "files_differ": true } }`
```

#### `file_tree`
```json
{ "path": "/path/to/project", "depth": 3, "exclude": ["node_modules", "__pycache__", ".git", "*.pyc"] }
→ `{ "ok": true, "data": { "entries": [{ "name", "type", "size", "modified" }] } }`
```

#### `file_exists`
```json
{ "path": "/path/to/file.py" }
→ `{ "ok": true, "data": { "exists": true, "type": "file" } }`
```

### 4.4 `code-quality-mcp`

Unified interface to ruff, mypy, shellcheck — all return structured `{ ok, data, error }` JSON.

#### `cq_ruff_check`
```json
{ "paths": ["src/redaction/", "tests/"], "fix": false, "output_format": "json" }
→ `{ "ok": true, "data": { "errors": [...], "warnings": [...], "exit_code": 0 } }`
```

Runs `ruff check --output-format=json`. On lint error, `ok: true` with `data.errors` populated — doesn't throw.

#### `cq_ruff_format`
```json
{ "path": "src/redaction/scanner.py", "check_only": false }
→ `{ "ok": true, "data": { "formatted": true, "diff": "..." } }`
```

`check_only: true` → dry-run, returns diff without writing.
`check_only: false` → writes formatted file.

#### `cq_mypy_check`
```json
{ "paths": ["src/redaction/"], "strict": false }
→ `{ "ok": true, "data": { "errors": [...], "exit_code": 0 } }`
```

Runs `mypy --output-format=json`. Returns lint-style errors with file:line:column.

#### `cq_shellcheck`
```json
{ "path": "scripts/deploy.sh" }
→ `{ "ok": true, "data": { "issues": [...], "exit_code": 0 } }`
```

Runs `shellcheck -f json`. Returns SCxxxx codes with line:column and text.

#### `cq_yamllint`
```json
{ "path": ".github/workflows/ci.yaml" }
→ `{ "ok": true, "data": { "errors": [...], "exit_code": 0 } }`
```

Runs `yamllint -d relaxed -f parsable`. Returns file:line:col:error.

#### `cq_run_all`
```json
{ "paths": ["src/"], "fix": true }
→ `{ "ok": true, "data": { "ruff": { ... }, "mypy": { ... }, "yamllint": { ... }, "total_issues": N } }`
```

Runs all checkers in parallel via `concurrent.futures`. Returns combined results.

### 4.5 `test-runner-mcp`

Structured pytest execution and reporting.

#### `test_run`
```json
{
  "paths": ["tests/integration/memory/"],
  "flags": ["-v", "--tb=short"],
  "parallel": false,
  "workers": 4,
  "coverage": true,
  "coverage_report": "term-missing",
  "timeout": 300
}
→ `{ "ok": true, "data": { "exit_code": 0, "passed": 47, "failed": 0, "skipped": 3, "duration_s": 12.3, "coverage_percent": 81.4 } }`
```

- `parallel: true` → runs via `pytest-xdist -n<workers>`
- `coverage: true` → runs with `--cov=. --cov-report=term-missing`
- On failure → `ok: false`, `data` includes `failures: [{ "test_name", "file", "line", "error_type", "error_message", "traceback" }]`

#### `test_run_one`
```json
{ "test_path": "tests/integration/memory/test_fact_store.py::test_add_and_search" }
→ `{ "ok": true, "data": { "exit_code": 0, "passed": 1, "failed": 0, "duration_s": 0.4 } }`
```

Single test, fast, for QA card verification.

#### `test_collect`
```json
{ "paths": ["tests/"] }
→ `{ "ok": true, "data": { "total": 142, "by_module": { "tests/unit": 38, "tests/integration": 104 } } }`
```

Counts tests without running them. Used by QA to verify test collection hasn't been broken by a change.

#### `test_last_run`
```json
{}
→ `{ "ok": true, "data": { "summary": { "passed": 47, "failed": 0 }, "artifacts": ["pytest output log path"] } }`
```

Returns results from the most recent test run (agents can fetch this after a long run without re-running).

### 4.6 `memory-mcp`

Structured access to Hermes local memory system.

#### `memory_query`
```json
{ "query": "redaction strategy decisions", "mode": "hybrid", "limit": 5 }
→ `{ "ok": true, "data": { "results": [{ "content", "score", "source_ref" }] } }`
```

Hybrid = FTS5 + Qdrant + Jaccard. Returns ranked results with source_refs.

#### `memory_add`
```json
{ "content": "Use xxhash for fast content fingerprinting in fact deduplication", "tags": ["implementation", "performance"] }
→ `{ "ok": true, "data": { "id": "..." } }`
```

#### `memory_recent`
```json
{ "limit": 10 }
→ `{ "ok": true, "data": { "entries": [{ "id", "content", "created_at", "tags" }] } }`
```

#### `session_search`
```json
{ "query": "redaction scanner T-007", "limit": 3 }
→ `{ "ok": true, "data": { "sessions": [{ "session_id", "title", "when", "snippet" }] } }`
```

---

## 5. Implementation Phases

### Phase 1: Core Infrastructure (this spec, do first)

**Goal:** Get `kanban-mcp`, `git-mcp`, and `file-mcp` running — the three tools every agent needs constantly.

#### Phase 1a: `file-mcp` (simplest, prove the pattern)
- Server skeleton with tool registry
- `file_read`, `file_write`, `file_search`, `file_exists`, `file_tree`
- Write `conventions/file_conventions.py`
- Unit tests using the response shape contract
- Register in `config.yaml`
- Smoke test from agent

**Estimated:** ~150 lines Python, 1-2h

#### Phase 1b: `kanban-mcp` (highest leverage)
- Wrap `hermes kanban` subcommands (create, move, show, list, block, comment, find, diagnostics, child_create)
- `conventions/kanban_conventions.py`: title pattern, body schema, assignee whitelist, phase rules
- `file_path` routing from `HERMES_KANBAN_DB`
- All 9 tools implemented
- Unit tests

**Estimated:** ~300 lines Python, 3-4h

#### Phase 1c: `git-mcp`
- Wrap `git` + `gh` (branch, commit, push, log, diff, status, pr_create, pr_list, pr_review)
- `conventions/git_conventions.py`: branch naming regex, conventional commit regex, PR body template
- `GH_TOKEN` from env — gracefully degrades if not set (disables PR tools, other tools still work)
- All 10 tools implemented
- Unit tests

**Estimated:** ~400 lines Python, 4-5h

### Phase 2: Quality + Testing (after Phase 1)

#### Phase 2a: `code-quality-mcp`
- ruff check + format, mypy, shellcheck, yamllint
- `cq_run_all` parallel runner
- Convention: exit_code preserved, errors include file:line:col for IDE integration

**Estimated:** ~250 lines Python, 2-3h

#### Phase 2b: `test-runner-mcp`
- pytest with coverage, parallel via xdist, structured failures
- `test_collect` for test count verification
- `test_last_run` for async result retrieval

**Estimated:** ~300 lines Python, 3-4h

### Phase 3: Polish (nice to have)

#### Phase 3a: `memory-mcp`
- fact_store operations, session search
- Used by orchestrator and any agent that needs cross-session context

**Estimated:** ~200 lines Python, 2h

---

## 6. Convention Files

Each MCP has a `conventions/` module with rules that are applied before any external command is run. Rules are:

```python
# conventions/git_conventions.py
BRANCH_PATTERN = re.compile(r"^(feat|fix|docs|refactor|test|chore)/[A-Z]+-[0-9]+")
COMMIT_PATTERN = re.compile(r"^(feat|fix|docs|refactor|test|chore)(\([a-z0-9_-]+\))?: .+")
MAX_COMMIT_SUBJECT = 72

def validate_branch_name(name: str) -> tuple[bool, str]:
    if not BRANCH_PATTERN.match(name):
        return False, f"Branch '{name}' must match <type>/<ticket-id>. Got: {name}"
    return True, ""

def validate_commit_message(msg: str) -> tuple[bool, str]:
    if not COMMIT_PATTERN.match(msg):
        return False, f"Commit message '{msg}' must be conventional commit format"
    if len(msg.split("\n")[0]) > MAX_COMMIT_SUBJECT:
        return False, f"Commit subject exceeds {MAX_COMMIT_SUBJECT} chars"
    return True, ""
```

These rules are the single source of truth for validation across all tools in that domain. If the convention changes, it changes in one place.

---

## 7. Testing Strategy

Each MCP server has a `tests/` directory with:
- **Contract tests** — verify every tool returns `{ ok, data, error }` shape
- **Convention tests** — verify each convention rule rejects bad input
- **Integration tests** — mock the underlying CLI, verify correct args are passed
- **Smoke tests** — run actual commands against a temp directory, verify output shape

Test runner: `pytest tests/ -v`

---

## 8. Error Handling

All MCP servers:
1. Wrap all tool implementations in `try/except`
2. Return `{ "ok": false, "error": { "code": "...", "message": "..." } }` on any exception
3. Log to `~/.hermes/logs/mcp-<name>.log` for debugging
4. Never crash the server — a bad tool call returns an error, the server continues

---

## 9. Directory Structure

```
~/.hermes/mcp-servers/
├── file-mcp/
│   ├── server.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── _read.py
│   │   ├── _write.py
│   │   ├── _search.py
│   │   └── _tree.py
│   ├── conventions/
│   │   └── file_conventions.py
│   └── tests/
│       ├── test_contract.py
│       ├── test_conventions.py
│       └── test_integration.py
├── kanban-mcp/
│   ├── server.py
│   ├── tools/
│   │   ├── _create.py
│   │   ├── _move.py
│   │   ├── _show.py
│   │   ├── _list.py
│   │   ├── _block.py
│   │   ├── _comment.py
│   │   ├── _find.py
│   │   ├── _diagnostics.py
│   │   └── _child_create.py
│   ├── conventions/
│   │   └── kanban_conventions.py
│   └── tests/
├── git-mcp/
│   ├── server.py
│   ├── tools/
│   │   ├── _branch.py
│   │   ├── _commit.py
│   │   ├── _push.py
│   │   ├── _log.py
│   │   ├── _diff.py
│   │   ├── _status.py
│   │   ├── _pr.py
│   │   └── _review.py
│   ├── conventions/
│   │   └── git_conventions.py
│   └── tests/
├── code-quality-mcp/
├── test-runner-mcp/
└── memory-mcp/
```

---

## 10. Out of Scope (this spec)

- **Agent spawning / lifecycle** — that's kanban-swarm / the dispatcher
- **State management** — MCPs are stateless; state lives in kanban board or git
- **File watching / hot reload** — not needed for stdio servers
- **Authentication beyond env vars** — GH_TOKEN via env, nothing more complex
- **Multi-tenant routing** — `HERMES_TENANT` env var set once per worker spawn, MCPs read it

---

## 11. Open Questions

1. **Staggered or parallel?** Phase 1a/1b/1c — should these be built sequentially (a proves pattern for b) or parallel (all three at once)?
2. **Convention config in project.yaml?** Currently conventions are hardcoded in `conventions/*.py`. Should these be configurable per-project via project.yaml vars?
3. **Hermes memory/kanban state** — should the MCP servers share the Hermes session context (current tenant, board state) or be purely stateless?
4. **Testing priority** — mock CLI vs real CLI? Integration tests need real git/kanban; contract tests use mocks.

---

*This spec is the starting point. The actual implementation will reveal adjustments — that's expected. Every MCP should be built and smoke-tested before moving to the next one.*
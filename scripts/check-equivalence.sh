#!/usr/bin/env bash
# check-equivalence.sh — byte-equivalence regression check for SOUL templates.
#
# Renders all 7 SOUL templates from <project.yaml> and diffs them against
# the hand-written reference SOULs in <souls-dir>.
#
# Usage:
#   check-equivalence.sh <project.yaml> <souls-dir> [--show-diff]
#   check-equivalence.sh examples/hermes-memory.yaml ~/.hermes/PROJECTS/hermes-memory/souls/
#
# Exit codes:
#   0  — all 7 SOULs match byte-for-byte
#   1  — one or more SOULs differ (diff output printed below)
#   2  — usage error or render failure
#
# CI-friendly output: one line per SOUL with [match] or [DIFFER] prefix,
# followed by the full unified diff if --show-diff is set.

set -euo pipefail

FRAMEWORK_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RENDER_SCRIPT="${FRAMEWORK_DIR}/scripts/render-soul.py"

show_diff=0
for arg in "$@"; do
  [[ "$arg" == "--show-diff" ]] && show_diff=1
done

# Strip --show-diff from positional args
args=()
for arg in "$@"; do
  [[ "$arg" != "--show-diff" ]] && args+=("$arg")
done

project_yaml="${args[0]:-}"
souls_dir="${args[1]:-}"

if [[ -z "$project_yaml" ]] || [[ -z "$souls_dir" ]]; then
  echo "Usage: $0 <project.yaml> <souls-dir> [--show-diff]" >&2
  echo "Example: $0 examples/hermes-memory.yaml ~/.hermes/PROJECTS/hermes-memory/souls/" >&2
  exit 2
fi

if [[ ! -f "$project_yaml" ]]; then
  echo "ERROR: project.yaml not found: $project_yaml" >&2
  exit 2
fi
if [[ ! -d "$souls_dir" ]]; then
  echo "ERROR: souls-dir not a directory: $souls_dir" >&2
  exit 2
fi

echo "=== SOUL Template Regression Check ==="
echo "project.yaml : $project_yaml"
echo "souls-dir    : $souls_dir"
echo

# Run render-soul.py --check (yaml is positional, --against is a flag)
python3 "$RENDER_SCRIPT" \
  --check \
  "$project_yaml" \
  --against "$souls_dir" \
  $([[ $show_diff -eq 1 ]] && echo --show-diff) \
  2>&1

exit_code=$?

echo
if [[ $exit_code -eq 0 ]]; then
  echo "=== RESULT: ✅ ALL 7 SOULs MATCH byte-for-byte ==="
else
  echo "=== RESULT: ❌ ONE OR MORE SOULs DIFFER ==="
  echo "To reconcile:"
  echo "  1. If hand-written SOUL is more correct → update the template"
  echo "  2. If rendered output is more correct → update the hand-written SOUL"
  echo "  3. If only whitespace/trimming → template is fine, normalise and re-run"
fi

exit $exit_code
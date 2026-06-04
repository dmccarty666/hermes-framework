#!/usr/bin/env python3
"""
render-soul.py — Jinja2 SOUL renderer for shared role pools.

Usage:
    python3 render-soul.py --template <tmpl> --vars <yaml> --output <out>
    python3 render-soul.py --template developer.md.tmpl --vars project.yaml --output ~/.hermes/profiles/developer/SOUL.md

Environment:
    HERMES_TENANT  — project slug (e.g. 'hermes-memory'), used as {{ env.TENANT }} in templates
    WORKSPACE_ROOT — override for paths.workdir (optional)
"""

import argparse
import os
import sys
from pathlib import Path

try:
    import yaml
    from jinja2 import Environment, FileSystemLoader, StrictUndefined
except ImportError:
    print("ERROR: jinja2 and pyyaml required. Install: pip install jinja2 pyyaml")
    sys.exit(1)


def load_vars_yaml(path: str) -> dict:
    with open(path) as f:
        raw = yaml.safe_load(f)
    return raw or {}


def build_jinja_env():
    """Create Jinja2 env with custom filters."""
    return Environment(
        undefined=StrictUndefined,  # catch unbound vars early
        trim_blocks=True,
        lstrip_blocks=True,
    )


def render(template_path: str, vars_path: str, output_path: str) -> None:
    vars_dict = load_vars_yaml(vars_path)

    # Detect role from template filename (e.g. developer.md.tmpl → developer)
    template_file = Path(template_path)
    role = template_file.stem.replace(".md.tmpl", "").replace(".tmpl", "")

    # Inject env vars (HERMES_TENANT, WORKSPACE_ROOT) and role
    env_context = {
        "TENANT": os.environ.get("HERMES_TENANT", vars_dict.get("project", {}).get("slug", "unknown")),
        "WORKSPACE_ROOT": os.environ.get("WORKSPACE_ROOT", ""),
    }
    vars_dict.setdefault("env", {}).update(env_context)
    vars_dict["role"] = role

    # Safe defaults for optional sections not in project.yaml
    vars_dict.setdefault("cq", {})
    vars_dict.setdefault("guardrails", {})
    vars_dict.setdefault("inputs", {})
    vars_dict.setdefault("paths", {})
    vars_dict.setdefault("phases", {})
    vars_dict.setdefault("test_environment", {})

    # Aliases for backward compatibility with templates that use different names
    project = vars_dict.get("project", {})
    if "lang_ext" not in vars_dict and "primary_language_ext" in project:
        vars_dict["lang_ext"] = project["primary_language_ext"]
    if "test_cmd" not in vars_dict and "test_command" in project:
        vars_dict["test_cmd"] = project["test_command"]

    env = build_jinja_env()
    loader = FileSystemLoader(template_file.parent)
    env.loader = loader
    template = env.get_template(template_file.name)

    rendered = template.render(**vars_dict)

    out_path = Path(output_path).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered)
    print(f"✓ Rendered {role} → {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Render a SOUL template with project.yaml vars")
    ap.add_argument("--template", required=True, help="Path to .md.tmpl template")
    ap.add_argument("--vars", required=True, help="Path to project.yaml")
    ap.add_argument("--output", required=True, help="Output path (e.g. ~/.hermes/profiles/developer/SOUL.md)")
    args = ap.parse_args()

    render(args.template, args.vars, args.output)
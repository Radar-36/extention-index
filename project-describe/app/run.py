#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
# Run: uv run run.py (RADAR36_WORKSPACE optionally selects an isolated fixture).
"""Summarize only the project fields already hydrated into the run envelope."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

MAX_INPUT_BYTES: Final = 1 << 20


@dataclass(frozen=True, slots=True)
class Project:
    name: str
    description: str | None
    status: str | None
    priority: str | None
    start_date: str | None
    due_date: str | None


class InputError(ValueError):
    """A malformed or unhydrated project envelope."""


def parse_project(raw: bytes) -> Project:
    if len(raw) > MAX_INPUT_BYTES:
        raise InputError("input exceeds 1 MiB")
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or not isinstance(envelope.get("inputs"), list):
        raise InputError("input envelope is invalid")
    projects = [item for item in envelope["inputs"] if isinstance(item, dict) and item.get("id") == "project"]
    if len(projects) != 1 or projects[0].get("type") != "radar.project":
        raise InputError("exactly one hydrated radar.project input is required")
    data = projects[0].get("data")
    if not isinstance(data, dict):
        raise InputError("project data is missing")
    for field in Project.__dataclass_fields__:
        value = data.get(field)
        if value is not None and not isinstance(value, str):
            raise InputError("project fields must be text or null")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise InputError("project name is required")
    return Project(name=name, description=data.get("description"), status=data.get("status"),
                   priority=data.get("priority"), start_date=data.get("start_date"), due_date=data.get("due_date"))


def execute(workspace: Path) -> None:
    output = workspace / "output" / "result.json"
    staged = output.with_suffix(".json.tmp")
    output.unlink(missing_ok=True)
    staged.unlink(missing_ok=True)
    with (workspace / "input.json").open("rb") as source:
        project = parse_project(source.read(MAX_INPUT_BYTES + 1))
    summary = (
        f"{project.name}\nStatus: {project.status or 'Not specified'}\n"
        f"Priority: {project.priority or 'Not specified'}\n"
        f"Schedule: {project.start_date or 'Not specified'} to {project.due_date or 'Not specified'}\n"
        f"Scope: {project.description or 'Not specified'}"
    )
    result = {"contract": "radar36.result/v1", "status": "ok", "summary": summary, "project": asdict(project)}
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        staged.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        staged.replace(output)
    finally:
        staged.unlink(missing_ok=True)


def main() -> int:
    try:
        execute(Path(os.environ.get("RADAR36_WORKSPACE", "/workspace")))
    except (OSError, ValueError, UnicodeError):
        print("project-describe failed: invalid input or workspace unavailable", file=sys.stderr)
        return 1
    print("project-describe completed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

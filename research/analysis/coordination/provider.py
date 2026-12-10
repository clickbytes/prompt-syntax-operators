"""Expose the local G11 runner to Promptfoo."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runner import run


def call_api(prompt, options, context):
    backend = os.environ.get("COORDINATION_BACKEND", "fixture")
    if backend not in {"fixture", "luna"}:
        raise ValueError(f"Unknown COORDINATION_BACKEND: {backend}")
    result = run(prompt.strip(), context["vars"]["case"], live=backend == "luna")
    summary = {key: result[key] for key in ("arm", "case", "backend", "decision", "passed", "trace_dir")}
    return {"output": json.dumps(summary, ensure_ascii=False)}

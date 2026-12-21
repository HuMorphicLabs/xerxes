"""Compute affected team checks. Unknown shared paths trigger every team."""

import json
import os
import subprocess
from pathlib import Path

modules = {"odin", "echo", "vesper", "kratos", "eblis"}
base = os.environ["BASE"]
paths = subprocess.run(
    ["git", "diff", "--name-only", base, "HEAD"], capture_output=True, text=True, check=False
)
selected = set()
for path in paths.stdout.splitlines():
    match = {
        m
        for m in modules
        if path.startswith(
            (f"src/xerxes/cognition/{m}/", f"tests/cognition/{m}/", f"config/cognition/{m}.yaml")
        )
    }
    selected.update(match or modules)
if (
    paths.returncode
    or os.getenv("GITHUB_REF_NAME") in ("main", "master")
    or os.getenv("GITHUB_REF_NAME", "").startswith("release/")
):
    selected = modules
with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf8") as out:
    print("modules=" + json.dumps(sorted(selected)), file=out)

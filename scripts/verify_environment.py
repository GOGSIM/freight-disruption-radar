"""Repository bootstrap verification checks."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


REQUIRED_PATHS = [
    "README.md",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    ".env.example",
    "compose.yml",
    "contracts/examples",
    "data/sample/dev-mini",
    "pyproject.toml",
    "cpp-router/CMakeLists.txt",
    "frontend/package.json",
]


def main() -> int:
    if sys.version_info < (3, 11):
        print("Python 3.11+ is required", file=sys.stderr)
        return 1

    missing = [path for path in REQUIRED_PATHS if not (ROOT / path).exists()]
    if missing:
        print("Missing required paths:", ", ".join(missing), file=sys.stderr)
        return 1

    json_files = [
        *Path(ROOT, "contracts/examples").glob("*.json"),
        *Path(ROOT, "data/sample/dev-mini").glob("*.json"),
    ]
    for path in json_files:
        json.loads(path.read_text(encoding="utf-8"))

    print("bootstrap environment ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


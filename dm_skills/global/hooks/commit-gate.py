"""Portable Codex/Git gate: require successful repository checks."""

import argparse
import subprocess
import sys
from pathlib import Path


def run_checks(root: Path) -> int:
    root = root.resolve()
    script = root / "tools" / "quality.py"
    if not script.is_file():
        print("Commit blocked: repository quality runner is missing.", file=sys.stderr)
        return 2
    result = subprocess.run(
        [sys.executable, str(script), "check"], cwd=root, check=False
    )
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    return run_checks(args.root)


if __name__ == "__main__":
    raise SystemExit(main())

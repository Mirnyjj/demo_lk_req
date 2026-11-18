"""Run repository checks without hiding failed or unavailable stages."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOTS = ("backend", "frontend/src", "tools", "tests", "dm_skills/global/hooks")
IGNORED = {
    ".venv",
    ".uv-cache",
    ".npm-cache",
    "node_modules",
    "migrations",
    "__pycache__",
    "dist",
}


def find_long_files(root: Path, limit: int = 150) -> list[tuple[Path, int]]:
    failures = []
    for relative in SOURCE_ROOTS:
        base = root / relative
        if not base.exists():
            continue
        for directory, folders, files in os.walk(base):
            folders[:] = sorted(folder for folder in folders if folder not in IGNORED)
            for name in sorted(files):
                path = Path(directory) / name
                if path.suffix not in {".py", ".ts", ".vue", ".css"}:
                    continue
                count = len(path.read_text(encoding="utf-8").splitlines())
                if count > limit:
                    failures.append((path, count))
    return failures


def run(command: list[str], cwd: Path) -> int:
    print(f"CHECK {cwd.name}: {' '.join(command)}", flush=True)
    return subprocess.run(command, cwd=cwd, check=False).returncode


def instruction_checks() -> int:
    for command in (
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "-s",
            "dm_skills/global/hooks",
            "-v",
        ],
    ):
        result = run(command, ROOT)
        if result:
            return result
    return 0


def backend_checks() -> int:
    folder = ROOT / "backend"
    if not (folder / "uv.lock").exists():
        print(
            "Backend dependencies are not locked; checks unavailable.", file=sys.stderr
        )
        return 2
    for arguments in (
        ["ruff", "format", "--check", "."],
        ["ruff", "check", "."],
        ["python", "manage.py", "check"],
        ["python", "manage.py", "makemigrations", "--check", "--dry-run"],
        ["pytest", "-q", "-p", "no:cacheprovider"],
    ):
        command = ["uv", "run", "--frozen"]
        if (ROOT / ".env").is_file():
            command.extend(["--env-file", str(ROOT / ".env")])
        result = run([*command, *arguments], folder)
        if result:
            return result
    return 0


def frontend_checks() -> int:
    folder = ROOT / "frontend"
    if not (folder / "package-lock.json").exists():
        print(
            "Frontend dependencies are not locked; checks unavailable.", file=sys.stderr
        )
        return 2
    npm = "npm.cmd" if os.name == "nt" else "npm"
    for script in ("format:check", "lint", "typecheck", "test", "build"):
        result = run([npm, "run", script], folder)
        if result:
            return result
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("check", "instructions", "backend", "frontend")
    )
    args = parser.parse_args()
    failures = find_long_files(ROOT)
    for path, count in failures:
        print(f"File length: {path.relative_to(ROOT)}: {count} > 150", file=sys.stderr)
    if failures:
        return 1
    checks = {
        "instructions": (instruction_checks,),
        "backend": (backend_checks,),
        "frontend": (frontend_checks,),
        "check": (instruction_checks, backend_checks, frontend_checks),
    }
    for check in checks[args.mode]:
        result = check()
        if result:
            return result
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

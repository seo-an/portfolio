#!/usr/bin/env python3
"""Read-only Base prerequisites check; installation remains an explicit uv action."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

MIN_PYTHON = (3, 12)
PROJECT_FILE = Path(__file__).resolve().parent / "pyproject.toml"
MODULE_NAMES = {
    "openpyxl": "openpyxl",
    "python-calamine": "python_calamine",
    "korean-lunar-calendar": "korean_lunar_calendar",
}


def dependency_pins(extras: tuple[str, ...] | None = None) -> dict[str, str]:
    """Read declared Base and selected extras; None preserves legacy full check."""
    import tomllib

    project = tomllib.loads(PROJECT_FILE.read_text(encoding="utf-8"))["project"]
    groups = project.get("optional-dependencies", {})
    selected = tuple(groups) if extras is None else extras
    requirements = list(project["dependencies"])
    for group in selected:
        requirements.extend(groups[group])
    return dict(requirement.split("==", 1) for requirement in requirements)


def check_python(version: tuple[int, ...] | None = None) -> tuple[bool, str]:
    detected = tuple(sys.version_info[:3] if version is None else version)
    supported = detected >= MIN_PYTHON
    details = ".".join(map(str, detected))
    return supported, details


def check_packages(expected: dict[str, str] | None = None) -> list[str]:
    """Return problems; use importlib metadata without running pip or uv."""
    problems = []
    for name, required in (dependency_pins() if expected is None else expected).items():
        try:
            installed = version(name)
        except PackageNotFoundError:
            problems.append(f"{name}: NOT INSTALLED (expected {required})")
        else:
            if installed != required:
                problems.append(f"{name}: {installed} (expected {required})")
    return problems



def check_isolated_imports(expected: dict[str, str] | None = None) -> list[str]:
    """Prove the same interpreter can import readers when -E drops PYTHONPATH.

    The ordinary package metadata check can give a false PASS in environments
    that expose python-calamine only through PYTHONPATH. Public standalone
    modules and several payroll subprocesses deliberately execute with -E.
    This is read-only and never installs or mutates packages.
    """
    pins = dependency_pins() if expected is None else expected
    code = "from importlib.metadata import version; "
    code += "; ".join(
        f"import {MODULE_NAMES[name]}; assert version({name!r}) == {required!r}"
        for name, required in pins.items()
    )
    env = {
        "HOME": os.environ.get("HOME", "/tmp"),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONNOUSERSITE": "1",
    }
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-c", code], env=env,
            text=True, capture_output=True, check=False, timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ["Python -E isolated dependency subprocess unavailable"]
    if result.returncode:
        return [
            "Python -E cannot import pinned Base packages; "
            "install dependencies into the active interpreter's site-packages "
            "or run with an independently provisioned uv environment"
        ]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check Bhandara Base prerequisites without changing the environment."
    )
    parser.add_argument(
        "--check", action="store_true", help="Check prerequisites without installing anything"
    )
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--base", action="store_true", help="Check Base only")
    selection.add_argument("--extra", action="append", choices=(
        "paid-time-off", "worktime", "payroll", "workflow", "calendar",
    ), help="Check Base plus a selected extra; repeat for multiple extras")
    args = parser.parse_args(argv)

    supported, detected = check_python()
    if not supported:
        print(f"INCOMPATIBLE: Python {detected}; Base requires Python 3.12+", file=sys.stderr)
        return 2
    extras = () if args.base else tuple(args.extra) if args.extra else None
    expected = dependency_pins(extras)
    problems = check_packages(expected)
    if not problems:
        problems.extend(check_isolated_imports(expected))
    if problems:
        for problem in problems:
            print(f"DEPENDENCY_MISMATCH: {problem}", file=sys.stderr)
        return 2
    print(f"BASE_CHECK_OK: Python {detected}")
    for name, required in expected.items():
        print(f"DEPENDENCY_CHECK_OK: {name}=={required}")
    available = [
        name for name in ("paid-time-off", "worktime", "payroll", "workflow")
        if (Path(__file__).resolve().parent / "bhandara"
            / ("workflow.py" if name == "workflow" else f"{name}/tool_cli.py")).is_file()
    ]
    normalizer = (Path(__file__).resolve().parent /
                  "bhandara/common/module/normalizer/module.json")
    if normalizer.is_file():
        available.insert(0, "common-normalizer")
    print("No packages were installed or changed. Present modules: "
          + (", ".join(available) if available else "none") + ".")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Install the known wheel offline; exercise its actual entry point outside the source tree."""

import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WHEEL_NAME = "project100_synthetic_costs-1.0.0-py3-none-any.whl"


def owned_directory(name):
    path = ROOT / name
    if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
        raise RuntimeError("refusing redirected verification directory")
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    scratch = owned_directory(".scratch")
    evidence = owned_directory("evidence")
    wheel = ROOT / "dist" / WHEEL_NAME
    if wheel.is_symlink() or not wheel.resolve().is_relative_to(ROOT) or not wheel.is_file():
        raise RuntimeError("build the expected wheel before running verification")
    sources = [ROOT / "fixtures/billing.csv", ROOT / "fixtures/budgets.json"]
    before = {p.name: (digest(p), p.stat().st_mtime_ns) for p in sources}
    result = {
        "schema": 1,
        "status": "FAIL",
        "python": sys.version.split()[0],
        "wheel": WHEEL_NAME,
        "wheel_sha256": digest(wheel),
        "cases": [],
        "fixture_sha256": {key: value[0] for key, value in before.items()},
        "sources_unchanged": False,
        "temporary_environment_removed": False,
    }
    demo = [
        "Project 059 — actual installed-wheel terminal demonstration",
        f"Runtime: {platform.system()} {platform.machine()}, Python {sys.version.split()[0]}; "
        "isolated installed wheel.",
        "",
        "Synthetic fixtures only; no cloud APIs or actual price data.",
        "",
    ]
    env = {
        key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}
    }
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PIP_DISABLE_PIP_VERSION_CHECK="1")
    directory = None
    try:
        with tempfile.TemporaryDirectory(prefix="wheel-smoke-", dir=scratch) as directory:
            temporary = Path(directory)
            install = temporary / "venv"
            venv.EnvBuilder(with_pip=False).create(install)
            python = install / "bin/python"
            command = [
                sys.executable,
                "-m",
                "pip",
                "--python",
                str(python),
                "install",
                "--no-index",
                "--no-deps",
                "--no-compile",
                str(wheel),
            ]
            installed = subprocess.run(
                command, cwd=temporary, env=env, capture_output=True, text=True, timeout=60
            )
            if installed.returncode:
                raise RuntimeError("offline wheel installation failed")
            probe = subprocess.run(
                [
                    str(python),
                    "-I",
                    "-c",
                    "import costs, importlib.metadata as m, json; "
                    "print(json.dumps({'file': costs.__file__, "
                    "'version': m.version('project100-synthetic-costs'), "
                    "'requires': m.requires('project100-synthetic-costs')}))",
                ],
                cwd=temporary,
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
            metadata = json.loads(probe.stdout)
            assert Path(metadata["file"]).is_relative_to(install)
            assert metadata["version"] == "1.0.0" and not metadata["requires"]
            result["imported_from_installed_environment"] = True
            cli = install / "bin/synthetic-costs"

            def run(name, arguments, *, code=0, input_file=None):
                process = subprocess.run(
                    [str(cli), str(input_file or sources[0]), *arguments],
                    cwd=temporary,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                assert process.returncode == code, name
                assert (not process.stderr) if code == 0 else (not process.stdout), name
                result["cases"].append({"name": name, "exit_code": process.returncode})
                return process.stdout if code == 0 else process.stderr

            text = run("terminal-monthly-budgets", ["--budgets", str(sources[1])])
            assert "Recorded total: USD 75.00" in text and "storage: at_budget" in text
            demo.extend(
                ["$ synthetic-costs fixtures/billing.csv --budgets fixtures/budgets.json", text, ""]
            )
            arguments = ["--start", "2026-11-01", "--as-of", "2026-11-15"]
            projected = json.loads(
                run("json-inclusive-cutoff-projection", [*arguments, "--format", "json"])
            )
            assert projected["recorded_total_cents"] == 4321
            assert projected["projection"]["estimated_cents"] == 8642
            projection_text = run("terminal-projection", arguments)
            demo.extend(
                [
                    "$ synthetic-costs fixtures/billing.csv --start 2026-11-01 --as-of 2026-11-15",
                    projection_text,
                    "",
                ]
            )
            selected = json.loads(
                run(
                    "combined-filters",
                    [
                        "--service",
                        "storage",
                        "--service",
                        "functions",
                        "--region",
                        "lab-west-1",
                        "--tag",
                        "team=research",
                        "--tag",
                        "env=dev",
                        "--format",
                        "json",
                    ],
                )
            )
            assert selected["recorded_total_cents"] == 971 and selected["selected_records"] == 3
            empty = json.loads(
                run("no-record-projection", ["--as-of", "2025-11-15", "--format", "json"])
            )
            assert empty["projection"]["estimated_cents"] is None and empty["months"] == []
            error = run("invalid-date", ["--start", "2026-02-29"], code=2)
            assert "date is not a calendar date" in error
            demo.extend(
                [
                    "$ synthetic-costs fixtures/billing.csv --start 2026-02-29",
                    error.rstrip(),
                    "Exit status: 2",
                    "",
                ]
            )
            duplicate = temporary / "duplicate.csv"
            duplicate.write_bytes(
                sources[0].read_bytes() + sources[0].read_bytes().splitlines(keepends=True)[1]
            )
            assert "duplicate record id" in run(
                "duplicate-before-excluding-filter",
                ["--service", "none"],
                code=2,
                input_file=duplicate,
            )
            assert "no budgets supplied" in run("no-budget-status", [])
            below = run("below-budget", ["--end", "2026-10-31", "--budgets", str(sources[1])])
            assert "below the supplied monthly limits" in below
        result["temporary_environment_removed"] = not Path(directory).exists()
        result["sources_unchanged"] = all(
            (digest(p), p.stat().st_mtime_ns) == before[p.name] for p in sources
        )
        assert result["temporary_environment_removed"] and result["sources_unchanged"]
        result["status"] = "PASS"
    finally:
        result["sources_unchanged"] = all(
            (digest(p), p.stat().st_mtime_ns) == before[p.name] for p in sources
        )
        result["temporary_environment_removed"] = (
            directory is not None and not Path(directory).exists()
        )
        (evidence / "installed-wheel.json").write_text(json.dumps(result, indent=2) + "\n")
        if result["status"] == "PASS":
            demo.extend(
                [
                    f"Installed CLI checks: {len(result['cases'])} passed",
                    "Billing and budget fixture bytes and modification times unchanged.",
                    "Temporary wheel environment removed.",
                ]
            )
            (evidence / "demo.txt").write_text("\n".join(demo) + "\n")
    print(f"Installed wheel: {result['status']}; {len(result['cases'])} CLI checks")


if __name__ == "__main__":
    main()

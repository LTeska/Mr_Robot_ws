"""Explicit DOC-006 offline regression orchestration; no simulator or installs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/regression-suites.json"
REQUIRED = {
    "foundation": ("shared", "tests", 113),
    "art": ("shared", "src/mr_robot_art/tests", 352),
    "personality": ("shared", "src/mr_robot_personality/tests", 44),
    "mechanical": ("mechanical", "src/mr_robot_description/tests", 270),
}
PINS = {
    "shared": {"jsonschema": "4.26.0", "pytest": "9.0.2", "ruff": "0.11.13",
               "setuptools": "82.0.1"},
    "mechanical": {"PyYAML": "6.0.3", "pytest": "9.0.2", "ruff": "0.11.13"},
}
AUTHORITY_HASHES = {
    "docs/mechanical/specifications/MR-01-mechanical-candidate.yaml":
        "700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef",
    "docs/mechanical/specifications/MR-01-dynamics-seed.yaml":
        "85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad",
}


class RegressionError(RuntimeError):
    """Invalid configuration or incomplete regression evidence."""


def clean_env(imports: tuple[str, ...] | list[str] = ()) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYTHON", "PYTEST", "RUFF_"))}
    env.update(PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in imports))
    return env


def repo_path(value: str, root: Path = ROOT) -> Path:
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise RegressionError(f"invalid repository path: {value!r}")
    path = root / value
    if not path.resolve().is_relative_to(root.resolve()) or not path.is_dir():
        raise RegressionError(f"missing or outside repository directory: {value}")
    return path


def discover_tests(root: Path = ROOT) -> set[str]:
    """Discover conventional test files across tracked and nonignored new paths."""
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    )
    files = set()
    for name in os.fsdecode(raw).split("\0"):
        p = Path(name)
        if name and (p.match("test_*.py") or p.match("*_test.py")):
            if not (root / p).is_file():
                raise RegressionError(f"registered test file missing: {name}")
            files.add(p.as_posix())
    return files


def validate_registry(data: dict, files: set[str], root: Path = ROOT) -> list[dict]:
    if not isinstance(data, dict) or set(data) != {"suites"} or not isinstance(data["suites"], list):
        raise RegressionError("registry requires a suites list")
    suites = data["suites"]
    names = set()
    owners = {f: [] for f in files}
    for s in suites:
        if not isinstance(s, dict) or set(s) != {
            "name", "environment", "tests", "minimum", "imports", "lint"
        }:
            raise RegressionError("invalid suite fields")
        name = s["name"]
        if not isinstance(name, str) or not name or name in names:
            raise RegressionError(f"invalid or duplicate suite: {name!r}")
        names.add(name)
        if s["environment"] not in PINS or type(s["minimum"]) is not int or s["minimum"] < 1:
            raise RegressionError(f"invalid interpreter or minimum: {name}")
        test_root = repo_path(s["tests"], root).relative_to(root)
        if name in REQUIRED:
            env, path, minimum = REQUIRED[name]
            if (s["environment"], s["tests"]) != (env, path) or s["minimum"] < minimum:
                raise RegressionError(f"accepted suite configuration weakened: {name}")
        for key in ("imports", "lint"):
            if not isinstance(s[key], list) or not s[key]:
                raise RegressionError(f"missing {key} for {name}")
            for path in s[key]:
                repo_path(path, root)
        matched = [f for f in files if Path(f).is_relative_to(test_root)]
        if not matched:
            raise RegressionError(f"no test files for suite {name}")
        for f in matched:
            if not any(Path(f).is_relative_to(Path(p)) for p in s["lint"]):
                raise RegressionError(f"test not covered by lint: {f}")
            owners[f].append(name)
    if REQUIRED.keys() - names:
        raise RegressionError(f"missing accepted suites: {sorted(REQUIRED.keys() - names)}")
    invalid = {f: n for f, n in sorted(owners.items()) if len(n) != 1}
    if invalid:
        raise RegressionError(f"unregistered or multiply registered test files: {invalid}")
    return suites


def verify_environment(info: dict, role: str) -> None:
    if info["version"] != [3, 14, 4] or info["prefix"] == info["base_prefix"]:
        raise RegressionError(f"{role}: expected isolated Python 3.14.4, got {info}")
    if info["pins"] != PINS[role]:
        raise RegressionError(f"{role}: approved direct pins mismatch: {info['pins']}")


def probe(interpreter: str, role: str) -> dict:
    code = (
        "import sys,json,importlib.metadata as m; "
        "print(json.dumps(dict(version=list(sys.version_info[:3]), prefix=sys.prefix, "
        "base_prefix=sys.base_prefix, pins={p:m.version(p) for p in sys.argv[1:]})))"
    )
    info = json.loads(subprocess.check_output(
        [interpreter, "-c", code, *PINS[role]], cwd=ROOT, env=clean_env(), text=True,
    ))
    print(f"ENVIRONMENT {role}: {json.dumps(info, sort_keys=True)}", flush=True)
    verify_environment(info, role)
    return info


def verify_authority() -> None:
    for path, expected in AUTHORITY_HASHES.items():
        actual = hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        if actual != expected:
            raise RegressionError(f"authority hash mismatch: {path}: {actual}")
        print(f"SHA256 {actual}  {path}", flush=True)


class StrictResults:
    """Pytest plugin: every collected item must actually pass, without skips/xfail."""

    def __init__(self):
        self.collected = set()
        self.files = set()
        self.passed = set()
        self.nonpasses = []

    def pytest_collection_finish(self, session):
        self.collected = {i.nodeid for i in session.items}
        self.files = {Path(i.path).relative_to(ROOT).as_posix() for i in session.items}
        if len(self.collected) != len(session.items):
            self.nonpasses.append("duplicate collected node IDs")

    def pytest_collectreport(self, report):
        if report.skipped or report.failed:
            self.nonpasses.append(f"collection {report.outcome}: {report.nodeid}")

    def pytest_deselected(self, items):
        if items:
            self.nonpasses.append(f"{len(items)} deselected tests")

    def pytest_runtest_logreport(self, report):
        if not report.passed or hasattr(report, "wasxfail"):
            self.nonpasses.append(f"{report.when} {report.outcome}: {report.nodeid}")
        elif report.when == "call":
            self.passed.add(report.nodeid)

    def verify(self, expected_files: set[str], minimum: int) -> None:
        if self.files != expected_files:
            raise RegressionError(f"collection file mismatch; missing={sorted(expected_files - self.files)}, "
                                  f"unexpected={sorted(self.files - expected_files)}")
        if self.nonpasses or self.passed != self.collected or len(self.passed) < minimum:
            raise RegressionError(f"incomplete suite: {len(self.passed)} passed / "
                                  f"{len(self.collected)} collected; minimum {minimum}; "
                                  f"nonpasses={self.nonpasses}; "
                                  f"missing calls={sorted(self.collected - self.passed)}")


def run_worker(name: str) -> None:
    import pytest

    files = discover_tests()
    suites = validate_registry(json.loads(REGISTRY.read_text()), files)
    suite = next(s for s in suites if s["name"] == name)
    expected = {f for f in files if Path(f).is_relative_to(Path(suite["tests"]))}
    plugin = StrictResults()
    status = pytest.main(["-q", "--strict-markers", suite["tests"]], plugins=[plugin])
    if status != 0:
        raise RegressionError(f"pytest exit {status} for {name}")
    plugin.verify(expected, suite["minimum"])
    print(f"STRICT PASS {name}: {len(plugin.passed)} tests, {len(expected)} files", flush=True)


def run_all(shared: str, mechanical: str) -> None:
    files = discover_tests()
    suites = validate_registry(json.loads(REGISTRY.read_text()), files)
    print(f"HEAD: {subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()}",
          flush=True)
    subprocess.run(["git", "status", "--short", "--branch"], cwd=ROOT, check=True)
    interpreters = {"shared": shared, "mechanical": mechanical}
    results = []

    def step(name, command, cwd=ROOT, imports=()):
        print(f"\n===== {name} =====", flush=True)
        try:
            subprocess.run(command, cwd=cwd, env=clean_env(imports), check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            results.append((name, "FAIL"))
            print(f"FAIL {name}: {exc}", flush=True)
        else:
            results.append((name, "PASS"))

    # A failed environment preflight blocks all dependent checks rather than falling back.
    infos = {role: probe(exe, role) for role, exe in interpreters.items()}
    if Path(infos["shared"]["prefix"]).resolve() == Path(infos["mechanical"]["prefix"]).resolve():
        raise RegressionError("shared and mechanical environments must be distinct")
    for role, exe in interpreters.items():
        step(f"{role} pip check", [exe, "-m", "pip", "check"])
    if any(status == "FAIL" for _, status in results):
        raise RegressionError("dependency preflight failed; all remaining checks BLOCKED")
    verify_authority()
    step("documentation manifest", ["sha256sum", "--check", "--quiet", "MANIFEST.sha256"], ROOT / "docs")
    if results[-1][1] == "FAIL":
        raise RegressionError("documentation integrity failed; contract and package checks BLOCKED")
    step("reference contracts", [shared, "docs/interfaces/validate_contracts.py"])
    for suite in suites:
        exe = interpreters[suite["environment"]]
        step(f"{suite['name']} pytest", [exe, str(Path(__file__).resolve()), "--worker", suite["name"]],
             imports=suite["imports"])
        step(f"{suite['name']} Ruff", [exe, "-m", "ruff", "check", *suite["lint"]])
    # Fresh scratch directory, never inside the checkout; no fixture overwrite.
    with tempfile.TemporaryDirectory(prefix="mr-robot-regression-", dir="/tmp") as scratch:
        output = Path(scratch)
        if output.resolve().is_relative_to(ROOT.resolve()):
            raise RegressionError("fixture scratch directory must be outside repository")
        for kind, command, imports in (
            ("mechanical", [mechanical, "src/mr_robot_description/scripts/generate_review_fixtures.py",
                            "--output", str(output / "mechanical")], ["src/mr_robot_description"]),
            ("art", [shared, "-m", "mr_robot_art.handoff", "--repo-root", str(ROOT),
                     "--output", str(output / "art")], ["src/mr_robot_art", "src/mr_robot_interfaces"]),
        ):
            step(f"{kind} fixture generation", command, imports=imports)
            if results[-1][1] == "PASS":
                step(f"{kind} fixture verification", [shared, "scripts/verify_regression_fixtures.py",
                                                     kind, str(output / kind)])
            else:
                results.append((f"{kind} fixture verification", "BLOCKED"))
    print("\n===== OFFLINE REGRESSION SUMMARY =====", flush=True)
    for name, status in results:
        print(f"{status:4} {name}", flush=True)
    if any(status == "FAIL" for _, status in results):
        raise RegressionError("one or more checks failed")
    print("INT-01B OFFLINE REGRESSION PASSED (runtime not included)", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared")
    parser.add_argument("--mechanical")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.worker:
            run_worker(args.worker)
        elif args.shared and args.mechanical:
            run_all(args.shared, args.mechanical)
        else:
            parser.error("both approved interpreters are required")
    except (RegressionError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"REGRESSION FAIL: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

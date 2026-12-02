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
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/regression-suites.json"
ROBOTICS_REGISTRY = ROOT / "config/regression-robotics.json"
ROBOTICS_SUBTREE = "5db0e0a4345268a1494b71395017d1a07c598cbb"
ROBOTICS_SUITE = {"name": "robotics", "environment": "shared",
                  "tests": "src/mr_robot_control/tests", "minimum": 1464,
                  "imports": ["src/mr_robot_control", "src/mr_robot_interfaces"],
                  "lint": ["src/mr_robot_control"]}
MECHANICAL_POLICY_HASHES = {
    "COL-DEC-004-mechanical-bindings.json":
        "27017e173ff77d1941a225fc0a14784b23b7941c1a4c4f619c949324010b7ca3",
    "COL-DEC-004-mechanical-recommendation.md":
        "68b1817a2f565f1e929763d10c5dde64be3dc884bcfcdf94aeded856e4c210c1",
    "INT-01C-COL-I02-signed-gap-reference.json":
        "938bcd158aa37d4f71427c7c9ab79e0b318a1bf55fcd2cd1738eab6570cfa309",
    "ROB-01B3.5-partial-review.zip":
        "bd12b7ecc4e097bacf3bad954e711349ff1e93f6e53bab8f9537a29eb41e5dfa",
    "ROB-01B3.5-consolidated-review.zip":
        "62ea5e6491afcba129f6681b7bab06c171c56f753c546034103dbc6557cd0311",
}
TOOLS_REGISTRY = ROOT / "config/regression-tools.json"
TOOLS_SUBTREES = {"src/mr_robot_tools": "349d79dbf7784f653ed29062a2ba9b1cf532e65c",
                  "src/mr_robot_materials": "e94c61205caad9cf3d381a9bc32761b63d4158dc"}
TOOLS_HASHES = {
    "src/mr_robot_tools/geometry/pen-v1.json":
        "2ffe0fb864a5fae4384c415707cb00bdc5918dbd52cc6e23d1cd9129dfd13fce",
    "src/mr_robot_tools/geometry/pen-v1-definition.json":
        "79f3dada0f117402835d00b0f83a7722e84111aaf4c21e7c043e276e9de3237a",
}
TOOLS_SUITE = {"name": "tools", "environment": "shared", "minimum": 173,
               "tests": ["src/mr_robot_tools/tests", "src/mr_robot_materials/tests"],
               "imports": ["src/mr_robot_tools", "src/mr_robot_materials", "src/mr_robot_interfaces"],
               "lint": ["src/mr_robot_tools", "src/mr_robot_materials"]}
TOOLS_PROFILE = {"component_commit": "210a7432a256fee1150f92e875b61e65c973347e",
                 "component_tree": "6caba35aa0c9ee19f4f2c29d3c472c52a9681d19",
                 "subtrees": TOOLS_SUBTREES, "artifacts": TOOLS_HASHES, "suite": TOOLS_SUITE}


def test_paths(suite):
    paths = suite["tests"]
    if isinstance(paths, str):
        return [paths]
    if suite != TOOLS_SUITE:
        raise RegressionError("multiple test roots permitted only for exact Tools suite")
    return paths


REQUIRED = {
    "foundation": ("shared", "tests", 178),
    "art": ("art", "src/mr_robot_art/tests", 352),
    "personality": ("shared", "src/mr_robot_personality/tests", 44),
    "mechanical": ("mechanical", "src/mr_robot_description/tests", 270),
}
PINS = {
    "shared": {"jsonschema": "4.26.0", "pytest": "9.0.2", "ruff": "0.11.13",
               "setuptools": "82.0.1"},
    "mechanical": {"PyYAML": "6.0.3", "pytest": "9.0.2", "ruff": "0.11.13"},
    "art": {"jsonschema": "4.26.0", "pytest": "9.0.2", "ruff": "0.11.13",
            "setuptools": "82.0.1", "Pillow": "13.0.0"},
}
ART02_SUBTREE = "c00648498477ddb47d6ef4cabf0d11fa7c9c4e1f"
ART02_SUITE = {"name": "art", "environment": "art", "tests": "src/mr_robot_art/tests",
               "minimum": 1093, "imports": ["src/mr_robot_art", "src/mr_robot_interfaces"],
               "lint": ["src/mr_robot_art"]}
ART02_IDENTITIES_SHA256 = "15faa66a4c50904e18f0c18f80c8a696831c3826ecfc4389b71150aba939bc62"
ART02_ENVIRONMENT_SHA256 = "99102e94b48cc155f8f41c702d1588b90887cb0143e0fd6dbce6daff79116b05"
ART02_PROFILE = {"component_commit": "b381cdb060bdb3e8433f99e9b53d64ea2aa78a50",
                 "component_tree": "958cd0c647b5bfcdd3fc59cf017b646991c13c8b",
                 "art_subtree": ART02_SUBTREE, "suite": ART02_SUITE,
                 "identities_sha256": ART02_IDENTITIES_SHA256,
                 "environment_sha256": ART02_ENVIRONMENT_SHA256}
ART_WHEEL = "pillow-13.0.0-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
ART_WHEEL_SHA256 = "e91c2b1cbeae768c98752e67e717e283d68dae45717b41f2d91eaee648e37b7d"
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
           if not k.startswith(("PYTHON", "PYTEST", "RUFF_", "ROB_"))}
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
        test_roots = [repo_path(p, root).relative_to(root) for p in test_paths(s)]
        if name in REQUIRED:
            env, path, minimum = REQUIRED[name]
            if (s["environment"], s["tests"]) != (env, path) or s["minimum"] < minimum:
                raise RegressionError(f"accepted suite configuration weakened: {name}")
        for key in ("imports", "lint"):
            if not isinstance(s[key], list) or not s[key]:
                raise RegressionError(f"missing {key} for {name}")
            for path in s[key]:
                repo_path(path, root)
        matched = [f for f in files if any(Path(f).is_relative_to(p) for p in test_roots)]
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


def load_registry(robotics: bool, tools: bool = False, art02: bool = False) -> dict:
    if robotics and not tools:
        raise RegressionError("B3 robotics requires --tools for accepted tool artifacts and complete suite coverage")
    data = json.loads(REGISTRY.read_text())
    if any(s.get("name") in {"robotics", "tools"} for s in data["suites"]):
        raise RegressionError("domain suites must be registered only through explicit profiles")
    if robotics:
        profile = json.loads(ROBOTICS_REGISTRY.read_text())
        if profile != {
            "component_commit": "38d7c96f48c50798e294aa1a3e345da2dfbefae3",
            "component_tree": "0a673f392cd1f73fcc48ec1760fa5428a504a776",
            "control_subtree": ROBOTICS_SUBTREE,
            "suite": ROBOTICS_SUITE,
        }:
            raise RegressionError("robotics profile differs from accepted source allocation")
        data["suites"].append(profile["suite"])
    if tools:
        profile = json.loads(TOOLS_REGISTRY.read_text())
        if profile != TOOLS_PROFILE:
            raise RegressionError("tools profile differs from accepted source allocation")
        data["suites"].append(profile["suite"])
    if art02:
        if not robotics or not tools:
            raise RegressionError("ART-02 requires the complete C.8 robotics and tools profiles")
        profile = json.loads((ROOT / "config/regression-art02.json").read_text())
        if profile != ART02_PROFILE:
            raise RegressionError("ART-02 profile differs from accepted source allocation")
        data["suites"] = [profile["suite"] if s["name"] == "art" else s for s in data["suites"]]
    return data


def verify_art02_source() -> None:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("branch", "--show-current") or git("status", "--porcelain", "--untracked-files=all"):
        raise RegressionError("ART-02 requires a clean committed detached integration worktree")
    if git("rev-parse", "HEAD:src/mr_robot_art") != ART02_SUBTREE:
        raise RegressionError("ART-02 source differs from accepted subtree")
    print(f"ART-02 PROFILE art subtree: {ART02_SUBTREE}", flush=True)


def verify_art02_environment(interpreter: str, info: dict) -> None:
    # Metadata alone is not an archive-byte check. Neither proves native reachability.
    verify_art_provenance(info)
    wheel = Path(unquote(urlsplit(info["pillow_origin"]["url"]).path))
    if not wheel.is_file() or hashlib.sha256(wheel.read_bytes()).hexdigest() != ART_WHEEL_SHA256:
        raise RegressionError("ART-02 original approved wheel bytes unavailable or changed")
    inventory = subprocess.check_output([interpreter, "-I", "-m", "pip", "freeze", "--all"],
                                        cwd=ROOT, env=clean_env())
    if hashlib.sha256(inventory).hexdigest() != ART02_ENVIRONMENT_SHA256:
        raise RegressionError("ART-02 qualified installed package inventory differs")
    print(f"ART-02 ENVIRONMENT PASS: approved wheel bytes {ART_WHEEL_SHA256}; qualified inventory", flush=True)


def verify_art02_identities(nodes: set[str]) -> None:
    raw = ("\n".join(sorted(nodes)) + "\n").encode()
    if len(nodes) != 1093 or hashlib.sha256(raw).hexdigest() != ART02_IDENTITIES_SHA256:
        raise RegressionError("ART-02 exact test identities differ")


def verify_tools_source() -> None:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("branch", "--show-current") or git("status", "--porcelain", "--untracked-files=all"):
        raise RegressionError("tools profile requires a clean committed detached worktree")
    for path, expected in TOOLS_SUBTREES.items():
        if git("rev-parse", f"HEAD:{path}") != expected:
            raise RegressionError(f"tools source differs from accepted subtree: {path}")
    for path, expected in TOOLS_HASHES.items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise RegressionError(f"tool artifact mismatch: {path}")
    print(f"TOOLS PROFILE combined tree: {git('rev-parse', 'HEAD^{tree}')}; "
          f"subtrees: {TOOLS_SUBTREES}; artifacts: {TOOLS_HASHES}", flush=True)


def read_policy_inputs(directory: Path) -> dict[str, bytes]:
    if directory.is_symlink() or not directory.is_dir():
        raise RegressionError("mechanical policy inputs require an actual directory")
    if directory.resolve().is_relative_to(ROOT.resolve()):
        raise RegressionError("mechanical policy inputs must be outside the checkout")
    blobs = {}
    for name, digest in MECHANICAL_POLICY_HASHES.items():
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise RegressionError(f"missing or symlink mechanical policy input: {name}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise RegressionError(f"mechanical policy artifact mismatch: {name}")
        blobs[name] = raw
    return blobs


def stage_policy_inputs(directory: Path, destination: Path) -> Path:
    blobs = read_policy_inputs(directory)
    destination.mkdir()
    for name, raw in blobs.items():
        (destination / name).write_bytes(raw)
    read_policy_inputs(destination)
    print(f"MECHANICAL REVIEW INPUTS: {MECHANICAL_POLICY_HASHES}", flush=True)
    return destination


def verify_robotics_source() -> None:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("branch", "--show-current"):
        raise RegressionError("robotics profile requires a detached integration worktree")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RegressionError("robotics profile requires a clean committed combined tree")
    tree = git("rev-parse", "HEAD^{tree}")
    if git("rev-parse", "HEAD:src/mr_robot_control") != ROBOTICS_SUBTREE:
        raise RegressionError("robotics source differs from accepted subtree")
    print(f"ROBOTICS PROFILE combined tree: {tree}; control subtree: {ROBOTICS_SUBTREE}",
          flush=True)


def verify_environment(info: dict, role: str) -> None:
    if info["version"] != [3, 14, 4] or info["prefix"] == info["base_prefix"]:
        raise RegressionError(f"{role}: expected isolated Python 3.14.4, got {info}")
    if info["pins"] != PINS[role]:
        raise RegressionError(f"{role}: approved direct pins mismatch: {info['pins']}")


def verify_art_provenance(info: dict) -> None:
    """Check installation metadata, not the original wheel bytes or security status."""
    if Path(info["prefix"]).resolve() != (Path.home() / ".venvs/mr_robot_art").resolve():
        raise RegressionError("art: unexpected virtual environment prefix")
    if info.get("editable_distributions") != []:
        raise RegressionError("art: editable distribution inventory missing or nonempty")
    origin = info.get("pillow_origin")
    if not isinstance(origin, dict) or not isinstance(origin.get("url"), str):
        raise RegressionError("art: Pillow wheel installation metadata missing")
    url = urlsplit(origin["url"])
    if (url.scheme != "file" or url.netloc not in ("", "localhost")
            or Path(unquote(url.path)).name != ART_WHEEL):
        raise RegressionError("art: Pillow installation does not identify the approved local wheel")
    archive = origin.get("archive_info")
    if not isinstance(archive, dict) or "dir_info" in origin or "vcs_info" in origin:
        raise RegressionError("art: Pillow archive provenance missing or inconsistent")
    hashes = archive.get("hashes", {})
    if not isinstance(hashes, dict):
        raise RegressionError("art: invalid Pillow archive hashes")
    recorded = []
    if "sha256" in hashes:
        recorded.append(hashes["sha256"])
    if "hash" in archive:
        legacy = archive["hash"]
        if not isinstance(legacy, str) or not legacy.startswith("sha256="):
            raise RegressionError("art: invalid Pillow legacy archive hash")
        recorded.append(legacy.removeprefix("sha256="))
    if not recorded or any(value != ART_WHEEL_SHA256 for value in recorded):
        raise RegressionError("art: Pillow approved wheel SHA-256 metadata mismatch")


def probe(interpreter: str, role: str) -> dict:
    code = (
        "import sys,json,importlib.metadata as m; "
        "print(json.dumps(dict(version=list(sys.version_info[:3]), prefix=sys.prefix, "
        "base_prefix=sys.base_prefix, pins={p:m.version(p) for p in sys.argv[1:]})))"
    )
    if role == "art":
        # The dedicated installation was qualified from an exact local wheel.
        # PEP 610 metadata is corroboration, not a rehash of the original archive.
        code = (
            "import sys,json,importlib.metadata as m; "
            "origins=[(d.metadata['Name'], json.loads(d.read_text('direct_url.json') or 'null')) "
            "for d in m.distributions()]; "
            "print(json.dumps(dict(version=list(sys.version_info[:3]), prefix=sys.prefix, "
            "base_prefix=sys.base_prefix, pins={p:m.version(p) for p in sys.argv[1:]}, "
            "pillow_origin=json.loads(m.distribution('Pillow').read_text('direct_url.json') or 'null'), "
            "editable_distributions=sorted(n for n,o in origins if o and "
            "o.get('dir_info',{}).get('editable') is True))))"
        )
    info = json.loads(subprocess.check_output(
        [interpreter, "-I", "-c", code, *PINS[role]], cwd=ROOT, env=clean_env(), text=True,
    ))
    print(f"ENVIRONMENT {role}: {json.dumps(info, sort_keys=True)}", flush=True)
    verify_environment(info, role)
    if role == "art":
        verify_art_provenance(info)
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


def run_worker(name: str, robotics: bool = False, tools: bool = False, art02: bool = False) -> None:
    import pytest

    files = discover_tests()
    suites = validate_registry(load_registry(robotics, tools, art02), files)
    suite = next(s for s in suites if s["name"] == name)
    expected = {f for f in files if any(Path(f).is_relative_to(Path(p)) for p in test_paths(suite))}
    if art02 and name == "art":
        verify_art02_source()
        verify_art02_environment(sys.executable, probe(sys.executable, "art"))
    plugin = StrictResults()
    status = pytest.main(["-q", "--strict-markers", *test_paths(suite)], plugins=[plugin])
    if status != 0:
        raise RegressionError(f"pytest exit {status} for {name}")
    plugin.verify(expected, suite["minimum"])
    if art02 and name == "art":
        verify_art02_identities(plugin.passed)
    print(f"STRICT PASS {name}: {len(plugin.passed)} tests, {len(expected)} files", flush=True)


def run_all(shared: str, mechanical: str, art: str, robotics: bool = False, tools: bool = False,
            policy_inputs: Path | None = None, art02: bool = False) -> None:
    if robotics != (policy_inputs is not None):
        raise RegressionError("--robotics requires explicit --mechanical-policy-inputs, and vice versa")
    files = discover_tests()
    suites = validate_registry(load_registry(robotics, tools, art02), files)
    if art02:
        verify_art02_source()
    if tools:
        verify_tools_source()
    if robotics:
        verify_robotics_source()
        read_policy_inputs(policy_inputs)
    print(f"HEAD: {subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()}",
          flush=True)
    subprocess.run(["git", "status", "--short", "--branch"], cwd=ROOT, check=True)
    interpreters = {"shared": shared, "mechanical": mechanical, "art": art}
    results = []

    def step(name, command, cwd=ROOT, imports=(), fixture_env=None):
        print(f"\n===== {name} =====", flush=True)
        try:
            subprocess.run(command, cwd=cwd, env=clean_env(imports) | (fixture_env or {}),
                           check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            results.append((name, "FAIL"))
            print(f"FAIL {name}: {exc}", flush=True)
        else:
            results.append((name, "PASS"))

    # A failed environment preflight blocks all dependent checks rather than falling back.
    infos = {role: probe(exe, role) for role, exe in interpreters.items()}
    if len({Path(info["prefix"]).resolve() for info in infos.values()}) != len(interpreters):
        raise RegressionError("shared, mechanical and art environments must be distinct")
    if art02:
        verify_art02_environment(art, infos["art"])
    for role, exe in interpreters.items():
        step(f"{role} pip check", [exe, "-m", "pip", "check"])
    if any(status == "FAIL" for _, status in results):
        raise RegressionError("dependency preflight failed; all remaining checks BLOCKED")
    verify_authority()
    step("documentation manifest", ["sha256sum", "--check", "--quiet", "MANIFEST.sha256"], ROOT / "docs")
    if results[-1][1] == "FAIL":
        raise RegressionError("documentation integrity failed; contract and package checks BLOCKED")
    step("reference contracts", [shared, "docs/interfaces/validate_contracts.py"])
    profile_args = ((["--robotics"] if robotics else []) + (["--tools"] if tools else [])
                    + (["--art02"] if art02 else []))

    def run_suite(suite, fixture_env=None):
        exe = interpreters[suite["environment"]]
        step(f"{suite['name']} pytest", [exe, str(Path(__file__).resolve()), *profile_args,
                                        "--worker", suite["name"]],
             imports=suite["imports"], fixture_env=fixture_env)
        step(f"{suite['name']} Ruff", [exe, "-m", "ruff", "check", *suite["lint"]])

    for suite in suites:
        if suite["name"] not in {"robotics", "tools"}:
            run_suite(suite)
    # Fresh scratch directory, never inside the checkout; no fixture overwrite.
    with tempfile.TemporaryDirectory(prefix="mr-robot-regression-", dir="/tmp") as scratch:
        output = Path(scratch)
        if output.resolve().is_relative_to(ROOT.resolve()):
            raise RegressionError("fixture scratch directory must be outside repository")
        if robotics:
            staged_policy = stage_policy_inputs(policy_inputs, output / "mechanical-policy")
        for kind, command, imports in (
            ("mechanical", [mechanical, "src/mr_robot_description/scripts/generate_review_fixtures.py",
                            "--output", str(output / "mechanical")], ["src/mr_robot_description"]),
            ("art", [art, "-m", "mr_robot_art.handoff", "--repo-root", str(ROOT),
                     "--output", str(output / "art")], ["src/mr_robot_art", "src/mr_robot_interfaces"]),
        ):
            step(f"{kind} fixture generation", command, imports=imports)
            if results[-1][1] == "PASS":
                step(f"{kind} fixture verification", [shared, "scripts/verify_regression_fixtures.py",
                                                     kind, str(output / kind)])
            else:
                results.append((f"{kind} fixture verification", "BLOCKED"))
        if art02:
            if all((name, "PASS") in results for name in ("art pytest", "art Ruff", "art fixture verification")):
                step("art02 fixture generation", [art, "-m", "mr_robot_art.image_handoff", "--repo-root", str(ROOT),
                                                  "--output", str(output / "art02")],
                     imports=ART02_SUITE["imports"])
                if results[-1][1] == "PASS":
                    step("art02 fixture verification", [shared, "scripts/verify_regression_fixtures.py",
                                                         "art02", str(output / "art02")])
                else:
                    results.append(("art02 fixture verification", "BLOCKED"))
            else:
                results.extend((name, "BLOCKED") for name in
                               ("art02 fixture generation", "art02 fixture verification"))
        if tools:
            if all((name, "PASS") in results for name in
                   ("reference contracts", "mechanical fixture verification")):
                run_suite(TOOLS_SUITE)
                if all((name, "PASS") in results for name in ("tools pytest", "tools Ruff")):
                    step("tools compatibility", [shared, "scripts/check_tools_compatibility.py",
                         str(output / "mechanical")], imports=TOOLS_SUITE["imports"])
                else:
                    results.append(("tools compatibility", "BLOCKED"))
            else:
                for name in ("tools pytest", "tools Ruff", "tools compatibility"):
                    results.append((name, "BLOCKED"))
        if robotics:
            read_policy_inputs(staged_policy)
            verified = all((f"{kind} fixture verification", "PASS") in results
                           for kind in ("mechanical", "art"))
            if verified and all((name, "PASS") in results for name in
                                ("reference contracts", "tools pytest", "tools Ruff", "tools compatibility")):
                fixture_env = {"ROB_MECH_FIXTURES": str(output / "mechanical"),
                               "ROB_ART_FIXTURES": str(output / "art"),
                               "ROB_TOOL_ARTIFACTS": str(ROOT / "src/mr_robot_tools/geometry"),
                               "ROB_MECH_POLICY_INPUTS": str(staged_policy)}
                run_suite(ROBOTICS_SUITE, fixture_env)
                if all((name, "PASS") in results for name in ("robotics pytest", "robotics Ruff")):
                    step("robotics compatibility", [shared, "scripts/check_robotics_compatibility.py"],
                         imports=ROBOTICS_SUITE["imports"], fixture_env=fixture_env)
                else:
                    results.append(("robotics compatibility", "BLOCKED"))
            else:
                for name in ("robotics pytest", "robotics Ruff", "robotics compatibility"):
                    results.append((name, "BLOCKED"))
            read_policy_inputs(staged_policy)
    print("\n===== OFFLINE REGRESSION SUMMARY =====", flush=True)
    for name, status in results:
        print(f"{status:4} {name}", flush=True)
    if any(status != "PASS" for _, status in results):
        raise RegressionError("one or more checks failed or blocked")
    if tools:
        verify_tools_source()
    if robotics:
        verify_robotics_source()
    if art02:
        verify_art02_source()
        verify_art02_environment(art, probe(art, "art"))
    print(("INT-01C TOOLS OFFLINE REGRESSION PASSED (runtime not included)" if tools else
           "INT-01C ROBOTICS OFFLINE REGRESSION PASSED (runtime not included)" if robotics
           else "INT-01B.1 OFFLINE REGRESSION PASSED (runtime not included)"), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shared")
    parser.add_argument("--mechanical")
    parser.add_argument("--art")
    parser.add_argument("--robotics", action="store_true")
    parser.add_argument("--tools", action="store_true")
    parser.add_argument("--art02", action="store_true")
    parser.add_argument("--mechanical-policy-inputs", type=Path)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.worker:
            run_worker(args.worker, args.robotics, args.tools, args.art02)
        elif args.shared and args.mechanical and args.art:
            run_all(args.shared, args.mechanical, args.art, args.robotics, args.tools, args.mechanical_policy_inputs, args.art02)
        else:
            parser.error("all three approved interpreters are required")
    except (RegressionError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"REGRESSION FAIL: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

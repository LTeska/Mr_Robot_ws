"""Failure-closed tests for the offline regression coordinator."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("run_regression", ROOT / "scripts/run_regression.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


@pytest.fixture
def registry():
    data = json.loads(runner.REGISTRY.read_text())
    files = {f"{s['tests']}/test_example.py" for s in data["suites"]}
    return data, files


def test_registry_accepts_complete_coverage(registry):
    data, files = registry
    assert len(runner.validate_registry(data, files)) == 4


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "wrong_environment", "lower_minimum",
                                      "unregistered", "overlap", "missing_directory", "no_lint"])
def test_registry_rejects_omissions(registry, mutation):
    data, files = registry
    if mutation == "missing":
        data["suites"].pop()
    elif mutation == "duplicate":
        data["suites"].append(copy.deepcopy(data["suites"][0]))
    elif mutation == "wrong_environment":
        data["suites"][-1]["environment"] = "shared"
    elif mutation == "lower_minimum":
        data["suites"][1]["minimum"] = 1
    elif mutation == "unregistered":
        files.add("src/new_package/tests/test_new.py")
    elif mutation == "overlap":
        extra = copy.deepcopy(data["suites"][0])
        extra["name"] = "overlap"
        data["suites"].append(extra)
    elif mutation == "missing_directory":
        data["suites"][0]["imports"] = ["does-not-exist"]
    elif mutation == "no_lint":
        data["suites"][0]["lint"] = ["scripts"]
    with pytest.raises(runner.RegressionError):
        runner.validate_registry(data, files)


def test_inventory_includes_untracked_and_staged_files(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name in ["test_first.py", "second_test.py", "not_a_test.txt"]:
        (tmp_path / name).touch()
    subprocess.run(["git", "add", "test_first.py"], cwd=tmp_path, check=True)
    assert runner.discover_tests(tmp_path) == {"test_first.py", "second_test.py"}
    (tmp_path / "test_first.py").unlink()
    with pytest.raises(runner.RegressionError, match="missing"):
        runner.discover_tests(tmp_path)


@pytest.mark.parametrize("mutation", ["version", "prefix", "pins"])
def test_environment_mismatch(mutation):
    info = {"version": [3, 14, 4], "prefix": "/venv", "base_prefix": "/base",
            "pins": dict(runner.PINS["shared"])}
    runner.verify_environment(info, "shared")
    if mutation == "version":
        info["version"] = [3, 13, 5]
    elif mutation == "prefix":
        info["prefix"] = info["base_prefix"]
    else:
        info["pins"]["pytest"] = "0"
    with pytest.raises(runner.RegressionError):
        runner.verify_environment(info, "shared")


def test_environment_clears_inherited_overrides(monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k nothing")
    monkeypatch.setenv("PYTHONPATH", "/other/worktree")
    monkeypatch.setenv("PYTEST_PLUGINS", "other_plugin")
    env = runner.clean_env(["src/mr_robot_interfaces"])
    assert "PYTEST_ADDOPTS" not in env and "PYTEST_PLUGINS" not in env
    assert env["PYTHONPATH"] == str(ROOT / "src/mr_robot_interfaces")
    assert env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
    assert env["PYTHONNOUSERSITE"] == "1"


@pytest.mark.parametrize("mutation", ["missing_file", "missing_call", "skipped", "xfail", "xpass",
                                      "teardown", "deselected", "collection_skip", "minimum"])
def test_strict_results_rejects_incomplete_suite(mutation):
    plugin = runner.StrictResults()
    plugin.collected = {"tests/test_example.py::test_a"}
    plugin.passed = set(plugin.collected)
    plugin.files = {"tests/test_example.py"}
    expected = set(plugin.files)
    plugin.verify(expected, 1)
    minimum = 1
    node = next(iter(plugin.collected))
    if mutation == "missing_file":
        expected.add("tests/test_missing.py")
    elif mutation == "missing_call":
        plugin.passed.clear()
    elif mutation == "minimum":
        minimum = 2
    elif mutation == "deselected":
        plugin.pytest_deselected([node])
    elif mutation == "collection_skip":
        plugin.pytest_collectreport(SimpleNamespace(skipped=True, failed=False,
                                                   outcome="skipped", nodeid=node))
    else:
        outcome = {"skipped": "skipped", "xfail": "skipped", "xpass": "passed",
                   "teardown": "failed"}[mutation]
        report = SimpleNamespace(passed=outcome == "passed", outcome=outcome,
                                 when="teardown" if mutation == "teardown" else "call",
                                 nodeid=node)
        if mutation in {"xfail", "xpass"}:
            report.wasxfail = "expected failure"
        plugin.pytest_runtest_logreport(report)
    with pytest.raises(runner.RegressionError):
        plugin.verify(expected, minimum)


@pytest.mark.parametrize("body,success", [
    ("def test_ok(): assert True\n", True),
    ("import pytest\n@pytest.mark.skip\ndef test_skip(): pass\n", False),
    ("import pytest\n@pytest.mark.xfail\ndef test_xfail(): assert False\n", False),
    ("import pytest\n@pytest.mark.xfail\ndef test_xpass(): pass\n", False),
    ("def test_bad(): assert False\n", False),
])
def test_real_pytest_hook(tmp_path, body, success):
    (tmp_path / "test_example.py").write_text(body)
    code = (
        "import pathlib, pytest, run_regression as r; "
        "r.ROOT=pathlib.Path.cwd(); p=r.StrictResults(); "
        "status=pytest.main(['-q','test_example.py'], plugins=[p]); "
        "assert status == 0; p.verify({'test_example.py'},1)"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path,
                            env=runner.clean_env(["scripts"]), capture_output=True, text=True)
    assert (result.returncode == 0) == success, result.stdout + result.stderr


@pytest.mark.parametrize("fail", [None, "pip", "manifest", "worker", "ruff", "fixture_generation", "fixture_verification"])
def test_orchestrator_reports_failure_and_blocks_dependents(monkeypatch, capsys, fail):
    commands = []
    monkeypatch.setattr(runner, "probe", lambda exe, role: {"prefix": f"/env/{role}"})
    monkeypatch.setattr(runner, "verify_authority", lambda: None)
    monkeypatch.setattr(runner, "discover_tests", lambda: {
        f"{s['tests']}/test_example.py" for s in json.loads(runner.REGISTRY.read_text())["suites"]
    })
    monkeypatch.setattr(runner.subprocess, "check_output", lambda *a, **k: "test-head\n")

    def execute(command, **kwargs):
        commands.append(command)
        if ((fail == "pip" and "pip" in command)
                or (fail == "manifest" and "sha256sum" in command)
                or (fail == "worker" and "--worker" in command and "art" in command)
                or (fail == "ruff" and "ruff" in command and "src/mr_robot_art" in command)
                or (fail == "fixture_generation" and "mr_robot_art.handoff" in command)
                or (fail == "fixture_verification" and "scripts/verify_regression_fixtures.py" in command)):
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(runner.subprocess, "run", execute)
    if fail:
        with pytest.raises(runner.RegressionError):
            runner.run_all("shared-python", "mech-python")
        assert "INT-01B OFFLINE REGRESSION PASSED" not in capsys.readouterr().out
    else:
        runner.run_all("shared-python", "mech-python")
        assert "INT-01B OFFLINE REGRESSION PASSED" in capsys.readouterr().out
    workers = [c for c in commands if "--worker" in c]
    if fail in {"pip", "manifest"}:
        assert workers == []
    else:
        assert [c[-1] for c in workers] == ["foundation", "art", "personality", "mechanical"]
        assert [c[0] for c in workers] == ["shared-python"] * 3 + ["mech-python"]
        assert len([c for c in commands if "ruff" in c]) == 4

        generators = [c for c in commands if "--output" in c]
        verifiers = [c for c in commands if "scripts/verify_regression_fixtures.py" in c]
        assert [c[0] for c in generators] == ["mech-python", "shared-python"]
        assert [c[-2] for c in verifiers] == (["mechanical"] if fail == "fixture_generation"
                                               else ["mechanical", "art"])
        assert all(not Path(c[-1]).is_relative_to(ROOT) for c in generators)
        assert all(not Path(c[-1]).exists() for c in generators)

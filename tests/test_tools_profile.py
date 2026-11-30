"""Offline Tools profile registration and gating without domain imports."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('run_regression', ROOT / 'scripts/run_regression.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def test_tools_profile_registration():
    base = runner.load_registry(False)
    combined = runner.load_registry(True, True)
    assert combined['suites'][:-2] == base['suites']
    assert combined['suites'][-2:] == [runner.ROBOTICS_SUITE, runner.TOOLS_SUITE]
    assert runner.test_paths(runner.TOOLS_SUITE) == ['src/mr_robot_tools/tests', 'src/mr_robot_materials/tests']
    assert runner.TOOLS_SUITE['minimum'] == 173
    assert runner.TOOLS_SUITE['environment'] == 'shared'


@pytest.mark.parametrize('key', ['component_commit', 'component_tree', 'subtrees', 'artifacts', 'suite'])
def test_changed_tools_profile_rejected(tmp_path, monkeypatch, key):
    data = json.loads(runner.TOOLS_REGISTRY.read_text())
    data[key] = 'changed'
    path = tmp_path / 'profile.json'
    path.write_text(json.dumps(data))
    monkeypatch.setattr(runner, 'TOOLS_REGISTRY', path)
    with pytest.raises(runner.RegressionError, match='accepted source'):
        runner.load_registry(False, True)


def test_multi_root_restricted():
    suite = deepcopy(runner.TOOLS_SUITE)
    suite['minimum'] = 1
    with pytest.raises(runner.RegressionError):
        runner.test_paths(suite)


@pytest.mark.parametrize('failure', [None, 'branch', 'dirty', 'tools', 'materials', 'artifact'])
def test_tools_source_guard(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    import hashlib
    payload = b'fixture'
    path = tmp_path / 'artifact'
    path.write_bytes(payload)
    monkeypatch.setattr(runner, 'TOOLS_HASHES', {'artifact': hashlib.sha256(
        b'wrong' if failure == 'artifact' else payload).hexdigest()})

    def git(command, **kwargs):
        args = command[1:]
        if args[0] == 'branch':
            return 'branch' if failure == 'branch' else ''
        if args[0] == 'status':
            return 'dirty' if failure == 'dirty' else ''
        if args[1] == 'HEAD^{tree}':
            return 'combined'
        path = args[1].split(':', 1)[1]
        return 'wrong' if failure and path.endswith(failure) else runner.TOOLS_SUBTREES[path]

    monkeypatch.setattr(runner.subprocess, 'check_output', git)
    if failure:
        with pytest.raises(runner.RegressionError):
            runner.verify_tools_source()
    else:
        runner.verify_tools_source()


@pytest.mark.parametrize('failure', [None, 'reference', 'mechanical', 'tools', 'ruff', 'compatibility'])
def test_tools_gate(monkeypatch, tmp_path, failure):
    suites = runner.load_registry(False, True)['suites']
    monkeypatch.setattr(runner, 'discover_tests', lambda: set())
    monkeypatch.setattr(runner, 'validate_registry', lambda *args: suites)
    monkeypatch.setattr(runner, 'verify_tools_source', lambda: None)
    monkeypatch.setattr(runner, 'probe', lambda exe, role: {'prefix': str(tmp_path / role)})
    monkeypatch.setattr(runner, 'verify_authority', lambda: None)
    monkeypatch.setattr(runner.subprocess, 'check_output', lambda *a, **k: 'head')
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if ((failure == 'reference' and 'docs/interfaces/validate_contracts.py' in command)
                or (failure == 'mechanical' and 'scripts/verify_regression_fixtures.py' in command
                    and command[-2] == 'mechanical')
                or (failure == 'tools' and '--worker' in command and command[-1] == 'tools')
                or (failure == 'ruff' and 'ruff' in command and 'src/mr_robot_tools' in command)
                or (failure == 'compatibility' and 'scripts/check_tools_compatibility.py' in command)):
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(runner.subprocess, 'run', run)
    if failure:
        with pytest.raises(runner.RegressionError):
            runner.run_all('shared', 'mech', 'art', tools=True)
    else:
        runner.run_all('shared', 'mech', 'art', tools=True)
    workers = [c for c in calls if '--worker' in c and c[-1] == 'tools']
    checks = [c for c in calls if 'scripts/check_tools_compatibility.py' in c]
    if failure in ('reference', 'mechanical'):
        assert not workers and not checks
    else:
        assert len(workers) == 1 and workers[0][0] == 'shared' and '--tools' in workers[0]
        assert len(checks) == int(failure not in ('tools', 'ruff'))
        if checks:
            assert checks[0][0] == 'shared'

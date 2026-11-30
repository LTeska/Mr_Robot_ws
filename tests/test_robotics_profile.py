"""Registry and fixture gating tests without importing candidate domain code."""
import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('run_regression', ROOT / 'scripts/run_regression.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def test_robotics_profile_registration():
    base = runner.load_registry(False)
    full = runner.load_registry(True, True)
    assert full['suites'][:-2] == base['suites']
    assert full['suites'][-2] == runner.ROBOTICS_SUITE
    assert full['suites'][-2]['minimum'] == 870


@pytest.mark.parametrize('key', ['component_commit', 'component_tree', 'control_subtree', 'suite'])
def test_changed_profile_rejected(tmp_path, monkeypatch, key):
    data = json.loads(runner.ROBOTICS_REGISTRY.read_text())
    data[key] = 'changed'
    path = tmp_path / 'profile.json'
    path.write_text(json.dumps(data))
    monkeypatch.setattr(runner, 'ROBOTICS_REGISTRY', path)
    with pytest.raises(runner.RegressionError, match='accepted source'):
        runner.load_registry(True, True)


@pytest.mark.parametrize('failure', [None, 'branch', 'dirty', 'subtree'])
def test_source_guard(monkeypatch, failure):
    def git(command, **kwargs):
        args = command[1:]
        if args[0] == 'branch':
            return 'feature/integration' if failure == 'branch' else ''
        if args[0] == 'status':
            return ' M example' if failure == 'dirty' else ''
        if args[1] == 'HEAD^{tree}':
            return 'combined'
        return 'wrong' if failure == 'subtree' else runner.ROBOTICS_SUBTREE

    monkeypatch.setattr(runner.subprocess, 'check_output', git)
    if failure:
        with pytest.raises(runner.RegressionError):
            runner.verify_robotics_source()
    else:
        runner.verify_robotics_source()


@pytest.mark.parametrize('failure', [None, 'mechanical', 'art', 'robotics', 'tools', 'tools compatibility'])
def test_robotics_fixture_gate(monkeypatch, tmp_path, failure):
    suites = runner.load_registry(True, True)['suites']
    monkeypatch.setattr(runner, 'discover_tests', lambda: set())
    monkeypatch.setattr(runner, 'validate_registry', lambda *args: suites)
    monkeypatch.setattr(runner, 'verify_robotics_source', lambda: None)
    monkeypatch.setattr(runner, 'verify_tools_source', lambda: None)
    monkeypatch.setattr(runner, 'probe', lambda exe, role: {'prefix': str(tmp_path / role)})
    monkeypatch.setattr(runner, 'verify_authority', lambda: None)
    monkeypatch.setattr(runner.subprocess, 'check_output', lambda *a, **k: 'head')
    monkeypatch.setenv('ROB_MECH_FIXTURES', '/untrusted/mech')
    monkeypatch.setenv('ROB_ART_FIXTURES', '/untrusted/art')
    monkeypatch.setenv('ROB_TOOL_ARTIFACTS', '/untrusted/tool')
    monkeypatch.setenv('ROB_MECH_POLICY_INPUTS', '/untrusted/policy')
    monkeypatch.setattr(runner, 'read_policy_inputs', lambda path: {})
    monkeypatch.setattr(runner, 'stage_policy_inputs', lambda source, destination: destination)
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs.get('env', {})))
        if 'scripts/verify_regression_fixtures.py' in command and command[-2] == failure:
            raise subprocess.CalledProcessError(1, command)
        if failure == 'tools compatibility' and 'scripts/check_tools_compatibility.py' in command:
            raise subprocess.CalledProcessError(1, command)
        if '--worker' in command and command[-1] == failure:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(runner.subprocess, 'run', run)
    if failure:
        with pytest.raises(runner.RegressionError):
            runner.run_all('shared', 'mech', 'art', robotics=True, tools=True, policy_inputs=tmp_path)
    else:
        runner.run_all('shared', 'mech', 'art', robotics=True, tools=True, policy_inputs=tmp_path)
    workers = [(c, e) for c, e in calls if '--worker' in c and c[-1] == 'robotics']
    compat = [(c, e) for c, e in calls if 'scripts/check_robotics_compatibility.py' in c]
    if failure in {'mechanical', 'art', 'tools', 'tools compatibility'}:
        assert not workers and not compat
    else:
        assert len(workers) == 1
        assert len(compat) == int(failure != 'robotics')
        c, env = workers[0]
        assert c[0] == 'shared' and '--robotics' in c
        assert env['ROB_MECH_FIXTURES'].endswith('/mechanical')
        assert env['ROB_ART_FIXTURES'].endswith('/art')
        assert env['ROB_MECH_FIXTURES'] != '/untrusted/mech'
        assert env['ROB_TOOL_ARTIFACTS'] == str(ROOT / 'src/mr_robot_tools/geometry')
        assert env['ROB_MECH_POLICY_INPUTS'].endswith('/mechanical-policy')
        assert env['ROB_MECH_POLICY_INPUTS'] != '/untrusted/policy'
        if compat:
            assert env == compat[0][1]
        worker_index = calls.index(workers[0])
        assert all(i < worker_index for i, (cmd, _) in enumerate(calls)
                   if 'scripts/verify_regression_fixtures.py' in cmd)
    assert all('ROB_MECH_FIXTURES' not in env and 'ROB_TOOL_ARTIFACTS' not in env
               and 'ROB_MECH_POLICY_INPUTS' not in env for c, env in calls
               if (c, env) not in workers + compat)


def test_b3_requires_tools_profile():
    with pytest.raises(runner.RegressionError, match="requires --tools"):
        runner.load_registry(True)


@pytest.mark.parametrize('case', ['valid', 'missing', 'modified', 'symlink', 'inside'])
def test_mechanical_policy_stage(tmp_path, monkeypatch, case):
    from hashlib import sha256

    source = tmp_path / 'inputs'
    source.mkdir()
    name = 'input.json'
    raw = b'accepted synthetic input'
    monkeypatch.setattr(runner, 'MECHANICAL_POLICY_HASHES', {name: sha256(raw).hexdigest()})
    if case == 'inside':
        monkeypatch.setattr(runner, 'ROOT', tmp_path)
    if case == 'symlink':
        target = tmp_path / 'target'
        target.write_bytes(raw)
        (source / name).symlink_to(target)
    elif case != 'missing':
        (source / name).write_bytes(raw + b'!' if case == 'modified' else raw)
    destination = tmp_path / 'scratch'
    if case == 'valid':
        assert runner.stage_policy_inputs(source, destination) == destination
        assert (destination / name).read_bytes() == raw
        (source / name).write_bytes(b'changed after staging')
        assert runner.read_policy_inputs(destination)[name] == raw
        (destination / name).write_bytes(b'changed during run')
        with pytest.raises(runner.RegressionError, match='artifact mismatch'):
            runner.read_policy_inputs(destination)
    else:
        with pytest.raises(runner.RegressionError):
            runner.stage_policy_inputs(source, destination)
        assert not destination.exists()


@pytest.mark.parametrize('robotics, has_inputs', [(True, False), (False, True)])
def test_mechanical_policy_argument_gate(robotics, has_inputs, tmp_path):
    with pytest.raises(runner.RegressionError, match='requires explicit'):
        runner.run_all('shared', 'mech', 'art', robotics=robotics, tools=robotics,
                       policy_inputs=tmp_path if has_inputs else None)

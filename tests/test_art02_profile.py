"""Offline ART-02 profile and immutable fixture authority checks."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


runner = module('run_regression')
verifier = module('verify_regression_fixtures')


def test_art02_replaces_single_suite():
    baseline = runner.load_registry(True, True)['suites']
    promoted = runner.load_registry(True, True, True)['suites']
    assert len(baseline) == len(promoted) == 6
    assert [s for s in baseline if s['name'] != 'art'] == [s for s in promoted if s['name'] != 'art']
    assert next(s for s in baseline if s['name'] == 'art')['minimum'] == 352
    assert [s for s in promoted if s['name'] == 'art'] == [runner.ART02_SUITE]


def test_art02_requires_complete_profile():
    with pytest.raises(runner.RegressionError, match='complete C.8'):
        runner.load_registry(False, False, True)


def test_art02_exact_identities(monkeypatch):
    nodes = {f'src/mr_robot_art/tests/test_fake.py::test_{i}' for i in range(1093)}
    raw = ('\n'.join(sorted(nodes)) + '\n').encode()
    monkeypatch.setattr(runner, 'ART02_IDENTITIES_SHA256', hashlib.sha256(raw).hexdigest())
    runner.verify_art02_identities(nodes)
    nodes.pop()
    nodes.add('src/mr_robot_art/tests/test_other.py::test_new')
    with pytest.raises(runner.RegressionError, match='exact test identities'):
        runner.verify_art02_identities(nodes)


def test_art02_missing_wheel_rejected(tmp_path, monkeypatch):
    wheel = tmp_path / runner.ART_WHEEL
    info = {'pillow_origin': {'url': wheel.as_uri()}}
    monkeypatch.setattr(runner, 'verify_art_provenance', lambda _: None)
    with pytest.raises(runner.RegressionError, match='wheel bytes'):
        runner.verify_art02_environment('not-executed', info)
    wheel.write_bytes(b'not the approved wheel')
    with pytest.raises(runner.RegressionError, match='wheel bytes'):
        runner.verify_art02_environment('not-executed', info)


@pytest.mark.parametrize('mutation', [None, 'missing', 'extra', 'changed', 'metadata'])
def test_art02_fixture_authority(tmp_path, monkeypatch, mutation):
    def artifact(name):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = name.encode()
        path.write_bytes(data)
        return {'path': name, 'bytes': len(data), 'sha256': verifier.digest(data)}

    sources = [artifact(f'sources/{i}') for i in range(4)]
    cases = [dict(source=sources[i % 4], **{k: artifact(f'{k}/{i}')
             for k in ('plan', 'preview', 'processing', 'workload')}) for i in range(30)]
    manifest = {'fixture_reference_commit': '5f5da075cd8f63937481224544e92f5f5b1aee29',
                'mock_tool': artifact('mock/tool'), 'mock_geometry': artifact('mock/geometry'),
                'sources': sources, 'cases': cases}
    raw = json.dumps(manifest).encode()
    (tmp_path / 'manifest.json').write_bytes(raw)
    monkeypatch.setattr(verifier, 'ART02_HASH', verifier.digest(raw))
    if mutation is None:
        verifier.verify_art02(tmp_path)
        return
    target = tmp_path / 'workload/0'
    if mutation == 'missing':
        target.unlink()
    elif mutation == 'extra':
        (tmp_path / 'extra').touch()
    elif mutation == 'changed':
        target.write_bytes(b'modified')
    else:
        manifest['fixture_reference_commit'] = 'b381cdb060bdb3e8433f99e9b53d64ea2aa78a50'
        (tmp_path / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(verifier.FixtureError):
        verifier.verify_art02(tmp_path)

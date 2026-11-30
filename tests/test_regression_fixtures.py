"""Independent verifier tests with synthetic manifests; no mechanical dependency."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "verify_regression_fixtures", ROOT / "scripts/verify_regression_fixtures.py")
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)


@pytest.fixture(params=["mechanical", "art"])
def bundle(tmp_path, monkeypatch, request):
    kind = request.param
    root = tmp_path / kind
    root.mkdir()

    def artifact(name):
        data = name.encode()
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {"path": name, "sha256": verifier.digest(data), "bytes": len(data)}

    if kind == "mechanical":
        refs = [artifact(f"case-{i}.{suffix}") for i in range(50)
                for suffix in ("kinematics.json", "properties.json", "sdf")]
        manifest = "SHA256SUMS"
        raw = "".join(f"{r['sha256']}  {r['path']}\n" for r in refs).encode()
        monkeypatch.setattr(verifier, "MECHANICAL_HASH", verifier.digest(raw))
        verify = verifier.verify_mechanical
    else:
        refs = [artifact(f"sources/{i}") for i in range(5)]
        cases = [{"source": refs[i % 5], "plan": artifact(f"plans/{i}.json"),
                  "preview": artifact(f"previews/{i}.svg")} for i in range(20)]
        raw = json.dumps({"mock_tool": artifact("mock/tool"),
                          "mock_geometry": artifact("mock/geometry"), "cases": cases}).encode()
        manifest = "manifest.json"
        monkeypatch.setattr(verifier, "ART_HASH", verifier.digest(raw))
        verify = verifier.verify_art
    (root / manifest).write_bytes(raw)
    return root, manifest, refs[0]["path"], verify


def test_exact_bundle(bundle):
    root, _, _, verify = bundle
    verify(root)


@pytest.mark.parametrize("mutation", ["modified", "missing", "extra", "manifest", "symlink",
                                      "directory_symlink", "replaced_manifest"])
def test_reject_mutation(bundle, tmp_path, mutation):
    root, manifest, name, verify = bundle
    path = root / name
    if mutation == "modified":
        path.write_bytes(b"wrong")
    elif mutation == "missing":
        path.unlink()
    elif mutation == "extra":
        (root / "extra").touch()
    elif mutation in {"manifest", "replaced_manifest"}:
        if mutation == "replaced_manifest":
            # A newly generated checksum for changed content cannot replace authority.
            old = verifier.digest(path.read_bytes()).encode()
            path.write_bytes(b"changed")
            new = verifier.digest(path.read_bytes()).encode()
            mf = root / manifest
            mf.write_bytes(mf.read_bytes().replace(old, new))
        else:
            (root / manifest).write_bytes(b"corrupt")
    elif mutation == "symlink":
        external = tmp_path / "external"
        external.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(external)
    else:
        (root / "extra-dir").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(verifier.FixtureError):
        verify(root)


def test_root_symlink(bundle, tmp_path):
    root, _, _, verify = bundle
    alias = tmp_path / "alias"
    alias.symlink_to(root, target_is_directory=True)
    with pytest.raises(verifier.FixtureError):
        verify(alias)

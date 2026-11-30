"""Portable fixture bundle verification, independent of live simulation."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest
from mr_robot_interfaces import Validator, canonical_bytes, strict_loads, verify_artifact
from mr_robot_interfaces.validation import GEOMETRY_PATH

from mr_robot_art import APPROVED_GEOMETRY_HASH
from mr_robot_art.handoff import generate_bundle, planned_svg

ROOT = Path(__file__).resolve().parents[3]
DIMS = {"miniature": (.15, .15), "small": (.4, .3), "standard": (.8, .6),
        "large": (1.2, 1.0), "masterwork": (2., 1.5)}
CASES = [(p, o, k) for p in DIMS for o in ("landscape", "portrait")
         for k in ("raster", "lettering")]


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    root = tmp_path_factory.mktemp("art-handoff") / "bundle"
    return root, generate_bundle(ROOT, root), Validator(ROOT)


@pytest.mark.parametrize("preset,orientation,kind", CASES)
def test_exported_case(bundle, preset, orientation, kind):
    root, manifest, validator = bundle
    entry = next(e for e in manifest["cases"] if e["case"] == f"{preset}-{orientation}-{kind}")
    plan_file = verify_artifact(root, entry["plan"])
    plan = strict_loads(plan_file.read_bytes())
    validator.validate_v1_request(plan)
    assert plan_file.read_bytes() == canonical_bytes(plan)
    assert entry["plan_id"] == plan["plan_id"]
    assert entry["source"] == plan["source"]
    verify_artifact(root, plan["source"])
    w, h = DIMS[preset]
    if orientation == "portrait":
        w, h = h, w
    assert (plan["canvas"]["width_m"], plan["canvas"]["height_m"]) == (w, h)
    assert plan["source_kind"] == kind
    assert ("image_mapping" in plan) == (kind == "raster")
    assert entry["stroke_count"] == len(plan["strokes"])
    assert entry["point_count"] == sum(len(s["points"]) for s in plan["strokes"])
    assert [s["stroke_id"] for s in plan["strokes"]] == [
        f"stroke-{i:06d}" for i in range(1, len(plan["strokes"]) + 1)]
    preview_file = verify_artifact(root, entry["preview"])
    assert preview_file.read_bytes() == planned_svg(plan)
    svg = ET.fromstring(preview_file.read_bytes())
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert "NOT EXECUTED" in " ".join(svg.itertext())
    paths = svg.findall(".//s:polyline", ns)
    assert len(paths) == len(plan["strokes"])
    scale = 600 / max(w, h)
    for path, stroke in zip(paths, plan["strokes"]):
        vertices = [tuple(map(float, p.split(","))) for p in path.attrib["points"].split()]
        assert len(vertices) == len(stroke["points"])
        for (x, y), point in zip(vertices, stroke["points"]):
            assert x == pytest.approx(16 + (point["u_m"] + w / 2) * scale, abs=1e-8)
            assert y == pytest.approx(32 + (h / 2 - point["v_m"]) * scale, abs=1e-8)


def test_manifest_inventory(bundle):
    root, manifest, validator = bundle
    assert len(manifest["cases"]) == 20
    assert len({e["plan_id"] for e in manifest["cases"]}) == 20
    assert len({e["source"]["path"] for e in manifest["cases"]}) == 5
    assert sha256((ROOT / GEOMETRY_PATH).read_bytes()).hexdigest() == APPROVED_GEOMETRY_HASH
    assert manifest["geometry_sha256"] == APPROVED_GEOMETRY_HASH
    tool = strict_loads(verify_artifact(root, manifest["mock_tool"]).read_bytes())
    validator.validate(tool)
    assert tool["geometry"] == manifest["mock_geometry"]
    verify_artifact(root, tool["geometry"])
    expected = {"manifest.json", manifest["mock_tool"]["path"], manifest["mock_geometry"]["path"]}
    for entry in manifest["cases"]:
        expected.update(entry[k]["path"] for k in ("source", "plan", "preview"))
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} == expected
    assert (root / "manifest.json").read_bytes() == canonical_bytes(manifest)


def test_cross_process_bundle_reproducibility(bundle, tmp_path):
    root, _, _ = bundle
    other = tmp_path / "second"
    env = dict(os.environ, PYTHONHASHSEED="8675309",
               PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in
                                          ("src/mr_robot_art", "src/mr_robot_interfaces")))
    subprocess.run([sys.executable, "-m", "mr_robot_art.handoff", "--repo-root", str(ROOT),
                    "--output", str(other)], env=env, check=True, capture_output=True)
    def files(directory):
        return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*")
                if p.is_file()}
    assert files(root) == files(other)


def test_refuse_existing_destination(bundle):
    root, manifest, _ = bundle
    with pytest.raises(FileExistsError):
        generate_bundle(ROOT, root)
    assert (root / "manifest.json").read_bytes() == canonical_bytes(manifest)


def test_no_completion_manifest_on_failure(tmp_path, monkeypatch):
    from mr_robot_art import handoff
    def fail(**kwargs):
        raise RuntimeError("synthetic technical failure")
    monkeypatch.setattr(handoff, "build_art_plan", fail)
    output = tmp_path / "failed"
    with pytest.raises(RuntimeError, match="synthetic technical failure"):
        generate_bundle(ROOT, output)
    assert output.is_dir()
    assert not (output / "manifest.json").exists()

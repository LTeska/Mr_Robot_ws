"""Generate ART-02D trusted synthetic planning evidence, never executed marks."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image
from mr_robot_interfaces import Validator, canonical_bytes, strict_loads, verify_artifact

from .handoff import ORIENTATIONS, PRESETS, _artifact, planned_svg
from .image_planning import build_image_art_plan
from .plans import APPROVED_GEOMETRY_HASH, SourceApproval
from .simplification import Simplification
from .workload import WORKLOAD_VERSION, measure_image_plan

BUNDLE_VERSION = "art-02d-local-evidence-0.1.0"
# Each pattern is original, synthetic and asymmetric or contains a hole.
PATTERNS = (
    ("alpha-oriented.png", "PNG", 6, ("1111100000", "1000000000", "1000000000",
      "1111000000", "1000000010", "1000000111", "0000000010", "0000000000")),
    ("nested-oriented.jpg", "JPEG", 8, ("1111111111", "1000000001", "1000000001",
      "1001110001", "1001110001", "1000000001", "1000000001", "1111111111")),
    ("boundary.png", "PNG", 1, ("1111111111", "1000000001", "1011000101",
      "1000100001", "1000011001", "1000000001", "1000000001", "1111111111")),
    ("asymmetric-mirror.jpg", "JPEG", 2, ("1111100000", "1000000000", "1000000000",
      "1111000000", "1000000010", "1000000111", "0000000010", "0000000000")),
)
MODES = (("disabled", None), ("exact", Simplification()),
         ("bounded", Simplification("bounded", 0.02)))


def _encode(fmt, orientation, rows) -> bytes:
    size = (len(rows[0]), len(rows))
    if fmt == "PNG":
        image = Image.new("RGBA", size)
        image.putdata([(0, 0, 0, 255 if p == "1" else 0) for row in rows for p in row])
    else:
        image = Image.new("RGB", size)
        image.putdata([(0, 0, 0) if p == "1" else (255, 255, 255)
                       for row in rows for p in row])
    exif = Image.Exif()
    exif[274] = orientation
    stream = BytesIO()
    if fmt == "PNG":
        image.save(stream, format=fmt, exif=exif, compress_level=9)
    else:
        image.save(stream, format=fmt, exif=exif, quality=95, subsampling=0,
                   optimize=False, progressive=False)
    return stream.getvalue()


def generate_bundle(repo_root: Path, output: Path) -> dict:
    """Create 30 cases (five presets, two orientations, three modes).

    Source encodings and metrics are reproducible in a fixed decoder/encoder
    environment. The completion manifest is written last; never overwrite.
    """
    validator = Validator(repo_root)
    fixtures = strict_loads((repo_root / "docs/interfaces/fixtures/valid-records.json").read_bytes())
    tool = next(record for record in fixtures if record["kind"] == "tool_definition")
    output.mkdir(parents=True, exist_ok=False)
    tool["geometry"] = _artifact(output, "mock/tool-placeholder.json", canonical_bytes({
        "purpose": "ART-02D synthetic compatibility fixture; no physical geometry",
    }))
    validator.validate(tool)
    tool_ref = _artifact(output, "mock/tool-definition.json", canonical_bytes(tool))
    sources = [_artifact(output, "sources/" + name, _encode(fmt, orientation, rows))
               for name, fmt, orientation, rows in PATTERNS]
    entries = []
    for i, preset in enumerate(PRESETS):
        for j, orientation in enumerate(ORIENTATIONS):
            ref = sources[(2*i+j) % len(sources)]
            approval = SourceApproval(ref["path"], ref["sha256"], ref["bytes"], "raster", True)
            group = f"{preset}-{orientation}"
            for mode, policy in MODES:
                case = f"{group}-{mode}"
                result = build_image_art_plan(
                    validator=validator, bundle_root=output, approval=approval,
                    episode_id="EP-art02-" + group, canvas_id="canvas-" + group,
                    canvas_preset=preset, orientation=orientation,
                    geometry_hash=APPROVED_GEOMETRY_HASH, tool_definition=tool,
                    medium_id="black_ink", speed_m_s=.05, threshold=128, simplification=policy,
                )
                plan = result.art_plan
                metrics = measure_image_plan(validator=validator, bundle_root=output,
                                             approval=approval, result=result, tool_definition=tool)
                entries.append({
                    "case": case, "preset": preset, "orientation": orientation, "mode": mode,
                    "plan_id": plan["plan_id"], "source": ref,
                    "plan": _artifact(output, f"plans/{case}.json", canonical_bytes(plan)),
                    "processing": _artifact(output, f"processing/{case}.json",
                                            canonical_bytes(result.processing)),
                    "workload": _artifact(output, f"workload/{case}.json", canonical_bytes(metrics)),
                    "preview": _artifact(output, f"previews/{case}.svg", planned_svg(plan)),
                })
    manifest = {
        "format": BUNDLE_VERSION, "workload_policy": WORKLOAD_VERSION,
        "interchange_version": "1.0.0", "geometry_sha256": APPROVED_GEOMETRY_HASH,
        "architecture_baseline": "85f903ad0a9d2814da6cafd03f0f29ff253e9c24",
        "fixture_reference_commit": "5f5da075cd8f63937481224544e92f5f5b1aee29",
        "scope": "trusted synthetic planning only; no execution or publication approval",
        "source_provenance": "original ART-02D synthetic patterns; no external assets",
        "approval_scope": "trusted local synthetic test authorization only; no rights audit",
        "mock_tool": tool_ref, "mock_geometry": tool["geometry"],
        "sources": sources, "cases": entries,
    }
    for ref in (tool_ref, tool["geometry"], *sources):
        verify_artifact(output, ref)
    for entry in entries:
        for key in ("source", "plan", "processing", "workload", "preview"):
            verify_artifact(output, entry[key])
    _artifact(output, "manifest.json", canonical_bytes(manifest))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = generate_bundle(args.repo_root.resolve(), args.output.resolve())
    print(f'Generated {len(manifest["cases"])} validated image workload fixtures: {args.output}')


if __name__ == "__main__":
    main()

"""Generate small, synthetic ART-01F fixture bundles; never execute artwork."""
import argparse
from hashlib import sha256
from pathlib import Path

from mr_robot_interfaces import Validator, canonical_bytes, strict_loads, verify_artifact

from .plans import APPROVED_GEOMETRY_HASH, ASSEMBLY_VERSION, SourceApproval, build_art_plan

# Original synthetic test patterns, not imported artwork or fonts.
SOURCES = {
    "asymmetric.raster": b"111111000\n100000000\n100000000\n111100000\n100000000\n100000010\n100000111\n000000010\n",
    "nested.raster": b"111111111\n100000001\n100000001\n100111001\n100111001\n100000001\n100000001\n111111111\n",
    "boundary.raster": b"111111111111\n100000000001\n101100000101\n100010001001\n100001110001\n100000000001\n111111111111\n",
    "message.txt": b"MR ROBOT!\nV1",
    "alphabet.txt": b"ABCDEFGHIJKLMNOPQRSTUVWXYZ\n0123456789\n.,!?-:'",
}
PRESETS = ("miniature", "small", "standard", "large", "masterwork")
ORIENTATIONS = ("landscape", "portrait")


def _artifact(root: Path, relative: str, data: bytes) -> dict:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    return {"path": relative, "sha256": sha256(data).hexdigest(), "bytes": len(data)}


def planned_svg(plan: dict) -> bytes:
    """Render only intended contact polylines; no connecting travel or repair."""
    w, h = plan["canvas"]["width_m"], plan["canvas"]["height_m"]
    scale = 600 / max(w, h)
    cw, ch = w * scale, h * scale
    width, height = cw + 32, ch + 58
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.9g}" height="{height:.9g}" '
        f'viewBox="0 0 {width:.9g} {height:.9g}">',
        '<title>Planned artwork only - not executed contact</title>',
        f'<rect width="{width:.9g}" height="{height:.9g}" fill="white"/>',
        '<text x="16" y="20" font-family="sans-serif" font-size="12">'
        'PLANNED ONLY - NOT EXECUTED</text>',
        f'<rect x="16" y="32" width="{cw:.12g}" height="{ch:.12g}" '
        'fill="none" stroke="#999"/>',
        '<g fill="none" stroke="#111" stroke-width="1.1" stroke-linejoin="round" '
        'stroke-linecap="round">',
    ]
    for stroke in plan["strokes"]:
        points = " ".join(
            f'{16 + (p["u_m"] + w / 2) * scale:.12g},'
            f'{32 + (h / 2 - p["v_m"]) * scale:.12g}' for p in stroke["points"]
        )
        lines.append(f'<polyline points="{points}"/>')
    lines.extend(["</g>", f'<text x="16" y="{ch + 49:.9g}" font-family="sans-serif" '
                  f'font-size="10">{w:g} x {h:g} m | display line width only</text>', "</svg>"])
    return ("\n".join(lines) + "\n").encode("utf-8")


def generate_bundle(repo_root: Path, output: Path) -> dict:
    """Create a new fixture directory; existing destinations are never overwritten.

    The final manifest is written only after all plans and artifacts validate.
    A failed run can leave an incomplete directory without a completion manifest.
    This is a local evidence format, not a new interchange record kind.
    """
    validator = Validator(repo_root)
    fixtures = strict_loads((repo_root / "docs/interfaces/fixtures/valid-records.json").read_bytes())
    tool = next(r for r in fixtures if r["kind"] == "tool_definition")
    output.mkdir(parents=True, exist_ok=False)
    # Replace the shared fixture's deliberately fake artifact reference with a
    # real, explicitly nonphysical placeholder. Do not claim it is tool geometry.
    tool["geometry"] = _artifact(output, "mock/tool-placeholder.json", canonical_bytes({
        "purpose": "ART-01F synthetic compatibility fixture; no physical geometry",
    }))
    validator.validate(tool)
    tool_ref = _artifact(output, "mock/tool-definition.json", canonical_bytes(tool))
    sources = {name: _artifact(output, "sources/" + name, data)
               for name, data in SOURCES.items()}
    entries = []
    for i, preset in enumerate(PRESETS):
        for orientation in ORIENTATIONS:
            for kind, name in (("raster", ("asymmetric.raster", "nested.raster",
                                         "boundary.raster")[i % 3]),
                               ("lettering", ("message.txt", "alphabet.txt")[i % 2])):
                case = f"{preset}-{orientation}-{kind}"
                ref = sources[name]
                approval = SourceApproval(ref["path"], ref["sha256"], ref["bytes"], kind, True)
                plan = build_art_plan(
                    validator=validator, bundle_root=output, approval=approval,
                    episode_id="EP-art-fixture-" + case, canvas_id="canvas-" + case,
                    canvas_preset=preset, orientation=orientation,
                    geometry_hash=APPROVED_GEOMETRY_HASH, tool_definition=tool,
                    medium_id="black_ink", speed_m_s=0.05,
                )
                validator.validate_v1_request(plan)
                verify_artifact(output, plan["source"])
                entries.append({
                    "case": case, "preset": preset, "orientation": orientation,
                    "source_kind": kind, "plan_id": plan["plan_id"], "canvas": plan["canvas"],
                    "source": ref, "plan": _artifact(output, f"plans/{case}.json", canonical_bytes(plan)),
                    "preview": _artifact(output, f"previews/{case}.svg", planned_svg(plan)),
                    "stroke_count": len(plan["strokes"]),
                    "point_count": sum(len(s["points"]) for s in plan["strokes"]),
                })
    manifest = {
        "format": "art-01f-local-evidence-0.1.0", "interchange_version": "1.0.0",
        "assembly_version": ASSEMBLY_VERSION, "geometry_sha256": APPROVED_GEOMETRY_HASH,
        "architecture_baseline": "a75ab390bab622e88eb7ee60ede38345c8386263",
        "fixture_reference_commit": "1986a52e8c72a870e68bb9f08816da96d294ca07",
        "scope": "synthetic planning only; not execution or publication approval",
        "source_provenance": "original ART-01F synthetic test patterns and project lettering",
        "approval_scope": "trusted synthetic test authorization only; no rights audit",
        "mock_tool": tool_ref, "mock_geometry": tool["geometry"], "cases": entries,
    }
    for ref in (tool_ref, tool["geometry"], *sources.values()):
        verify_artifact(output, ref)
    for entry in entries:
        for key in ("plan", "preview", "source"):
            verify_artifact(output, entry[key])
    _artifact(output, "manifest.json", canonical_bytes(manifest))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = generate_bundle(args.repo_root.resolve(), args.output.resolve())
    print(f'Generated {len(manifest["cases"])} validated planning fixtures: {args.output}')


if __name__ == "__main__":
    main()

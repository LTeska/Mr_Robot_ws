"""ART-02C geometric certificates and encoded-plan integration regression."""
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import math

import pytest
from PIL import Image

from mr_robot_art.contours import RasterContours, plan_binary_contours
from mr_robot_art.image_planning import build_image_art_plan
from mr_robot_art.mapping import PixelCenterMapping
from mr_robot_art.plans import SourceApproval
from mr_robot_art import simplification as s
from mr_robot_interfaces import ContractError, canonical_bytes
from test_image_planning import image_request_args as image_request_args
from test_image_planning import validator as validator


def area(loop):
    return sum(a[0]*b[1]-a[1]*b[0] for a, b in zip(loop, loop[1:]))


def inside(point, loop):
    # Independent even/odd ray-crossing test, on exactly representable grids.
    x, y = point
    crossings = sum((a[1] > y) != (b[1] > y) and
                    x < a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1])
                    for a, b in zip(loop, loop[1:]))
    return bool(crossings % 2)


def segment_distance(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    t = max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)


def independent_intersection(a, b, c, d):
    # Parametric segment intersection, independent of orientation predicates.
    x, y = b[0]-a[0], b[1]-a[1]
    u, v = d[0]-c[0], d[1]-c[1]
    p, q = c[0]-a[0], c[1]-a[1]
    determinant = x*v-y*u
    if determinant:
        t, z = (p*v-q*u)/determinant, (p*y-q*x)/determinant
        return 0 <= t <= 1 and 0 <= z <= 1
    if p*y-q*x:
        return False
    k = 0 if x else 1
    return max(min(a[k], b[k]), min(c[k], d[k])) <= min(max(a[k], b[k]), max(c[k], d[k]))


def assert_topology(before, after):
    assert len(before) == len(after)
    edges = []
    for index, (old, new) in enumerate(zip(before, after)):
        assert new[0] == old[0] == new[-1]
        assert len(set(new[:-1])) == len(new)-1 >= 3
        assert area(old)*area(new) > 0
        assert [p for p in old[:-1] if p in new[:-1]] == list(new[:-1])
        for j, (a, b) in enumerate(zip(new, new[1:])):
            for k, edge_index, c, d in edges:
                if k == index and (j-edge_index == 1 or (edge_index == 0 and j == len(new)-2)):
                    continue
                assert not independent_intersection(a, b, c, d)
            edges.append((index, j, a, b))
    for i in range(len(before)):
        for j in range(len(before)):
            if i != j:
                assert inside(before[i][0], before[j]) == inside(after[i][0], after[j])


@pytest.mark.parametrize("bits", range(1, 512))
def test_all_small_masks(bits):
    data = f"{bits:09b}"
    rows = tuple(data[i:i+3] for i in range(0, 9, 3))
    original = plan_binary_contours(rows, .375, .375)
    for policy in (s.Simplification(), s.Simplification("bounded", .08)):
        paths, evidence = s._simplify(original, policy)
        assert_topology(original.strokes, paths)
        assert evidence["output_point_count"] == sum(map(len, paths))
        assert evidence["original_point_count"] == sum(map(len, original.strokes))
        f = evidence["max_deviation_squared_m2"]
        distance = math.sqrt(Fraction(int(f["numerator"]), int(f["denominator"])))
        assert distance <= policy.tolerance_m
        # Sample both directions on each path, including every source vertex.
        for old, new in zip(original.strokes, paths):
            for src, dst in ((old, new), (new, old)):
                for a, b in zip(src, src[1:]):
                    for t in (0, .25, .5, .75, 1):
                        p = tuple(x+(y-x)*t for x, y in zip(a, b))
                        assert min(segment_distance(p, x, y) for x, y in zip(dst, dst[1:])) <= distance+1e-15


def test_exact_removes_only_redundant_points():
    original = plan_binary_contours(("11111111",)*6, .5, .375)
    paths, evidence = s._simplify(original, s.Simplification())
    assert len(paths[0]) == 9
    assert evidence["output_point_count"] < evidence["original_point_count"]
    assert evidence["max_deviation_upper_bound_m"] == 0
    assert_topology(original.strokes, paths)


def test_near_collinear_not_exact():
    assert s._exact([(0,0), (2,1), (4,0), (4,4), (0,4)]) == [
        (0,0), (2,1), (4,0), (4,4), (0,4)]


@pytest.mark.parametrize("edge,blocked", [(((0,0), (-1,-1)), False),
    (((0,0), (3,1)), True), (((1,1), (2,1)), True), (((-1,1), (5,1)), True),
    (((-2,-2), (-1,-1)), False), (((4,0), (5,0)), False),
    (((2,2), (2,3)), True), (((1,0), (3,0)), True)])
def test_swept_triangle_predicates(edge, blocked):
    assert s._blocks((0,0), (2,2), (4,0), *edge) is blocked


def test_nested_contours_preserve_winding_and_nesting():
    rows = ("1111111", "1000001", "1011101", "1010101", "1011101", "1000001", "1111111")
    original = plan_binary_contours(rows, .875, .875)
    paths, _ = s._simplify(original, s.Simplification("bounded", .5))
    assert_topology(original.strokes, paths)


@pytest.mark.parametrize("limit,status", [("MAX_APPROX_EDGES", "edge_limit"),
                                         ("MAX_EDGE_CHECKS", "check_limit")])
def test_budget_fallback(monkeypatch, limit, status):
    original = plan_binary_contours(("11111",)*5, .625, .625)
    exact, _ = s._simplify(original, s.Simplification())
    monkeypatch.setattr(s, limit, 0)
    paths, evidence = s._simplify(original, s.Simplification("bounded", 1))
    assert paths == exact
    assert evidence["approximation_status"] == status
    assert evidence["approximate_vertices_removed"] == 0


@pytest.mark.parametrize("mode,tolerance", [("bad",0), (None,0), ("exact",.01),
    ("bounded",True), ("bounded",float("nan")), ("bounded",float("inf")),
    ("bounded",-1), ("bounded",3), ("bounded",".1")])
def test_invalid_policy(mode, tolerance):
    with pytest.raises(ContractError) as exc:
        s.Simplification(mode,tolerance)
    assert exc.value.code == "INVALID_INPUT"


def test_exact_distance_at_threshold():
    assert s._distance2((0,0), (2,1), (4,0)) == 1
    assert s._distance2((0,0), (-1,2), (4,0)) == 5
    assert s._distance2((0,0), (5,2), (4,0)) == 5


def test_exact_represented_deviation_and_no_accumulation():
    loop = ((0.,0.), (1.,1.), (2.,0.), (3.,1.), (4.,0.), (4.,-2.), (0.,-2.), (0.,0.))
    original = RasterContours(PixelCenterMapping(1,1,10,10), (loop,))
    paths, evidence = s._simplify(original, s.Simplification("bounded",1))
    assert evidence["approximate_vertices_removed"] >= 1
    assert_topology(original.strokes, paths)
    for p in loop:
        assert min(segment_distance(p,a,b) for a,b in zip(paths[0],paths[0][1:])) <= 1


def test_plan_integration(request_args):
    image = Image.new("RGB", (8,6), (0,0,0))
    buf = BytesIO()
    image.save(buf, "PNG")
    data = buf.getvalue()
    (request_args["bundle_root"]/"solid.png").write_bytes(data)
    request_args["approval"] = SourceApproval("solid.png",sha256(data).hexdigest(),len(data),"raster",True)
    base = build_image_art_plan(**request_args)
    assert base.art_plan["planner_version"] == "encoded-image-contour-0.1.0"
    assert "simplification" not in base.processing
    assert canonical_bytes(base.art_plan) == canonical_bytes(build_image_art_plan(
        **request_args, simplification=None).art_plan)
    for config in (s.Simplification(), s.Simplification("bounded",.02)):
        plan = build_image_art_plan(**request_args, simplification=config)
        request_args["validator"].validate_v1_request(plan.art_plan)
        assert plan.art_plan["planner_version"] == "encoded-image-contour-0.2.0"
        assert plan.art_plan["image_mapping"] == base.art_plan["image_mapping"]
        assert plan.art_plan["source"] == base.art_plan["source"]
        assert plan.art_plan["plan_id"] != base.art_plan["plan_id"]
        assert plan.processing["simplification"]["output_point_count"] < sum(
            len(stroke["points"]) for stroke in base.art_plan["strokes"])
        again = build_image_art_plan(**request_args,simplification=config)
        assert canonical_bytes(plan.art_plan) == canonical_bytes(again.art_plan)
        assert canonical_bytes(plan.processing) == canonical_bytes(again.processing)
        proc = dict(plan.processing)
        record = dict(plan.art_plan)
        proc.pop("plan_id")
        plan_id = record.pop("plan_id")
        assert plan_id == "plan-"+sha256(canonical_bytes({"processing":proc,
            "record":record,"tool_definition":request_args["tool_definition"]})).hexdigest()


def test_invalid_request_policy(request_args):
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args,simplification={})
    assert exc.value.code == "INVALID_INPUT"


def test_actual_edge_limit():
    rows = tuple("".join(str((i+j)%2) for i in range(34)) for j in range(34))
    original = plan_binary_contours(rows, .5, .5)
    paths, evidence = s._simplify(original, s.Simplification("bounded",.01))
    assert paths == original.strokes
    assert evidence["approximation_status"] == "edge_limit"
    assert evidence["edge_checks"] == 0


def test_contained_boundary_blocks_removal():
    outer = ((0.,0.), (2.,2.), (4.,0.), (4.,-2.), (0.,-2.), (0.,0.))
    inner = ((1.5,.5), (2.,1.), (2.5,.5), (1.5,.5))
    original = RasterContours(PixelCenterMapping(1,1,10,10), (outer,inner))
    paths, evidence = s._simplify(original, s.Simplification("bounded",2))
    assert evidence["topology_rejections"] > 0
    assert_topology(original.strokes, paths)


def test_config_identity_when_geometry_unchanged(request_args):
    a = build_image_art_plan(**request_args, simplification=s.Simplification())
    b = build_image_art_plan(**request_args, simplification=s.Simplification("bounded",0))
    assert a.art_plan["strokes"] == b.art_plan["strokes"]
    assert a.art_plan["plan_id"] != b.art_plan["plan_id"]


def test_technical_simplification_failure(request_args, monkeypatch):
    from mr_robot_art import image_planning
    def fail(*args):
        raise RuntimeError("injected")
    monkeypatch.setattr(image_planning, "_simplify", fail)
    with pytest.raises(ContractError) as exc:
        build_image_art_plan(**request_args, simplification=s.Simplification())
    assert exc.value.code == "INTERNAL"

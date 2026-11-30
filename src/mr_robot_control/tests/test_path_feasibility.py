"""Offline mapping, indexed IK and evidence boundary regressions."""
from math import cos, dist, radians, sin
import os
from pathlib import Path
import shutil

import pytest

from mr_robot_control.kinematics import forward
from mr_robot_control.path_feasibility import (
    load_canvas, load_review_stroke, targets, assess, Target,
)
from mr_robot_control.transforms import Pose

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope='session')
def mech():
    return Path(os.environ['ROB_MECH_FIXTURES'])


@pytest.fixture(scope='session')
def art():
    return Path(os.environ['ROB_ART_FIXTURES'])


@pytest.fixture(scope='session')
def canvas(mech):
    return load_canvas(ROOT, mech, 'small-landscape-90.kinematics.json')


@pytest.mark.parametrize('tilt', [0, 30, 45, 60, 90])
@pytest.mark.parametrize('orientation', ['landscape', 'portrait'])
def test_mapping(mech, tilt, orientation):
    c = load_canvas(ROOT, mech, f'small-{orientation}-{tilt:02d}.kinematics.json')
    w, h = (.4, .3) if orientation == 'landscape' else (.3, .4)
    assert (c.width_m, c.height_m) == (w, h)
    u, v = w/2, h/2
    p = targets(c, ((u, v), (-u, -v)), spacing_m=.03)
    surface = next(t for t in p if t.phase == 'contact').pose
    th = radians(tilt)
    # Independent ICD-001 oracle: study C + u U - v V, then world transform.
    expected = (5.6+u, 4.35-1.7+v*cos(th), 1+.45*sin(th)-v*sin(th))
    assert surface.p == pytest.approx(expected, abs=1e-12, rel=0)
    assert tuple(row[0] for row in surface.r) == pytest.approx(
        (0., -sin(th), -cos(th)), abs=1e-12, rel=0)
    assert tuple(row[1] for row in surface.r) == pytest.approx((1., 0., 0.), abs=1e-12)
    assert dist(p[0].pose.p, surface.p) == pytest.approx(.05)
    assert all(dist(a.pose.p, b.pose.p) <= .03+1e-12 for a, b in zip(p, p[1:]))
    assert p[0].phase == 'approach' and p[-1].phase == 'retract'
    assert dist(p[-1].pose.p, [t.pose.p for t in p if t.phase == 'contact'][-1]) == (
        pytest.approx(.05))


@pytest.mark.parametrize('points', [(), ((0, 0),), ((0, 0), (0, 0)),
                                    ((0, 0), (.201, 0)), ((0, 0), (0, -.151)),
                                    ((0, 0), (float('nan'), 0)), ((0, 0), (True, 0)),
                                    ((0, 0), (0, 0, 0))])
def test_bad_points(canvas, points):
    with pytest.raises(ValueError):
        targets(canvas, points)


@pytest.mark.parametrize('spacing,lift', [(0, .05), (-1, .05), (1e-20, .05),
                                         (.01, 0), (.01, float('inf')), (.01, -1)])
def test_bad_sampling(canvas, spacing, lift):
    with pytest.raises(ValueError):
        targets(canvas, ((0, 0), (.1, 0)), spacing_m=spacing, lift_m=lift)


@pytest.mark.parametrize('indices', [(), (0, 0), (1.31,), (-1.31,), (float('nan'),),
                                    (True,), tuple(range(33))])
def test_bad_indices(canvas, indices):
    with pytest.raises(ValueError):
        assess(canvas, targets(canvas, ((0, 0), (.1, 0))), indices, reference=(0.,)*7)


@pytest.mark.parametrize('step', [0, -1, float('nan'), 4])
def test_bad_step(canvas, step):
    with pytest.raises(ValueError):
        assess(canvas, targets(canvas, ((0, 0), (.1, 0))), (0,), reference=(0.,)*7,
               max_joint_step_rad=step)


def test_preserve_vertices_and_order(canvas):
    points = ((-.1, .02), (.03, .04), (.03, -.04), (-.1, .02))
    path = targets(canvas, points)
    surface = [canvas.pose.inverse() @ t.pose for t in path if t.phase == 'contact']
    cursor = 0
    for u, v in points:
        cursor = next(i+1 for i in range(cursor, len(surface))
                      if dist(surface[i].p, (u, v, 0.)) < 1e-12)
    assert cursor == len(surface)


def test_fixed_index_selection(canvas):
    path = targets(canvas, ((-.05, 0), (.05, 0)))
    result = assess(canvas, path, (0., -.65, .65), reference=(.5, 0., 0., 0., 0., 0., 0.))
    assert result.status == 'OFFLINE_SAMPLED_ONLY'
    assert [a.carriage_m for a in result.attempts] == [.65, 0., -.65]
    assert result.selected is result.attempts[0]
    for a in result.attempts:
        assert a.failure is None and a.failed_index is None
        assert len(a.samples) == len(path)
        for sample, target in zip(a.samples, path):
            assert sample.target == target
            assert sample.coordinates[0] == a.carriage_m
            assert canvas.model.validate(sample.coordinates) == sample.coordinates
            actual = forward(canvas.model, sample.coordinates)['nominal_tool_tip']
            assert actual.p == pytest.approx(target.pose.p, abs=1e-9, rel=0)
            for row, expected in zip(actual.r, target.pose.r):
                assert row == pytest.approx(expected, abs=1e-9, rel=0)
        for x, y in zip(a.samples, a.samples[1:]):
            assert max(abs(j-k) for j, k in zip(x.coordinates[1:], y.coordinates[1:])) <= .15
    assert assess(canvas, path, (.65, -.65, 0.),
                  reference=(.5, 0., 0., 0., 0., 0., 0.)) == result


def test_partial_and_unreachable(canvas):
    path = targets(canvas, ((0, 0), (.1, 0)))
    bad = Target('contact', Pose((100., 100., 100.)))
    report = assess(canvas, (path[0], bad), (0.,), reference=(0.,)*7)
    assert report.selected is None
    a = report.attempts[0]
    assert a.failure == 'OUTSIDE_REACH' and a.failed_index == 1 and len(a.samples) == 1


def test_step_rejection(canvas):
    path = targets(canvas, ((0, 0), (.1, 0)))
    report = assess(canvas, path, (0.,), reference=(0.,)*7, max_joint_step_rad=1e-12)
    assert report.selected is None
    assert report.attempts[0].failure == 'JOINT_STEP_EXCEEDED'
    assert report.attempts[0].failed_index == 1


def test_singular_rejection(canvas):
    pose = forward(canvas.model, (0.,)*7)['nominal_tool_tip']
    p = (Target('approach', pose), Target('retract', pose))
    report = assess(canvas, p, (0.,), reference=(0.,)*7)
    assert report.selected is None
    assert report.attempts[0].failure in ('SINGULAR_SAMPLE', 'SAMPLED_CONTINUUM_UNRESOLVED')


def test_art_review_stroke(canvas, art):
    intent = load_review_stroke(ROOT, art, canvas, 'small-landscape-raster', 'stroke-000001')
    path = targets(canvas, intent.points)
    assert intent.plan_id.startswith('plan-') and len(intent.points) == 35
    assert intent.points[0] == intent.points[-1]
    assessment = assess(canvas, path, (0., -.65, .65), reference=(0.,)*7)
    assert assessment.selected is not None
    assert len(assessment.selected.samples) == len(path)


@pytest.mark.parametrize('case,stroke', [('small-portrait-raster', 'stroke-000001'),
                                       ('masterwork-landscape-raster', 'stroke-000001'),
                                       ('small-landscape-raster', 'unknown')])
def test_wrong_art_binding(canvas, art, case, stroke):
    with pytest.raises(ValueError):
        load_review_stroke(ROOT, art, canvas, case, stroke)


@pytest.mark.parametrize('relative', ['manifest.json', 'plans/small-landscape-raster.json',
                                      'sources/nested.raster'])
def test_tampered_art(canvas, art, tmp_path, relative):
    from mr_robot_interfaces import ContractError

    bundle = tmp_path/'art'
    shutil.copytree(art, bundle)
    file = bundle/relative
    assert file.is_file()
    file.write_bytes(file.read_bytes()+b' ')
    with pytest.raises((ValueError, ContractError)):
        load_review_stroke(ROOT, bundle, canvas, 'small-landscape-raster', 'stroke-000001')


@pytest.mark.parametrize('tilt', [0, 30, 45, 60, 90])
@pytest.mark.parametrize('orientation', ['landscape', 'portrait'])
def test_small_stroke_across_sampled_configurations(mech, tilt, orientation):
    c = load_canvas(ROOT, mech, f'small-{orientation}-{tilt:02d}.kinematics.json')
    p = targets(c, ((-.05, 0), (.05, 0)))
    report = assess(c, p, (-1.3, -.65, 0., .65, 1.3), reference=(0.,)*7)
    assert report.selected is not None
    assert all(a.failure is None and len(a.samples) == len(p) for a in report.attempts)


def test_select_alternative_index_after_reach_failure(canvas):
    q = (1.3, 1.57, .1, .3, .2, .4, .5)
    q2 = (*q[:3], .31, *q[4:])
    p = tuple(Target('diagnostic', forward(canvas.model, state)['nominal_tool_tip'])
              for state in (q, q2))
    report = assess(canvas, p, (-1.3, 1.3), reference=(0.,)*7)
    assert report.attempts[0].failure == 'OUTSIDE_REACH'
    assert report.selected is report.attempts[1]

"""Tree FK and world-frame geometric Jacobian for the nominal unloaded TCP."""
from .geometry import Model
from .transforms import Pose, Vec, cross, mv, rotation, scale, sub, ZERO


def _evaluate(model: Model, coordinates: tuple[float, ...]) -> tuple[
        dict[str, Pose], tuple[tuple[Vec, Vec], ...]]:
    values = iter(model.validate(coordinates))
    frames = {'world': Pose()}
    axes = []
    for e in model.edges:
        zero = frames[e.parent] @ e.origin
        if e.kind == 'fixed':
            frames[e.child] = zero
        else:
            q = next(values)
            axes.append((zero.p, mv(zero.r, e.axis)))
            motion = (Pose(scale(e.axis, q)) if e.kind == 'prismatic'
                      else Pose(r=rotation(e.axis, q)))
            frames[e.child] = zero @ motion
    return frames, tuple(axes)


def forward(model: Model, coordinates: tuple[float, ...]) -> dict[str, Pose]:
    """All nominal world frames; never actual tool_tip or runtime telemetry."""
    return _evaluate(model, coordinates)[0]


def jacobian(model: Model, coordinates: tuple[float, ...]) -> tuple[tuple[float, ...], ...]:
    """6x7, world linear then angular velocity, columns s,J1..J6."""
    frames, axes = _evaluate(model, coordinates)
    tip = frames['nominal_tool_tip'].p
    columns = []
    for e, (origin, axis) in zip(model.moving, axes):
        columns.append((*axis, *ZERO) if e.kind == 'prismatic'
                       else (*cross(axis, sub(tip, origin)), *axis))
    return tuple(zip(*columns))

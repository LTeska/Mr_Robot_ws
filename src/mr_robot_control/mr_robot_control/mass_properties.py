"""Source-bound offline moving-mass ledger. No dynamics or collision authority."""
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

from .collision import SEED_HASH
from .geometry import GEOMETRY_HASH, MANIFEST_HASH
from .tool_geometry import DEFINITION_HASH, TOOL_HASH, load_tool_scene
from .transforms import Mat, Pose, Vec, add, dot, mm, mv, real, scale, sub, transpose, vec

RETAINED = ('carriage', 'pedestal', 'shoulder_housing', 'upper_arm', 'elbow_housing',
            'forearm', 'wrist_roll', 'wrist_pitch', 'wrist_center', 'coupling', 'wig')
REMOVED = ('holder', 'pen')
TOOL = ('holder_core', 'holder_guide', 'pen_body', 'pen_nib')


def _diagonal(values):
    return tuple(tuple(x if i == j else 0. for j in range(3)) for i, x in enumerate(values))


@dataclass(frozen=True)
class BodyMass:
    id: str
    frame: str
    mass_kg: float
    com_m: Vec
    inertia_kg_m2: Mat  # at body COM, expressed in frame axes


@dataclass(frozen=True)
class AggregateMass:
    frame: str
    constituent_ids: tuple[str, ...]
    mass_kg: float
    com_m: Vec
    inertia_kg_m2: Mat  # at aggregate COM, expressed in frame axes


def _body(identity, frame, mass, center, principal):
    m = real(mass)
    p = vec(principal)
    if m <= 0 or min(p) <= 0 or 2*max(p) > fsum(p):
        raise ValueError('invalid body mass or principal inertia')
    return BodyMass(identity, frame, m, vec(center), _diagonal(p))


def _tool_body(record):
    """Uniform virtual mass, +X axis, cone base at x0 and apex at x1."""
    m, a, b, r = (real(record[k]) for k in ('mass_kg', 'x0_m', 'x1_m', 'radius_m'))
    length = b-a
    shape = record['shape']
    if length <= 0 or r <= 0 or m <= 0:
        raise ValueError('invalid tool primitive')
    if shape in ('cylinder_x', 'annulus_x'):
        bore = real(record.get('bore_radius_m', 0.))
        if not 0 <= bore < r or (shape == 'cylinder_x' and bore) or (shape == 'annulus_x' and not bore):
            raise ValueError('invalid bore')
        radial = r*r+bore*bore
        center = (a+b)/2
        axial, transverse = m*radial/2, m*(3*radial+length*length)/12
    elif shape == 'cone_x' and 'bore_radius_m' not in record:
        center = a+length/4
        axial = 3*m*r*r/10
        transverse = 3*m*r*r/20+3*m*length*length/80
    else:
        raise ValueError('invalid tool shape')
    return _body(record['id'], record['frame'], m, (center, 0., 0.), (axial, transverse, transverse))


def _transform(body, pose, frame):
    # Rotation at COM precedes parallel-axis translation. Symmetrize by computing
    # the upper triangle once; this avoids different roundoff in mirrored terms.
    rotated = mm(mm(pose.r, body.inertia_kg_m2), transpose(pose.r))
    tensor = tuple(tuple(rotated[min(i, j)][max(i, j)] for j in range(3)) for i in range(3))
    return BodyMass(body.id, frame, body.mass_kg, add(pose.p, mv(pose.r, body.com_m)), tensor)


def _aggregate(bodies, frame):
    if (not bodies or any(b.frame != frame for b in bodies)
            or len({b.id for b in bodies}) != len(bodies)):
        raise ValueError('invalid aggregate inventory or frame')
    mass = fsum(b.mass_kg for b in bodies)
    center = tuple(fsum(b.mass_kg*b.com_m[i] for b in bodies)/mass for i in range(3))
    offsets = [(b, sub(b.com_m, center)) for b in bodies]

    def term(b, d, i, j):
        # Diagonal uses perpendicular squares, avoiding subtractive cancellation.
        shift = fsum(d[k]**2 for k in range(3) if k != i) if i == j else -d[i]*d[j]
        return b.inertia_kg_m2[i][j]+b.mass_kg*shift

    tensor = tuple(tuple(fsum(term(b, d, i, j) for b, d in offsets)
                         for j in range(3)) for i in range(3))
    return AggregateMass(frame, tuple(b.id for b in bodies), mass, center, tensor)


def _groups(bodies):
    return tuple(_aggregate(tuple(b for b in bodies if b.frame == frame), frame)
                 for frame in dict.fromkeys(b.frame for b in bodies))


def _read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('STALE_REVISION: mass property source bytes')
    return json.loads(raw)


def _ledger(props, tool, frames):
    records = props['mass_ledger']
    ids = tuple(b['id'] for b in records)
    if len(ids) != len(set(ids)) or set(ids) != set(RETAINED+REMOVED):
        raise ValueError('unexpected mechanical mass inventory')
    if tuple(tool['replace_temporary_ids']) != REMOVED or tool['retain_robot_side_id'] != 'coupling':
        raise ValueError('unexpected replacement authority')
    retained, removed = [], []
    for row in records:
        temporary = row['id'] in REMOVED
        if (row['temporary_payload'] is not temporary or row['owner'] != ('05' if temporary else '02')
                or row['frame'] not in frames):
            raise ValueError('mass ledger ownership or frame mismatch')
        body = _body(row['id'], row['frame'], row['mass_kg'], row['com_m'], row['principal_kg_m2'])
        (removed if temporary else retained).append(body)
    parts = tuple(_tool_body(p) for p in tool['components'])
    if tuple(b.id for b in parts) != TOOL or tuple(b.frame for b in parts) != (
            'attachment_face', 'attachment_face', 'pen_slider', 'pen_slider'):
        raise ValueError('unexpected tool mass inventory')
    expected = ('184.80', '1.04', '1.00', '0.04', '185.84')
    groups = (retained, removed, parts[:2], parts[2:], (*retained, *parts))
    if any(sum(Decimal(str(b.mass_kg)) for b in group) != Decimal(m)
           for group, m in zip(groups, expected)):
        raise ValueError('mass reconciliation failed')
    if next(b.mass_kg for b in retained if b.id == 'coupling') != 1.5:
        raise ValueError('coupling mass mismatch')
    if tuple(b.mass_kg for b in parts) != (.9, .1, .0398, .0002):
        raise ValueError('tool component mass mismatch')
    return tuple(retained), tuple(removed), parts


@dataclass(frozen=True)
class CompressionLaw:
    """Ideal local translation at fixed robot coordinates, not rounded world FK.

    c(delta) = c0 + c1*delta; I(delta) = I0 + I1*delta + I2*delta**2.
    All tensors are about the aggregate COM, expressed in the named frame.
    """
    frame: str
    com0_m: Vec
    com_per_m: Vec
    inertia0_kg_m2: Mat
    inertia_per_m: Mat
    inertia_per_m2: Mat
    travel_m: tuple[float, float]


def _law(fixed, moving, axis, travel):
    """Two-group parallel-axis identity, with moving COM at zero compression."""
    frame = fixed[0].frame
    a, b = _aggregate(fixed, frame), _aggregate(moving, frame)
    whole = _aggregate(fixed+moving, frame)
    mu = a.mass_kg*b.mass_kg/whole.mass_kg
    d = sub(b.com_m, a.com_m)
    first = tuple(tuple(mu*(2*dot(d, axis)*(i == j)-d[i]*axis[j]-axis[i]*d[j])
                        for j in range(3)) for i in range(3))
    second = tuple(tuple(mu*(dot(axis, axis)*(i == j)-axis[i]*axis[j])
                         for j in range(3)) for i in range(3))
    return CompressionLaw(frame, whole.com_m, scale(axis, b.mass_kg/whole.mass_kg),
                          whole.inertia_kg_m2, first, second, travel)


@dataclass(frozen=True)
class MassReview:
    fixture: str
    coordinates: tuple[float, ...]
    source_hashes: tuple[tuple[str, str], ...]
    retained: tuple[BodyMass, ...]
    removed: tuple[BodyMass, ...]
    replacement: tuple[BodyMass, ...]
    frame_aggregates: tuple[AggregateMass, ...]
    world_bodies: tuple[BodyMass, ...]
    world_aggregate: AggregateMass
    payload_in_attachment: AggregateMass
    payload_in_mount: AggregateMass
    payload_compression_law: CompressionLaw
    world_compression_law: CompressionLaw
    status: str = 'OFFLINE_MASS_PROPERTIES_ONLY'


def review_mass_properties(repo: Path, fixtures: Path, name: str, artifacts: Path,
                           coordinates: tuple[float, ...]) -> MassReview:
    """Only bound accepted bytes and valid eight-coordinate poses; no caller ledger."""
    scene = load_tool_scene(repo, fixtures, name, artifacts)
    q = scene.validate(coordinates)
    props = _read(fixtures/(name.removesuffix('.kinematics.json')+'.properties.json'),
                  scene.mechanical.properties_sha256)
    tool = _read(artifacts/'pen-v1.json', TOOL_HASH)
    _read(artifacts/'pen-v1-definition.json', DEFINITION_HASH)
    if tool['dynamics_seed_sha256'] != SEED_HASH:
        raise ValueError('mass seed binding mismatch')
    frames = scene.frames(q)
    retained, removed, parts = _ledger(props, tool, frames)
    local = retained+parts
    world = tuple(_transform(b, frames[b.frame], 'world') for b in local)
    slider = Pose(add(scene.unloaded_slider, scale(scene.slider_axis, q[7])))
    payload = parts[:2]+tuple(_transform(b, slider, 'attachment_face') for b in parts[2:])
    mount = scene.mechanical.model.edge('attachment_face').origin
    if (scene.mechanical.model.edge('attachment_face').parent != 'tool_mount'
            or mount != Pose(tuple(tool['attachment_face_in_mount_m']))):
        raise ValueError('attachment mass frame mismatch')
    mount_parts = tuple(_transform(b, mount, 'tool_mount') for b in payload)
    unloaded = tuple(_transform(b, Pose(scene.unloaded_slider), 'attachment_face') for b in parts[2:])
    zero_frames = scene.frames((*q[:7], 0.))
    world_fixed = tuple(_transform(b, zero_frames[b.frame], 'world') for b in retained+parts[:2])
    world_moving = tuple(_transform(b, zero_frames[b.frame], 'world') for b in parts[2:])
    hashes = (('geometry', GEOMETRY_HASH), ('dynamics_seed', SEED_HASH), ('manifest', MANIFEST_HASH),
              ('kinematics', scene.mechanical.model.description_sha256),
              ('properties', scene.mechanical.properties_sha256), ('tool', TOOL_HASH),
              ('tool_definition', DEFINITION_HASH))
    return MassReview(name, q, hashes, retained, removed, parts, _groups(local), world,
                      _aggregate(world, 'world'), _aggregate(payload, 'attachment_face'),
                      _aggregate(mount_parts, 'tool_mount'),
                      _law(parts[:2], unloaded, scene.slider_axis, scene.travel),
                      _law(world_fixed, world_moving, mv(frames['attachment_face'].r, scene.slider_axis),
                           scene.travel))

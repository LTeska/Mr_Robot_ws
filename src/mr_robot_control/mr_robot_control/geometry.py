"""Consume exact accepted Wave A fixture bytes, not a second geometry authority."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from .transforms import Pose, Vec, real, vec

GEOMETRY_HASH = '700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef'
MANIFEST_HASH = '0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb'
GEOMETRY_PATH = 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml'
IDS = ('s', 'J1', 'J2', 'J3', 'J4', 'J5', 'J6')


@dataclass(frozen=True)
class Edge:
    parent: str
    child: str
    origin: Pose
    kind: str
    coordinate: str | None = None
    axis: Vec | None = None
    limits: tuple[float, float] | None = None


@dataclass(frozen=True)
class Model:
    edges: tuple[Edge, ...]
    description_sha256: str

    @property
    def moving(self) -> tuple[Edge, ...]:
        return tuple(e for e in self.edges if e.coordinate is not None)

    def edge(self, child: str) -> Edge:
        return next(e for e in self.edges if e.child == child)

    def validate(self, coordinates: tuple[float, ...]) -> tuple[float, ...]:
        if len(coordinates) != 7:
            raise ValueError('expected s, J1..J6')
        values = tuple(real(x) for x in coordinates)
        for e, x in zip(self.moving, values):
            if not e.limits[0] <= x <= e.limits[1]:
                raise ValueError(f'LIMIT: {e.coordinate}={x}')
        return values


def load_model(repo_root: Path, fixture_dir: Path, filename: str) -> Model:
    """Only accepted configuration sweep artifacts; exact bytes, fail closed."""
    if sha256((repo_root / GEOMETRY_PATH).read_bytes()).hexdigest() != GEOMETRY_HASH:
        raise ValueError('STALE_REVISION: canonical geometry')
    manifest = (fixture_dir / 'SHA256SUMS').read_bytes()
    if sha256(manifest).hexdigest() != MANIFEST_HASH:
        raise ValueError('STALE_REVISION: mechanical fixture manifest')
    entries = {name: digest for digest, name in
               (line.split('  ') for line in manifest.decode('ascii').splitlines())}
    if filename not in entries or not filename.endswith('.kinematics.json'):
        raise ValueError('unsupported fixture name')
    raw = (fixture_dir / filename).read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != entries[filename]:
        raise ValueError('STALE_REVISION: description bytes')
    data = json.loads(raw)
    if (data['format'], data['geometry_revision'], data['geometry_sha256'],
        data['interchange_target'], data['root'], data['runtime_ready']) != (
            'mr01-offline-kinematics/1', '0.6.0', GEOMETRY_HASH, '1.0.0', 'world', False):
        raise ValueError('unsupported private model')
    edges = []
    seen = {'world'}
    for item in data['joints']:
        if item['parent'] not in seen or item['child'] in seen:
            raise ValueError('invalid frame tree')
        origin = item['origin']
        edges.append(Edge(item['parent'], item['child'],
                          Pose(origin['translation_m'], origin['rotation_row_major']),
                          item['kind'], item.get('id'),
                          vec(item['axis_child_zero']) if 'id' in item else None,
                          tuple(real(x) for x in item['position_limits']) if 'id' in item else None))
        seen.add(item['child'])
    model = Model(tuple(edges), digest)
    if tuple(e.coordinate for e in model.moving) != IDS:
        raise ValueError('unsupported coordinate register')
    return model

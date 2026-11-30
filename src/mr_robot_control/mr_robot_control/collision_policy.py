"""ROB-01B3.1: complete, fail-closed offline review; no pair permissions.

Synthetic probes exercise exact pair/phase matching only. They cannot change
raw classifications, aggregate clearance, or authorize contact or execution.
"""
from dataclasses import dataclass
from itertools import combinations
from math import hypot
from pathlib import Path

from .collision import (
    GUARD_M, IntervalResult, PairResult, Scene, load_scene,
    screen_configuration, screen_pair, screen_segment,
)
from .transforms import Vec, mv, sub, transpose, vec

CLEAR = 'PROXY_CLEARANCE_ESTABLISHED'
UNKNOWN = 'CLEARANCE_UNCERTIFIED'
OVERLAP = 'INTERSECTION_WITNESS'
SWEEP_CLEAR = 'PROXY_SWEEP_ESTABLISHED'
CANONICAL = 'ACCEPTED_MECHANICAL_FIXTURE'
SYNTHETIC = 'SYNTHETIC_ONLY'
PHASES = ('park', 'transit', 'approach', 'contact', 'retract')


@dataclass(frozen=True)
class SyntheticRule:
    """Exact fixture rule, NOT an approved COL-DEC-001/002 disposition."""
    rule_id: str
    pair: tuple[str, str]
    phase: str

    def __post_init__(self):
        if (not isinstance(self.rule_id, str) or not self.rule_id
                or not isinstance(self.pair, tuple) or len(self.pair) != 2
                or any(not isinstance(p, str) or not p for p in self.pair)
                or self.pair[0] == self.pair[1] or self.phase not in PHASES):
            raise ValueError('invalid synthetic rule')
        object.__setattr__(self, 'pair', tuple(sorted(self.pair)))


@dataclass(frozen=True)
class RuleMatch:
    rule: SyntheticRule
    status: str


@dataclass(frozen=True)
class ConfigurationReview:
    provenance: str
    description_sha256: str
    properties_sha256: str
    coordinates: tuple[float, ...]
    phase: str
    pairs: tuple[PairResult, ...]
    same_frame_blockers: tuple[tuple[str, str], ...]
    synthetic_matches: tuple[RuleMatch, ...] = ()

    @property
    def status(self) -> str:
        return ('ALL_PROXY_CLEARANCES_ESTABLISHED' if self.pairs and
                all(p.status == CLEAR for p in self.pairs) else 'CONFIGURATION_REJECTED')


@dataclass(frozen=True)
class SegmentReview:
    provenance: str
    description_sha256: str
    properties_sha256: str
    start: tuple[float, ...]
    end: tuple[float, ...]
    pairs: tuple[IntervalResult, ...]

    @property
    def status(self) -> str:
        return ('ALL_PROXY_SWEEPS_ESTABLISHED' if self.pairs and
                all(p.status == SWEEP_CLEAR for p in self.pairs) else 'SEGMENT_REJECTED')


def _inventory(scene: Scene) -> set[tuple[str, str]]:
    pairs = {tuple(sorted((a.id, b.id))) for a, b in combinations(scene.proxies, 2)}
    if not pairs:
        raise ValueError('review needs at least two proxies')
    return pairs


def _require_complete(expected, results):
    if len(results) != len(expected) or {r.pair for r in results} != expected:
        raise ValueError('incomplete or duplicate pair results')


def _configuration(scene, coordinates, phase, provenance, rules):
    if phase not in PHASES:
        raise ValueError('unsupported offline review phase')
    coordinates = scene.model.validate(coordinates)
    expected = _inventory(scene)
    if (any(not isinstance(r, SyntheticRule) or r.pair not in expected for r in rules)
            or len({r.rule_id for r in rules}) != len(rules)
            or len({(r.pair, r.phase) for r in rules}) != len(rules)):
        raise ValueError('unknown or duplicate synthetic rule')
    results = screen_configuration(scene, coordinates)
    _require_complete(expected, results)
    indexed = {r.pair: r for r in results}
    frames = {p.id: p.frame for p in scene.proxies}
    blockers = tuple(r.pair for r in results if r.status != CLEAR and
                     frames[r.pair[0]] == frames[r.pair[1]])
    matches = []
    for rule in rules:
        status = indexed[rule.pair].status
        match = ('PHASE_MISMATCH' if rule.phase != phase else
                 'SYNTHETIC_MATCH_ONLY' if status == UNKNOWN else
                 'INTERSECTION_RETAINED' if status == OVERLAP else 'NO_CLEARANCE_FAILURE')
        matches.append(RuleMatch(rule, match))
    return ConfigurationReview(provenance, scene.model.description_sha256,
                               scene.properties_sha256, coordinates, phase, results,
                               blockers, tuple(matches))


def review_configuration(repo: Path, fixtures: Path, name: str,
                         coordinates: tuple[float, ...], *, phase: str) -> ConfigurationReview:
    """Canonical entry point always reloads hash-bound sidecars; no rule input."""
    return _configuration(load_scene(repo, fixtures, name), coordinates, phase, CANONICAL, ())


def review_synthetic_configuration(scene: Scene, coordinates: tuple[float, ...], *,
                                   phase: str, rules: tuple[SyntheticRule, ...] = ()) -> ConfigurationReview:
    """Test-only policy matching. Even a match cannot clear an unknown pair."""
    return _configuration(scene, coordinates, phase, SYNTHETIC, tuple(rules))


def _segment(scene, start, end, max_depth, provenance):
    expected = _inventory(scene)
    start, end = scene.model.validate(start), scene.model.validate(end)
    results = screen_segment(scene, start, end, max_depth=max_depth)
    _require_complete(expected, results)
    return SegmentReview(provenance, scene.model.description_sha256,
                         scene.properties_sha256, start, end, results)


def review_segment(repo: Path, fixtures: Path, name: str, start: tuple[float, ...],
                   end: tuple[float, ...], *, max_depth: int = 6) -> SegmentReview:
    """All-pair joint-linear sweep, not a validated transit or controller command."""
    return _segment(load_scene(repo, fixtures, name), start, end, max_depth, CANONICAL)


def review_synthetic_segment(scene: Scene, start: tuple[float, ...], end: tuple[float, ...], *,
                             max_depth: int = 6) -> SegmentReview:
    return _segment(scene, start, end, max_depth, SYNTHETIC)


@dataclass(frozen=True)
class WitnessReview:
    pair: tuple[str, str]
    point_world_m: Vec
    interior_margins_m: tuple[float, float]
    original: PairResult

    @property
    def strict_common_interior(self) -> bool:
        return all(m > GUARD_M for m in self.interior_margins_m)


def _margin(placed, world):
    x, y, z = mv(transpose(placed.pose.r), sub(world, placed.pose.p))
    d = placed.proxy.dimensions
    if placed.proxy.shape == 'box':
        return min(a-abs(b) for a, b in zip(d, (x, y, z)))
    if placed.proxy.shape == 'sphere':
        return d[0]-hypot(x, y, z)
    if placed.proxy.shape == 'cylinder_x':
        return min(d[0]-abs(x), d[1]-hypot(y, z))
    raise ValueError('unsupported witness shape')


def check_world_witness(scene: Scene, coordinates: tuple[float, ...], pair: tuple[str, str],
                        point_world_m: Vec) -> WitnessReview:
    """Supplementary containment evidence; preserves original B2 result unchanged.

    Margins lower-bound the common interior ball radius at this supplied point,
    not penetration depth. Caller-supplied scenes/points carry no authority.
    """
    point = vec(point_world_m)
    pair = tuple(sorted(pair))
    if pair not in _inventory(scene):
        raise ValueError('unknown witness pair')
    placed = scene.placed(coordinates)
    original = screen_pair(*(placed[p] for p in pair))
    return WitnessReview(pair, point, tuple(_margin(placed[p], point) for p in pair), original)

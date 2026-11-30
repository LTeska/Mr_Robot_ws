"""TOOL-01B offline candidate: geometry, mass and nib-pair review; no runtime adapter."""
from hashlib import sha256
from math import cos, dist, hypot, isfinite, radians, sin
from pathlib import Path

from mr_robot_interfaces import Validator, canonical_bytes

from .contact import GEOMETRY_HASH, PenCalibration, Record, require, validate_definition, vector

SEED_PATH = Path('docs/mechanical/specifications/MR-01-dynamics-seed.yaml')
SEED_HASH = '85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad'
GEOMETRY_PATH = Path('src/mr_robot_tools/geometry/pen-v1.json')
DEFINITION_PATH = Path('src/mr_robot_tools/geometry/pen-v1-definition.json')
TOOL_ID = 'mr01-pen'
REVISION = 'offline-v1'
MOUNT_ID = 'mr01'
CALIBRATION_REVISION = 'nominal-offline-v1'


def components() -> list[Record]:
    """Each uniform virtual mass primitive is coaxial, with local +X toward nib."""
    return [
        dict(id='holder_core', frame='attachment_face', shape='cylinder_x',
             x0_m=0., x1_m=.120, radius_m=.035, mass_kg=.9),
        dict(id='holder_guide', frame='attachment_face', shape='annulus_x',
             x0_m=.120, x1_m=.130, radius_m=.035, bore_radius_m=.0095, mass_kg=.1),
        dict(id='pen_body', frame='pen_slider', shape='cylinder_x',
             x0_m=-.003, x1_m=.040, radius_m=.009, mass_kg=.0398),
        dict(id='pen_nib', frame='pen_slider', shape='cone_x',
             x0_m=.040, x1_m=.055, radius_m=.003, mass_kg=.0002),
    ]


def _deflection(delta: float) -> None:
    require(type(delta) in (int, float) and 0 <= delta <= .006,
            'candidate deflection outside travel', 'LIMIT')


def mass_properties(parts: list[Record], delta: float = 0., *, mount: bool = False) -> Record:
    """Aggregate about COM in attachment axes, or tool_mount axes when requested.

    Input parts are the candidate's known analytic primitives, not arbitrary wire data.
    """
    _deflection(delta)
    entries = []
    for p in parts:
        m, r, length = p['mass_kg'], p['radius_m'], p['x1_m'] - p['x0_m']
        inner = p.get('bore_radius_m', 0.)
        if p['shape'] == 'cone_x':
            offset = length / 4
            axial = 3 * m * r**2 / 10
            transverse = 3 * m * r**2 / 20 + 3 * m * length**2 / 80
        else:
            offset = length / 2
            axial = m * (r*r + inner*inner) / 2
            transverse = m * (3*(r*r + inner*inner) + length*length) / 12
        x = p['x0_m'] + offset + (.130-delta if p['frame'] == 'pen_slider' else 0.)
        entries.append((m, x + (.035 if mount else 0.), axial, transverse))
    mass = sum(e[0] for e in entries)
    com = sum(m*x for m, x, _, _ in entries) / mass
    axial = sum(e[2] for e in entries)
    transverse = sum(t + m*(x-com)**2 for m, x, _, t in entries)
    return dict(mass_kg=mass, com_m=[com, 0., 0.],
                inertia_kg_m2=[axial, 0., 0., 0., transverse, 0., 0., 0., transverse])


def geometry() -> Record:
    parts = components()
    return dict(format='mr01-offline-pen-candidate/1', runtime_ready=False,
                geometry_sha256=GEOMETRY_HASH, dynamics_seed_sha256=SEED_HASH,
                tool_id=TOOL_ID, revision=REVISION, mount_id=MOUNT_ID,
                calibration_revision=CALIBRATION_REVISION,
                attachment_face_in_mount_m=[.035, 0., 0.],
                unloaded_slider_in_attachment_m=[.130, 0., 0.],
                slider_axis_in_attachment=[-1, 0, 0],
                nib_apex_in_slider_m=[.055, 0., 0.],
                components=parts,
                primitive_convention='axis +X; x0 base, x1 end/apex; uniform virtual mass',
                nominal_payload_in_mount=mass_properties(parts, mount=True),
                stationary_in_attachment=mass_properties(parts[:2]),
                moving_in_attachment_unloaded=mass_properties(parts[2:]),
                moving_in_slider=mass_properties([dict(p, frame='attachment_face') for p in parts[2:]]),
                compliance=dict(joint='pen_compliance', travel_m=[0., .006],
                                spring_N_m=200., trial_force_N=[.2, 1.],
                                offline_velocity_limit_m_s=.1, damping_N_s_m=None,
                                preload_N=None),
                replace_temporary_ids=['holder', 'pen'], retain_robot_side_id='coupling',
                contact_policy=dict(surface_collision_id='panel_backing', nib_id='pen_nib',
                                    backing_normal_bounds_m=[-.080, 0.],
                                    backing_outer_margin_m=.050,
                                    active_plane_z_m=0., permitted_phases=['begin', 'sample'],
                                    max_alignment_deg=2., offline_point_tolerance_m=1e-9,
                                    proposed_noncontact_clearance_m=.010))


def definition_for(raw: bytes) -> Record:
    return dict(schema_version='1.0.0', kind='tool_definition', tool_id=TOOL_ID,
                revision=REVISION, compatible_mount_id=MOUNT_ID,
                nominal_mount_tcp=dict(frame_id='tool_mount', child_frame_id='tool_tip',
                                       translation_m=[.220, 0., 0.], rotation_xyzw=[0, 0, 0, 1]),
                geometry=dict(path=GEOMETRY_PATH.as_posix(), sha256=sha256(raw).hexdigest(),
                              bytes=len(raw)),
                **mass_properties(components(), mount=True),
                active_joint_defs=[dict(name='pen_compliance', kind='prismatic', lower=0.,
                                        upper=.006, velocity_limit=.1)],
                supported_operations=['draw'], medium_ids=['black_ink'], force_band_N=[.2, 1.])


def load_candidate(validator: Validator, repo_root: Path) -> tuple[Record, PenCalibration]:
    """Verify exact candidate artifacts, mechanical authority and dynamics seed bytes."""
    require(repo_root.resolve() == validator.repo_root, 'candidate repository mismatch',
            'STALE_REVISION')
    validator.verify_geometry(GEOMETRY_HASH)
    require(sha256((repo_root / SEED_PATH).read_bytes()).hexdigest() == SEED_HASH,
            'dynamics seed mismatch', 'STALE_REVISION')
    raw = (repo_root / GEOMETRY_PATH).read_bytes()
    require(raw == canonical_bytes(geometry()), 'candidate geometry mismatch', 'STALE_REVISION')
    definition = definition_for(raw)
    require((repo_root / DEFINITION_PATH).read_bytes() == canonical_bytes(definition),
            'candidate definition mismatch', 'STALE_REVISION')
    validate_definition(validator, definition)
    calibration = PenCalibration(TOOL_ID, REVISION, MOUNT_ID, CALIBRATION_REVISION,
                                 definition_for(raw)['nominal_mount_tcp'])
    return definition, calibration


def plane_clearance(delta: float, angle_deg: float) -> dict[str, float]:
    """Exact minimum signed normal coordinate of each primitive when apex is on face.

    Axisymmetric geometry; angle is between tool +X and inward plane normal.
    Infinite-plane result only: not finite-panel, clip, robot or swept collision clearance.
    """
    _deflection(delta)
    require(type(angle_deg) in (int, float) and 0 <= angle_deg <= 2., 'offline angle range')
    c, s = cos(radians(angle_deg)), sin(radians(angle_deg))
    out = {}
    apex = .185 - delta
    for p in components():
        shift = .130-delta if p['frame'] == 'pen_slider' else 0.
        if p['shape'] == 'cone_x':
            out[p['id']] = min(0., (apex-shift-p['x0_m'])*c-p['radius_m']*s)
        else:
            out[p['id']] = (apex-shift-p['x1_m'])*c-p['radius_m']*s
    return out


def eligible_nib_pair(*, pairs: list[tuple[str, str]], evidence_complete: bool,
                      phase: str, intended: bool, width_m: float, height_m: float,
                      point_canvas: list[float], tcp_canvas: list[float],
                      axis_canvas: list[float]) -> bool:
    """Synthetic pair/point screen only; never generates contact records or exemptions.

    Caller must preserve all raw collisions, normalize ordered IDs (tool, obstacle),
    and separately prove full geometry/penetration and run ContactEvaluator.
    Exactly one normalized external pair is supported; unknown/multiple fails closed.
    """
    return bool(evidence_complete is True and intended is True and phase in ('begin', 'sample')
                and pairs == [('pen_nib', 'panel_backing')]
                and all(type(v) in (int, float) and isfinite(v) and v > 0 for v in (width_m, height_m))
                and vector(point_canvas, 3) and vector(tcp_canvas, 3) and vector(axis_canvas, 3)
                and abs(hypot(*axis_canvas)-1) <= 1e-6
                and axis_canvas[2]/hypot(*axis_canvas) <= -cos(radians(2.))
                and abs(point_canvas[2]) <= 1e-9 and abs(tcp_canvas[2]) <= 1e-9
                and abs(point_canvas[0]) <= width_m/2 and abs(point_canvas[1]) <= height_m/2
                and abs(tcp_canvas[0]) <= width_m/2 and abs(tcp_canvas[1]) <= height_m/2
                and dist(point_canvas, tcp_canvas) <= 1e-9)

# TOOL-01B — Removable pen candidate and ROB-I04 coordination

Status: offline candidate for Master review; not a runtime model. Owner baseline
`7347fa5041994608f83b03dd285e886cf89c9073`, tree
`53a613de8a699e70757ab080243b0ae58234cae7`. The original 01A and R1 are preserved.
R1 final closure belongs to Master. No shared files or dependencies changed.

## Authority and deliverables

Read DOC-006 wave-b-handoff, WAVE-A-001, ICD-001/004/005, PDR-007, CDR-001,
MR-01 mechanical candidate and dynamics seed, and the Role 02 offline sidecar
`src/mr_robot_description/mr_robot_description/mechanical_properties.py`.
The authority hashes are recorded in `geometry/pen-v1.json`. This private Role 05
artifact contains exact original primitive geometry, transforms, mass properties,
compliance seed and contact-policy metadata. `geometry/pen-v1-definition.json`
is a valid interchange 1.0.0 tool_definition referring to the exact geometry
bytes (repository-relative path; rebind relative path appropriately for an
exported bundle, without changing geometry bytes or digest). The public module
`mr_robot_tools.pen_candidate` verifies exact artifact bytes and both authority
hashes; it supplies a nominal offline PenCalibration and validated definition.
It is not a live calibration measurement, nor a generic untrusted geometry parser.

## Geometry and payload handoff to 02/03/06

All lengths SI; right-handed coaxial +X toward nib. `attachment_face` is at
+0.035 m in `tool_mount`, and `tool_mount` at +0.100 m from `wrist_center`.
`pen_slider` is a private candidate frame at +0.130 m in `attachment_face`
unloaded and translates in -X by measured compression delta. Positive joint
position is compression. Nib apex is +0.055 m in `pen_slider`; `tool_tip` is
that apex with identical axis orientation. Do not move the stationary holder.
Thus actual mount-to-TCP is [0.220-delta, 0, 0], attachment-to-TCP is
[0.185-delta, 0, 0], wrist-to-TCP is [0.320-delta, 0, 0]. The 6 mm endpoint
is a geometric limit, not valid deposition (R1 bottom-out rejection preserved).

| ID | Frame | x extent (m) | Primitive | Mass (kg) |
|---|---|---|---|---:|
| holder_core | attachment_face | 0 to .120 | cylinder R=.035 | .9 |
| holder_guide | attachment_face | .120 to .130 | annulus R=.035, bore R=.0095 | .1 |
| pen_body | pen_slider | -.003 to .040 | cylinder R=.009 | .0398 |
| pen_nib | pen_slider | .040 to .055 | cone base R=.003 at .040, apex at .055 | .0002 |

The body has 3 mm guide engagement unloaded, 9 mm at full travel, 0.5 mm radial
clearance and at least 1 mm axial clearance to the core. These are ideal coaxial
geometric checks, not a manufactured mechanism or lateral-load model. The bore
must be represented faithfully (or a reviewed equivalent) for runtime collision;
a solid cylinder substitute would overlap the slider. Cone and annulus are
analytic collision descriptions, not native SDF primitives or runtime meshes.
The intentional interfaces are attachment-face mating and internal guide fit;
no other collision suppression or exemption is implied. The virtual prismatic
constraint and spring are conceptual; actual mechanical attachment/guide,
contact solver and implementation need 03/Master review. Role 06 should use
these same component IDs and transforms for original visual geometry, including
moving nib and body, without changing collision or material authority.

Remove both Role 02 temporary `holder` and `pen` collision and mass ledger
entries in a future reviewed runtime configuration, not just their visuals.
Retain 1.50 kg `coupling` unchanged; replacement stationary=1.00 kg, moving=.04 kg,
total=1.04 kg; combined with coupling=2.54 kg. Use separate link inertias in
`stationary_in_attachment` and `moving_in_slider` (both about their own COM),
not also the aggregate tool_definition mass. The aggregate definition is
unloaded, in tool_mount axes, about its own COM; it is not the dynamic link
ledger. Uniform virtual component masses are assigned, not material densities.
Inertias use solid cylinder, thick annulus and solid cone formulae plus
parallel-axis theorem. `mass_properties` gives state-dependent aggregate if
needed. The joint definition requires a measured prismatic position equal to
axial deflection and a measured velocity. 0.1 m/s is a proposed offline-only
velocity ceiling copied from the R1 fixture, not a validated actuator limit.
Spring seed 200 N/m, force 0.2–1.0 N, preload/damping unknown; no dynamic tuning.
Candidate identity `mr01-pen`, revision `offline-v1`, mount `mr01`, calibration
`nominal-offline-v1` are proposed offline identities, not released runtime IDs.

## ROB-I04 — drawing face and expected-contact policy

The Role 02 offline `panel_backing` box in `canvas` has center z=-.040 m,
normal interval [-.080, 0] m and dimensions (width+.100, height+.100, .080).
The active drawing surface is the rectangle on its outward +Z face at z=0,
|u|<=width/2 and |v|<=height/2, NOT the complete backing box or its margin.
There is no separate physical drawing skin/thickness/collision ID in DOC-006.
Do not introduce one independently or offset the active plane. Existing clips,
posts, cradle and the backing volume remain obstacles. The logical surface ID
`canvas` is not interchangeable with arbitrary backing collision IDs.

With the actual apex on z=0, inward nib axis within 2 degrees of -Z, and
compression delta in [0,.006], exact minimum signed distance to the infinite
plane for a cylinder/annulus is (apex_x-front_x) cos(theta) - R sin(theta).
For the cone the minimum is min(0, .015 cos(theta)-.003 sin(theta)), hence only
the apex can touch. The worst bounds occur at theta=2 degrees and (for fixed
holder) delta=.006: core 57.742576 mm, guide 47.748668 mm, body 14.676767 mm,
nib 0 mm. The non-nib bounds exceed PDR-007 proposed 10 mm plane clearance.
These are NOT finite-obstacle, clip, full robot, continuous or runtime clearance
proofs. In particular a clipped border may still intersect the pen or holder;
03 must check it. With actual apex on the plane at delta>0, unloaded TCP would
be behind the plane by delta*cos(theta); rigid nominal geometry must not be
used for actual contact collision. Conversely a rigid nominal preflight pose
with its apex on plane does not prove compression or actual contact.

Proposed phase-specific pair eligibility (fixture API `eligible_nib_pair`):
- Caller supplies a complete observed external collision set in explicit
  (tool-component ID, obstacle ID) order, not just a favorable subset. Only
  a single pen_nib / panel_backing pair is eligible for this simple fixture.
- Intended `begin` or `sample` phase only; not approach, travel, lift/end,
  unintended contact, margin, side or interior/back face. Contact point must
  agree with actual TCP in canvas frame and lie on active plane and rectangle;
  observed tool axis must be within 2 degrees inward. Point comparisons use
  approved offline 1e-9 m; not a runtime penetration tolerance.
- This is a necessary synthetic pair/point screen, not a blanket pair exemption,
  collision solver, completeness authenticator or sufficient contact condition.
  The full geometry and penetration checks and `ContactEvaluator.classify`
  still apply, including force, tool lock, calibration, joint and timestamp
  evidence, and deposition continuity. No nib-body, holder, clip, robot or
  other collision is permitted by this screen. Incomplete/multiple observations
  must be retained and mapped to a fault/discontinuity per TOOL-I02; no fabricated
  record and no marks. The raw evidence adapter is not implemented here.
- Role 03 must coordinate actual runtime collision IDs, shape realization,
  actual contact point(s)/normal/force and positive compression measurement.
  A single pair can produce multiple solver points; current fixture supports
  only a single normalized pair/point observation and cannot certify a contact
  manifold. Runtime penetration/contact tolerances and all phase transitions
  require Master review. No collision suppression or dynamic execution.

## Verification and integration

Run `PYTHONPATH="$PWD/src/mr_robot_tools:$PWD/src/mr_robot_materials:$PWD/src/mr_robot_interfaces" python -m pytest -q src/mr_robot_tools/tests src/mr_robot_materials/tests`.
New fixtures cover artifact binding/mutation, mass and COM, stack/guide fit,
25 plane-clearance combinations, expected and rejected collision geometry,
actual candidate definition through the R1 evaluator and deposition, and
preservation of valid ink after a multiple-pair fault. All observations are
synthetic. No planned strokes create material. Role 11 should use the exact
artifact bytes, independently cross-check source identities and retain rejected
raw pairs and explicit R1 recovery actions. TOOL-I01/I02 remain open under
approved dispositions. No changes to existing contact/deposition behavior.

The ROB-01B2 branch source and reported collision witness coordinates were not
supplied in this worktree. The nominal backing conflict is addressed analytically
for the candidate; Role 03 must independently re-run its offline assessment
with this geometry and submit exact evidence. This report does not close ROB-I04
or TOOL-CR-001/002. No dynamic model, full collision certification, Gazebo trial,
measured calibration, or formal V1 acceptance is claimed.

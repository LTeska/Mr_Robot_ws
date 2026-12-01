# ROB-01A — Independent offline nominal kinematics

Role 03, `feature/robotics-control`; base DOC-006 `85f903ad0a9d2814da6cafd03f0f29ff253e9c24`.
Interchange target 1.0.0. Offline technical increment, not runtime approval or V1 acceptance.
Only `src/mr_robot_control/` added. `src/mr_robot_recording/` deliberately deferred.

## Authority and dependency boundary

Read `docs/development/wave-b-handoff.md`, `docs/development/reports/WAVE-A-001.md`,
`design/MECH-01F-handoff.md`, ICD-001/002/004/006/009 and CDR-001. Use canonical
geometry revision 0.6.0, SHA-256
`700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef`.
The accepted mechanical fixture generator produces 150 offline artifacts for 50
configurations. The loader checks the actual canonical YAML bytes, the exact accepted
SHA256SUMS digest `0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb`,
and the selected exact kinematics bytes against that manifest. It checks the private
format, revision, root, frame order, runtime flag and coordinate register. A modified
or new description/configuration is not authorized by this loader. The entire accepted
sweep is required for the test suite; only selected kinematics bytes are loaded for a
specific model. Model instances should be obtained through `load_model`, not constructed
from arbitrary data. No extra YAML parser, numerical package, ROS or simulator dependency;
standard-library implementation, existing pytest/Ruff for tests. Independent ICD-001
oracle constants in tests are test expectations, not production geometry.

## Public offline API

- `geometry.load_model(repo_root, fixture_dir, filename)` returns a frozen model
  of the accepted private frame tree, with exact description digest.
- `kinematics.forward(model, (s,J1,J2,J3,J4,J5,J6))` returns nominal world poses
  in metres/radians, active child-to-parent, proper row-major rotations. Includes
  `tool_mount`, `attachment_face`, `nominal_tool_tip`, `canvas`; no actual `tool_tip`.
- `kinematics.jacobian(model, coordinates)` returns 6 rows x 7 columns, world linear
  velocity then world angular velocity; rail column is m/m, angular part zero;
  rotary columns linear m/rad and angular rad/rad. Axes and origins derive from
  the accepted zero-edge tree. It is not a controller or a trajectory validator.
- `inverse_kinematics.inverse(model, target_world: Pose, s, reference=None)` returns
  `IKResult` with deterministic `Solution` tuples in increasing squared *direct*
  rotary displacement from the reference, default zero. Both signs of radial projection,
  elbow angle, and nonsingular X-Y-X wrist branch are considered, including in-limit
  equivalent angle representations. Hard limits are inclusive; no automatic joint
  wrap during execution. Every returned candidate passes FK residual verification.
  `OUTSIDE_REACH` is a wrist-center reach failure. `NO_LIMIT_VALID_RESIDUAL_SOLUTION`
  means no enumerated candidate passed limits and residual, not a collision or path
  verdict. Invalid values raise explicit errors. No automatic rail motion.

### Singularities and numerical decisions (proposed for Master review)

The shoulder yaw, planar elbow and X-Y-X wrist decomposition independently follow
ICD-001; no historical academic math imported. For a zero radial wrist position,
shoulder yaw is unobservable from position, so sample reference and cardinal yaw
angles; if no representative succeeds return `SINGULAR_SEARCH_INCOMPLETE`, never
claim exhaustive infeasibility. At wrist pitch zero, only the sum of roll angles is
observable; project reference onto each feasible sum line, respecting both joint
limits. `sampled_continuum` signals that a continuous family was sampled; singularity
flags describe each candidate. The +/-pi wrist pitch is outside accepted limits.
Straight elbow is a singularity even when a pose is reconstructible. These are
fixed-carriage geometric singularities, not a rank/conditioning guarantee for the
redundant seven-coordinate Jacobian. Near-singular paths must be separately checked.

Accepted FK comparison: 1e-12 absolute, zero relative. Proposed private offline settings:
proper rotation component tolerance 1e-12; singular wrist/shoulder threshold 1e-10
(dimensionless sine magnitude / metres respectively), elbow flag 1e-10 sine;
cosine reach and angular-equivalence rounding 1e-12; cosine endpoint snap 2e-15
for floating-point exact straight/folded cases; verified IK maximum component
position and rotation residual 1e-9 (m / dimensionless); Jacobian central differences
h=1e-6 (m/rad), absolute comparison 2e-8. Nearest-reference roundtrip tolerance 1e-8
rad, continuity fixture 1e-9 rad. These are local numerical test settings, not
approved runtime tracking, singularity margin or collision tolerances. The solver
samples singular continua and is not an exhaustive general-purpose redundant IK.
Nearest reference is a local preference, not proof of continuous joint feasibility.

## Reproduce on BART (from the dedicated worktree)

```bash
(
set -euo pipefail
cd ~/Mr_Robot_worktrees/robotics
source ~/.venvs/mr_robot_develop/bin/activate
SHARED="$VIRTUAL_ENV/bin/python"
MECH="$HOME/.venvs/mr_robot_mechanical/bin/python"
"$SHARED" --version
"$SHARED" -m pip check
"$MECH" --version
"$MECH" -m pip check
OUT="$(mktemp -d)"
PYTHONPATH="$PWD/src/mr_robot_description" "$MECH" \
  src/mr_robot_description/scripts/generate_review_fixtures.py --output "$OUT/mech"
(cd "$OUT/mech" && sha256sum -c --quiet SHA256SUMS && sha256sum SHA256SUMS)
PYTHONPATH="$PWD/src/mr_robot_art:$PWD/src/mr_robot_interfaces" \
  "$SHARED" -m mr_robot_art.handoff --repo-root "$PWD" --output "$OUT/art"
sha256sum "$OUT/art/manifest.json"
ROB_MECH_FIXTURES="$OUT/mech" ROB_ART_FIXTURES="$OUT/art" \
  PYTHONPATH="$PWD/src/mr_robot_control:$PWD/src/mr_robot_interfaces" \
  "$SHARED" -m pytest -q src/mr_robot_control/tests
"$SHARED" -m ruff check src/mr_robot_control
PYTHON="$SHARED" bash scripts/check_foundation.sh
printf 'Offline fixture directory retained: %s\n' "$OUT"
)
```

Root pytest alone does not discover robotics tests. No installation, no editable
package, no dynamic SDF launch. Mechanical interpreter is used only for the
accepted mechanical generator; robotics runs in the shared interpreter.

## Evidence and remaining gates

Sandbox Python 3.13.5, pytest 9.0.2, PyYAML 6.0.3 for accepted mechanical fixture
regeneration: exact accepted manifest matched; 315 robotics pytest cases passed
(40 independent ICD-001 FK targets, 120 independent IK targets with all returned
branches checked, 12 seven-column finite-difference Jacobians, 50 canvas frame
configurations, singular/limit/provenance/malformed/infeasible/continuity tests).
Additional sandbox diagnostics: 1,000 regular/wrist/elbow/combined singular FK/IK
roundtrips with zero failed searches; 1,500 accepted mechanical API frame comparisons
across 100 deterministic states (seed 2901), max component difference 0.
Foundation pytest 60 passed, reference contracts 48 passed, docs manifest passed.
Sandbox Ruff unavailable; BART Python 3.14.4, pip checks and Ruff pending. Owner
verified clean baseline before this increment. No live BART modification, no runtime
or collision evidence. No source/schema/authority changes requested.

ROB-01B next: indexed rail candidate selection, art plan mapping, retracted travel,
continuous path checks, singularity/conditioning policy, geometric collision proxies
and failure evidence. Coordinate Role 05 calibration/payload and Role 06 frame/proxy
alignment. ROB-01C separate runtime candidate requires Master approval before any
motion; MECH-I03 remains open. No physical machine, no actual contact, no execution
records, no dynamics pass, no V-02/03/04/07 closure, no independent merge or Wave C.

## ROB-01B1 — Nominal sampled path feasibility

Increment baseline: owner commit `f704015d5b1f7e31b791e38d077bafcc464b8261`,
verified tree `1d9adc076e08fc00efa2ea8e14dd995ac9b60bfe`. Owner verified
315 robotics tests, 60 foundation tests, 48 contract checks, both approved
Python 3.14.4 environments, mechanical manifest and Ruff before committing.

`path_feasibility.load_canvas` consumes the same verified private kinematics
file and obtains canvas dimensions and world frame from it. `load_review_stroke`
accepts only the exact Wave A ART-01 manifest (SHA-256
`81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a`),
checks the selected plan/source bytes and shared V1 validator, matches preset,
orientation, dimensions and plan ID to the manifest, and preserves the selected
stroke's ordered centered SI points. It is a private fixture adapter, not a
runtime art-plan binding, tool authorization or command handler.

`targets` builds a nominal tool pose with +X toward the surface (-canvas Z),
+Y along canvas X and +Z along -canvas Y. The roll choice is a proposed offline
setting. Positive normal offset is lift. Ordered input vertices and closed
polylines are preserved, without clamping or contact stroke splitting. An
approach and retract at each end use a proposed 0.05 m nominal offset. Every
segment is linearly subdivided with proposed maximum spacing 0.01 m; the first
surface endpoint is labelled contact intent. Labels do not assert actual contact.
Reject invalid points, duplicate consecutive points, nonpositive parameters and
excessive resource requests (4096 total samples, 32 distinct carriage indices).

`assess` uses caller-supplied finite rail indices within authority limits; index
spacing is not a new geometry authority. Each index is evaluated independently,
nearest to the reference carriage first, lower signed coordinate on ties. At
fixed index, greedy reference-nearest IK chooses regular solutions subject to a
proposed 0.15 rad maximum direct adjacent joint displacement. No wrapping across
limits; first sample is an independent IK seed, NOT validated from reference pose.
All tested indices are reported, including partial samples, first failed sample
index and diagnostic reason. The first complete sample sequence is selected; a
failure of the greedy search or finite index grid is NOT proof of infeasibility.
Exact singular samples are rejected; near-singularity conditioning is not bounded.
No exhaustive branch graph, inter-sample joint interpolation guarantee, velocity,
acceleration, time law, swept collision validation, safe initial pose, actual tool
binding or inter-stroke transit. `OFFLINE_SAMPLED_ONLY` is never a motion permit.

B1 uses small-canvas synthetic paths and one accepted closed raster stroke.
Independent ICD-001 mapping tests cover both small-canvas orientations and five
tilts. The 10 cm horizontal test stroke is sampled at five trial rail indices
(-1.30, -0.65, 0, +0.65, +1.30 m). The accepted small landscape vertical raster
stroke contains 35 ordered input points, 143 approach/contact/retract targets
at default settings; all three trial rail indices (-0.65, 0, +0.65 m) solve the
sample sequence. These are nominal sampled IK results, not continuous reach,
clearance, execution or coverage evidence. Tests explicitly exercise unreachable
and singular targets, excessive angular steps, invalid inputs, stale art bytes,
wrong canvas bindings and selection of an alternate index after a failed search.

B2 must consume accepted collision proxies, document exact versus conservative
checks, expose unresolved pairs and propose narrowly scoped intentional interfaces
for Master review. B3 must validate entry/retract/rail travel/inter-stroke paths
before broad coverage. No rail movement is emitted by B1. No new dependency,
shared authority change, dynamic SDF launch or actual execution/deposition record.
MECH-I03 and all runtime gates remain open. Offline sample spacing is NOT the
0.25 mm actual contact gap requirement or a replacement for CDR-001 tolerances.

## ROB-01B2 — conservative offline collision proxy assessment

Starting configuration: owner-confirmed ROB-01B1 commit
`78ea7f81043f257c786065723546450cda54d9d3`, tree
`f0d4e29d37a2e4941fdf659a4ec53669c0d083e8`. DOC-006 unchanged.
No dependencies or changes outside the control package. No runtime launch.

`collision.load_scene(repo, fixtures, kinematics_filename)` verifies the accepted
geometry, seed, manifest, kinematics and matching properties bytes, including
sidecar binding. It uses all accepted box, sphere and local-X cylinder proxies,
including the temporary holder/pen, provisional pedestal transition and exact
miniature clip union. `screen_configuration(scene, q)` returns all unordered
pairs, including fixed/fixed pairs. No exemptions, no collision disable flags.
`screen_interval(scene, pair, q0, q1)` assesses one named pair; `screen_segment`
returns every pair's result on one joint-linear segment. A caller must retain
all results and cannot treat a single successful pair as a scene pass.

### Mathematical scope and numerical settings

For each tested unit world direction n, the support half-width of a box is
sum(h_i * abs(n_local_i)), a sphere is r, a cylinder is
h * abs(n_local_x) + r * hypot(n_local_y, n_local_z). A positive gap between
projections lower-bounds Euclidean distance. Take the maximum of zero and
all tested gaps (center direction, both frame bases, and their cross products),
less the local 1e-10 m numerical guard on each gap. Ignore axes with norm <= 1e-12.
A lower bound >= the CDR-001 0.01 m trial clearance is sufficient. This finite
axis set is not a complete mixed-primitive distance/intersection solver. A
strict center containment or overlapping sphere pair is an intersection witness;
other failed separation tests are CLEARANCE_UNCERTIFIED, not proven collisions.
A true 10 mm gap may fail closed because of the guard or conservative axes.

For a linearly interpolated coordinate interval [a,b] within [0,1], the sum of
absolute coordinate changes times motion coefficients bounds any proxy point's
travel over the full segment. The prismatic ancestor coefficient is 1, and
for a revolute ancestor the coefficient is the sum of downstream origin-offset
norms, local center norm and primitive circumscribed radius. Include maximum
possible downstream prismatic extension. This follows from the triangle
inequality and the arc length bound for a rotation; the accepted model has
unit joint axes. The sum of both proxies' travel bounds times (b-a)/2 bounds
loss of separation away from the midpoint. If midpoint projection clearance
minus that loss and an additional guard is >= 0.01 m, the entire interval is
established for the stated proxies and interpolation in exact arithmetic.
Otherwise subdivide; reject uncleared samples or exhausted intervals. Endpoints
are checked first. Default depth 6, hard maximum 10 (at most 2,049 evaluations
per pair). Shared rigid motion is not cancelled, so the bound is intentionally
loose. The floating-point guard is a proposed engineering margin, not formal
interval arithmetic or a guarantee for arbitrary untrusted geometries. No time
parameterization, actual tracking, complete scene geometry or Cartesian path
bound is implied. Mock Scene constructors are for tests, not trusted authority.

### Pair policy review request (not implemented or approved)

The following exact named pairs or explicitly enumerated groups need Master
and mechanical/materials review before runtime. They are candidate structural
interfaces, NOT a list of automatic exemptions. A joint connection alone does
not prove that overlap outside its mating interface is acceptable.

- rail_bed/carriage; carriage/pedestal; pedestal/pedestal_transition;
  pedestal_transition/shoulder_housing: inspect guide and mating volume.
- shoulder_housing/upper_arm; upper_arm/elbow_housing; elbow_housing/forearm;
  forearm/wrist_housing; wrist_housing/coupling; coupling/holder; holder/pen:
  inspect actual permitted joint and attachment interface geometry.
- panel_backing/trunnion_left; panel_backing/trunnion_right; foot_left/post_left;
  foot_right/post_right; post_left/trunnion_left; post_right/trunnion_right:
  inspect static assembly interfaces.
- panel_backing with clip_left_0, clip_left_1, clip_right_0, clip_right_1 in
  non-miniature presets; panel_backing with clip_left_union and clip_right_union
  in miniature: inspect retaining interfaces; do not exempt robot/clip pairs.

Other observed unresolved pairs are **not** proposed exemptions: pedestal/shoulder_housing,
upper_arm/forearm, pedestal/upper_arm, pedestal_transition/upper_arm,
forearm/wig, forearm/panel_backing and each same-side clip/trunnion pair.
Investigate geometry and alternate IK branches. Nominal pen/panel_backing is
also unresolved: only actual nib-to-valid-surface contact within an approved
phase-specific policy may be allowed. Do not exempt the entire temporary pen
cylinder or any other robot/canvas pair. Coordinate Role 05 payload replacement;
flange stem, guide detail, mount plate and actual tool/contact remain omitted by
accepted properties. No change to canonical geometry or collision pairs here.

### Observed negative evidence

Small landscape vertical canvas, zero coordinates: 325 pairs, 296 established,
24 uncertified and 5 intersection witnesses (pedestal_transition/shoulder_housing
and the four clip/panel pairs). Zero is not a park pose. A nominal 100 mm centered
horizontal stroke at s=0 with 10 mm sampling has 21 total targets (11 contact).
The first contact pose gives 294 established, 25 uncertified and 6 intersection
witnesses, including pedestal_transition/upper_arm. The first contact-to-contact
joint-linear segment gives 294 pair sweeps established and 31 sample-rejected
pairs, including forearm/wig, pen/panel_backing and pedestal_transition/upper_arm.
This is a failed all-pair assessment of one IK branch, not proof that the stroke
is globally infeasible. No exemptions applied, no motion authorized.

Synthetic tests cover clear endpoints with an intervening translation or rotation
collision, a quarter-interval collision after subdivision, an analytically clear
path that initially exhausts its budget, and positive clearance bounds. All 50
accepted configurations screen all pairs at zero, not a coverage guarantee.
B3 integration, branch alternatives, transit and complete workspace evidence are
still blocked on collision-policy/geometry resolution. MECH-I03 and runtime gate
remain open. No formal V1 acceptance.

## ROB-01B3.1 — fail-closed policy review infrastructure

Starting configuration: Master-accepted ROB-01B2 commit
`6f2a1fb2e912180054a0754ca2661be2316f14ea`, tree
`2f77259edca6b64d0d27e08f1be6d8a5e7df4955`. DOC-006 and the accepted
geometry are unchanged. The bounded B3 authorization does not authorize runtime
motion, pair exclusions, new dependencies, or independent integration.

COL-DEC-001 remains controlling; no individual pair exclusion is approved.
COL-DEC-002 is a provisional nib-specific policy for proposed TOOL-01B geometry.
Its complete decision text and exact TOOL-01B geometry bytes are needed before
policy-specific implementation. B2 cannot model cones, annular occupied volumes
or the independent compliance coordinate. No substitution of solid cylinders
for the guide bore, no temporary pen/backing exemption, and no contact-policy
approval is implemented by B3.1.

### Private review API

`collision_policy.review_configuration(repo, fixtures, name, coordinates,
phase=...)` reloads exact hash-bound sidecars, validates coordinates and checks
all pairs. The phase is one of park/transit/approach/contact/retract and is
metadata only. `ConfigurationReview` retains provenance, both sidecar digests,
coordinates, phase, all raw `PairResult` values and same-frame blocker pairs.
Status is `ALL_PROXY_CLEARANCES_ESTABLISHED` only for a nonempty inventory
whose every pair passed B2; otherwise `CONFIGURATION_REJECTED`. Same-frame
blockers identify failed pairs sharing a rigid attachment frame, not an
exemption or a new exact penetration oracle. The canonical entry point has no
rule or pair-filter parameter.

`review_segment(repo, fixtures, name, start, end, max_depth=6)` returns the
complete raw B2 swept-pair inventory with provenance and endpoints. Status is
`ALL_PROXY_SWEEPS_ESTABLISHED` only when all pairs establish clearance, otherwise
`SEGMENT_REJECTED`. This is a joint-linear interval assessment, not a validated
transit, Cartesian path, timing, or execution command. Both review functions
reject empty, incomplete or duplicate inventories.

`review_synthetic_configuration(scene, coordinates, phase=..., rules=...)`
and `review_synthetic_segment(scene, start, end, max_depth=6)` are explicitly
synthetic diagnostic entry points. A `SyntheticRule` specifies a nonempty rule
ID, one exact unordered proxy pair and one private review phase. Unknown pairs,
duplicate IDs, duplicate pair/phase rules and invalid phases are rejected.
Matches are `PHASE_MISMATCH`, `SYNTHETIC_MATCH_ONLY` (raw clearance uncertified),
`INTERSECTION_RETAINED`, or `NO_CLEARANCE_FAILURE`. These are fixture metadata,
not contact eligibility, and never alter the raw pair or aggregate result.
Even a synthetic match against canonical proxy names is only synthetic and
cannot clear a rejection. No rule file loader or runtime permission is added.
Python constructors are not a security boundary; callers must use the canonical
loader and must not trust externally constructed review results as authority.

`check_world_witness(scene, coordinates, pair, point_world_m)` computes strict
common-interior evidence for supplied points. Box margins are minimum local
face distance, sphere margins radial distance to its surface, cylinder margins
the minimum of radial and axial face distances. Positive margins exceeding the
existing B2 1e-10 m guard establish a strict common interior ball at the point
for these modeled primitives. The original `PairResult` is retained unchanged.
This is not a general intersection solver, exact penetration depth, or a
trusted provenance mechanism for caller-constructed scenes.

### Mechanical negative evidence retained

All 50 zero configurations remain rejected, with 276 pairs for miniature
and 325 otherwise. The original first contact segment retains its exact
294 established / 31 rejected pair sweep inventory. The accepted pedestal
and transition boxes share base_link and touch at local Z=.6 m; that rigid
boundary cannot acquire 10 mm separation by changing robot coordinates.
The same-frame blocker is reported without silently filtering any pair.

Additional mechanical witness fixtures (small-landscape-90, s=0, other
coordinates zero) reproduce J2=-30 deg pedestal_transition/upper_arm at
world (5.6,4.194115427318801,1.06), J3=90 deg forearm/wig at
(5.6,3,1.415), and J3=165 deg upper_arm/forearm at (5.6,3.2,1.15).
The shoulder and elbow housing exclusion from the relevant supplied witness
points is independently checked by strict exterior sphere distance; no pair
permission follows from those checks.

For the original 21-sample stroke, independent supplied witness constructions
are retained for pedestal/upper_arm (.300 m along upper_arm local X),
forearm/wig (.250 m along forearm local X), and upper_arm/forearm (.150 m
from the elbow along the interior bisector of the upper-arm back-ray and
forearm forward-ray). Minimum common interior radii across the samples are
approximately 43.200066, 34.103009, and 19.024652 mm respectively; the
bisector point is outside the elbow housing sphere. These strict interior
witnesses coexist with the original B2 uncertified results. The ten 30-degree
zero-pose forearm/backing intersection witnesses across all presets and both
orientations are also retained. These are sampled modeled intersections, not
continuous penetration or refined-mesh evidence.

Alternative IK search, collision-valid park search, transit and workspace
reporting remain subsequent B3 increments. The invariant assembly blocker
precludes all-pair success under the current canonical policy. No attempt
will be marked valid merely because its nonstructural failures improve.
MECH-I03, ROB-I01--I06, runtime approval and formal V1 acceptance remain open.

## ROB-01B3.2T — exact TOOL-01B offline geometry foundation

Independent ROB-DEC-008 checkpoint before COL-DEC-004 predicates. The accepted
TOOL-01B incremental patch supplies exact `pen-v1.json` and
`pen-v1-definition.json`; keep these in an external artifact directory (set
`ROB_TOOL_ARTIFACTS` for tests). Do not copy Role 05 source into this branch.
The geometry hash is `2ffe0fb864a5fae4384c415707cb00bdc5918dbd52cc6e23d1cd9129dfd13fce`.
The definition hash independently recovered from that patch is
`79f3dada0f117402835d00b0f83a7722e84111aaf4c21e7c043e276e9de3237a`.
`tool_geometry.load_tool_scene` binds both byte digests and the unchanged B2
mechanical loader. The increment does not claim reconstruction of the complete
Role 05 tree from its incremental patch or runtime tool definition acceptance.

The separate eight-coordinate private state is `(s,J1,...,J6,compression)`;
compression is finite, SI, inclusive 0 to 0.006 m for geometric analysis only.
`ToolScene.frames` returns modeled `actual_tcp`, not measured state. The holder
is stationary in attachment_face, and pen_slider retracts by compression in -X.
`inverse_actual_tcp` offsets a desired apex target in +tool X by compression
before invoking unchanged seven-coordinate IK. Its output is still seven-axis
nominal IK candidates; the caller retains compression separately. A geometric
6 mm limit does not authorize deposition or bottom-out behavior.

The replacement inventory removes only holder and pen, retaining coupling and
all other accepted mechanical obstacles. Adds holder_core (cylinder),
holder_guide (annulus), pen_body (cylinder), pen_nib (cone). Miniature now 26
proxies/325 pairs; other presets 28/378. `review_tool_configuration` reloads
bound artifacts and returns every unordered pair, exact hashes, eight-coordinate
state, phase metadata, modeled actual TCP and aggregate fail-closed status.
`ToolScene.placed` supplies original world-centered Placed objects for retained
mechanical proxies and source-frame ToolPlaced objects for the four components.
For retained mechanical pairs, B2 classifications and lower bounds are unchanged.
For new pairs, finite candidate projection directions follow B2; support uses
both signs rather than assuming centrally symmetric shapes. For cone with local
axis direction component x and transverse norm r, support is max(x0*x+R*r,x1*x).
Annular external support is that of its convex hull, but containment preserves
bore and an exact coaxial guide/body relative transform enables a guarded radial
separation lower bound. Boundary contacts and sub-10-mm internal guide fit are
NOT allowed. Strict common interior witnesses use finite candidate points and
are not exhaustive; no signed penetration depth is returned. The original
B2 1e-10 m guard and 10 mm threshold remain. No directed rounding proof.

`review_tool_segment` assesses every unordered pair for joint-linear eight-
coordinate interpolation. A conservative attachment-frame enclosing sphere
bounds rotational lever arms across full compliance travel; moving parts have
compression coefficient one, stationary parts zero. Coefficients are summed
per pair even for shared rigid or prismatic motion, intentionally conservative.
Endpoint/midpoint rejection, subdivision budget and clearance bound follow B2.
No automatic exemptions, measured contact, force, material, timing or runtime
behavior. Annular support cannot establish separation from an arbitrary object
inside its bore: only exact loaded coaxial guide/body fit has a specialized
bound. All other uncertain cases remain rejected. No mass ledger or SDF changes.
COL-DEC-002/003 phase-specific eligibility and COL-DEC-004 final mechanical
predicate bounds are separate pending implementation. This increment is not
integrated policy acceptance and does not close ROB-I04.

### ROB-01B3.2M — COL-DEC-004 candidate review (not executable allowances)

External review inputs must be the exact Role 02 recommendation and bindings
JSON (SHA-256 constants in `mechanical_interfaces.py`). Set
`ROB_MECH_POLICY_INPUTS` to their directory for tests. The accepted 50 fixture
bindings are verified against the canonical mechanical loader, complete manifest
bytes, selected sidecars, raw proxy definitions, frame edges and configuration.
The optional TOOL-01B adapter verifies its two exact artifact hashes separately.
No candidate data is copied into canonical geometry or used to relax clearance.

`review_mechanical_configuration(repo, fixtures, name, inputs, coordinates,
phase=..., tool_artifacts=...)` retains the original B3.1 or B3.2T review object
and all its pair results; `candidate(pair)` gives an exact unordered pair lookup.
Seven coordinates apply to the original inventory, eight to the replacement.
`review_mechanical_segment` retains the original swept pair results. Only its
fixed-fixture affine coordinate law is represented; no caller-provided arbitrary
transform, motion callback, or policy list is accepted. For fixed and spherical
interfaces ancestor motion cancels and the local intersection sets are invariant;
rail patch extents are affine in s and contained over the endpoint interval.
Compression does not change the 21 mechanical relationships. No deferred or
replacement internal tool interface inherits a candidate disposition.

The 14 overlap and seven boundary identities have explicit local-set derivations:
box/sphere cap, coaxial cylinder/sphere, box/box intersection, affine rail patch,
and exact rational clipping of the canvas-edge patch against rail X/Z limits.
Rational values are strings representing the exact binary64 input values in the
existing loader, not rounded decimal values. Sphere constraints and cylinder
radial constraints are retained with axial bounds; the canvas patch retains its
vertices in (v,n), with its separate lateral interval. These are analytical
local-model derivations, not interval-rounded world FK or a general collision
solver. Spherical invariance assumes the accepted analytical rotation law; the
canvas patch uses the exact stored affine coefficients. No sample point is
used as proof of the complete permitted set.

A separate conservative literal-decimal containment test evaluates the Role 02
nominal bounds (H and canvas coefficients taken from the bound fixture). Sphere
containment uses a sufficient entire-ball inclusion test, and patch containment
uses all polygon vertices. `SOURCE_*_SET_DERIVED_REVIEW_ONLY` records topology
and source-set derivation, not predicate acceptance. `candidate_disposition`
requires both expected topology and nominal containment; otherwise unresolved.
For boundaries, any nonzero exact signed gap is unresolved, including minute
binary64 discrepancies, with no diagnostic tolerance applied. The conservative
nominal comparison can reject actual contained sets; it is not a new approved
numerical policy. Synthetic exact-decimal cases exercise positive bounds; they
are not canonical allowances. Master must review the source-bound versus nominal
representation semantics before any executable allowance is enabled.

All aggregate statuses are unchanged, regardless of candidate results. The five
confirmed nonexempt interference pairs, temporary tool interfaces and all five
new tool internal recommendations remain outside this policy. Ordinary 10 mm
clearance and the 1e-10 m guard are unchanged. COL-I01 and ROB-I01–I06 remain open.

### ROB-01B3.2M-R1 — source-bound interface representation (COL-DEC-005/006)

`interface_representation.py` adds a separate **review-only** result to B3.2M.
`review_representation_configuration(repo, fixtures, name, inputs, coordinates,
phase=..., tool_artifacts=None)` and `review_representation_segment(repo,
fixtures, name, inputs, start, end, max_depth=6, tool_artifacts=None)` use the
existing exact-byte loaders and all-pair reviews. No original result, candidate
status or ordinary clearance decision is altered. No allowance activation API
exists. COL-I01, COL-I02 and ROB-I06 remain open.

The independent recipe transcribes the accepted MR-01 geometry and the
mechanical sidecar construction formulas for the candidate primitives. The
complete bound frame edges remain mandatory; the independent recipe additionally
checks relative joint axes, parent relations, origins and fixed canvas rotation.
The recipe regenerates binary64 centers and dimensions before comparing them
with the exact accepted records. The nominal companion uses decimal rational
constants; configured height and canvas matrix coefficients are the fixed
accepted source parameters, not a claim of exact transcendental arithmetic.
The nominal region must satisfy Role 02's independently written literal
permitted-set test. The source region is derived from the regenerated faces,
ball and radial constraints or clipped canvas patch before matching the B3.2M
intersection. No observed intersection can enlarge the permitted region.

Each `RepresentationCandidate` preserves `original_topology`, `nominal_topology`,
exact `source_region` and `nominal_region` tuples (axis intervals, optional
sphere center and radius, optional cylinder radius, optional canvas V/N polygon,
ordered normal face locations), and signed gap. For boundary cases the individual
normal face residuals are the exact differences between regenerated source
faces and the ideal common plane. Their absolute sum bounds the signed gap;
the entire source normal interval lies in the independently constructed slab
between those signed face offsets. Tangential confinement follows from the
exact source region, including every vertex of the canvas polygon. A disjoint
interval retains inverted endpoints and is not an occupied contact region.
No epsilon, rounding-to-zero, penetration allowance or global guard change is
introduced. These residual bounds describe only the exact bound source model,
not permissible perturbations, world-frame floating-point roundoff, or hardware.

`SOURCE_REGION_ESTABLISHED_REVIEW_ONLY` means source-region correspondence
with the nominal mechanical construction established for the stored topology.
`SIGNED_RESIDUAL_CONFINED_REVIEW_ONLY` means nonzero signed boundary discrepancy
confined to its independently derived local representation region; it is not
exact tangency or acceptance of the discrepancy. `REPRESENTATION_UNRESOLVED`
means correspondence failed. All preserve the original assessment. The fixed
fixture affine sweep result retains source and nominal regions at both ends;
only the rail tangential patch varies affinely, with the entire rail interval
bounded by the existing B3.2M proof. No other motion law is represented.

All five confirmed interference pairs remain outside this interface inventory.
No tool mating or nib contact candidate has been enabled. These results are
submitted for Master review, not executable collision allowances.

### ROB-01B3.3T — COL-DEC-007 internal tool mating review

`tool_interfaces.review_tool_mating_configuration(repo, fixtures, name, artifacts,
coordinates, phase=...)` and `review_tool_mating_segment(repo, fixtures, name,
artifacts, start, end, max_depth=...)` retain the complete original B3.2T review
as `original`. `status` is exactly the original disposition. These are private
offline diagnostics, not runtime contact, clearance or deposition permission.
Canonical entry points reload the accepted mechanical and TOOL-01B bytes; no
caller-supplied rule or original assessment is accepted.

The independent COL-DEC-007 recipe requires the exact four components, retained
coupling cylinder (including its loaded centre and half-length), mount and
attachment edges, slider axis and full geometric travel. Three local boundary
regions are disk, annular face and cone-base disk; opposite axial half-spaces
and common radial sets establish the entire local intersection. Two other
interfaces have disjoint occupied sets: guide/body radial clearance with bounded
axial engagement, and core/body axial separation. The other five internal pairs
retain ordinary screening; their independent axial lower bounds are diagnostics.
All five mandatory mechanical interference pairs remain non-exempt.

Exact rational strings distinguish nominal decimal, stored-source affine and
constructed local relationships. The nominal formulas use the supplied exact
stored compression coordinate, not a snapped endpoint. The coupling uses the
actual centre/half-length construction; the slider's rounded subtraction is
monotonic over the validated affine coordinate interval. Its half-ulp absolute
bound derives from the accepted translation magnitude, not an observed gap.
The reported constructed engagement and clearance extrema use the rounded
translation endpoints. Boundary face residuals are recorded separately from
signed gap and local construction error. Region tuples use (plane, inner radius,
outer radius) for disks/annuli; (min body start, max body start, guide end,
body radius, bore radius) for guide/body; (core end, min body start, max body
start) for core/body, all SI. No negative gap is rounded to contact.

The actual B3.2T world embedding is audited at each requested endpoint against
its construction and common frame. Exact rational translation residual vectors
are reported even when nonzero. This does **not** establish world-frame
coincidence, exact orthogonality, directed-rounded FK or swept world topology.
The full-interval proof applies only to fixed-fixture local analytical geometry
and the supported affine joint/rail/compression law; it is not inferred from
endpoint world pose sampling. No executable allowance, global tolerance, guard
change, canonical geometry edit, mass-ledger integration or dynamic execution.
The 6 mm compression endpoint is geometric only, not valid deposition authority.

### ROB-01B3.4 — offline replacement mass properties

`mass_properties.review_mass_properties(repo, fixtures, name, artifacts, q)`
consumes the accepted mechanical geometry, dynamics seed, manifest and selected
kinematics/properties sidecars plus both exact TOOL-01B artifacts. `q` is the
existing eight-coordinate `(s, J1..J6, compression)` vector. No caller-supplied
ledger, proxy mass, runtime state, or collision allowance is accepted.

The original mechanical ledger is partitioned by exact identity and ownership:
11 retained bodies (184.80 kg, including the 1.50 kg coupling and the three
4 kg wrist entries), two removed temporary bodies (1.04 kg), and four new
bodies (0.90, 0.10, 0.0398, 0.0002 kg). Decimal mass reconciliation is exact;
ordinary binary64 calculations are used for COM and inertia. There are 15 final
moving-mass entries, totaling 185.84 kg. Collision-only structural proxies
are not new mass entries. Accepted masses are virtual seed assumptions, not
measured CAD masses or validated dynamics.

Each tool component uses its actual uniform primitive: solid cylinder, annulus
(with bore), or solid cone with apex at x1. Component COM and inertia about COM
are independently derived. The retained mechanical COM and principal inertias
come from the exact bound sidecar (not from collision proxy dimensions).
The review returns source-frame bodies, removed bodies, frame-group aggregates,
world-transformed bodies, world aggregate at its COM, and the tool-only aggregate
in attachment and mount coordinates. All tensors are 3x3 about the stated COM,
expressed in the named frame axes, using active R I R^T rotation and the full
parallel-axis tensor m((d dot d) I - d d^T). No inertia is about the world origin.

For fixed robot coordinates, the two-group identity gives full-travel ideal
compression laws for the tool and complete assembly: COM affine in compression,
inertia about combined COM quadratic. If a and b are the fixed and moving group
COMs at zero compression, u the slider axis in the reporting frame, and
mu = M_fixed*M_moving/M_total, their separation is d = b-a+u*compression.
The aggregate inertia is the sum of group COM inertias plus
mu((d dot d) I - d d^T). Coefficients are derived from the zero-compression
groups, not fitted from samples. The returned point evaluation instead uses the
actual accepted rounded local slider and FK transformations at the requested
coordinate. The polynomial describes the ideal fixed-robot translation, not an
exact polynomial in rounded world placement or simultaneous joint motion.
The formulas apply to all valid compression values, including the modeled
6 mm geometric limit. They do not authorize deposition there.

The tests cover every fixture, both joint-limit corners, intermediate and
endpoint compression, independently integrated component moments, independent
origin-based aggregate moments, source aggregate reconciliation, rotation,
products of inertia, source hash mutations, replacement and inventory failures,
and invalid coordinates. Test-only mass-arithmetic comparisons are not collision
policy tolerances. This module does not change geometry, existing collision
results, numerical guards, controller behavior or ROB-01C gating.

### ROB-01B3.5 — Conservative nib/front-face geometric review (partial)

`nib_contact.review_nib_configuration` and `review_nib_segment` add diagnostic
records for the exact `pen_nib` / `panel_backing` pair only. They load the
accepted kinematics/properties, tool geometry and definition via the existing
hash-bound loaders and verify the designated contact metadata, canvas binding,
cone apex, slider direction and backing representation. No new collision IDs,
contact observations, or alternate geometry are accepted through these APIs.
The original complete configuration/segment result and its status are retained;
`other_rejected_pairs` lists every original non-designated rejected pair.

For a represented placement p + R x, binary64 parameters are interpreted as
exact rationals. The dual basis of the actual stored matrix (not its rounded
transpose) defines the backing face and logical active plane. The exact cone
apex and separately rounded compensated TCP are compared without snapping.
Signed coordinates are retained; negative front-plane coordinates do not by
themselves establish intersection with the finite backing volume. Strict
active-rectangle interior membership is a sufficient, conservative subset.
The complete cone lies in the outward closed half-space only if its apex and
entire base disk satisfy the support inequality; squared comparisons avoid
square-root rounding. A unique apex minimum excludes base/side contact. The
alignment test uses the sufficient rational slope 349/10000 < tan(2 degrees),
not a changed angle policy. Positive gap diagnostics require both planes and
both apex/TCP to be strictly between zero and 10 mm in physical normal distance.
No point comparison tolerance, penetration allowance, or clearance reduction
is used. A synthetic exact contact positive test is not canonical eligibility.

For fixed robot coordinates only, each represented slider translation component
and actual TCP component is monotone in the compression coordinate under the
accepted binary64 construction. Endpoint coordinate boxes (including the
rounded interpolation endpoint) enclose all intermediate placements; exact
linear projections and disk support establish sufficient interval confinement.
A positive subsegment diagnostic requires the requested approach/retract phase
and respective decreasing/increasing compression, with a sufficient
componentwise sign proof of non-strict projected-gap monotonicity in both
planes. Mixed signs remain unresolved. It does not prove strict monotonicity,
connection to an exact contact endpoint, an entire transition
from ordinary guarded clearance, or any articulated sweep. Articulated motion
and unsupported interval construction remain unresolved with the original
segment record preserved. Contact at a point requires exact coincidence of the
represented apex and rounded TCP on both designated planes; positive/negative
arithmetic residuals are not converted into contact.

The full original COL-DEC-002/003 texts were not available for this increment;
the accepted TOOL-01B metadata and supplied Master constraints establish only
the conservative geometric subset above. Full phase-policy eligibility is
always unresolved. The modeled `begin`/`sample` argument is not an observed
contact event. No material deposition eligibility, force/lock/calibration or
contact-manifold evidence, runtime authority, or executable allowance is
established. All ordinary clearance results, 26 review-only candidates and
five mandatory interference rejections remain unchanged. ROB-01C stays gated.

### ROB-01B3.5 — consolidated COL-DEC-002/003 review

`nib_contact` and its 106 tests retain the historical conservative partial
checkpoint exactly. Its strict-interior, subthreshold point/subsegment
labels are diagnostics only, not the consolidated decision semantics.
Use `nib_policy.review_contact_policy_configuration` for the new point
review and `review_contact_policy_segment` for a complete proposed contact
segment or staging/contact transition. Neither replaces the original
`tool_geometry` result or changes any pair/aggregate rejection.

The point reviewer includes the **closed artwork rectangle** and excludes
the backing margin, physical side and rear faces. Exact stored artwork
boundaries can correspond to exact decimal boundaries only by the checked
source-width encoding; no neighbourhood of an edge is accepted. It uses
exact dual bases, complete cone apex/base-disk support, and rational brackets
of tan(2 degrees). Ambiguous angle comparisons remain unresolved. Separate
nominal decimal and stored-source attachment offsets, rounded slider
construction, represented cone apex, rounded actual TCP, logical active
plane and represented backing front coordinates are recorded. A positive
or negative signed gap is not tangency. Exact stored construction and
apex/TCP consistency are sufficient conditions, not a general residual
allowance. An inconsistent raw intersection witness cannot become a
candidate. All other pairs must independently meet ordinary clearance.

Transitions load the exact accepted ART-01 plan, source and stroke through
`load_review_stroke`. The first stroke point binds approach, the last
binds retract. The 0.050 m nominal staging target and its stored encoding
are distinct. The stage must be on the exact planned normal line and
independently pass the complete original guarded-clearance inventory.
The shared contact endpoint is reviewed in contact phase. The actual TCP
must match the exact stored planned tangential coordinates; no lateral
radius or tracking tolerance exists. Free transit and park are not
transition phases. A positive near-surface subsegment is not a complete
approach/retraction chain.

`nib_interval` evaluates the eight-coordinate affine **real-arithmetic
reference** with stored fixed matrices, constant constructed revolute
matrices and ideal varying-angle trigonometry. Rational Taylor remainder
and Lipschitz bounds, outward dyadic enclosure, and interval derivatives
cover every cell, not just its samples. Active-region projection,
alignment, unique apex, signed gap, normal-line, height and direction are
recorded separately. Non-strict monotonicity plus strict derivative near
an exact shared zero endpoint can prove reference open-interval positivity.
The real reference is not a certified enclosure of platform libm or
rounded FK. Both endpoint residual intervals are retained; agreement at
endpoints does not prove continuous represented consistency. No interval
budget or exhaustion is evidence of eligibility.

The actual represented reviewer retains exact stationary and conservative
closed fixed-robot compression proofs. A rounded path may plateau near a
zero endpoint, so the closed enclosure does not prove strict positivity
on the open interval. General articulated/rail rounded representation
consistency is still unresolved, and therefore no such path is promoted.
All eight exact and rounded affine coordinate bounds and limits are
reported. No complete canonical approach/retraction or articulated
contact path is established by these predicates. Unresolved is not proof
of penetration or global infeasibility.

Geometric candidate review, synthetic observation eligibility, deposition
eligibility and runtime authority are separate. The latter three are not
established. No contact, force, normal, released or compression
observation is fabricated; Tools continuity and recovery remain outside
this offline geometric reviewer. All 26 other candidates and the five
mandatory nonexempt pairs retain their original dispositions. The ordinary
10 mm guarded clearance, geometry, dependencies, shared schemas and dynamic
execution gates remain unchanged.

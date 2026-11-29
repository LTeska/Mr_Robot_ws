# Mechanical and studio engineering design plan

Revision 0.7.0 | Mandatory pre-implementation design phase. Dimensions are candidates; PDR-003–005 discrete workspace screening exists; PDR-007 adds static checks.

## Design inputs

Original articulated arm on straight V1 working rail; future curved and branched network with full perimeter loop. Candidate six rotary axes with independent carriage coordinate. Full one-sided masterwork coverage is mandatory without the loop. Master canvas 2,000 × 1,500 mm; smaller and portrait formats; horizontal, inclined and vertical orientation. V1 pen and coupling, storage, gallery, wig. Master layout reserves future host corner/chair, paint, cleaning, exchanges and expansion. Design for credible virtual mechanics, not manufacturing drawings or physical certification. Avoid dependence on third-party robot geometry.

Proposed canvas presets (mm, width × height): miniature 150 × 150; small 400 × 300; standard 800 × 600; large 1,200 × 1,000; masterwork 2,000 × 1,500. Custom and portrait sizes supported within verified envelope. Presets other than masterwork are candidates. Prior arm reach 1.8–2.0 m and 3 m rail were preliminary brainstorms, not requirements; rail length must serve studio, not merely canvas.

## Deliverables

All schematics require revision, scale or explicit not-to-scale label, dimension units, frame references, assumptions, component IDs and validation status. Deliver editable sources and dimensioned export; maintain a common geometry parameter source.

| Drawing | Required views / content |
|---|---|
| DWG-001 | V1 and master studio floor plan; room footprint, walls, stations, reserved expansions, rail, access and clearances |
| DWG-002 | Studio elevation and side views; floor/ceiling, mounting heights, working heights, tilt and robot envelope |
| DWG-003 | Workstation assembly, component list, spacing, support structure, canvas offsets and tool access |
| DWG-004 | Canvas station; adjustable support and clamping, size/orientation presets, height/tilt and swept envelope |
| DWG-005 | Rail/carriage; mounting, travel/stop limits, base placement, station reach, clearances |
| DWG-006 | Arm assembly; link geometry, joint locations, offsets, housing envelope, mass/inertia assumptions |
| DWG-007 | Kinematic diagram; axes, transforms, limits, zero pose and joint naming |
| DWG-008 | Universal wrist coupling; alignment, mounting, tool identification and active-tool provision |
| DWG-009 | Pen holder; tool geometry, contact tip/TCP, clearance and calibration |
| DWG-010 | Tool storage and future exchange; slot geometry/spacing, approaches and reserved envelope |
| DWG-011 | Future corner host station; rail enters chair, docking and resting posture, camera space; not a V1 blocker |
| DWG-012 | Cameras and lighting; position, viewing directions/FOV, visibility, interference and future host coverage |
| DWG-013 | Wig/accessory attachment and collision envelopes; future costume provision |
| DWG-014 | Coordinate frame diagram; world, rail, carriage, arm, tool, canvas, stations and cameras |
| DWG-015 | Validated workspace; reachable/dexterous regions, orientation and collision margins, station paths |

## Engineering study sequence

1. Define spatial requirements and initial tool orientation/contact needs; identify supported canvas orientations/presets and future station envelopes.
2. Propose dimensioned V1/master studio alternatives and station spacing; define rail/base/canvas arrangement. Include camera sightlines and service clearance.
3. Build simplified parametric candidates (boxes/cylinders) with joint types/axes/limits, approximate mass/inertia and tool offsets. Compare link dimensions, rail travel, base elevation and station placement.
4. Sample canvas grids across size/orientation and required tool poses; test IK, limits, manipulability/conditioning, clearance and continuous path feasibility. Record method, sampling resolution, failure locations, candidate ranking and reproducible configuration. A point within reach is not proof of tool-pose or path feasibility.
5. Validate transitions and tool-lift indexed rail motion; assess seam-spanning strokes and whether coordinated motion is needed for V1. Verify auxiliary stations, tool approach, gesture envelope, retraction and safe travel. Design actual collision geometry including wig and attachments.
6. Iterate geometry and layout until coverage and motion criteria are justified; finalize original wrist/pen and rail mounting interfaces. Confirm renderer and Gazebo agree on mechanical geometry.
7. Produce drawings, component and parameter tables, frame definitions, traceable analysis results and open-item register. Approve baseline at CDR before dependent implementation.

## Validation requirements and gates

- PDR: candidate layouts, joint-chain concepts, dimensional inputs, trade study and unresolved constraints available for review.
- CDR: approved parametric geometry, drawings DWG-001–015, supported canvas envelope, limits and clearance, analysis evidence, interfaces and ownership. Any deferred drawing detail must be explicitly approved with impact assessment; no implicit pass.
- Evidence: sample coverage by orientation, tool pose constraints, worst-case joint margins/conditioning, collision and path test results, rail travel/transition test, geometry agreement. Report assumptions and untested regions. Simulation accuracy is not proof of real-world manufacturability.

Trial numeric thresholds are proposed in PDR-007; review before freezing and validate during implementation. No geometry-dependent work is authorized by this plan alone.

## DOC-003 simulation-only scope clarification

The owner confirmed the robot will not be physically built. Assembly schematics define virtual envelopes and interfaces, not manufacture. Real-world actuator selection, strength/fatigue calculations, electrical design, machining tolerances and certification are not deliverables. Use plausible virtual constraints, approximate inertia, and reliable simulation contact. Runtime verification remains mandatory for the actual virtual system.

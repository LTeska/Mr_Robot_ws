# TOOL-01A-R2 — residual corrective review

Authorized localized correction following TOOL-01A-R1 source review. Parent
configuration: TOOL-01B commit `3e873691500c391e9f6dee0fc854a9657bf70810`,
tree `3fb265c7bdf9aafaabc23db04f29c9e53200e119`. DOC-006 baseline and
TOOL-01A/R1/B history are preserved; R2 changes no geometry or shared authority.

## TOOL-CR-001-R1

A declared physical upper travel limit is an exclusive deposition boundary,
not an inclusive position acceptance boundary. The effective stop is the lesser
of the declared prismatic joint upper bound and the trial maximum of 0.006 m;
without a declared joint the trial maximum applies. Reject deflection at or
above that stop with LIMIT before TCP consistency can grant contact validity.
Existing lower bound, force, joint identity, position equality and velocity
checks remain. Geometric actual_mount_tcp still represents the full trial
travel including bottom-out; geometric representation is not deposition approval.
No numerical slack is added to the stop comparison.

## TOOL-CR-002-R1

Separate identified pre-active recovery identity and unidentified recovery
obligation. Later missing sequences or declared discontinuities with no active
contact add the unidentified obligation but cannot erase a known identity.
If both obligations exist, consume a consecutive clean released end for the
known identity without the flag, then a separate consecutive clean released end
with recover_unidentified=True and trusted caller confirmation. The flag is
rejected before consumption if any known obligation remains, even for a matching
ID. Neither recovery deposits ink. Ordinary unrelated ends do not clear either
obligation. Previously accepted events and used-ID protections remain intact.
Repeated uncertainty remains latched until recovery. Existing association of
active-contact discontinuities with the active identity is unchanged; this is a
localized correction to the pre-active scope, not a new runtime recovery policy.
The caller must preserve original ordered observations, discontinuities and the
explicit recovery flag (TOOL-DEC-006); a material checkpoint still restores only
material events. Runtime authorization remains gated. Coordinate with active
Roles 03 and 11; no shared schema change.

## Regression evidence

Original R2 reproduction: four targeted cases failed on the exact TOOL-01B tree
(narrow stop equality; pre-active explicit discontinuity; missing sequence;
repeated discontinuity). Corrected suite contains 173 tests, including all 59
TOOL-01B tests. Two earlier valid fixtures now use strictly sub-stop travel;
the earlier contradictory pre-active recovery test is replaced by stronger
parameterized tests. The old fault message assertion is updated to LIMIT /
compliance limit or bottom-out. New tests exercise narrower/equal/wider declared
stops and the no-joint trial case below/at/beyond the stop, prefix preservation,
input immutability, both obligations, premature flag rejection, repeated gaps,
and deterministic replay. Tests use synthetic observations, not execution.

TOOL-I01, TOOL-I02 and ROB-I04 remain open; no collision exemption, runtime
adapter, damping/preload validation, simulation or merge is authorized.

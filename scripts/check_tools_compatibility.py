"""Offline synthetic cross-domain checks; no runtime adapter or collision permission."""
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, sqrt
from pathlib import Path
import sys

from mr_robot_interfaces import ContractError, Validator, canonical_bytes
from mr_robot_materials import Deposition, Surface, SurfaceState
from mr_robot_tools import ContactEvaluator, actual_mount_tcp
from mr_robot_tools.pen_candidate import load_candidate, eligible_nib_pair

ROOT = Path(__file__).resolve().parents[1]
DOWN = [0, sqrt(.5), 0, sqrt(.5)]
EPISODE = 'synthetic-int-c2'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pose(parent, child, xyz, q=None):
    return dict(frame_id=parent, child_frame_id=child, translation_m=xyz,
                rotation_xyzw=q if q is not None else [0, 0, 0, 1])


def observation(cal, seq, cid, phase='begin', delta=.002, u=0., released=False, joint=True):
    # Independently constructed synthetic poses, not inferred from a planned stroke.
    ns = seq * 4_000_000
    joints = [dict(name='pen_compliance', kind='prismatic', position=delta, velocity=0)] if joint else []
    return dict(episode_id=EPISODE, sequence=seq, timestamp_ns=ns, contact_id=cid,
                phase=phase, intended_contact=not released, mount_id=cal.mount_id,
                measured_surface_id=None if released else 'canvas', nib_contact=not released,
                actual_tcp_world=pose('world', 'tool_tip', [u, 0, 1], DOWN),
                mount_world=pose('world', 'tool_mount', [u, 0, 1+.22-delta], DOWN),
                canvas_world=pose('world', 'canvas', [0, 0, 1]),
                force_N=0 if released else .6, normal_world=None if released else [0, 0, 1],
                tool_state=dict(schema_version='1.0.0', kind='tool_state', episode_id=EPISODE,
                                sequence=seq, timestamp_ns=ns, tool_id=cal.tool_id,
                                tool_revision=cal.tool_revision, calibration_valid=True,
                                calibration_revision=cal.calibration_revision, lock_state='locked',
                                joints=joints, axial_deflection_m=delta,
                                actual_mount_tcp=pose('tool_mount', 'tool_tip', [.22-delta, 0, 0])))


def evaluator(v, definition, cal):
    return ContactEvaluator(v, cal, definition, surface_id='canvas', width_m=.4, height_m=.3)


def consumer(v, cal):
    return Deposition(v, Surface(EPISODE, 'canvas', .4, .3), tool_id=cal.tool_id)


def rejected(fn, code=None):
    try:
        fn()
    except ContractError as exc:
        require(code is None or exc.code == code, f'wrong rejection: {exc}')
    else:
        raise ValueError('expected rejection')


def check_limits(v, definition, cal):
    cases = 0
    for upper in (.003, .006, .010, None):
        d = deepcopy(definition)  # synthetic declared-limit variant, never a revised authority
        if upper is None:
            d['active_joint_defs'] = []
        else:
            d['active_joint_defs'][0]['upper'] = upper
        stop = min(.006, upper) if upper is not None else .006
        for offset in (-.000001, 0., .000001):
            e, c = evaluator(v, d, cal), consumer(v, cal)
            first = observation(cal, 0, 'prefix', joint=upper is not None)
            require(c.ingest(e.classify(**first)) is not None, 'missing prefix')
            prefix = c.state.events
            o = observation(cal, 1, 'prefix', 'sample', stop+offset, .0002, joint=upper is not None)
            raw = deepcopy(o)
            r = e.classify(**o)
            require(o == raw and r['contact_valid'] == (offset < 0), 'effective stop')
            event = c.ingest(r)
            require((event is not None) == (offset < 0), 'stop deposition')
            require(c.state.events[:len(prefix)] == prefix, 'prefix changed')
            if offset >= 0:
                require(r['fault']['code'] == 'LIMIT' and c.state.events == prefix, 'stop fault')
            cases += 1
    d = deepcopy(definition)
    d['force_band_N'] = [.4, .7]
    d['active_joint_defs'][0]['lower'] = .001
    d['active_joint_defs'][0]['velocity_limit'] = .05
    e = evaluator(v, d, cal)
    for mutation, code in [('force', 'LIMIT'), ('velocity', 'LIMIT'), ('lower', 'LIMIT'),
                           ('missing', 'DATA_GAP'), ('position', 'CONTACT_FAULT'),
                           ('actual', 'CONTACT_FAULT'), ('nominal', 'CONTACT_FAULT')]:
        o = observation(cal, 0, mutation, delta=.0005 if mutation == 'lower' else .002)
        state = o['tool_state']
        if mutation == 'force':
            o['force_N'] = .8
        elif mutation == 'velocity':
            state['joints'][0]['velocity'] = -.051
        elif mutation == 'missing':
            state['joints'] = []
        elif mutation == 'position':
            state['joints'][0]['position'] = .003
        elif mutation == 'actual':
            o['actual_tcp_world']['translation_m'][2] += .002
        elif mutation == 'nominal':
            state['actual_mount_tcp'] = deepcopy(definition['nominal_mount_tcp'])
        r = e.classify(**o)
        c = consumer(v, cal)
        require(not r['contact_valid'] and r['fault']['code'] == code and c.ingest(r) is None
                and not c.state.events, f'invalid {mutation} deposited')
        cases += 1
    wrong = deepcopy(definition)
    wrong['nominal_mount_tcp']['rotation_xyzw'] = DOWN
    rejected(lambda: evaluator(v, wrong, cal), 'STALE_REVISION')
    require(actual_mount_tcp(cal, .006)['translation_m'][0] == .22-.006, 'geometric stop')
    print(f'LIMIT PASS: {cases} contact cases, nominal axis and geometric bottom-out separation')


def gap(seq, ns):
    return dict(schema_version='1.0.0', kind='discontinuity', episode_id=EPISODE,
                sequence=seq, timestamp_ns=ns, end_ns=ns, stream_id='contact', reason='gap')


def actions(cal):
    def ingest(seq, cid, phase='begin', released=False, **extra):
        return dict(synthetic=True, operation='ingest', observation=observation(
            cal, seq, cid, phase, released=released, u=.0002 if phase == 'sample' else 0.),
            recover_unidentified=False, authorization=None) | extra
    result = [ingest(0, 'prefix'), ingest(1, 'prefix', 'sample'), ingest(2, 'prefix', 'end', True),
              ingest(3, 'known'), dict(synthetic=True, operation='discontinuity', record=gap(0, 12_000_000)),
              ingest(4, 'unrelated', 'end', True), ingest(5, 'blocked'),
              ingest(6, 'known', 'end', True), ingest(7, 'still-blocked'),
              ingest(8, 'release', 'end', True, recover_unidentified=True,
                     authorization='synthetic-review-8'), ingest(9, 'fresh'), ingest(10, 'fresh', 'sample')]
    result[3]['observation']['force_N'] = 0.1
    return result


def execute(v, definition, cal, history, *, trusted=True):
    # This test-local authorization table is not a runtime permission protocol.
    e, c = evaluator(v, definition, cal), consumer(v, cal)
    require(not c.state.events and not c.state.covered(0, 0), 'blank surface fabricated ink')
    rejected(lambda: c.state.checkpoint(timestamp_ns=0, sequence=0, path='blank.json'), 'UNSUPPORTED')
    raw = deepcopy(history)
    prefix = None
    restored_prefix = None
    for a in history:
        require(a['synthetic'] is True, 'non-synthetic input')
        if a['operation'] == 'discontinuity':
            c.discontinuity(a['record'])
            continue
        flag = a['recover_unidentified']
        require(type(flag) is bool and (a['authorization'] == 'synthetic-review-8') == flag,
                'missing or conflicting recovery provenance')
        require(not flag or (trusted and a['observation']['sequence'] == 8), 'unauthorized recovery')
        seq = a['observation']['sequence']
        event = c.ingest(e.classify(**a['observation']), recover_unidentified=flag)
        require((event is not None) == (seq in (0, 1, 9, 10)), f'unexpected deposition at {seq}')
        if seq == 1:
            prefix = c.state.events
        if 2 <= seq <= 8:
            require(c.state.events == prefix, 'material prefix changed during rejection or recovery')
        if seq == 7:
            record, data = c.state.checkpoint(timestamp_ns=28_000_000, sequence=0, path='fault-prefix.json')
            restored_prefix = SurfaceState.restore(v, c.state.surface, record, data)
            require(restored_prefix.events == prefix, 'fault-time material checkpoint prefix')
    require(restored_prefix is not None, 'missing fault-time checkpoint')
    for event in c.state.events[len(prefix):]:
        restored_prefix.apply(event)
    require(restored_prefix.events == c.state.events, 'material prefix plus tail mismatch')
    require(history == raw, 'raw history mutated')
    return c


def check_replay(v, definition, cal):
    history = actions(cal)
    first = execute(v, definition, cal, history)
    encoded = canonical_bytes({'actions': history})
    replay = execute(v, definition, cal, json.loads(encoded)['actions'])
    require(first.state.events == replay.state.events and first.diagnostics == replay.diagnostics,
            'consumer replay mismatch')
    require([x['source_sequences'] for x in first.state.events] == [[0], [0, 1], [9], [9, 10]],
            'authoritative source sequence mismatch')
    rec, payload = first.state.checkpoint(timestamp_ns=40_000_000, sequence=0, path='state.json')
    require((rec, payload) == replay.state.checkpoint(timestamp_ns=40_000_000, sequence=0, path='state.json'),
            'checkpoint replay mismatch')
    restored = SurfaceState.restore(v, first.state.surface, rec, payload)
    require(restored.events == first.state.events and not isinstance(restored, Deposition), 'material-only restore')
    print(f'SYNTHETIC RECOVERY HISTORY SHA256: {sha256(encoded).hexdigest()}')
    print(f'SYNTHETIC RECOVERY HISTORY: {encoded.decode()}')
    print(f'SYNTHETIC MATERIAL EVENTS: {canonical_bytes({'events': first.state.events}).decode()}')
    print(f'SYNTHETIC RECOVERY DIAGNOSTICS: {canonical_bytes({'diagnostics': first.diagnostics}).decode()}')
    print(f'SYNTHETIC CHECKPOINT SHA256: {sha256(payload).hexdigest()}')
    # Missing/conflicting provenance and untrusted caller fail at the adapter boundary.
    for mode in ('missing', 'conflicting', 'unauthorized', 'normalized-only'):
        changed = deepcopy(history)
        if mode == 'missing':
            changed[9]['recover_unidentified'] = False
        elif mode == 'conflicting':
            changed[9]['authorization'] = None
        elif mode == 'normalized-only':
            changed[9]['authorization'] = None
            changed[9]['recover_unidentified'] = False
        try:
            execute(v, definition, cal, changed, trusted=mode != 'unauthorized')
        except ValueError as exc:
            require(('unexpected deposition at 9' in str(exc)) if mode == 'normalized-only' else
                    ('provenance' in str(exc) or 'unauthorized' in str(exc)), 'wrong adapter rejection')
        else:
            raise ValueError('invalid recovery evidence accepted')
    # Exercise premature explicit recovery and reused identity on a fresh consumer.
    e, c = evaluator(v, definition, cal), consumer(v, cal)
    for a in history[:5]:
        if a['operation'] == 'discontinuity':
            c.discontinuity(a['record'])
        else:
            c.ingest(e.classify(**a['observation']))
    prefix = c.state.events
    premature = e.classify(**observation(cal, 4, 'known', 'end', released=True))
    rejected(lambda: c.ingest(premature, recover_unidentified=True), 'CONTACT_FAULT')
    require(c.state.events == prefix, 'premature recovery changed prefix')
    c.ingest(premature)  # same sequence accepted, confirming rejected request did not consume it
    c.ingest(e.classify(**observation(cal, 5, 'release', 'end', released=True)), recover_unidentified=True)
    require(c.ingest(e.classify(**observation(cal, 6, 'known'))) is None and c.state.events == prefix,
            'reused contact identity deposited')
    print('REPLAY PASS: ordered synthetic observations, discontinuity, explicit trusted recovery, '
          '4 events, diagnostics, checkpoint and fresh identity; material-only restore')


def check_raw(v, definition, cal):
    e = evaluator(v, definition, cal)
    for pairs, complete in [([('pen_nib', 'panel_backing')], False),
                            ([('pen_nib', 'panel_backing'), ('holder_core', 'panel_backing')], True),
                            ([], False)]:
        raw = dict(synthetic=True, pairs=pairs, evidence_complete=complete,
                   observation=observation(cal, 0, 'raw'))
        before = deepcopy(raw)
        eligible = eligible_nib_pair(pairs=raw['pairs'], evidence_complete=complete, phase='begin',
                                     intended=True, width_m=.4, height_m=.3, point_canvas=[0, 0, 0],
                                     tcp_canvas=[0, 0, 0], axis_canvas=[0, 0, -1])
        c = consumer(v, cal)
        require(not eligible, 'ambiguous raw collision eligible')
        c.discontinuity(gap(0, 0))  # no normalized contact is fabricated
        require(raw == before and not c.state.events, 'raw evidence lost or fabricated ink')
        print(f'SYNTHETIC RAW REJECTED: {canonical_bytes(dict(raw, pairs=[list(p) for p in raw['pairs']])).decode()}')
    o = observation(cal, 0, 'missing-pose')
    o['actual_tcp_world'] = None
    before = deepcopy(o)
    rejected(lambda: e.classify(**o))
    require(o == before, 'malformed raw pose changed')
    print(f'SYNTHETIC RAW REJECTED: {canonical_bytes(o).decode()}')
    print('RAW PASS: incomplete/multiple collision evidence and missing pose preserved; no invented contact')


def check_mass(mech):
    geometry = json.loads((ROOT / 'src/mr_robot_tools/geometry/pen-v1.json').read_bytes())
    parts = geometry['components']
    require({p['id'] for p in parts} == {'holder_core', 'holder_guide', 'pen_body', 'pen_nib'}, 'tool inventory')
    require(parts[1]['shape'] == 'annulus_x' and parts[1]['bore_radius_m'] == .0095
            and parts[3]['shape'] == 'cone_x', 'primitive identity')
    for key, group in [('stationary_in_attachment', parts[:2]), ('moving_in_slider', parts[2:]),
                       ('nominal_payload_in_mount', parts)]:
        entries = []
        for p in group:
            m, r, length = p['mass_kg'], p['radius_m'], p['x1_m']-p['x0_m']
            inner = p.get('bore_radius_m', 0.)
            cone = p['shape'] == 'cone_x'
            x = p['x0_m']+length/(4 if cone else 2)
            if key == 'nominal_payload_in_mount':
                x += .035 + (.130 if p['frame'] == 'pen_slider' else 0)
            axial = .3*m*r*r if cone else .5*m*(r*r+inner*inner)
            transverse = .15*m*r*r+.0375*m*length**2 if cone else m*(3*(r*r+inner*inner)+length**2)/12
            entries.append((m, x, axial, transverse))
        mass = sum(a[0] for a in entries)
        com = sum(m*x for m, x, _, _ in entries)/mass
        axial = sum(a[2] for a in entries)
        trans = sum(t+m*(x-com)**2 for m, x, _, t in entries)
        expected = geometry[key]
        require(all(isclose(a, b, rel_tol=1e-12, abs_tol=1e-15) for a, b in zip(
            [mass, com, axial, trans, trans], [expected['mass_kg'], expected['com_m'][0],
                                             *[expected['inertia_kg_m2'][i] for i in (0, 4, 8)]])), key)
    configs = sorted(mech.glob('*.properties.json'))
    require(len(configs) == 50, 'mechanical inventory')
    for file in configs:
        data = json.loads(file.read_bytes())
        ledger = data['mass_ledger']
        retained = [x for x in ledger if not x['temporary_payload']]
        removed = [x for x in ledger if x['temporary_payload']]
        require({x['id'] for x in removed} == set(geometry['replace_temporary_ids']) and
                isclose(sum(x['mass_kg'] for x in removed), 1.04), 'temporary payload')
        require(isclose(sum(x['mass_kg'] for x in retained), 184.80) and
                next(x for x in retained if x['id'] == 'coupling')['mass_kg'] == 1.5, 'retained mass')
        require(isclose(sum(x['mass_kg'] for x in retained)+sum(x['mass_kg'] for x in parts), 185.84),
                'replacement ledger mass')
    print('MASS PASS: 50 accepted ledgers, 4 components, 3 assembly/aggregate COM and inertia checks; '
          '185.84 kg replacement arithmetic only')


def main():
    v = Validator(ROOT)
    definition, cal = load_candidate(v, ROOT)
    for name, expected in [('pen-v1.json', definition['geometry']['sha256']),
                           ('pen-v1-definition.json', '79f3dada0f117402835d00b0f83a7722e84111aaf4c21e7c043e276e9de3237a')]:
        require(sha256((ROOT / 'src/mr_robot_tools/geometry' / name).read_bytes()).hexdigest() == expected,
                'artifact hash')
    check_limits(v, definition, cal)
    check_replay(v, definition, cal)
    check_raw(v, definition, cal)
    check_mass(Path(sys.argv[1]))
    print('TOOLS COMPATIBILITY PASS: synthetic only; no runtime authorization or collision exemption')


if __name__ == '__main__':
    main()

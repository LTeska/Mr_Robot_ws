"""Independent offline mass-property verification; no dynamics or clearance authority.

Original full historical review objects and supplementary preparation projections
are hash-bound separately. Arithmetic uses independent rational component moments,
source FK and raw second-moment polynomial aggregation, not production helpers.
"""
from collections import Counter, defaultdict
from dataclasses import asdict
from fractions import Fraction as F
from hashlib import sha256
import json
from math import cos, sin, fsum, isclose

REFERENCE_SHA256 = "b45512a3b195ed3d3e794d2ae0cf865b6dec9b919a8916a5a760a943deb92afb"

def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(row):
    return row['fixture'], tuple(row['coordinates'])


def canonical_digest(rows):
    return sha256(json.dumps(sorted(rows, key=key), sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def project_historical(row):
    return {'fixture': row['fixture'], 'pose': {'lower': 'low', 'upper': 'high'}.get(row['pose'], row['pose']),
            'coordinates': row['coordinates'], 'mass_kg': row['world_aggregate']['mass_kg'],
            'world_com_m': row['world_aggregate']['com_m'], 'world_inertia_kg_m2': row['world_aggregate']['inertia_kg_m2'],
            'payload_mount_com_m': row['payload_in_mount']['com_m'],
            'payload_mount_inertia_kg_m2': row['payload_in_mount']['inertia_kg_m2'], 'status': row['status']}


def verify_populations(historical, preparation, reference):
    h = {key(row): row for row in historical}
    p = {key(row): row for row in preparation}
    require(len(h) == len(historical) and len(p) == len(preparation), 'duplicate mass case')
    require(len(h) == reference['historical']['count'] and len(p) == reference['preparation']['count'], 'mass population count')
    shared = h.keys() & p.keys()
    require(len(shared) == reference['shared'] and len(h.keys() | p.keys()) == reference['unique'], 'mass population overlap')
    require(all(project_historical(h[k]) == p[k] for k in shared), 'shared mass case changed')
    require(canonical_digest(historical) == reference['historical']['canonical_sha256'], 'historical mass digest changed')
    require(canonical_digest(preparation) == reference['preparation']['canonical_sha256'], 'preparation mass digest changed')


def check_mass_reference(repo, fixtures, tool_dir):
    from mr_robot_control.mass_properties import review_mass_properties
    raw = (repo / 'config/regression-mass-reference.json').read_bytes()
    require(sha256(raw).hexdigest() == REFERENCE_SHA256, 'mass reference bytes changed')
    reference = json.loads(raw)
    def digest(path):
        return sha256(path.read_bytes()).hexdigest()

    def check_digest(path, expected):
        actual = digest(path)
        require(actual == expected, (str(path), actual, expected))
        return actual
    manifest = check_digest(fixtures / 'SHA256SUMS', '0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb')
    entries = [line.split() for line in (fixtures / 'SHA256SUMS').read_text().splitlines()]
    require(len(entries) == len({n for _, n in entries}) == 150, 'mass reference: len(entries) == len({n for _, n in entries}) == 150')
    for h, n in entries:
        check_digest(fixtures / n, h)
    require({p.name for p in fixtures.iterdir()} == {n for _, n in entries} | {'SHA256SUMS'}, "mass reference: {p.name for p in fixtures.iterdir()} == {n for _, n in entries} | {'SHA256SUMS'}")
    geometry = check_digest(repo / 'docs/mechanical/specifications/MR-01-mechanical-candidate.yaml', '700c29e31b9155336e60f7488ddb282e731ce1b4c75c16df829ffdab7050ddef')
    seed = check_digest(repo / 'docs/mechanical/specifications/MR-01-dynamics-seed.yaml', '85bb63ed8e9a8cb2979558b739ac950926fef056178a11ad34ca7cf586ac74ad')
    toolhash = check_digest(tool_dir / 'pen-v1.json', '2ffe0fb864a5fae4384c415707cb00bdc5918dbd52cc6e23d1cd9129dfd13fce')
    defhash = check_digest(tool_dir / 'pen-v1-definition.json', '79f3dada0f117402835d00b0f83a7722e84111aaf4c21e7c043e276e9de3237a')
    tool = json.loads((tool_dir / 'pen-v1.json').read_bytes())
    require(tool['geometry_sha256'] == geometry and tool['dynamics_seed_sha256'] == seed, "mass reference: tool['geometry_sha256'] == geometry and tool['dynamics_seed_sha256'] == seed")
    require(tool['replace_temporary_ids'] == ['holder', 'pen'] and tool['retain_robot_side_id'] == 'coupling', "mass reference: tool['replace_temporary_ids'] == ['holder', 'pen'] and tool['retain_robot_side_id'] == 'coupling'")
    Z = (0.0, 0.0, 0.0)
    E = tuple((tuple((float(i == j) for j in range(3))) for i in range(3)))
    axes = range(3)

    def dot(a, b):
        return fsum((x * y for x, y in zip(a, b)))

    def add(a, b):
        return tuple((x + y for x, y in zip(a, b)))

    def sub(a, b):
        return tuple((x - y for x, y in zip(a, b)))

    def scale(a, s):
        return tuple((s * x for x in a))

    def mv(A, v):
        return tuple((dot(r, v) for r in A))

    def trans(A):
        return tuple(zip(*A))

    def mm(A, B):
        return tuple((tuple((dot(r, c) for c in trans(B))) for r in A))

    def compose(a, b):
        return (add(a[0], mv(a[1], b[0])), mm(a[1], b[1]))

    def diagonal(d):
        return tuple((tuple((d[i] if i == j else 0.0 for j in axes)) for i in axes))

    def rotation(axis, t):
        x, y, z = axis
        K = ((0, -z, y), (z, 0, -x), (-y, x, 0))
        c, s = (cos(t), sin(t))
        return tuple((tuple((c * (i == j) + (1 - c) * axis[i] * axis[j] + s * K[i][j] for j in axes)) for i in axes))

    def frames(edges, q):
        result = {'world': (Z, E)}
        index = 0
        for edge in edges:
            origin = edge['origin']
            pose = (tuple(origin['translation_m']), tuple(map(tuple, origin['rotation_row_major'])))
            if edge['kind'] != 'fixed':
                axis = edge['axis_child_zero']
                val = q[index]
                index += 1
                require(edge['position_limits'][0] <= val <= edge['position_limits'][1], "mass reference: edge['position_limits'][0] <= val <= edge['position_limits'][1]")
                motion = (scale(axis, val), E) if edge['kind'] == 'prismatic' else (Z, rotation(axis, val))
                pose = compose(pose, motion)
            result[edge['child']] = compose(result[edge['parent']], pose)
        require(index == 7, 'mass reference: index == 7')
        return result

    def component(p):
        m, a, b, r = (F(str(p[k])) for k in ('mass_kg', 'x0_m', 'x1_m', 'radius_m'))
        bore = F(str(p.get('bore_radius_m', 0)))
        length = b - a
        w = (F(1), F(-2), F(1)) if p['shape'] == 'cone_x' else (F(1),)

        def integral(k):
            return sum((v / F(i + k + 1) for i, v in enumerate(w)))
        et = integral(1) / integral(0)
        et2 = integral(2) / integral(0)
        varx = length ** 2 * (et2 - et ** 2)
        vary = (r * r * (1 - 2 * et + et2) + bore * bore) / 4 if p['shape'] == 'cone_x' else (r * r + bore * bore) / 4
        com = a + length * et
        moment = (2 * m * vary, m * (varx + vary), m * (varx + vary))
        return (p['id'], p['frame'], float(m), (float(com), 0.0, 0.0), diagonal(tuple(map(float, moment))))
    parts = tuple((component(p) for p in tool['components']))
    require(tuple((b[0] for b in parts)) == ('holder_core', 'holder_guide', 'pen_body', 'pen_nib'), "mass reference: tuple((b[0] for b in parts)) == ('holder_core', 'holder_guide', 'pen_body', 'pen_nib')")
    require(tuple((b[1] for b in parts)) == ('attachment_face', 'attachment_face', 'pen_slider', 'pen_slider'), "mass reference: tuple((b[1] for b in parts)) == ('attachment_face', 'attachment_face', 'pen_slider', 'pen_slider')")
    require(tuple((b[2] for b in parts)) == (0.9, 0.1, 0.0398, 0.0002), 'mass reference: tuple((b[2] for b in parts)) == (0.9, 0.1, 0.0398, 0.0002)')

    def mechanical_body(row):
        return (row['id'], row['frame'], float(row['mass_kg']), tuple(row['com_m']), diagonal(row['principal_kg_m2']))

    def transformed(b, pose, frame):
        identity, _, mass, c, tensor = b
        p, R = pose
        return (identity, frame, mass, add(p, mv(R, c)), mm(mm(R, tensor), trans(R)))

    def moment_law(bodies, slopes):
        mass = fsum((b[2] for b in bodies))
        anchor = bodies[0][3]
        coeff = [tuple((fsum((b[2] * (b[3][i] - anchor[i] if k == 0 else slopes[b[0]][i]) for b in bodies)) / mass for i in axes)) for k in range(2)]

        def raw(k, i, j):
            terms = []
            for ident, _, m, c, tensor in bodies:
                a = sub(c, anchor)
                b = slopes[ident]
                if k == 0:
                    terms.append((fsum((tensor[d][d] for d in axes)) / 2 if i == j else 0.0) - tensor[i][j] + m * a[i] * a[j])
                elif k == 1:
                    terms.append(m * (a[i] * b[j] + b[i] * a[j]))
                else:
                    terms.append(m * b[i] * b[j])
            return fsum(terms)

        def centered(k, i, j):
            return raw(k, i, j) - mass * fsum((coeff[a][i] * coeff[k - a][j] for a in range(2) if 0 <= k - a < 2))
        tensors = []
        for k in range(3):
            S = tuple((tuple((centered(k, i, j) for j in axes)) for i in axes))
            trace = fsum((S[i][i] for i in axes))
            tensors.append(tuple((tuple(((trace if i == j else 0.0) - S[i][j] for j in axes)) for i in axes)))
        return (mass, add(anchor, coeff[0]), coeff[1], *tensors)

    def aggregate(bodies):
        mass, center, _, tensor, _, _ = moment_law(bodies, {b[0]: Z for b in bodies})
        return (mass, center, tensor)
    counts = Counter()
    maxima = defaultdict(float)
    historical = []
    preparation = []

    def close(actual, expected, category):
        if isinstance(expected, (list, tuple)):
            require(len(actual) == len(expected), 'mass reference: len(actual) == len(expected)')
            for a, e in zip(actual, expected):
                close(a, e, category)
            return
        err = abs(actual - expected)
        maxima[category] = max(maxima[category], err)
        abs_tol = 2e-11 if category.startswith('world') else 2e-13
        require(isclose(actual, expected, abs_tol=abs_tol, rel_tol=2e-13), (category, actual, expected, err))
        counts['scalar_comparisons'] += 1

    def check_body(actual, expected, category):
        require((actual.id, actual.frame) == expected[:2], 'mass reference: (actual.id, actual.frame) == expected[:2]')
        require(actual.mass_kg == expected[2], 'mass reference: actual.mass_kg == expected[2]')
        close(actual.com_m, expected[3], category + '_com')
        close(actual.inertia_kg_m2, expected[4], category + '_inertia')

    def check_aggregate(actual, bodies, frame, category):
        require(actual.frame == frame and len(actual.constituent_ids) == len(bodies) and (set(actual.constituent_ids) == {b[0] for b in bodies}), 'mass reference: actual.frame == frame and len(actual.constituent_ids) == len(bodies) and (set(actual.constituent_ids) == {b[0] for b in bodies})')
        m, c, tensor = aggregate(bodies)
        close(actual.mass_kg, m, category + '_mass')
        close(actual.com_m, c, category + '_com')
        close(actual.inertia_kg_m2, tensor, category + '_inertia')

    def check_law(actual, bodies, slopes, frame, category):
        require(actual.frame == frame and tuple(actual.travel_m) == (0.0, 0.006), 'mass reference: actual.frame == frame and tuple(actual.travel_m) == (0.0, 0.006)')
        _, c0, c1, I0, I1, I2 = moment_law(bodies, slopes)
        for field, ref in [('com0_m', c0), ('com_per_m', c1), ('inertia0_kg_m2', I0), ('inertia_per_m', I1), ('inertia_per_m2', I2)]:
            close(getattr(actual, field), ref, category + '_' + field)
    axis = tuple(tool['slider_axis_in_attachment'])
    slider = tuple(tool['unloaded_slider_in_attachment_m'])
    mount = tuple(tool['attachment_face_in_mount_m'])
    require(axis == (-1, 0, 0) and tuple(tool['compliance']['travel_m']) == (0.0, 0.006), "mass reference: axis == (-1, 0, 0) and tuple(tool['compliance']['travel_m']) == (0.0, 0.006)")
    local0 = parts[:2] + tuple((transformed(b, (slider, E), 'attachment_face') for b in parts[2:]))
    local_slopes = {b[0]: axis if b[0] in ('pen_body', 'pen_nib') else Z for b in local0}
    expected_retained = {'carriage', 'pedestal', 'shoulder_housing', 'upper_arm', 'elbow_housing', 'forearm', 'wrist_roll', 'wrist_pitch', 'wrist_center', 'coupling', 'wig'}
    expected_removed = {'holder', 'pen'}
    for file in sorted(fixtures.glob('*.kinematics.json')):
        name = file.name
        k = json.loads(file.read_bytes())
        propfile = fixtures / name.replace('.kinematics.', '.properties.')
        p = json.loads(propfile.read_bytes())
        require(p['kinematics_sha256'] == digest(file) and p['geometry_sha256'] == geometry and (p['dynamics_seed_sha256'] == seed), "mass reference: p['kinematics_sha256'] == digest(file) and p['geometry_sha256'] == geometry and (p['dynamics_seed_sha256'] == seed)")
        rows = p['mass_ledger']
        retained = tuple((mechanical_body(b) for b in rows if not b['temporary_payload']))
        removed = tuple((mechanical_body(b) for b in rows if b['temporary_payload']))
        require(len(retained) == 11 and {b[0] for b in retained} == expected_retained and (len(removed) == 2) and ({b[0] for b in removed} == expected_removed), 'mass reference: len(retained) == 11 and {b[0] for b in retained} == expected_retained and (len(removed) == 2) and ({b[0] for b in removed} == expected_removed)')
        require(all((b['owner'] == ('05' if b['temporary_payload'] else '02') for b in rows)), "mass reference: all((b['owner'] == ('05' if b['temporary_payload'] else '02') for b in rows))")
        require([b[2] for b in retained if b[0] == 'coupling'] == [1.5], "mass reference: [b[2] for b in retained if b[0] == 'coupling'] == [1.5]")
        require(sum((F(str(b[2])) for b in retained)) == F('184.80') and sum((F(str(b[2])) for b in removed)) == F('1.04'), "mass reference: sum((F(str(b[2])) for b in retained)) == F('184.80') and sum((F(str(b[2])) for b in removed)) == F('1.04')")
        allb = retained + parts
        require(len(allb) == 15 and sum((F(str(b[2])) for b in allb)) == F('185.84'), "mass reference: len(allb) == 15 and sum((F(str(b[2])) for b in allb)) == F('185.84')")
        bounds = [e['position_limits'] for e in k['joints'] if e['kind'] != 'fixed']
        poses = {'zero': (0.0,) * 7, 'rotated': (0.7, 0.6, -0.8, 1.1, -0.4, 0.5, -0.9), 'low': tuple((b[0] for b in bounds)), 'high': tuple((b[1] for b in bounds))}
        for label, q in poses.items():
            f = frames(k['joints'], q)
            f['pen_slider'] = compose(f['attachment_face'], (slider, E))
            world0 = tuple((transformed(b, f[b[1]], 'world') for b in allb))
            wslopes = {b[0]: mv(f['attachment_face'][1], axis) if b[1] == 'pen_slider' else Z for b in allb}
            for delta in (0.0, 0.001, 0.00123456789, 0.003, 0.00432198765, 0.005, 0.006):
                r = review_mass_properties(repo, fixtures, name, tool_dir, (*q, delta))
                require(r.status == 'OFFLINE_MASS_PROPERTIES_ONLY' and r.fixture == name and (r.coordinates == (*q, delta)), "mass reference: r.status == 'OFFLINE_MASS_PROPERTIES_ONLY' and r.fixture == name and (r.coordinates == (*q, delta))")
                require(dict(r.source_hashes) == {'geometry': geometry, 'dynamics_seed': seed, 'manifest': manifest, 'kinematics': digest(file), 'properties': digest(propfile), 'tool': toolhash, 'tool_definition': defhash}, "mass reference: dict(r.source_hashes) == {'geometry': geometry, 'dynamics_seed': seed, 'manifest': manifest, 'kinematics': digest(file), 'properties': digest(propfile), 'tool': toolhash, 'tool_definition': defhash}")
                for field, expected in [('retained', retained), ('removed', removed), ('replacement', parts)]:
                    actual = getattr(r, field)
                    require(len(actual) == len(expected), 'mass reference: len(actual) == len(expected)')
                    by_id = {b.id: b for b in actual}
                    require(set(by_id) == {b[0] for b in expected}, 'mass reference: set(by_id) == {b[0] for b in expected}')
                    for b in expected:
                        check_body(by_id[b[0]], b, 'source')
                groups = defaultdict(list)
                for b in allb:
                    groups[b[1]].append(b)
                require(len(r.frame_aggregates) == len(groups) and {g.frame for g in r.frame_aggregates} == set(groups), 'mass reference: len(r.frame_aggregates) == len(groups) and {g.frame for g in r.frame_aggregates} == set(groups)')
                for group in r.frame_aggregates:
                    check_aggregate(group, groups[group.frame], group.frame, 'local_group')
                f['pen_slider'] = compose(f['attachment_face'], (add(slider, scale(axis, delta)), E))
                world = tuple((transformed(b, f[b[1]], 'world') for b in allb))
                require(len(r.world_bodies) == 15 and {b.id for b in r.world_bodies} == {b[0] for b in world}, 'mass reference: len(r.world_bodies) == 15 and {b.id for b in r.world_bodies} == {b[0] for b in world}')
                for actual, expected in zip(r.world_bodies, world):
                    check_body(actual, expected, 'world_body')
                check_aggregate(r.world_aggregate, world, 'world', 'world_aggregate')
                require(r.world_aggregate.mass_kg == 185.84, 'mass reference: r.world_aggregate.mass_kg == 185.84')
                local = parts[:2] + tuple((transformed(b, (add(slider, scale(axis, delta)), E), 'attachment_face') for b in parts[2:]))
                check_aggregate(r.payload_in_attachment, local, 'attachment_face', 'attachment')
                check_aggregate(r.payload_in_mount, tuple((transformed(b, (mount, E), 'tool_mount') for b in local)), 'tool_mount', 'mount')
                check_law(r.payload_compression_law, local0, local_slopes, 'attachment_face', 'local_law')
                check_law(r.world_compression_law, world0, wslopes, 'world', 'world_law')
                for agg, law, cat in [(r.world_aggregate, r.world_compression_law, 'world_evaluation'), (r.payload_in_attachment, r.payload_compression_law, 'local_evaluation')]:
                    close(agg.com_m, add(law.com0_m, scale(law.com_per_m, delta)), cat + '_com')
                    close(agg.inertia_kg_m2, tuple((tuple((law.inertia0_kg_m2[i][j] + delta * law.inertia_per_m[i][j] + delta ** 2 * law.inertia_per_m2[i][j] for j in axes)) for i in axes)), cat + '_inertia')
                full = asdict(r)
                historical_pose = {'low': 'lower', 'high': 'upper'}.get(label, label)
                full['pose'] = historical_pose
                if delta in (0.0, 0.00123456789, 0.003, 0.00432198765, 0.006):
                    historical.append(full)
                if delta in (0.0, 0.001, 0.003, 0.005, 0.006):
                    preparation.append(project_historical(full))
                counts.update(cases=1, retained_entries=11, removed_entries=2, replacement_entries=4, world_entries=15, compression_laws=2)
        counts['fixtures'] += 1
    require(counts['fixtures'] == 50 and counts['cases'] == 1400 and counts['compression_laws'] == 2800 and counts['scalar_comparisons'] == 918400, 'mass oracle coverage changed')
    verify_populations(historical, preparation, reference)
    print('MASS PROPERTY PASS: 50 fixtures / 1400 unique cases / 1000 historical / 1000 preparation / 600 shared; 918400 scalar comparisons / 2800 compression laws; 15 entries / 185.84 kg; offline only')
    print('MASS ARITHMETIC DIAGNOSTICS:', json.dumps(dict(maxima), sort_keys=True))

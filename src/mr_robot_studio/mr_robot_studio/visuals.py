"""Original offline visual candidates; no runtime assembly or collision authority."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from mr_robot_interfaces import canonical_bytes

from .blockout import DIGEST, GEOMETRY, IDENTITY, build, mesh_bytes

# Pin the accepted frame register and proxy implementation as well as MR-01.
FRAME_REGISTER = 'design/MECH-01F-handoff.md'
PROXY_SOURCE = 'src/mr_robot_description/mr_robot_description/mechanical_properties.py'
AUTHORITIES = {
    GEOMETRY: DIGEST,
    FRAME_REGISTER: 'e9f3e7d245d5eca822254d97d1c496fc51797e55a55e2118428b8f74c11d678f',
    PROXY_SOURCE: '6dd7cf8076f565554b9496f5e6013f2eef1996f215693f8a810037cbd8a0bea0',
}
PALETTE = {
    'cream_enamel': (.76, .72, .60), 'petrol_enamel': (.075, .23, .25),
    'graphite': (.12, .13, .14), 'bronze': (.55, .33, .15),
    'steel': (.39, .42, .43), 'wig_dark': (.17, .075, .035),
    'wig_light': (.29, .14, .055), 'holder': (.16, .18, .19),
    'pen_body': (.10, .20, .22), 'nib': (.045, .045, .045),
    'oak': (.40, .25, .14), 'oak_light': (.49, .32, .19),
    'oak_dark': (.30, .17, .09), 'plaster': (.84, .76, .64),
    'metal': (.24, .27, .28), 'blank_canvas': (.92, .89, .81),
    'gallery_wood': (.27, .15, .085), 'wall_warm': (.78, .69, .56),
}


def materials(names):
    lines = ['# Original procedural diffuse colors; no textures']
    for name in sorted(names):
        lines.extend((f'newmtl {name}', 'Kd ' + ' '.join(map(str, PALETTE[name]))))
    return ('\n'.join(lines) + '\n').encode()


class Mesh:
    """Simple planar-face OBJ, metres, local right-handed Z-up frame."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.part = None

    def face(self, vertices, material):
        start = len(self.vertices) + 1
        self.vertices.extend(vertices)
        self.faces.append((self.part, material, tuple(range(start, start+len(vertices)))))

    def box(self, low, high, side, top=None):
        a, b, c = low
        d, e, f = high
        v = [(a,b,c),(d,b,c),(d,e,c),(a,e,c),(a,b,f),(d,b,f),(d,e,f),(a,e,f)]
        for i, indices in enumerate(((0,3,2,1),(0,1,5,4),(1,2,6,5),
                                     (2,3,7,6),(3,0,4,7),(4,5,6,7))):
            self.face([v[j] for j in indices], top if i == 5 and top else side)

    def lathe(self, center, radii, rings, bands, sides=16):
        """X-axis profile (x,r) scaled by radii; poles are single vertices per face."""
        def point(x, r, i):
            t = 2*math.pi*i/sides
            return (center[0]+x*radii[0], center[1]+r*math.cos(t)*radii[1],
                    center[2]+r*math.sin(t)*radii[2])

        for j, ((x0, r0), (x1, r1)) in enumerate(zip(rings, rings[1:])):
            for i in range(sides):
                a, b = point(x0, r0, i), point(x0, r0, i+1)
                c, d = point(x1, r1, i+1), point(x1, r1, i)
                # Circumferential then axial => outward on +Y side.
                face = [a, c, d] if r0 == 0 else [a, b, d] if r1 == 0 else [a, b, c, d]
                # An elliptical profile can make quads nonplanar if rings shift;
                # these coaxial, homothetic rings are planar.
                self.face(face, bands[j])
        for end, reverse, mat in ((rings[0], True, bands[0]), (rings[-1], False, bands[-1])):
            x, r = end
            if r:
                ids = range(sides-1, -1, -1) if reverse else range(sides)
                self.face([point(x, r, i) for i in ids], mat)

    def ellipsoid(self, center, radii, color, sides=12):
        rings = [(-1., 0.), (-.8660254, .5), (-.5, .8660254), (0., 1.),
                 (.5, .8660254), (.8660254, .5), (1., 0.)]
        self.lathe(center, radii, rings, [color]*6, sides)

    def obj(self, name):
        lines = ['# Offline frame-local visual; metres, Z up', 'mtllib '+name+'.mtl']
        # Weld equal serialized coordinates; omit unused vertices after panel partition.
        lookup = {}
        remap = {}
        for _, _, ids in self.faces:
            for i in ids:
                key = tuple(format(0. if abs(v) < 5e-10 else v, '.9f')
                            for v in self.vertices[i-1])
                if key not in lookup:
                    lookup[key] = len(lookup)+1
                    lines.append('v '+' '.join(key))
                remap[i] = lookup[key]
        last = None
        for part, mat, ids in self.faces:
            if part != last:
                lines.append('o '+part)
                last = part
            lines.extend(('usemtl '+mat, 'f '+' '.join(str(remap[i]) for i in ids)))
        return ('\n'.join(lines)+'\n').encode()


def specifications():
    """Hash-bound transcription of the accepted local collision proxies, not new proxies."""
    def box(name, frame, center, size):
        return dict(id=name, frame_id=frame, shape='box', center_m=center, size_m=size)

    def cylinder(name, frame, length, radius):
        return dict(id=name, frame_id=frame, shape='cylinder_x', center_m=(length/2,0,0),
                    length_m=length, radius_m=radius)

    def sphere(name, frame, center, radius):
        return dict(id=name, frame_id=frame, shape='sphere', center_m=center, radius_m=radius)

    return [box('carriage','rail_carriage',(0,0,.125),(.65,.65,.25)),
            box('pedestal','base_link',(0,0,.30),(.4,.4,.6)),
            box('pedestal_transition','base_link',(0,0,.675),(.4,.4,.15)),
            sphere('shoulder_housing','shoulder_yaw',(0,0,0),.14),
            cylinder('upper_arm','upper_arm',1.35,.10),
            sphere('elbow_housing','upper_arm',(1.35,0,0),.13),
            cylinder('forearm','forearm',1.60,.09),
            sphere('wrist_housing','wrist_center',(0,0,0),.11),
            box('wig','wig_reference',(0,0,0),(.36,.30,.22)),
            cylinder('coupling','tool_mount',.035,.055),
            cylinder('holder','attachment_face',.13,.035),
            cylinder('pen','holder_end',.055,.009)]


def component(spec):
    name, center, shape = spec['id'], spec['center_m'], spec['shape']
    m = Mesh()
    m.part = name
    if name == 'wig':
        # Original clustered curled silhouette. No human likeness or mounting plate.
        # All lobes are contained in the accepted reference-centered proxy box.
        for row, x in enumerate((-.105, -.035, .035, .105)):
            for col, y in enumerate((-.085, 0., .085)):
                m.part = f'curl_{row}_{col}'
                z = .014 if (row+col) % 2 else .026
                m.ellipsoid((x, y, z), (.068,.060,.080),
                            'wig_dark' if (row+col)%2 else 'wig_light')
        m.part = 'wig_underlayer'
        m.ellipsoid((0.,0.,-.035),(.17,.14,.070),'wig_dark',16)
    elif shape == 'box':
        # Material panels partition the proxy volume; no protruding decoration.
        lo = tuple(c-d/2 for c,d in zip(center,spec['size_m']))
        hi = tuple(c+d/2 for c,d in zip(center,spec['size_m']))
        a,b,c = lo
        d,e,f = hi
        m.box(lo,hi,'petrol_enamel' if name == 'pedestal' else 'graphite','bronze')
        # Replace the four side faces with inset color panels, not overlapping overlays.
        del m.faces[1:5]
        for i, (p,q) in enumerate((((a,b),(d,b)),((d,b),(d,e)),
                                  ((d,e),(a,e)),((a,e),(a,b)))):
            for j,(t0,t1,z0,z1,mat) in enumerate((
                    (0,1,c,c+.15*(f-c),'graphite'),
                    (0,1,f-.12*(f-c),f,'bronze'),
                    (0,.12,c+.15*(f-c),f-.12*(f-c),'petrol_enamel'),
                    (.88,1,c+.15*(f-c),f-.12*(f-c),'petrol_enamel'),
                    (.12,.88,c+.15*(f-c),f-.12*(f-c),'cream_enamel'))):
                m.part = f'{name}_panel_{i}_{j}'
                def pt(t,z):
                    return (p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]),z)
                m.face([pt(t0,z0),pt(t1,z0),pt(t1,z1),pt(t0,z1)],mat)
    elif shape == 'sphere':
        r = spec['radius_m']
        m.ellipsoid(center,(r,r,r),'graphite',16)
        # Color bands on the actual sphere surface; no separate protruding fasteners.
        m.faces = [(p, 'bronze' if 16 <= i < 32 or 64 <= i < 80 else
                    'petrol_enamel' if 32 <= i < 64 else mat, ids)
                   for i,(p,mat,ids) in enumerate(m.faces)]
    else:
        length, radius = spec['length_m'], spec['radius_m']
        if name == 'pen':
            profile = [(0,.93),(.55,.93),(.76,.65),(.94,.16),(1,0.)]
            colors = ['pen_body','pen_body','bronze','nib']
        elif name == 'holder':
            profile = [(0,.88),(.12,1),(.28,1),(.78,.78),(.9,.91),(1,.7)]
            colors = ['steel','bronze','holder','graphite','steel']
        elif name == 'coupling':
            profile = [(0,.86),(.2,1),(.8,1),(1,.86)]
            colors = ['steel','bronze','steel']
        else:
            profile = [(0,.76),(.08,1),(.16,1),(.22,.8),(.78,.8),(.84,1),(.92,1),(1,.76)]
            colors = ['graphite','bronze','petrol_enamel','cream_enamel',
                      'petrol_enamel','bronze','graphite']
        m.lathe((0,0,0),(length,radius,radius),profile,colors)
    return m


def styled_studio(layout):
    """Recolor original world-baked geometry; preserve the blank canvas face exactly."""
    lines = mesh_bytes(layout).decode().splitlines()
    out = []
    name = ''
    for line in lines:
        if line.startswith('mtllib '):
            line = 'mtllib studio.mtl'
        if line.startswith('o '):
            name = line[2:]
        if line == 'usemtl wood':
            color = ('gallery_wood' if name == 'gallery_display' else
                     'oak_dark' if name.startswith(('foot_', 'post_')) else
                     'oak_light' if name == 'panel_backing' else 'oak')
            line = 'usemtl '+color
        if line == 'usemtl plaster' and name != 'rear_wall':
            line = 'usemtl wall_warm'
        out.append(line)
    # Replace the floor's top face with an original staggered plank pattern, no overlays.
    floor_end = out.index('o rear_wall')
    if out[floor_end-1] != 'f 21 22 23 24':
        raise ValueError('unexpected floor face in blockout')
    del out[floor_end-2:floor_end]
    plank = Mesh()
    plank.part = 'floor_planks'
    for row in range(41):
        y0,y1 = row*.2,(row+1)*.2
        edges = [0.] + ([.75] if row%2 else [])
        while edges[-1]+1.5 < 9.:
            edges.append(edges[-1]+1.5)
        edges.append(9.)
        for col,(x0,x1) in enumerate(zip(edges,edges[1:])):
            plank.face([(x0,y0,0),(x1,y0,0),(x1,y1,0),(x0,y1,0)],
                       ('oak','oak_light','oak_dark')[(row*7+col*5)%3])
    n = sum(line.startswith('v ') for line in out)
    out.append('o floor_planks')
    for p in plank.vertices:
        out.append('v '+' '.join(format(v,'.9f') for v in p))
    for _, mat, ids in plank.faces:
        out.extend(('usemtl '+mat,'f '+' '.join(str(i+n) for i in ids)))
    return ('\n'.join(out)+'\n').encode()


def generate(repo: Path, output: Path):
    for path,digest in AUTHORITIES.items():
        if sha256((repo/path).read_bytes()).hexdigest() != digest:
            raise ValueError('STALE_REVISION: '+path)
    layout = build(repo,'masterwork','landscape',0.)
    payloads = {}
    bindings = []
    for spec in specifications():
        name = spec['id']
        folder = 'tools' if name in ('holder','pen') else 'robot'
        stem = f'{folder}/visual-v1/{name}'
        mesh = component(spec)
        payloads[stem+'.obj'] = mesh.obj(name)
        payloads[stem+'.mtl'] = materials({face[1] for face in mesh.faces})
        bindings.append(dict(asset=stem+'.obj', material=stem+'.mtl',
                             mechanical_proxy_ref=name, frame_id=spec['frame_id'],
                             mesh_to_frame=dict(translation_m=[0,0,0], rotation_row_major=IDENTITY),
                             nominal_tool_only=folder == 'tools', mount_verified=False if name == 'wig' else None))
    studio = 'studio/styled-v1/studio'
    payloads[studio+'.obj'] = styled_studio(layout)
    payloads[studio+'.mtl'] = materials({line.split()[1] for line in
        payloads[studio+'.obj'].decode().splitlines() if line.startswith('usemtl ')})
    manifest = dict(format='mr-robot-studio-visual-candidate/1', geometry_sha256=DIGEST,
                    interchange_target='1.0.0', units='m', runtime_ready=False,
                    authority_sha256=AUTHORITIES, asset_path_base='assets',
                    external_assets=[], creator='Mr. Robot project, AI-assisted procedural implementation',
                    rights_status='pending_owner_review_not_release_cleared',
                    studio=dict(asset=studio+'.obj', material=studio+'.mtl', frame_id='world',
                                mesh_to_frame=dict(translation_m=[0,0,0],rotation_row_major=IDENTITY),
                                canvas_configuration=layout['canvas_configuration'], artwork_source=None),
                    bindings=bindings, collision_authority='Role 02 unchanged; no collision assets',
                    assets=[dict(path=k,sha256=sha256(v).hexdigest(),bytes=len(v))
                            for k,v in sorted(payloads.items())])
    payloads['studio/styled-v1/manifest.json'] = canonical_bytes(json.loads(json.dumps(manifest)))
    output.mkdir(parents=False, exist_ok=False)
    for path,data in payloads.items():
        dest = output/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(args.repo_root,args.output)


if __name__ == '__main__':
    main()

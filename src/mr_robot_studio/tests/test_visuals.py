"""Offline asset validation, independent OBJ readback, no native importer claims."""
from hashlib import sha256
import json
import math
from pathlib import Path

import pytest
from mr_robot_studio.blockout import build, mesh_bytes
from mr_robot_studio.visuals import AUTHORITIES, generate, specifications

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT/'assets'
MANIFEST = ASSETS/'studio/styled-v1/manifest.json'
# Independent transcription from MECH-01F accepted proxy/frame register.
EXPECTED = {
    'carriage': ('rail_carriage','box',(0,0,.125),(.65,.65,.25)),
    'pedestal': ('base_link','box',(0,0,.3),(.4,.4,.6)),
    'pedestal_transition': ('base_link','box',(0,0,.675),(.4,.4,.15)),
    'shoulder_housing': ('shoulder_yaw','sphere',(0,0,0),(.14,)),
    'upper_arm': ('upper_arm','cylinder',(0,0,0),(1.35,.1)),
    'elbow_housing': ('upper_arm','sphere',(1.35,0,0),(.13,)),
    'forearm': ('forearm','cylinder',(0,0,0),(1.6,.09)),
    'wrist_housing': ('wrist_center','sphere',(0,0,0),(.11,)),
    'wig': ('wig_reference','box',(0,0,0),(.36,.3,.22)),
    'coupling': ('tool_mount','cylinder',(0,0,0),(.035,.055)),
    'holder': ('attachment_face','cylinder',(0,0,0),(.13,.035)),
    'pen': ('holder_end','cylinder',(0,0,0),(.055,.009)),
}


def parse_obj(text):
    vertices, faces = [], []
    group = material = None
    for line in text.splitlines():
        fields = line.split()
        if not fields or fields[0].startswith('#'):
            continue
        op, *args = fields
        if op == 'v':
            p = tuple(map(float,args))
            assert len(p) == 3 and all(map(math.isfinite,p))
            vertices.append(p)
        elif op == 'o':
            group = args[0]
        elif op == 'usemtl':
            material = args[0]
        elif op == 'f':
            ids = [int(i) for i in args]
            assert len(ids) >= 3 and len(set(ids)) == len(ids)
            assert group and material and all(1 <= i <= len(vertices) for i in ids)
            faces.append((group,material,[vertices[i-1] for i in ids]))
        else:
            assert op == 'mtllib'
    return vertices,faces


def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def polygon_area(points):
    normal = [0.,0.,0.]
    for a,b in zip(points,points[1:]+points[:1]):
        normal = [x+y for x,y in zip(normal,cross(a,b))]
    return math.hypot(*normal)/2


@pytest.mark.parametrize('name', EXPECTED)
def test_proxy_containment_and_materials(name):
    manifest = json.loads(MANIFEST.read_bytes())
    binding, = [b for b in manifest['bindings'] if b['mechanical_proxy_ref']==name]
    frame, shape, center, size = EXPECTED[name]
    assert binding['frame_id'] == frame
    assert binding['mesh_to_frame'] == dict(translation_m=[0,0,0],
                                          rotation_row_major=[[1,0,0],[0,1,0],[0,0,1]])
    assert binding['nominal_tool_only'] == (name in ('holder','pen'))
    obj = (ASSETS/binding['asset']).read_text()
    mtl = (ASSETS/binding['material']).read_text()
    assert f'mtllib {name}.mtl\n' in obj
    vertices, faces = parse_obj(obj)
    assert vertices and faces
    assert {mat for _,mat,_ in faces} == {line.split()[1] for line in mtl.splitlines()
                                         if line.startswith('newmtl ')}
    assert all(polygon_area(points)>1e-12 for _,_,points in faces)
    assert not any(line.startswith(('vt ','map_')) for line in (obj+'\n'+mtl).splitlines())
    for vertex in vertices:
        p = sub(vertex,center)
        if shape == 'box':
            assert all(abs(v)<=d/2+1e-9 for v,d in zip(p,size))
        elif shape == 'sphere':
            assert math.hypot(*p)<=size[0]+1e-9
        else:
            assert -1e-9<=p[0]<=size[0]+1e-9
            assert math.hypot(*p[1:])<=size[1]+1e-9
    if name != 'wig':
        origin = (size[0]/2,0,0) if shape == 'cylinder' else center
        # For nonconvex lathe profiles use the local axis, not the global center.
        for _,_,points in faces:
            normal = cross(sub(points[1],points[0]),sub(points[2],points[0]))
            reference = origin
            if shape == 'cylinder' and max(p[0] for p in points) > min(p[0] for p in points):
                # A pointed end starts at a pole; use a non-pole vertex.
                radial = max(points,key=lambda p: math.hypot(*p[1:]))
                reference = (radial[0],0,0)
                assert dot(normal,sub(radial,reference))>0
            else:
                assert dot(normal,sub(points[0],reference))>0
    if name == 'pen':
        assert max(v[0] for v in vertices)==.055
        assert {v for v in vertices if v[0]==.055} == {(.055,0.,0.)}
    if name == 'wig':
        assert binding['mount_verified'] is False
        assert len({group for group,_,_ in faces})==13


def test_studio_surface_preservation():
    layout = build(ROOT,'masterwork','landscape',0.)
    _, old = parse_obj(mesh_bytes(layout).decode())
    _, new = parse_obj((ASSETS/'studio/styled-v1/studio.obj').read_text())
    assert [(g,p) for g,_,p in old if g!='floor'] == [
        (g,p) for g,_,p in new if g not in ('floor','floor_planks')]
    assert [(g,p) for g,m,p in old if m=='blank_canvas'] == [
        (g,p) for g,m,p in new if m=='blank_canvas']
    planks = [p for g,_,p in new if g=='floor_planks']
    assert len(planks)==266
    assert sum(polygon_area(p) for p in planks)==pytest.approx(9*8.2)
    for p in planks:
        assert all(0<=x<=9 and 0<=y<=8.2 and z==0 for x,y,z in p)
    # Rectangle interiors do not overlap; boundaries may touch.
    bounds = [(min(x for x,_,_ in p),min(y for _,y,_ in p),
               max(x for x,_,_ in p),max(y for _,y,_ in p)) for p in planks]
    for i,(a,b,c,d) in enumerate(bounds):
        for e,f,g,h in bounds[i+1:]:
            assert min(c,g)<=max(a,e) or min(d,h)<=max(b,f)
    assert len([p for g,_,p in new if g=='floor'])==5


def test_bundle_identity(tmp_path):
    a,b = tmp_path/'a',tmp_path/'b'
    generate(ROOT,a)
    generate(ROOT,b)
    manifest = json.loads(MANIFEST.read_bytes())
    assert not manifest['runtime_ready'] and not manifest['external_assets']
    assert manifest['studio']['artwork_source'] is None
    assert manifest['authority_sha256']==AUTHORITIES
    assert {s['id'] for s in specifications()}==set(EXPECTED)
    assert {x['mechanical_proxy_ref'] for x in manifest['bindings']}==set(EXPECTED)
    expected = {p['path'] for p in manifest['assets']} | {'studio/styled-v1/manifest.json'}
    assert {p.relative_to(a).as_posix() for p in a.rglob('*') if p.is_file()}==expected
    assert len(expected)==27
    for p in expected:
        assert (a/p).read_bytes()==(b/p).read_bytes()==(ASSETS/p).read_bytes()
    for entry in manifest['assets']:
        data = (a/entry['path']).read_bytes()
        assert sha256(data).hexdigest()==entry['sha256'] and len(data)==entry['bytes']
    with pytest.raises(FileExistsError):
        generate(ROOT,a)


@pytest.mark.parametrize('path',AUTHORITIES)
def test_stale_authority(tmp_path,path):
    for name in AUTHORITIES:
        dest = tmp_path/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes()+(b'\n' if name==path else b''))
    with pytest.raises(ValueError,match='STALE_REVISION'):
        generate(tmp_path,tmp_path/'out')
    assert not (tmp_path/'out').exists()

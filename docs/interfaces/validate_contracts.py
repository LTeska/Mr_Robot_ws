"""Reference fixture checks, not application code. Run with jsonschema 4.x."""
import copy
import json
import math
from pathlib import Path
from fractions import Fraction
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parent

def strict_load(path):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate key: '+key)
            out[key] = value
        return out
    def reject(value):
        raise ValueError('nonfinite: '+value)
    return json.loads(path.read_text(), object_pairs_hook=pairs, parse_constant=reject)

SCHEMA = strict_load(ROOT/'schemas/interchange-v1.schema.json')
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def unique(values):
    return len(values) == len(set(values))

def walk(value):
    if isinstance(value, dict):
        if 'rotation_xyzw' in value:
            require(abs(math.hypot(*value['rotation_xyzw'])-1) <= 1e-6, 'quaternion norm')
            require(value['frame_id'] != value['child_frame_id'], 'self frame')
        for item in value.values():
            walk(item)
    elif isinstance(value, list):
        for item in value:
            walk(item)
    elif isinstance(value, float):
        require(math.isfinite(value), 'nonfinite')

def validate(r):
    VALIDATOR.validate(r)
    walk(r)
    k = r['kind']
    if k == 'command_status':
        require(r['status'] not in ('failed','rejected','cancelled') or 'diagnostic' in r, 'terminal diagnostic')
    elif k == 'robot_telemetry':
        require(unique([j['name'] for j in r['joints']]), 'duplicate joint')
        require(set(f'J{i}' for i in range(1,7)) <= {j['name'] for j in r['joints'] if j['kind']=='revolute'}, 'missing arm joint')
        if r['carriage']['segment_id']=='v1_straight':
            require(abs(r['carriage']['coordinate_m'])<=1.3,'rail range')
    elif k == 'art_plan':
        require(r['source_kind']!='raster' or 'image_mapping' in r,'source mapping required')
        require(unique([s['stroke_id'] for s in r['strokes']]),'duplicate stroke')
        for s in r['strokes']:
            for p in s['points']:
                require(abs(p['u_m'])<=r['canvas']['width_m']/2 and abs(p['v_m'])<=r['canvas']['height_m']/2,'outside canvas')
            require(any(p!=s['points'][0] for p in s['points'][1:]),'zero-length stroke')
    elif k=='tool_definition':
        require(unique([j['name'] for j in r['active_joint_defs']]),'duplicate tool joint')
        require(all(j['lower']<=j['upper'] for j in r['active_joint_defs']),'tool joint range')
        if 'force_band_N' in r:
            require(r['force_band_N'][0]<=r['force_band_N'][1],'force range')
    elif k=='tool_state':
        if r['calibration_valid']:
            require(r['tool_id'] is not None and r['lock_state']=='locked' and all(x in r for x in ('tool_revision','calibration_revision','actual_mount_tcp')),'invalid calibration')
    elif k=='contact_sample':
        if r['contact_valid']:
            require(r['intended_contact'] and r['measured_contact'] and r['phase']!='end' and 'contact_uv_m' in r and 'normal_world' in r and 'fault' not in r,'invalid contact')
            require(abs(math.hypot(*r['normal_world'])-1)<=1e-6,'normal norm')
    elif k=='deposition_event':
        seq=r['source_sequences']; require(len(seq)==len(r['path_uv_m']),'sample/path count')
        require(len(seq)==1 or seq[1]==seq[0]+1,'contact gap')
    elif k=='studio_manifest':
        require(unique([s['station_id'] for s in r['stations']]),'duplicate station')
        require(unique([s['segment_id'] for s in r['rail_segments']]),'duplicate segment')
        require(all(s['allowed_rail_m'][0]<=s['allowed_rail_m'][1] for s in r['stations']),'station interval')
    elif k=='personality_event':
        if r['event_type']=='dialogue': require('text' in r and 'language' in r,'dialogue fields')
        if r['event_type']=='gesture': require('gesture_id' in r,'gesture id')
        if r['event_type']=='reaction': require('text' in r or 'gesture_id' in r,'reaction fields')
        if 'text' in r: require('language' in r,'text language')
    elif k=='stage_state':
        require(r['status']!='succeeded' or bool(r['outputs']),'missing outputs')
        require(r['status'] not in ('failed','cancelled') or 'diagnostic' in r,'stage diagnostic')
    elif k=='execution_manifest':
        require(unique([s['stream_id'] for s in r['streams']]),'duplicate stream')
        for s in r['streams']:
            require(s['first_ns']<=s['last_ns']<=r['duration_ns'],'stream time range')
            require(all(0<=a<b<=r['duration_ns'] for a,b in s['gaps']),'invalid gap')
            require(r['completeness_state']!='complete' or not s['gaps'],'complete with gap')
    elif k=='discontinuity': require(r['end_ns']>=r['timestamp_ns'],'discontinuity interval')
    elif k=='edit_plan':
        end=0
        for c in r['clips']:
            require(c['media_start_frame']==end and c['source_start_ns']<c['source_end_ns'],'invalid clip interval')
            end+=c['frame_count']
        require(unique([c['clip_id'] for c in r['clips']]),'duplicate clip')
        require(all(c['start_frame']<c['end_frame']<=end for c in r['captions']),'caption interval')
    elif k=='render_job': require(unique(r['frame_indices']),'duplicate frame')
    elif k=='character_state':
        require(unique([m['memory_id'] for m in r['memories']]),'duplicate memory')
        require(all(m['provenance']!='screen_history' or ('episode_id' in m and 'event_ref' in m) for m in r['memories']),'history provenance')
    elif k=='production_manifest':
        types={a['artifact_type'] for a in r['artifacts']}
        require({'full_video','short','thumbnail','captions','metadata'}<=types,'missing output')
        require(('artwork' in types)==(r['artwork_status']=='included'),'artwork status')
        require(r['review_state']!='approved' or r['qa_status']=='passed','approval before QA')
        require(unique([a['artifact']['path'] for a in r['artifacts']]),'duplicate artifact')
        for a in r['artifacts']:
            if a['artifact_type'] in ('full_video','short'): require('media' in a,'missing media')
            if a['artifact_type']=='short': require(a['media']['height']>a['media']['width'],'not vertical')


def run():
    fixtures=strict_load(ROOT/'fixtures/valid-records.json')
    index=strict_load(ROOT/'fixtures/record-index.json')
    by={r['kind']:r for r in fixtures}
    require(set(by)=={k for ks in index.values() for k in ks},'fixture inventory')
    for r in fixtures: validate(r)
    negatives=[]
    def bad(kind, mutate):
        r=copy.deepcopy(by[kind]); mutate(r); negatives.append(r)
    bad('frame_sample',lambda r:r['transform'].update(rotation_xyzw=[0,0,0,0]))
    bad('robot_command',lambda r:r['parameters'].update(joint_positions=[0]*6))
    bad('robot_command',lambda r:r.update(schema_version='2.0.0'))
    bad('command_status',lambda r:r.update(status='failed'))
    bad('robot_telemetry',lambda r:r['carriage'].update(coordinate_m=1.31))
    bad('art_plan',lambda r:r.update(autonomy_level=4))
    bad('art_plan',lambda r:r['strokes'][0]['points'][0].update(u_m=2))
    bad('art_plan',lambda r:r['source'].update(path='../private'))
    bad('tool_state',lambda r:r.update(lock_state='unlocked'))
    bad('tool_definition',lambda r:r['active_joint_defs'][0].update(lower=2))
    bad('contact_sample',lambda r:r.update(measured_contact=False))
    bad('deposition_event',lambda r:r.update(source_sequences=[0,2],path_uv_m=[[0,0],[.1,.1]]))
    bad('studio_manifest',lambda r:r['stations'][0].update(allowed_rail_m=[1,-1]))
    bad('personality_event',lambda r:r.pop('text'))
    bad('stage_state',lambda r:r.update(status='succeeded'))
    bad('execution_manifest',lambda r:r['streams'][0].update(gaps=[[1,2]]))
    bad('edit_plan',lambda r:r['clips'][0].update(media_start_frame=1))
    bad('edit_plan',lambda r:r['captions'][0].update(end_frame=31))
    bad('render_job',lambda r:r.update(frame_indices=[0,0]))
    bad('character_state',lambda r:r['memories'][0].update(approval_state='draft'))
    bad('production_manifest',lambda r:r.update(review_state='approved',qa_status='failed'))
    for r in negatives:
        try: validate(r)
        except (ValidationError,ValueError): continue
        raise AssertionError('negative accepted: '+r['kind'])
    # Cross-record synthetic mapping and geometry checks (not simulator data).
    plan=by['art_plan']; a,b,c,d,e,f=plan['image_mapping']['pixel_center_to_uv']
    require(abs(a*399+c-.1995)<1e-9 and abs(e*299+f+.1495)<1e-9,'pixel center mapping')
    x,y,z=1.7,0,1; world=(5.6+y,4.35-x,z)
    require(all(abs(a-b)<1e-9 for a,b in zip(world,(5.6,2.65,1))),'study mapping')
    clip=by['edit_plan']['clips'][0]; rec=by['execution_manifest']
    require(clip['source_end_ns']<=rec['duration_ns'],'clip outside record')
    source_mid=clip['source_start_ns']+Fraction((clip['source_end_ns']-clip['source_start_ns'])*15,clip['frame_count'])
    require(source_mid==1_000_000_000,'time mapping')
    require(by['deposition_event']['path_uv_m'][0]==by['contact_sample']['contact_uv_m'],'actual contact source')
    print(f'{len(fixtures)} positive records, {len(negatives)} negative mutations, 5 cross-record/arithmetic checks passed.')

if __name__=='__main__': run()

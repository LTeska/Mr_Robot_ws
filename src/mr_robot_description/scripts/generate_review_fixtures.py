"""Generate offline review fixtures; never launch a simulator."""
import argparse
import json
from hashlib import sha256
from math import radians
from pathlib import Path

from mr_robot_description.description import description_bytes
from mr_robot_description.kinematics import GEOMETRY_PATH, load_geometry
from mr_robot_description.mechanical_properties import SEED_PATH, properties_bytes
from mr_robot_description.sdf_export import sdf_bytes


def generate(output: Path) -> None:
    """Create 50 configuration triples and a deterministic exact-byte manifest."""
    geometry = load_geometry(GEOMETRY_PATH)
    output.mkdir(exist_ok=False)
    records = []
    for preset, _ in geometry.presets:
        for orientation in ('portrait', 'landscape'):
            for degrees in (0, 30, 45, 60, 90):
                stem = f'{preset}-{orientation}-{degrees:02d}'
                tilt = radians(degrees)
                kin = description_bytes(GEOMETRY_PATH, preset, orientation, tilt)
                props = properties_bytes(GEOMETRY_PATH, SEED_PATH, preset, orientation, tilt)
                sdf = sdf_bytes(GEOMETRY_PATH, SEED_PATH, preset, orientation, tilt)
                if json.loads(props)['kinematics_sha256'] != sha256(kin).hexdigest():
                    raise ValueError(f'Binding mismatch: {stem}')
                for suffix, raw in (('kinematics.json', kin), ('properties.json', props),
                                    ('sdf', sdf)):
                    name = f'{stem}.{suffix}'
                    with (output / name).open('xb') as stream:
                        stream.write(raw)
                    records.append((name, sha256(raw).hexdigest()))
    with (output / 'SHA256SUMS').open('x', encoding='utf-8', newline='\n') as stream:
        for name, digest in sorted(records):
            stream.write(f'{digest}  {name}\n')
    print(f'{len(records)} artifacts generated for {len(records)//3} configurations')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    generate(args.output)


if __name__ == '__main__':
    main()

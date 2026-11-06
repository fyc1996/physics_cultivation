"""Run in Blender to verify a pipeline calibration FBX, independently of its report."""
import argparse
import json
import sys
from pathlib import Path

import bpy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fbx', required=True, type=Path)
    parser.add_argument('--dimensions-cm', nargs=3, type=float, default=[100, 100, 100])
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=str(args.fbx.resolve()))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    render = [o for o in meshes if o.name.startswith('SM_')]
    assert len(render) == 1, 'expected one render mesh'
    obj = render[0]
    collision = [o for o in meshes if o.name == f'UCX_{obj.name}_00']
    assert len(collision) == 1, 'collision must reference the exported mesh name'
    expected = [v / 100 for v in args.dimensions_cm]
    for mesh in [obj, collision[0]]:
        assert all(abs(a-b) < 1e-4 for a, b in zip(mesh.dimensions, expected)), (mesh.name, list(mesh.dimensions), expected)
    assert obj.data.uv_layers, 'UV missing after FBX roundtrip'
    assert obj.data.materials, 'material missing after FBX roundtrip'
    assert all(abs(v) < 1e-5 for v in obj.location), 'origin not at zero'
    print(json.dumps({'status': 'PASS', 'blender': bpy.app.version_string,
                      'dimensions_m': list(obj.dimensions), 'collision': collision[0].name}))


if __name__ == '__main__':
    main()

"""Assemble real image-to-3D plinth, column and beam prototypes in Blender.

Usage: blender --background --python assemble_component_validation.py -- request.json
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_component_mesh import ROOT, add_presentation, bounds, inspect, project_path, write_json

PROTOTYPES = ('plinth', 'column', 'beam')
COLORS = {'plinth': (.29, .33, .32), 'column': (.24, .135, .065), 'beam': (.19, .10, .045)}


def dimensions(objects):
    box = bounds(objects)
    if box is None:
        raise ValueError('Prototype has no finite geometry bounds')
    result = list(box[1] - box[0])
    if any(value <= 1e-8 for value in result):
        raise ValueError('Prototype has a collapsed dimension')
    return result


def normalize(objects, target, base_z):
    minimum, maximum = bounds(objects)
    source_dimensions = maximum - minimum
    origin = Vector(((minimum.x + maximum.x) / 2, (minimum.y + maximum.y) / 2, minimum.z))
    factors = [target[axis] / source_dimensions[axis] for axis in range(3)]
    snapshots = [(obj, [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]) for obj in objects]
    for obj, coordinates in snapshots:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        for vertex, point in zip(obj.data.vertices, coordinates):
            position = [(point[axis] - origin[axis]) * factors[axis] for axis in range(3)]
            position[2] += base_z
            vertex.co = position
        obj.data.update()
    return factors


def supply_editing_materials(objects, identifier):
    """Add explicitly authored neutral materials/UVs when raw generated meshes lack them."""
    actions = []
    material = None
    for obj in objects:
        mesh = obj.data
        if not mesh.uv_layers:
            uv = mesh.uv_layers.new(name='Blender_authored_box_UV')
            for polygon in mesh.polygons:
                dominant = max(range(3), key=lambda axis: abs(polygon.normal[axis]))
                axes = [axis for axis in range(3) if axis != dominant]
                for index in polygon.loop_indices:
                    coordinate = mesh.vertices[mesh.loops[index].vertex_index].co
                    uv.data[index].uv = coordinate[axes[0]], coordinate[axes[1]]
            actions.append({'object': obj.name, 'action': 'Blender_authored_box_projection_UV'})
        if not mesh.materials or any(slot is None for slot in mesh.materials):
            if material is None:
                material = bpy.data.materials.new(identifier + '_Blender_authored_basic_PBR')
                material.use_nodes = True
                color = COLORS[identifier]
                material.diffuse_color = (*color, 1)
                shader = next(node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')
                shader.inputs['Base Color'].default_value = (*color, 1)
                shader.inputs['Roughness'].default_value = .8
            if not mesh.materials:
                mesh.materials.append(material)
            else:
                for index, slot in enumerate(mesh.materials):
                    if slot is None:
                        mesh.materials[index] = material
            actions.append({'object': obj.name, 'action': 'Blender_authored_basic_PBR_no_AI_texture'})
    return actions


def connector(objects, side):
    minimum, maximum = bounds(objects)
    return [(minimum.x + maximum.x) / 2, (minimum.y + maximum.y) / 2,
            maximum.z if side == 'top' else minimum.z]


def validate_request(request):
    parts = request['parts']
    if set(parts) != set(PROTOTYPES):
        raise ValueError('parts must contain exactly plinth, column and beam')
    for identifier in PROTOTYPES:
        specification = parts[identifier]
        model = project_path(specification['model'])
        if not model.is_file() or model.suffix.lower() != '.glb':
            raise ValueError(identifier + ': model must be an existing project GLB')
        target = specification['dimensions_m']
        if len(target) != 3 or not all(isinstance(value, (int, float)) and math.isfinite(value) and value > 0
                                      for value in target):
            raise ValueError(identifier + ': dimensions_m must contain three finite positive values')


def assemble(request, output):
    validate_request(request)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1
    groups, lineages, adjustments = {}, {}, []
    base_z = 0
    for identifier in PROTOTYPES:
        specification = request['parts'][identifier]
        source = project_path(specification['model'])
        if source == output / 'assembly.glb':
            raise ValueError('Input prototype must not be the assembly output')
        previous = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(source))
        imported = set(bpy.data.objects) - previous
        meshes = [obj for obj in imported if obj.type == 'MESH']
        if not meshes or not sum(len(obj.data.polygons) for obj in meshes):
            raise ValueError(identifier + ': imported prototype has no mesh faces')
        original = dimensions(meshes)
        factors = normalize(meshes, specification['dimensions_m'], base_z)
        parent = bpy.data.objects.new(identifier + '_prototype_instance_01', None)
        scene.collection.objects.link(parent)
        for index, obj in enumerate(meshes, 1):
            obj.name = identifier + '_mesh_' + str(index).zfill(2)
            obj.parent = parent
            obj['prototype'] = identifier
            obj['geometry_source'] = 'imported_image_to_3D_GLB'
        # Imported non-mesh roots have become unused after world-space normalization.
        for obj in imported:
            if obj.type != 'MESH':
                bpy.data.objects.remove(obj, do_unlink=True)
        actions = supply_editing_materials(meshes, identifier)
        groups[identifier] = meshes
        lineages[identifier] = {'model': str(source.relative_to(ROOT)),
                                'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}
        adjustments.append({'prototype': identifier, 'source_dimensions_m': original,
                            'dimension_factors': factors, 'editing_actions': actions})
        # The next placement uses the current imported geometry's measured upper surface.
        base_z = connector(meshes, 'top')[2]
    expected = {identifier: {'count': 1, 'dimensions_m': request['parts'][identifier]['dimensions_m']}
                for identifier in PROTOTYPES}
    parts = [{'id': identifier + '_01', 'prototype': identifier, 'dimensions_m': dimensions(groups[identifier])}
             for identifier in PROTOTYPES]
    mates = [
        {'name': 'plinth_top_to_column_bottom', 'actual_a_m': connector(groups['plinth'], 'top'),
         'actual_b_m': connector(groups['column'], 'bottom'), 'tolerance_m': .01},
        {'name': 'column_top_to_beam_bottom', 'actual_a_m': connector(groups['column'], 'top'),
         'actual_b_m': connector(groups['beam'], 'bottom'), 'tolerance_m': .01},
    ]
    all_meshes = [obj for meshes in groups.values() for obj in meshes]
    measured = inspect(all_meshes)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = all_meshes[0]
    model = output / 'assembly.glb'
    bpy.ops.export_scene.gltf(filepath=str(model), export_format='GLB', use_selection=True, export_apply=True)
    center, extent = add_presentation(all_meshes)
    blend = output / 'assembly.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(model))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    imported = inspect(meshes)
    tolerance = max(max(measured['dimensions_m']) * .0001, .000001)
    round_trip = (imported['finite_coordinates'] and imported['faces'] > 0
                  and imported['uv'] and imported['materials']
                  and all(abs(a-b) <= tolerance for a, b in zip(measured['dimensions_m'], imported['dimensions_m'])))
    if not round_trip:
        raise ValueError('Assembled GLB failed round-trip dimensions, UV or material check')
    report = {'expected': expected, 'parts': parts, 'mates': mates, 'geometry_lineages': lineages,
              'adjustments': adjustments, 'round_trip': {'passed': True, 'dimensions_m': imported['dimensions_m']},
              'output_model': str(model.relative_to(ROOT)), 'blend': str(blend.relative_to(ROOT)),
              'scope': 'component_validation; Blender-authored material/UV additions are listed explicitly',
              'visual_review': 'pending', 'human_approved': False, 'previews': []}
    # Save geometric measurements before rendering so renderer failure preserves audit evidence.
    write_json(output / 'assembly_measurements.json', report)
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    for name, direction in {'front': (0, -1, 0), 'side': (1, 0, 0), 'three_quarter': (1, -1.4, .8)}.items():
        scene.camera.location = center + Vector(direction).normalized() * extent * 3
        scene.camera.rotation_euler = (center-scene.camera.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(output / (name + '.png'))
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError:
            if scene.render.engine == 'CYCLES':
                raise
            scene.render.engine = 'CYCLES'
            scene.cycles.device = 'CPU'
            scene.cycles.samples = 8
            bpy.ops.render.render(write_still=True)
        report['previews'].append(str((output / (name + '.png')).relative_to(ROOT)))
    write_json(output / 'assembly_measurements.json', report)
    return report


def main():
    arguments = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(arguments) != 1:
        raise ValueError('Expected one request.json after --')
    request = json.loads(project_path(arguments[0]).read_text(encoding='utf-8-sig'))
    output = project_path(request['output_dir'])
    output.mkdir(parents=True, exist_ok=True)
    try:
        result = assemble(request, output)
    except Exception as error:
        write_json(output / 'assembly_error.json', {'status': 'needs_fix', 'error': str(error),
                                                   'traceback': traceback.format_exc(), 'human_approved': False})
        raise
    print(json.dumps({'round_trip': result['round_trip'], 'report': str(output / 'assembly_measurements.json')},
                     ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

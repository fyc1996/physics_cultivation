"""Audit one image-to-3D component in an isolated Blender background process.

Usage: blender --background --python audit_component_mesh.py -- request.json
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]


def project_path(value: str) -> Path:
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Input and output paths must be inside the project')
    return path


def write_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(path)


def bounds(objects):
    points = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    if not points:
        return None
    if not all(math.isfinite(component) for point in points for component in point):
        return None
    minimum = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    maximum = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return minimum, maximum


def connected_components(mesh):
    parents = list(range(len(mesh.vertices)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for edge in mesh.edges:
        first, second = edge.vertices
        parents[find(first)] = find(second)
    return len({find(index) for index in range(len(parents))})


def inspect(objects):
    box = bounds(objects)
    detail = []
    for obj in objects:
        mesh = obj.data
        referenced = {index for polygon in mesh.polygons for index in polygon.vertices}
        textured = any(material and material.use_nodes and any(
            node.type == 'TEX_IMAGE' and node.image for node in material.node_tree.nodes)
            for material in mesh.materials)
        detail.append({
            'name': obj.name,
            'vertices': len(mesh.vertices),
            'faces': len(mesh.polygons),
            'uv_layers': len(mesh.uv_layers),
            'materials': [material.name for material in mesh.materials if material],
            'has_image_texture': textured,
            'connected_components': connected_components(mesh),
            'loose_vertices': len(mesh.vertices) - len(referenced),
            'degenerate_faces': sum(polygon.area < 1e-12 for polygon in mesh.polygons),
        })
    return {
        'meshes': detail,
        'mesh_count': len(objects),
        'vertices': sum(item['vertices'] for item in detail),
        'faces': sum(item['faces'] for item in detail),
        'dimensions_m': list(box[1] - box[0]) if box else None,
        'finite_coordinates': box is not None,
        'uv': bool(detail) and all(item['uv_layers'] for item in detail),
        'materials': bool(detail) and all(item['materials'] for item in detail),
        'image_textures': bool(detail) and all(item['has_image_texture'] for item in detail),
        'connected_components': sum(item['connected_components'] for item in detail),
    }


def transform_component(objects, target):
    minimum, maximum = bounds(objects)
    dimensions = maximum - minimum
    factors = Vector(tuple(target[axis] / dimensions[axis] for axis in range(3))) if target else Vector((1, 1, 1))
    origin = Vector(((minimum.x + maximum.x) / 2, (minimum.y + maximum.y) / 2, minimum.z))
    # Keep world-space vertex positions explicit so imported object hierarchies do not
    # cause a second transform when the corrected component is exported.
    positions = [(obj, [(obj.matrix_world @ vertex.co - origin) * factors for vertex in obj.data.vertices])
                 for obj in objects]
    for obj, coordinates in positions:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        for vertex, coordinate in zip(obj.data.vertices, coordinates):
            vertex.co = coordinate
        obj.data.update()
    return list(factors)


def repair_mesh(objects):
    merged = 0
    for obj in objects:
        mesh = obj.data
        before = len(mesh.vertices)
        editable = bmesh.new()
        editable.from_mesh(mesh)
        bmesh.ops.remove_doubles(editable, verts=list(editable.verts), dist=0.00001)
        bmesh.ops.recalc_face_normals(editable, faces=list(editable.faces))
        editable.to_mesh(mesh)
        editable.free()
        mesh.update()
        merged += before - len(mesh.vertices)
    return merged


def add_presentation(objects):
    scene = bpy.context.scene
    box = bounds(objects)
    dimensions = box[1] - box[0]
    center = (box[0] + box[1]) / 2
    extent = max(dimensions)
    scene.world = bpy.data.worlds.new('Component_audit_daylight')
    scene.world.use_nodes = True
    background = next(node for node in scene.world.node_tree.nodes if node.type == 'BACKGROUND')
    background.inputs[0].default_value = (.57, .64, .7, 1)
    background.inputs[1].default_value = .7
    light_data = bpy.data.lights.new('Audit_sun', 'SUN')
    light_data.energy = 2
    light_data.angle = .2
    light = bpy.data.objects.new('Audit_sun', light_data)
    scene.collection.objects.link(light)
    light.rotation_euler = (.45, -.4, -.4)
    camera_data = bpy.data.cameras.new('Audit_camera')
    camera = bpy.data.objects.new('Audit_camera', camera_data)
    scene.collection.objects.link(camera)
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = extent * 1.6
    scene.camera = camera
    scene.render.resolution_x = 800
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 8
    return center, extent


def audit(request, output):
    source = project_path(request['input_model'])
    if source.suffix.lower() != '.glb' or not source.is_file():
        raise ValueError('input_model must be an existing GLB file')
    target = request.get('target_dimensions_m')
    normalize = request.get('normalize_dimensions', False)
    repair = request.get('repair', False)
    if not isinstance(normalize, bool) or not isinstance(repair, bool):
        raise ValueError('normalize_dimensions and repair must be JSON booleans')
    if target is not None and (len(target) != 3 or not all(
            isinstance(value, (int, float)) and math.isfinite(value) and value > 0 for value in target)):
        raise ValueError('target_dimensions_m must contain three finite positive values')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1
    bpy.ops.import_scene.gltf(filepath=str(source))
    objects = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    initial = inspect(objects)
    report = {
        'status': 'uncertain', 'passed': False, 'needs_fix': False, 'uncertain': True,
        'input_model': str(source.relative_to(ROOT)),
        'input_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
        'request': request, 'before': initial, 'problems': [], 'actions': [], 'previews': [],
        'visual_review': 'pending', 'human_approved': False,
    }
    if not initial['finite_coordinates'] or not initial['faces']:
        report.update(initial)
        report['problems'].append('Geometry has no faces or contains non-finite coordinates')
        report.update(status='needs_fix', needs_fix=True, uncertain=False)
        return report
    if min(initial['dimensions_m']) <= 1e-8:
        report.update(initial)
        report['problems'].append('Geometry has a collapsed dimension')
        report.update(status='needs_fix', needs_fix=True, uncertain=False)
        return report
    if normalize or repair:
        factors = transform_component(objects, target if normalize else None)
        report['actions'].append({'action': 'center_xy_ground_z', 'dimension_factors': factors})
    if repair:
        report['actions'].append({'action': 'merge_close_vertices_and_recalculate_normals',
                                  'merged_vertices': repair_mesh(objects), 'merge_distance_m': .00001})
    current = inspect(objects)
    report.update(current)
    if target and any(abs(measured / desired - 1) > .01 for measured, desired in zip(current['dimensions_m'], target)):
        report['problems'].append('Dimensions differ from target by more than one percent')
    if any(item['degenerate_faces'] for item in current['meshes']):
        report['problems'].append('Degenerate faces need inspection')
    if not current['uv']:
        report['problems'].append('Some meshes lack UV coordinates')
    if not current['materials']:
        report['problems'].append('Some meshes lack materials')
    if not current['image_textures']:
        report['problems'].append('Image textures are incomplete or absent')
    output_model = output / 'component.glb'
    if output_model.resolve() == source:
        raise ValueError('output_dir must not overwrite input_model')
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(output_model), export_format='GLB',
                              use_selection=True, export_apply=True)
    center, extent = add_presentation(objects)
    blend = output / 'component.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(output_model))
    imported = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    round_trip = inspect(imported)
    tolerance = max(max(current['dimensions_m']) * 1e-4, 1e-6)
    consistent = round_trip['finite_coordinates'] and round_trip['faces'] > 0 and all(
        abs(first - second) <= tolerance for first, second in zip(current['dimensions_m'], round_trip['dimensions_m']))
    uv_preserved = not current['uv'] or round_trip['uv']
    materials_preserved = not current['materials'] or round_trip['materials']
    consistent = consistent and uv_preserved and materials_preserved
    report['round_trip'] = {'passed': consistent, 'dimensions_m': round_trip['dimensions_m'],
                            'uv_preserved': uv_preserved, 'materials_preserved': materials_preserved}
    if not consistent:
        report['problems'].append('Exported GLB failed round-trip geometry/dimension checks')
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    directions = {'front': (0, -1, 0), 'side': (1, 0, 0), 'back': (0, 1, 0),
                  'three_quarter': (1, -1.4, .8)}
    for name, direction in directions.items():
        scene.camera.location = center + Vector(direction).normalized() * extent * 3
        scene.camera.rotation_euler = (center - scene.camera.location).to_track_quat('-Z', 'Y').to_euler()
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
    geometry_problem = not consistent or any('Dimensions' in problem or 'Degenerate' in problem for problem in report['problems'])
    report['status'] = 'needs_fix' if geometry_problem else ('uncertain' if report['problems'] else 'passed')
    for flag in ('passed', 'needs_fix', 'uncertain'):
        report[flag] = report['status'] == flag
    report['output_model'] = str(output_model.relative_to(ROOT))
    report['blend'] = str(blend.relative_to(ROOT))
    return report


def main():
    arguments = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(arguments) != 1:
        raise ValueError('Expected one request.json after --')
    request_file = project_path(arguments[0])
    request = json.loads(request_file.read_text(encoding='utf-8-sig'))
    output = project_path(request['output_dir'])
    output.mkdir(parents=True, exist_ok=True)
    try:
        report = audit(request, output)
    except Exception as error:
        report = {'status': 'needs_fix', 'passed': False, 'needs_fix': True, 'uncertain': False,
                  'problems': [str(error)], 'traceback': traceback.format_exc(),
                  'visual_review': 'pending', 'human_approved': False}
        write_json(output / 'report.json', report)
        raise
    write_json(output / 'report.json', report)
    print(json.dumps({'status': report['status'], 'report': str(output / 'report.json')}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()

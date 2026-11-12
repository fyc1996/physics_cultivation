"""Prepare a scene's ComfyUI workflows and local visual review page."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

from workflow import HERE, ROOT, build, read_json, write_json
from scene_audit import init_run, overview


def project_file(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('Scene files must be inside the project')
    return path


def prepare(config_path):
    brief = read_json(config_path)
    scene_id = brief['scene_id']
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', scene_id):
        raise ValueError('scene_id accepts letters, numbers, underscores and hyphens')
    scene = brief['scene']
    for field in ('name', 'camera', 'prompt', 'width', 'height', 'review'):
        if field not in scene:
            raise ValueError('Missing scene field: ' + field)
    for field in ('width', 'height'):
        if not isinstance(scene[field], int) or not 256 <= scene[field] <= 1536 or scene[field] % 8:
            raise ValueError('Dimensions must be multiples of 8 between 256 and 1536')
    output = ROOT / 'art/validation/scene_reviews' / scene_id
    output.mkdir(parents=True, exist_ok=True)
    # Versions use separate scene_id values so earlier image reviews remain accessible.
    build(brief.get('preset', '05'), brief['seed'], brief['comfy_reference_name'],
          output / 'workflows', scene)
    for mode in ('explore', 'reference', 'refine'):
        api_path = output / 'workflows' / f'lanchuan_{mode}.api.json'
        ui_path = output / 'workflows' / f'lanchuan_{mode}.json'
        api, ui = read_json(api_path), read_json(ui_path)
        prefix = f'PhysicsCultivation/scenes/{scene_id}/{mode}/scene'
        for node in api.values():
            if node['class_type'] == 'SaveImage':
                node['inputs']['filename_prefix'] = prefix
        for node in ui['nodes']:
            if node['type'] == 'SaveImage':
                node['widgets_values'][0] = prefix
        write_json(api_path, api)
        write_json(ui_path, ui)
    stages = []
    for key, label in [('reference_image', '项目参考'), ('render_image', '场景渲染候选'),
                       ('model_preview', 'Blender 单件检查'), ('assembly_preview', 'UE5 场景对照')]:
        if brief.get(key):
            source = project_file(brief[key])
            destination = output / (key + source.suffix.lower())
            shutil.copyfile(source, destination)
            stages.append((label, destination.name))
        else:
            stages.append((label, None))
    assets = []
    if brief.get('render_image'):
        from PIL import Image, ImageDraw
        with Image.open(project_file(brief['render_image'])) as image:
            image = image.convert('RGB')
            annotated = image.copy()
            draw = ImageDraw.Draw(annotated)
            for number, asset in enumerate(brief.get('assets', []), 1):
                coordinates = asset['box']
                if len(coordinates) != 4 or not (0 <= coordinates[0] < coordinates[2] <= 1
                                              and 0 <= coordinates[1] < coordinates[3] <= 1):
                    raise ValueError('Asset box must be normalized [left, top, right, bottom]')
                box = tuple(round(v * image.size[i % 2]) for i, v in enumerate(coordinates))
                filename = f'asset_{number:02d}.jpg'
                image.crop(box).save(output / filename, quality=94)
                draw.rectangle(box, outline='#ffbf55', width=4)
                draw.text((box[0] + 5, box[1] + 5), str(number), fill='#ffbf55')
                assets.append({**asset, 'number': number, 'image': filename,
                               'status': '待评估拆分位置', 'dimensions': '待依据结构与人尺度确定'})
            if assets:
                annotated.save(output / 'asset_locations.jpg', quality=94)
    write_json(output / 'scene.json', brief)
    write_json(output / 'assets.json', assets)
    source_hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in
                     ('docs/art/STYLE_GUIDE.md', 'docs/art/岚川山宗_空间母版_v2.md')}
    write_json(output / 'sources.json', source_hashes)
    review = output / 'review.json'
    if not review.exists():
        write_json(review, {'scene': scene_id, 'scene_image': '待用户评估',
                           'asset_breakdown': '待用户评估', 'model': '待制作',
                           'assembly': '待制作', 'notes': ''})
    init_run(output)
    overview(output)
    esc = html.escape
    cards = ''.join('<figure><figcaption>' + esc(label) + '</figcaption>' +
                    (f'<a href="{filename}"><img src="{filename}"></a>' if filename else '<p>待制作</p>') +
                    '</figure>' for label, filename in stages)
    asset_cards = ''.join(f'<figure><img src="{a["image"]}"><figcaption>{a["number"]}. '
                          + esc(a['name']) + '</figcaption><p>' + esc(a['purpose']) + '</p><p>'
                          + esc(a['method']) + '</p></figure>' for a in assets)
    checks = ''.join('<li>' + esc(item) + '</li>' for item in scene['review'])
    page = ('<!doctype html><meta charset="utf-8"><title>' + esc(scene['name']) + '</title>'
            '<style>body{background:#18201d;color:#ede9dd;font:16px/1.6 system-ui;margin:28px}'
            '.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:20px}'
            'figure{margin:0;background:#27332d;padding:14px}img{width:100%}a{color:#d6c28c}'
            'figcaption{font-weight:600}h1{font-size:27px}</style><h1>' + esc(scene['name']) + '</h1>'
            '<p>场景候选与构件拆分供评估。点击图片查看原尺寸。</p>'
            '<p><a href="audit.html">对象级自动审查、纠正历史与用户确认</a></p>'
            '<p>本页候选图由配置中的 render_image 指定；工作流重新生成后，运行并选择新图可更新此页。</p><div class="grid">' + cards + '</div>'
            '<h2>本场景评估项</h2><ul>' + checks + '</ul><h2>构件拆分候选</h2>'
            + ('<img src="asset_locations.jpg" style="max-width:1000px">' if assets else '<p>待选择场景图并标记构件。</p>')
            + '<div class="grid">' + asset_cards + '</div>'
            '<p>裁图提供可见外观依据，建模时仍需补齐背面、连接面与实际尺寸。</p>'
            '<h2>ComfyUI 工作流</h2><p>'
            '<a href="workflows/lanchuan_reference.json">参考重绘</a> · '
            '<a href="workflows/lanchuan_explore.json">文生图探索</a> · '
            '<a href="workflows/lanchuan_refine.json">选图后细化</a></p>'
            '<p>相机方向 ' + esc(scene['camera']) + '</p>')
    (output / 'index.html').write_text(page, encoding='utf-8')
    print(output / 'index.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path)
    prepare(parser.parse_args().scene)

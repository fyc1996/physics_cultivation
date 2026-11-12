"""Build portable native SDXL graphs; check or upload inputs without queuing jobs."""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECKPOINT = "sd_xl_base_1.0.safetensors"
VAE = "sdxl_vae_fp16fix.safetensors"
DEFAULT_REFERENCE = "physics_cultivation/lanchuan_8f8c4d3debd8d153.png"
# Socket and widget order verified against this installation's /object_info.
SPECS = {
    "CheckpointLoaderSimple": ([], ["MODEL", "CLIP", "VAE"], ["ckpt_name"]),
    "VAELoader": ([], ["VAE"], ["vae_name"]),
    "CLIPTextEncodeSDXL": ([('clip', 'CLIP')], ["CONDITIONING"],
        ["width", "height", "crop_w", "crop_h", "target_width", "target_height", "text_g", "text_l"]),
    "EmptyLatentImage": ([], ["LATENT"], ["width", "height", "batch_size"]),
    "LoadImage": ([], ["IMAGE", "MASK"], ["image"]),
    "ImageScaleToTotalPixels": ([('image', 'IMAGE')], ["IMAGE"],
        ["upscale_method", "megapixels", "resolution_steps"]),
    "GetImageSize": ([('image', 'IMAGE')], ["INT", "INT", "INT"], []),
    "VAEEncodeTiled": ([('pixels', 'IMAGE'), ('vae', 'VAE')], ["LATENT"],
        ["tile_size", "overlap", "temporal_size", "temporal_overlap"]),
    "KSampler": ([('model', 'MODEL'), ('positive', 'CONDITIONING'),
        ('negative', 'CONDITIONING'), ('latent_image', 'LATENT')], ["LATENT"],
        ["seed", "steps", "cfg", "sampler_name", "scheduler", "denoise"]),
    "VAEDecodeTiled": ([('samples', 'LATENT'), ('vae', 'VAE')], ["IMAGE"],
        ["tile_size", "overlap", "temporal_size", "temporal_overlap"]),
    "SaveImage": ([('images', 'IMAGE')], ["IMAGE"], ["filename_prefix"]),
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def request_json(base, route, data=None, content_type="application/json"):
    headers = {"Content-Type": content_type} if data is not None else {}
    req = urllib.request.Request(base.rstrip('/') + route, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.load(response)


class Graph:
    def __init__(self):
        self.api, self.nodes, self.links = {}, [], []

    def add(self, kind, title, pos, values, refs=None, size=(320, 150)):
        refs = refs or {}
        nid = len(self.nodes) + 1
        sockets, outputs, widgets = SPECS[kind]
        sockets = list(sockets) + [(name, 'INT') for name in widgets if name in refs]
        inputs = {**values, **{name: [str(src), slot] for name, (src, slot) in refs.items()}}
        self.api[str(nid)] = {"class_type": kind, "inputs": inputs, "_meta": {"title": title}}
        node = {
            "id": nid, "type": kind, "title": title, "pos": list(pos), "size": list(size),
            "flags": {}, "order": nid - 1, "mode": 0,
            "inputs": [{"name": name, "type": dtype, "link": None} for name, dtype in sockets],
            "outputs": [{"name": dtype, "type": dtype, "links": [], "slot_index": i}
                        for i, dtype in enumerate(outputs)],
            "properties": {"Node name for S&R": kind, "cnr_id": "comfy-core"},
            "widgets_values": [values[key] for key in widgets],
        }
        for item in node['inputs']:
            if item['name'] in widgets:
                item['widget'] = {'name': item['name']}
        if kind == 'GetImageSize':
            for output, name in zip(node['outputs'], ('width', 'height', 'batch_size')):
                output['name'] = name
        if kind == "KSampler":
            node["widgets_values"].insert(1, "fixed")
        if kind == "LoadImage":
            node["widgets_values"].append("image")
        self.nodes.append(node)
        for i, (name, dtype) in enumerate(sockets):
            src, slot = refs[name]
            link = len(self.links) + 1
            self.links.append([link, src, slot, nid, i, dtype])
            node["inputs"][i]["link"] = link
            self.nodes[src - 1]["outputs"][slot]["links"].append(link)
        return nid

    def ui(self, note, scene_id, mode):
        note_node = {"id": len(self.nodes) + 1, "type": "Note", "title": "使用说明 / 当前镜头",
                     "pos": [20, -270], "size": [1320, 230], "flags": {}, "order": 0,
                     "mode": 0, "inputs": [], "outputs": [], "properties": {},
                     "widgets_values": [note], "color": "#432", "bgcolor": "#653"}
        return {"last_node_id": note_node["id"], "last_link_id": len(self.links),
                "nodes": self.nodes + [note_node], "links": self.links,
                "groups": [], "config": {}, "version": 0.4,
                "extra": {"ds": {"scale": 0.65, "offset": [50, 310]},
                          "physics_cultivation": {"scene": scene_id, "mode": mode,
                          "status": "WORKFLOW_SETUP_ONLY", "preset_file": "scene_presets.json"}}}


def build(scene_id, seed, reference, output_dir, scene_override=None):
    presets = read_json(HERE / "scene_presets.json")
    scene = presets["scenes"][scene_id]
    if scene_override:
        scene = {**scene, **scene_override}
    w, h = scene["width"], scene["height"]
    tile = dict(tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8)
    global_text = scene["prompt"] + " " + presets["style_global"]
    local_text = scene["prompt"] + " " + presets["style_local"]
    for mode in ("explore", "reference", "refine"):
        g = Graph()
        loader = g.add("CheckpointLoaderSimple", "01 模型 / 本机 SDXL Base", (20, 40),
                       {"ckpt_name": CHECKPOINT})
        vae = g.add("VAELoader", "02 VAE / SDXL fp16 fix", (20, 240), {"vae_name": VAE})
        dimension_refs = {}
        if mode != 'explore':
            image = g.add("LoadImage", "05 选择单幅参考图 / 细化时换成已选成图", (20, 460),
                          {"image": reference}, size=(330, 410))
            scaled = g.add("ImageScaleToTotalPixels", "06 保持比例 / 重绘 1MP；细化 2MP", (20, 930),
                           dict(upscale_method="lanczos", megapixels=2.0 if mode == "refine" else 1.0,
                                resolution_steps=8), {"image": (image, 0)}, size=(330, 170))
            size_node = g.add("GetImageSize", "自动读取尺寸 / 同步 SDXL 编码", (20, 1160),
                             {}, {"image": (scaled, 0)}, size=(330, 110))
            dimension_refs = {key: (size_node, slot) for key, slot in
                              [('width', 0), ('height', 1), ('target_width', 0), ('target_height', 1)]}
        positive = g.add("CLIPTextEncodeSDXL", "03 场景、风格与构造 / 正向", (420, 40),
                        dict(width=w, height=h, crop_w=0, crop_h=0,
                             target_width=w, target_height=h, text_g=global_text, text_l=local_text),
                        {"clip": (loader, 1), **dimension_refs}, size=(560, 440))
        negative = g.add("CLIPTextEncodeSDXL", "04 排除风格 / 负向", (420, 540),
                        dict(width=w, height=h, crop_w=0, crop_h=0,
                             target_width=w, target_height=h,
                             text_g=presets["negative"], text_l=presets["negative"]),
                        {"clip": (loader, 1), **dimension_refs}, size=(560, 380))
        if mode == "explore":
            latent = g.add("EmptyLatentImage", "05 构图尺寸 / 单张", (20, 460),
                           dict(width=w, height=h, batch_size=1))
        else:
            latent = g.add("VAEEncodeTiled", "07 分块编码 / 保留参考构图", (420, 980),
                           tile, {"pixels": (scaled, 0), "vae": (vae, 0)}, size=(330, 210))
        sampler = g.add("KSampler", "08 采样 / 记录种子与降噪", (1050, 40),
                        dict(seed=seed, steps=20 if mode == "refine" else 30,
                             cfg=5.0 if mode == "refine" else 5.5,
                             sampler_name="dpmpp_2m", scheduler="karras",
                             denoise={"explore": 1.0, "reference": 0.48, "refine": 0.22}[mode]),
                        {"model": (loader, 0), "positive": (positive, 0),
                         "negative": (negative, 0), "latent_image": (latent, 0)}, size=(330, 320))
        decoded = g.add("VAEDecodeTiled", "09 分块解码 / 不代表采样分块", (1460, 40),
                        tile, {"samples": (sampler, 0), "vae": (vae, 0)}, size=(330, 210))
        prefix = f"PhysicsCultivation/lanchuan/{scene_id}_{mode}/lanchuan_{scene_id}_{mode}"
        g.add("SaveImage", "10 保存 PNG / 自带提示词和工作流", (1880, 40),
              {"filename_prefix": prefix}, {"images": (decoded, 0)}, size=(520, 500))
        note = (f"岚川山宗 | {scene_id} {scene['name']} | {mode}\n相机：{scene['camera']}\n"
                "工作流已搭建；尚未执行采样或通过视觉验收。种子固定，改 seed 探索，不保证跨机逐像素一致。\n"
                "文本和普通图生图无法锁定地图坐标；空间母版优先。同一世界的多镜头需同一白模相机图。\n"
                "参考/细化：选择无字单幅图；默认旧鸟瞰有标注，仅作可读取输入示例，不输入整张多格概念板。\n"
                "细化前先更换 LoadImage 为选定成图；编码尺寸由 GetImageSize 自动同步。\n"
                "检查：" + "；".join(scene["review"]))
        stem = f"lanchuan_{mode}"
        write_json(output_dir / f"{stem}.json", g.ui(note, scene_id, mode))
        write_json(output_dir / f"{stem}.api.json", g.api)
        print(f"Built {stem}: scene={scene_id}, seed={seed}, nodes={len(g.api)}")


def check(base, output_dir, report):
    info = request_json(base, "/object_info")
    stats = request_json(base, "/system_stats")
    queue = request_json(base, "/queue")
    results, errors = [], []
    paths = sorted(output_dir.glob("*.api.json"))
    if not paths:
        raise ValueError(f"No API workflows in {output_dir}")
    for path in paths:
        api = read_json(path)
        ui = read_json(path.with_name(path.name.replace(".api.json", ".json")))
        ui_nodes = {str(n['id']): n for n in ui['nodes'] if n['type'] != 'Note'}
        local_errors = []
        if set(ui_nodes) != set(api):
            local_errors.append("UI/API node IDs differ")
        for nid, node in api.items():
            kind = node['class_type']
            if kind not in info:
                local_errors.append(f"{nid}: missing node {kind}")
                continue
            if ui_nodes.get(nid, {}).get('type') != kind:
                local_errors.append(f"{nid}: UI/API node types differ")
            required = info[kind]['input'].get('required', {})
            for key in required:
                if key not in node['inputs']:
                    local_errors.append(f"{nid}: missing required input {key}")
            for key, value in node['inputs'].items():
                schema = required.get(key, info[kind]['input'].get('optional', {}).get(key))
                if schema is None:
                    local_errors.append(f"{nid}: unknown input {key}")
                    continue
                if isinstance(value, list):
                    src, slot = value
                    if src not in api or not isinstance(slot, int):
                        local_errors.append(f"{nid}.{key}: invalid reference")
                        continue
                    output = info[api[src]['class_type']]['output']
                    if slot < 0 or slot >= len(output) or output[slot] != schema[0]:
                        local_errors.append(f"{nid}.{key}: incompatible socket")
                else:
                    options = schema[0] if isinstance(schema[0], list) else (
                        schema[1].get('options') if schema[0] == 'COMBO' and len(schema) > 1 else None)
                    # LoadImage's flat options list may omit files in subfolders.
                    if options is not None and value not in options and kind != 'LoadImage':
                        local_errors.append(f"{nid}.{key}: unavailable option {value}")
                    limits = schema[1] if len(schema) > 1 and isinstance(schema[1], dict) else {}
                    if isinstance(value, (float, int)) and (
                        value < limits.get('min', float('-inf')) or value > limits.get('max', float('inf'))):
                        local_errors.append(f"{nid}.{key}: out of range")
        # Every serialized UI connection must agree with the executable API graph.
        for link, src, slot, dst, input_index, dtype in ui['links']:
            target = ui_nodes[str(dst)]['inputs'][input_index]
            if api[str(dst)]['inputs'].get(target['name']) != [str(src), slot]:
                local_errors.append(f"UI link {link}: differs from API")
            if target['link'] != link or link not in ui_nodes[str(src)]['outputs'][slot]['links']:
                local_errors.append(f"UI link {link}: inconsistent endpoints")
        for nid, node in api.items():
            sockets, _, widgets = SPECS[node['class_type']]
            for index, (key, _) in enumerate(sockets):
                link_id = ui_nodes[nid]['inputs'][index]['link']
                if not any(x[0] == link_id for x in ui['links']):
                    local_errors.append(f"{nid}.{key}: missing UI link")
            actual_widgets = ui_nodes[nid]['widgets_values']
            expected_widgets = [node['inputs'][key] if not isinstance(node['inputs'][key], list)
                                else actual_widgets[index] for index, key in enumerate(widgets)]
            if node['class_type'] == 'KSampler':
                expected_widgets.insert(1, 'fixed')
            if node['class_type'] == 'LoadImage':
                expected_widgets.append('image')
            if ui_nodes[nid]['widgets_values'] != expected_widgets:
                local_errors.append(f"{nid}: UI/API widgets differ")
        # A graph may contain valid individual links yet have a cycle.
        visited, visiting = set(), set()
        def visit(nid):
            if nid in visiting:
                raise ValueError(f"cycle at {nid}")
            if nid in visited:
                return
            visiting.add(nid)
            for value in api[nid]['inputs'].values():
                if isinstance(value, list) and value[0] in api:
                    visit(value[0])
            visiting.remove(nid)
            visited.add(nid)
        try:
            for nid in api:
                visit(nid)
        except ValueError as exc:
            local_errors.append(str(exc))
        outputs = [nid for nid, node in api.items() if info.get(node['class_type'], {}).get('output_node')]
        if not outputs:
            local_errors.append('no output node')
        results.append({"file": path.name, "nodes": len(api), "outputs": outputs,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "errors": local_errors})
        errors.extend(f"{path.name}: {e}" for e in local_errors)
    result = {"checked_at_local": time.strftime('%Y-%m-%dT%H:%M:%S%z'),
              "server": base, "system_stats": stats, "queue": queue,
              "scope": "live_schema_and_ui_api_consistency_only; no inference submitted",
              "workflows": results, "passed": not errors, "errors": errors}
    write_json(report, result)
    print(json.dumps({"passed": result['passed'], "workflows": len(results),
                      "errors": errors, "report": str(report)}, ensure_ascii=False, indent=2))
    return not errors


def upload(base, path):
    path = path.resolve(strict=True)
    boundary = '----PhysicsCultivation' + uuid.uuid4().hex
    body = bytearray()
    for name, value in [('type', 'input'), ('subfolder', 'physics_cultivation'), ('overwrite', 'false')]:
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    filename = f"lanchuan_{hashlib.sha256(path.read_bytes()).hexdigest()[:16]}{path.suffix.lower()}"
    mime = mimetypes.guess_type(filename)[0] or 'application/octet-stream'
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode())
    body.extend(path.read_bytes())
    body.extend(f'\r\n--{boundary}--\r\n'.encode())
    response = request_json(base, '/upload/image', bytes(body), f'multipart/form-data; boundary={boundary}')
    reference = '/'.join(x for x in (response.get('subfolder', ''), response['name']) if x)
    print(reference)
    return reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', default='http://127.0.0.1:8188')
    sub = parser.add_subparsers(dest='command', required=True)
    b = sub.add_parser('build', help='Write UI + API JSON files; never submit generation')
    b.add_argument('--scene', choices=list(read_json(HERE / 'scene_presets.json')['scenes']), default='02')
    b.add_argument('--seed', type=int, default=2026111602)
    b.add_argument('--reference-name', default=DEFAULT_REFERENCE)
    b.add_argument('--output-dir', type=Path, default=HERE / 'workflows')
    c = sub.add_parser('check', help='Read live schemas and verify serialized graphs; never queue')
    c.add_argument('--output-dir', type=Path, default=HERE / 'workflows')
    c.add_argument('--report', type=Path, default=ROOT / 'art/validation/comfyui_workflow_setup/schema_check.json')
    u = sub.add_parser('upload', help='Upload one reference image into ComfyUI input; never queue')
    u.add_argument('image', type=Path)
    args = parser.parse_args()
    if args.command == 'build':
        if not 0 <= args.seed <= 18446744073709551615:
            parser.error('seed must be an unsigned 64-bit integer')
        build(args.scene, args.seed, args.reference_name, args.output_dir)
    elif args.command == 'check':
        raise SystemExit(0 if check(args.server, args.output_dir, args.report) else 1)
    else:
        upload(args.server, args.image)


if __name__ == '__main__':
    main()

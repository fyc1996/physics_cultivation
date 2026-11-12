"""Use this machine's ComfyUI validator without queuing or sampling anything."""
import argparse
import asyncio
import hashlib
import importlib
import json
from pathlib import Path
import sys
import time


async def run(args):
    # Import with --cpu: this validation process must not reserve the running UI's GPU.
    sys.argv = [str(args.comfy_root / 'main.py'), '--cpu']
    sys.path.insert(0, str(args.comfy_root.resolve()))
    print('Importing native ComfyUI nodes on CPU...', flush=True)
    import nodes
    print('Importing native execution validator...', flush=True)
    import execution
    # Only load the two builtin modules actually used by these native workflows.
    for name in ('nodes_clip_sdxl', 'nodes_post_processing', 'nodes_images'):
        module = importlib.import_module('comfy_extras.' + name)
        if hasattr(module, 'NODE_CLASS_MAPPINGS'):
            nodes.NODE_CLASS_MAPPINGS.update(module.NODE_CLASS_MAPPINGS)
        else:
            extension = await module.comfy_entrypoint()
            await extension.on_load()
            for node in await extension.get_node_list():
                nodes.NODE_CLASS_MAPPINGS[node.GET_SCHEMA().node_id] = node
        print('Registered builtin module: ' + name, flush=True)
    results = []
    paths = sorted(args.workflow_dir.glob('*.api.json'))
    if not paths:
        raise ValueError(f'No API workflows in {args.workflow_dir}')
    for path in paths:
        prompt = json.loads(path.read_text(encoding='utf-8'))
        valid, error, outputs, node_errors = await execution.validate_prompt(
            'physics-cultivation-validate-only', prompt, None)
        results.append({'file': path.name, 'valid': valid, 'error': error,
                        'outputs': outputs, 'node_errors': node_errors,
                        'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    passed = all(item['valid'] and not item['node_errors'] for item in results)
    report = {'checked_at_local': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
              'method': 'execution.validate_prompt, CPU import, no model loading or inference',
              'comfy_root': str(args.comfy_root), 'python': sys.executable,
              'passed': passed, 'results': results}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return passed


if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comfy-root', type=Path, default=Path('D:/AI/ComfyUI-aki-v1.4'))
    parser.add_argument('--workflow-dir', type=Path, default=here / 'workflows')
    parser.add_argument('--report', type=Path,
                        default=here.parents[1] / 'art/validation/comfyui_workflow_setup/native_validation.json')
    raise SystemExit(0 if asyncio.run(run(parser.parse_args())) else 1)

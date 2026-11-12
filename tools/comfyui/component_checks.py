"""Technical evidence for images, mesh reports and component mating interfaces."""
import json
from pathlib import Path
import math
from PIL import Image, ImageFilter, ImageStat


def inspect_image(path, minimum_subject_pixels=384):
    with Image.open(path) as image:
        image.load()
        rgb = image.convert('RGB')
        grey = rgb.convert('L')
        stats = ImageStat.Stat(grey)
        # Edge energy is only a blur warning; a visual review must still judge object count and structure.
        edges = grey.filter(ImageFilter.FIND_EDGES).crop((2, 2, image.width-2, image.height-2))
        edge_energy = ImageStat.Stat(edges).mean[0]
        laplacian = grey.filter(ImageFilter.Kernel((3,3), (0,1,0,1,-4,1,0,1,0), scale=1, offset=128))
        laplacian_variance = ImageStat.Stat(laplacian.crop((2,2,image.width-2,image.height-2))).var[0]
        issues = []
        if min(image.size) < minimum_subject_pixels:
            issues.append('input_resolution_too_small')
        if stats.stddev[0] < 2:
            issues.append('blank_or_nearly_uniform_image')
        if edge_energy < .45 or laplacian_variance < 1:
            issues.append('blur_suspected_requires_visual_review')
        return {'verdict': 'needs_fix' if issues else 'passed', 'size': list(image.size),
                'edge_energy': edge_energy, 'laplacian_variance': laplacian_variance, 'issues': issues,
                'scope': 'technical_checks_only; object/background/style judged visually'}


def inspect_assembly(spec):
    """Parts carry actual observed bounds; mates identify actual versus target connector positions."""
    issues = []
    actual = spec['parts']
    for identifier, expected in spec['expected'].items():
        matches = [part for part in actual if part['prototype'] == identifier]
        if len(matches) != expected['count']:
            issues.append({'kind': 'part_count', 'object': identifier,
                           'expected': expected['count'], 'actual': len(matches)})
        for part in matches:
            dims = part['dimensions_m']
            target = expected['dimensions_m']
            if any(not math.isfinite(x) or x <= 0 for x in dims):
                issues.append({'kind': 'invalid_dimensions', 'object': part['id']})
            elif any(abs(a-b) > max(.005, b*.02) for a, b in zip(dims, target)):
                issues.append({'kind': 'scale_mismatch', 'object': part['id'], 'actual': dims, 'expected': target})
    expected_ids = set(spec['expected'])
    for part in actual:
        if part['prototype'] not in expected_ids:
            issues.append({'kind': 'unexpected_part', 'object': part['id']})
    for mate in spec.get('mates', []):
        a, b = mate['actual_a_m'], mate['actual_b_m']
        distance = math.dist(a, b)
        if not math.isfinite(distance) or distance > mate.get('tolerance_m', .01):
            issues.append({'kind': 'interface_gap', 'object': mate['name'], 'gap_m': distance})
    return {'verdict': 'needs_fix' if issues else 'passed', 'issues': issues}


def write_report(path, report):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

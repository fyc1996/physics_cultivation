import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[3]
MODULE = Path(__file__).resolve().parents[1] / 'tools' / 'compile_catalog.py'
ADOPTION = ROOT / 'docs/game_content/packages/data/content_adoption_v0.14.json'
TEMP_ROOT = MODULE.parents[1] / 'build' / 'python_tests'
TEMP_ROOT.mkdir(parents=True, exist_ok=True)


class CompileCatalogTests(unittest.TestCase):
    def compile(self, adoption, output):
        self.assertTrue(MODULE.exists(), 'content compiler has not been implemented')
        spec = importlib.util.spec_from_file_location('compile_catalog', MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.compile_catalog(adoption, output)

    def copy_sources(self, folder):
        manifest = json.loads(ADOPTION.read_text(encoding='utf8'))
        for item in manifest['dependencies']:
            (folder / item['file']).write_bytes((ADOPTION.parent / item['file']).read_bytes())
        target = folder / ADOPTION.name
        target.write_text(json.dumps(manifest), encoding='utf8')
        return target, manifest

    def test_real_sources_select_only_growth_subset(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            output = Path(folder) / 'content.hpp'
            self.compile(ADOPTION, output)
            result = output.read_text(encoding='utf8')
            self.assertIn('realm.qi.layer_01', result)
            self.assertIn('realm.foundation.late', result)
            self.assertIn('method.hidden_return', result)
            self.assertNotIn('realm.core.early', result)
            for token in ['growth_sensitivity', 'next_content', 'expected_answers', 'hidden_guard']:
                self.assertNotIn(token, result)
            first = output.read_bytes()
            self.compile(ADOPTION, output)
            self.assertEqual(first, output.read_bytes())

    def test_changed_source_or_version_rejected_without_overwriting_output(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            base = Path(folder)
            path, manifest = self.copy_sources(base)
            output = base / 'out.hpp'
            output.write_text('old output', encoding='utf8')
            source = base / manifest['dependencies'][0]['file']
            source.write_bytes(source.read_bytes() + b' ')
            with self.assertRaises(ValueError):
                self.compile(path, output)
            self.assertEqual('old output', output.read_text(encoding='utf8'))
            source.write_bytes((ADOPTION.parent / source.name).read_bytes())
            manifest['dependencies'][0]['version'] = '99.0.0'
            path.write_text(json.dumps(manifest), encoding='utf8')
            with self.assertRaises(ValueError):
                self.compile(path, output)

    def test_missing_required_field_or_duplicate_stage_rejected(self):
        for problem in ['missing', 'duplicate']:
            with self.subTest(problem=problem), tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
                base = Path(folder)
                path, manifest = self.copy_sources(base)
                source = base / 'realm_lifespan_v0.5.json'
                data = json.loads(source.read_text(encoding='utf8'))
                if problem == 'missing':
                    del data['stages'][0]['standard_work_days']
                else:
                    data['stages'].append(data['stages'][0].copy())
                source.write_text(json.dumps(data), encoding='utf8')
                for item in manifest['dependencies']:
                    if item['file'] == source.name:
                        item['sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
                path.write_text(json.dumps(manifest), encoding='utf8')
                with self.assertRaises(ValueError):
                    self.compile(path, base / 'out.hpp')

    def test_path_escape_and_unsupported_adoption_rejected(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            path, manifest = self.copy_sources(Path(folder))
            manifest['dependencies'][0]['file'] = '../escape.json'
            path.write_text(json.dumps(manifest), encoding='utf8')
            with self.assertRaises(ValueError):
                self.compile(path, Path(folder) / 'out.hpp')
            manifest['content_version'] = '99.0.0'
            path.write_text(json.dumps(manifest), encoding='utf8')
            with self.assertRaises(ValueError):
                self.compile(path, Path(folder) / 'out.hpp')

    def test_build_does_not_reuse_cached_content_when_compiler_missing(self):
        module_root = MODULE.parents[1]
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT, ignore_cleanup_errors=True) as folder:
            base = Path(folder)
            for relative in ['build.ps1', 'src/content.cpp', 'include/cultivation/content.hpp',
                             'tests/content_tests.cpp', 'tests/test_support.hpp']:
                target = base / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((module_root / relative).read_bytes())
            self.compile(ADOPTION, base / 'build/generated_content.hpp')
            result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                                     '-File', str(base / 'build.ps1'), '-Target', 'Content'],
                                    capture_output=True, timeout=40)
            self.assertNotEqual(0, result.returncode, 'missing compiler silently reused stale generated definitions')


if __name__ == '__main__':
    unittest.main()

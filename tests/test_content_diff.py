"""Revision review through real temporary SQLite catalogs and the public CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from content_catalog import store

try:
    from content_catalog import compare
except ImportError:
    compare = None


class DiffFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'catalog.sqlite3'
        store.create(self.path)
        self.db = store.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO rule_baseline VALUES ('rules-test','test','fixed')")
        self.db.execute("INSERT INTO rule_reference VALUES ('rules-test','NS-01','docs/rule.md')")
        self.db.execute("INSERT INTO source_reference VALUES ('source_a','docs/source.md','fixed','game_design','original')")
        rid = store.add_entry(self.db, 'pill_a', 'item', '养脉散', '调养',
                              {'effect': '调养组织', 'limitations': '不能代替突破'}, 'rules-test')
        self.db.execute("INSERT INTO entry_source VALUES (?,'source_a','effect','reference')", (rid,))
        self.db.execute("INSERT INTO revision_rule VALUES (?,'rules-test','NS-01')", (rid,))
        store.adopt(self.db, 'pill_a', 'M110', 'temporary test approval')
        self.db.execute("INSERT INTO content_snapshot VALUES ('fixed-test','rules-test','M110','test')")
        self.db.execute("INSERT INTO snapshot_entry VALUES ('fixed-test','pill_a',?)", (rid,))

    def diff(self, entry='pill_a', before='adopted', after='working'):
        self.assertIsNotNone(compare, 'content revision comparison is not implemented')
        return compare.diff_entry(self.db, entry, before, after)

    def cli(self, *args, db_path=None):
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        return subprocess.run(
            [sys.executable, '-m', 'content_catalog', '--db', str(db_path or self.path), 'diff', *args],
            cwd=Path(__file__).resolve().parents[1], env=env,
            capture_output=True, text=True, encoding='utf-8',
        )


class ContentDiffTests(DiffFixture):
    def test_unchanged_content_has_no_changes_and_identifies_both_revisions(self):
        result = self.diff()
        self.assertEqual(result['id'], 'pill_a')
        self.assertEqual(result['kind'], 'item')
        self.assertEqual(result['from'], {'selector': 'adopted', 'revision_id': 'pill_a@1', 'status': 'adopted'})
        self.assertEqual(result['to'], {'selector': 'working', 'revision_id': 'pill_a@1', 'status': 'adopted'})
        self.assertEqual(result['changes'], [])

    def test_reports_chinese_multiline_fields_empty_values_and_source_review(self):
        store.edit(self.db, 'pill_a', {
            'name': '养脉散新名', 'summary': '日常调养',
            'profile': {'effect': '新作用\n仍须适配', 'limitations': ''},
        }, 'first revision')
        changes = {row['field']: row for row in self.diff()['changes']}
        self.assertEqual(changes['name'], {'field': 'name', 'before': '养脉散', 'after': '养脉散新名'})
        self.assertEqual(changes['summary']['after'], '日常调养')
        self.assertEqual(changes['profile.effect']['before'], '调养组织')
        self.assertEqual(changes['profile.effect']['after'], '新作用\n仍须适配')
        self.assertEqual(changes['profile.limitations']['after'], '')
        self.assertIn({'field_name': 'effect', 'origin_kind': 'needs_review', 'rationale': 'first revision'},
                      changes['provenance']['after'])
        self.assertEqual(changes['sources']['before'][0]['role'], 'reference')
        self.assertEqual(changes['sources']['after'][0]['role'], 'historical')
        self.assertNotIn('created_at', changes)

    def test_metadata_only_revision_does_not_report_design_changes(self):
        store.edit(self.db, 'pill_a', {'profile': {}}, 'new reason and timestamp only')
        result = self.diff()
        self.assertEqual(result['to']['revision_id'], 'pill_a@2')
        self.assertEqual(result['changes'], [])

    def test_snapshot_remains_pinned_after_a_new_revision_is_adopted(self):
        store.edit(self.db, 'pill_a', {'name': '后来采用的名称'}, 'new design')
        store.adopt(self.db, 'pill_a', 'M114', 'temporary test approval')
        result = self.diff(before='snapshot:fixed-test', after='adopted')
        self.assertEqual(result['from']['revision_id'], 'pill_a@1')
        self.assertEqual(result['to']['revision_id'], 'pill_a@2')
        self.assertIn({'field': 'name', 'before': '养脉散', 'after': '后来采用的名称'}, result['changes'])
        self.assertEqual(self.diff()['changes'], [])

    def test_relations_keep_old_pins_and_report_explicit_pin_condition_changes(self):
        store.add_entry(self.db, 'care_a', 'care', '照护', '调养', {'treatment': '适配'}, 'rules-test')
        store.link(self.db, 'care_a', 'depends_on', 'pill_a', '原条件', 'create relation')
        store.adopt(self.db, 'care_a', 'M110', 'temporary test approval')
        store.edit(self.db, 'pill_a', {'name': '目标新修订'}, 'target changed')
        self.assertEqual(self.diff('care_a')['changes'], [])
        store.link(self.db, 'care_a', 'depends_on', 'pill_a', '新条件', 'repin explicitly')
        changes = {row['field']: row for row in self.diff('care_a')['changes']}
        self.assertEqual(changes['relations']['before'], [
            {'role': 'depends_on', 'target_id': 'pill_a', 'target_revision_id': 'pill_a@1', 'conditions': '原条件'},
        ])
        self.assertEqual(changes['relations']['after'], [
            {'role': 'depends_on', 'target_id': 'pill_a', 'target_revision_id': 'pill_a@2', 'conditions': '新条件'},
        ])

    def test_added_and_removed_relations_are_visible_in_both_directions(self):
        store.link(self.db, 'pill_a', 'depends_on', 'pill_a', 'self reference', 'review relation')
        forward = next(c for c in self.diff()['changes'] if c['field'] == 'relations')
        backward = next(c for c in self.diff(before='working', after='adopted')['changes'] if c['field'] == 'relations')
        self.assertEqual(forward['before'], [])
        self.assertEqual(len(forward['after']), 1)
        self.assertEqual(backward['before'], forward['after'])
        self.assertEqual(backward['after'], [])

    def test_path_stage_changes_and_rule_references_are_not_omitted(self):
        store.add_entry(self.db, 'realm_a', 'realm', '初阶', '形成', {'formation': '起点'}, 'rules-test')
        store.adopt(self.db, 'realm_a', 'M110', 'temporary test approval')
        rid = store.add_entry(self.db, 'path_a', 'path', '道路', '成长', {'conditions': '适配'}, 'rules-test')
        self.db.execute("INSERT INTO path_stage VALUES (?,0,'realm_a','realm_a@1','原条件')", (rid,))
        store.adopt(self.db, 'path_a', 'M110', 'temporary test approval')
        new = store.edit(self.db, 'path_a', {'profile': {}}, 'stage changes')
        self.db.execute("UPDATE path_stage SET position=1,conditions='新条件' WHERE revision_id=?", (new,))
        self.db.execute("INSERT INTO revision_rule VALUES (?,'rules-test','NS-01')", (new,))
        changes = {row['field']: row for row in self.diff('path_a')['changes']}
        self.assertEqual(changes['path_stages']['before'], [
            {'position': 0, 'stage_id': 'realm_a', 'stage_revision_id': 'realm_a@1', 'conditions': '原条件'},
        ])
        self.assertEqual(changes['path_stages']['after'][0]['position'], 1)
        self.assertEqual(changes['path_stages']['after'][0]['conditions'], '新条件')
        self.assertEqual(changes['rules']['before'], [])
        self.assertEqual(changes['rules']['after'], [{'baseline_id': 'rules-test', 'code': 'NS-01'}])

    def test_rule_baseline_changes_are_reported(self):
        self.db.execute("INSERT INTO rule_baseline VALUES ('rules-next','next','fixed')")
        rid = store.edit(self.db, 'pill_a', {'profile': {}}, 'rule reference review')
        self.db.execute("UPDATE entry_revision SET rule_baseline_id='rules-next' WHERE id=?", (rid,))
        self.assertIn({'field': 'rule_baseline_id', 'before': 'rules-test', 'after': 'rules-next'}, self.diff()['changes'])

    def test_missing_versions_and_unknown_selectors_fail_without_fallback(self):
        store.add_entry(self.db, 'new_item', 'item', '未采用条目', '', {'effect': '待审'}, 'rules-test')
        for args, error in [
            (('pill_a', 'snapshot:missing', 'working'), KeyError),
            (('new_item', 'snapshot:fixed-test', 'working'), KeyError),
            (('new_item', 'adopted', 'working'), ValueError),
            (('missing', 'adopted', 'working'), KeyError),
            (('pill_a', 'snapshot:', 'working'), ValueError),
            (('pill_a', 'typo', 'working'), ValueError),
        ]:
            with self.subTest(args=args), self.assertRaises(error):
                self.diff(*args)

    def test_readonly_comparison_is_repeatable_and_leaves_catalog_bytes_unchanged(self):
        store.edit(self.db, 'pill_a', {'name': '新名'}, 'test')
        before = hashlib.sha256(self.path.read_bytes()).digest()
        self.assertIsNotNone(compare, 'content revision comparison is not implemented')
        with store.connect(self.path, readonly=True) as db:
            first = compare.diff_entry(db, 'pill_a')
            second = compare.diff_entry(db, 'pill_a')
            self.assertFalse(db.in_transaction)
        self.assertEqual(first, second)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        self.assertEqual(store.get_entry(self.db, 'pill_a', snapshot='fixed-test')['revision_id'], 'pill_a@1')


class ContentDiffCliTests(DiffFixture):
    def test_default_command_outputs_json_changes_without_writes_or_exports(self):
        store.edit(self.db, 'pill_a', {'name': '审阅的新名'}, 'test')
        sql = self.path.with_suffix('.sql')
        catalog = self.path.parent / 'CATALOG.md'
        sql.write_text('keep SQL unchanged', encoding='utf-8')
        catalog.write_text('keep Markdown unchanged', encoding='utf-8')
        before = hashlib.sha256(self.path.read_bytes()).digest()
        result = self.cli('pill_a')
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertIn({'field': 'name', 'before': '养脉散', 'after': '审阅的新名'}, payload['changes'])
        self.assertEqual(result.stderr, '')
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        self.assertEqual(sql.read_text(encoding='utf-8'), 'keep SQL unchanged')
        self.assertEqual(catalog.read_text(encoding='utf-8'), 'keep Markdown unchanged')

    def test_snapshot_selectors_and_empty_diff_have_success_exit_codes(self):
        result = self.cli('pill_a', '--from', 'snapshot:fixed-test', '--to', 'working')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['changes'], [])
        self.assertEqual(json.loads(result.stdout)['from']['revision_id'], 'pill_a@1')

    def test_cli_errors_are_nonzero_and_do_not_create_a_missing_database(self):
        missing = self.path.parent / 'missing.sqlite3'
        for args, db_path in [
            (('pill_a',), missing),
            (('pill_a', '--from', 'snapshot:unknown'), self.path),
            (('pill_a', '--to', 'typo'), self.path),
            (('missing',), self.path),
        ]:
            with self.subTest(args=args, db_path=db_path):
                result = self.cli(*args, db_path=db_path)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, '')
                self.assertTrue(result.stderr)
                self.assertNotIn('Traceback', result.stderr)
        self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()

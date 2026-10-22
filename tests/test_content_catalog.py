"""Behavior tests use temporary real databases, never the canonical authoring file."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

try:
    from content_catalog import store
except ImportError:
    store = None


class CatalogStoreTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(store, "content catalog storage API is not implemented")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'catalog.sqlite3'
        store.create(self.path)
        self.db = store.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO rule_baseline VALUES ('rules-test','test','frozen')")
        store.add_entry(self.db, 'pill_a', 'item', '养脉散', '调养', {'subtype':'pill','effect':'调养承灵组织','usage':'按适配运转','limitations':'不包办筑基','maintenance':'保存条件'}, 'rules-test')
        store.adopt(self.db, 'pill_a', 'M110', '用户已审核通过')

    def test_edit_keeps_approved_revision_and_rule_baseline(self):
        old = store.get_entry(self.db, 'pill_a')['revision_id']
        new = store.edit(self.db, 'pill_a', {'name':'养脉散改称','profile':{'effect':'调养组织并说明适配'}}, '频繁内容维护')
        self.assertNotEqual(new, old)
        self.assertEqual(store.get_entry(self.db, 'pill_a')['name'], '养脉散改称')
        self.assertEqual(store.get_entry(self.db, 'pill_a', adopted=True)['name'], '养脉散')
        self.assertEqual(store.get_entry(self.db, 'pill_a')['rule_baseline_id'], 'rules-test')
        self.assertEqual(self.db.execute('SELECT count(*) FROM review_event').fetchone()[0], 1)

    def test_approved_text_cannot_be_overwritten_in_sql(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE entry_revision SET name='覆盖' WHERE entry_id='pill_a'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE item_profile SET effect='覆盖'")

    def test_changed_field_provenance_is_marked_for_review(self):
        store.edit(self.db, 'pill_a', {'profile':{'effect':'新的具体内容'}}, '修改')
        row = self.db.execute("SELECT origin_kind FROM field_provenance WHERE revision_id=? AND field_name='effect'", (store.get_entry(self.db, 'pill_a')['revision_id'],)).fetchone()
        self.assertEqual(row[0], 'needs_review')

    def test_invalid_patch_is_atomic(self):
        before = self.db.execute('SELECT count(*) FROM entry_revision').fetchone()[0]
        with self.assertRaises(ValueError):
            store.edit(self.db, 'pill_a', {'profile':{'does_not_exist':'x'}}, '错误字段')
        self.assertEqual(self.db.execute('SELECT count(*) FROM entry_revision').fetchone()[0], before)
        self.assertEqual(store.validate(self.db), [])

    def test_readonly_missing_database_is_not_created(self):
        missing = Path(self.tmp.name) / 'missing.sqlite3'
        with self.assertRaises((FileNotFoundError, sqlite3.OperationalError)):
            store.connect(missing, readonly=True)
        self.assertFalse(missing.exists())

    def test_create_does_not_replace_existing_database(self):
        with self.assertRaises(FileExistsError):
            store.create(self.path)

    def test_incompatible_relation_type_is_rejected(self):
        rid = store.edit(self.db, 'pill_a', {'summary':'补充'}, '修改')
        with self.assertRaises(ValueError):
            store.add_relation(self.db, rid, 'uses_material', 'pill_a')
        self.assertEqual(self.db.execute('SELECT count(*) FROM entry_relation').fetchone()[0], 0)

    def test_missing_relation_target_is_rejected(self):
        with self.assertRaises(KeyError):
            store.add_relation(self.db, store.get_entry(self.db,'pill_a')['revision_id'], 'depends_on', 'missing')

    def test_cyclic_realm_relation_rolls_back_revision(self):
        for ident in ['realm_a','realm_b']:
            store.add_entry(self.db, ident, 'realm', ident, '结构', {'conditions':'已学','formation':'形成'}, 'rules-test')
        store.link(self.db, 'realm_a', 'next_stage', 'realm_b', '条件转变', '关系维护')
        before=self.db.execute('SELECT count(*) FROM entry_revision').fetchone()[0]
        with self.assertRaises(ValueError):
            store.link(self.db, 'realm_b', 'next_stage', 'realm_a', '循环', '错误关系')
        self.assertEqual(self.db.execute('SELECT count(*) FROM entry_revision').fetchone()[0],before)

    def test_snapshot_must_pin_same_entry(self):
        store.add_entry(self.db, 'pill_b', 'item', '另一个药', '说明', {'effect':'另一种作用'}, 'rules-test')
        self.db.execute("INSERT INTO content_snapshot VALUES('snapshot','rules-test','M110','snapshot')")
        self.db.execute("INSERT INTO snapshot_entry VALUES('snapshot','pill_b',?)",(store.get_entry(self.db,'pill_a')['revision_id'],))
        self.assertIn('invalid snapshot revision',store.validate(self.db))

    def test_path_stage_requires_path_and_realm_types(self):
        rid=store.edit(self.db,'pill_a',{'summary':'新稿'},'错误映射')
        self.db.execute('INSERT INTO path_stage VALUES(?,?,?,?,?)',(rid,0,'pill_a',store.get_entry(self.db,'pill_a',adopted=True)['revision_id'],'错误类型'))
        self.assertTrue(any('path stage' in x for x in store.validate(self.db)))

    def test_path_cannot_be_adopted_with_working_stage(self):
        store.add_entry(self.db,'stage_a','realm','阶段','形成',{'formation':'承接'},'rules-test')
        rid=store.add_entry(self.db,'path_a','path','道路','学习',{'conditions':'实际组织'},'rules-test')
        self.db.execute('INSERT INTO path_stage VALUES(?,?,?,?,?)',(rid,0,'stage_a','stage_a@1','有条件形成'))
        with self.assertRaises(ValueError):store.adopt(self.db,'path_a','M110','整批审核')
        self.assertEqual(store.get_entry(self.db,'path_a')['status'],'working')

    def test_downstream_check_reports_pinned_outdated_revision(self):
        store.add_entry(self.db,'care_a','care','照护','借助',{'treatment':'药物调养'},'rules-test')
        store.link(self.db,'care_a','depends_on','pill_a','适配时','建立依赖')
        store.adopt(self.db,'care_a','M110','审核通过')
        store.edit(self.db,'pill_a',{'name':'药物新名'},'内容维护')
        rows=store.dependents(self.db,'pill_a')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['target_revision_id'],'pill_a@1')
        self.assertTrue(rows[0]['outdated'])

    def test_adoption_rejects_invalid_working_database(self):
        rid=store.edit(self.db,'pill_a',{'summary':'新稿'},'修改')
        self.db.execute('DELETE FROM item_profile WHERE revision_id=?',(rid,))
        with self.assertRaises(ValueError):
            store.adopt(self.db,'pill_a','M110','明确审核')


class CatalogMigrationTests(unittest.TestCase):
    def setUp(self):
        path=Path(__file__).resolve().parents[1]/'content/catalog.sqlite3'
        self.assertTrue(path.is_file(), 'approved content has not been migrated')
        self.db=store.connect(path,readonly=True)
        self.addCleanup(self.db.close)

    def test_all_43_sources_have_entity_mappings(self):
        sources=[r[0] for r in self.db.execute("SELECT id FROM source_fragment WHERE document_id='m108' AND id LIKE 'CN-%'")]
        self.assertEqual(len(sources),43)
        for source in sources:
            self.assertGreater(self.db.execute('SELECT count(*) FROM source_map WHERE fragment_id=?',(source,)).fetchone()[0],0,source)
        self.assertGreater(self.db.execute('SELECT count(*) FROM entry').fetchone()[0],43)
        self.assertEqual(store.validate(self.db),[])
        for row in self.db.execute("SELECT revision_id FROM snapshot_entry WHERE snapshot_id='content-m110'"):
            self.assertIsNotNone(self.db.execute('SELECT 1 FROM revision_rule WHERE revision_id=?',(row[0],)).fetchone(),row[0])

    def test_pills_and_backgrounds_are_separate_entities(self):
        self.assertEqual(store.get_entry(self.db,'pill_yangmai',snapshot='content-m110')['name'],'养脉散')
        self.assertEqual(store.get_entry(self.db,'pill_wenji',snapshot='content-m110')['name'],'稳基丹')
        kinds={r[0] for r in self.db.execute("SELECT e.kind FROM source_map m JOIN entry e ON e.id=m.entry_id WHERE m.fragment_id='CN-L01'")}
        self.assertEqual(kinds,{'species','background'})
        kinds={r[0] for r in self.db.execute("SELECT e.kind FROM source_map m JOIN entry e ON e.id=m.entry_id WHERE m.fragment_id='CN-R12'")}
        self.assertNotIn('realm',kinds)

    def test_initial_definitions_preserve_every_source_sentence(self):
        # Pin migration verification to @1 so future content edits remain valid.
        import re
        def clean(value):
            value=re.sub(r'\*\*[^*]+\*\*\s*','',value)
            return re.sub(r'\s+','',value)
        for fragment in self.db.execute("SELECT id,body FROM source_fragment WHERE document_id='m108' AND id LIKE 'CN-%'"):
            values=[]
            for row in self.db.execute('SELECT e.id,e.kind FROM source_map m JOIN entry e ON e.id=m.entry_id WHERE m.fragment_id=?',(fragment['id'],)):
                values += list(store.profile(self.db,row['id']+'@1',row['kind']).values())
            combined=clean(''.join(values))
            for sentence in re.split(r'(?<=。)',clean(fragment['body'])):
                if sentence:self.assertIn(sentence,combined,fragment['id'])

    def test_source_snapshot_is_verbatim_and_approval_is_specific(self):
        import hashlib
        row=self.db.execute("SELECT body,sha256 FROM source_document WHERE id='m108'").fetchone()
        self.assertEqual(hashlib.sha256(row['body'].encode()).hexdigest(), 'a8588c035135bd2e120d08101433c5dbe5bf8796a9cc8856289062386fe92fe2')
        self.assertEqual(row['sha256'],'a8588c035135bd2e120d08101433c5dbe5bf8796a9cc8856289062386fe92fe2')
        self.assertEqual(self.db.execute("SELECT count(*) FROM snapshot_entry s JOIN entry_revision r ON r.id=s.revision_id WHERE s.snapshot_id='content-m110' AND r.status!='adopted'").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM snapshot_entry s WHERE s.snapshot_id='content-m110' AND NOT EXISTS(SELECT 1 FROM review_event e WHERE e.revision_id=s.revision_id AND e.milestone='M110' AND e.decision='adopt')").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM snapshot_entry WHERE snapshot_id='content-m110'").fetchone()[0],84)


class CatalogExportTests(unittest.TestCase):
    def setUp(self):
        import shutil
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'catalog.sqlite3'
        shutil.copyfile(Path(__file__).resolve().parents[1]/'content/catalog.sqlite3',self.path)
        try:
            from content_catalog import render
        except ImportError:
            render=None
        self.assertIsNotNone(render,'catalog export and restore are not implemented')
        self.render=render

    def test_sql_roundtrip_preserves_all_logical_records(self):
        sql_path=self.path.with_suffix('.sql')
        self.render.export(self.path)
        restored=self.path.parent/'restored.sqlite3'
        self.render.restore(sql_path,restored)
        with store.connect(self.path,readonly=True) as a,store.connect(restored,readonly=True) as b:
            self.assertEqual(self.render.dump_sql(a),self.render.dump_sql(b))
            self.assertEqual(store.validate(b),[])

    def test_stale_export_is_detected(self):
        self.render.export(self.path)
        self.assertEqual(self.render.check_outputs(self.path),[])
        with store.connect(self.path) as db:
            store.edit(db,'pill_yangmai',{'name':'养脉散新名'},'日常设计修改')
        self.assertTrue(self.render.check_outputs(self.path))
        self.render.export(self.path)
        self.assertEqual(self.render.check_outputs(self.path),[])
        self.assertIn('养脉散新名',(self.path.parent/'CATALOG.md').read_text(encoding='utf-8'))

    def test_name_change_preserves_relationships_and_snapshot(self):
        with store.connect(self.path) as db:
            before=store.get_entry(db,'recipe_yangmai')['relations']
            store.edit(db,'pill_yangmai',{'name':'养脉散新名'},'日常设计修改')
            self.assertEqual(store.get_entry(db,'recipe_yangmai')['relations'],before)
            self.assertEqual(store.get_entry(db,'pill_yangmai',snapshot='content-m110')['name'],'养脉散')
            self.assertEqual(store.get_entry(db,'pill_yangmai')['name'],'养脉散新名')

    def test_backup_is_consistent_and_refuses_overwrite(self):
        backup=self.path.parent/'copy.sqlite3'
        self.render.backup(self.path,backup)
        with store.connect(self.path,readonly=True) as a,store.connect(backup,readonly=True) as b:
            self.assertEqual(self.render.dump_sql(a),self.render.dump_sql(b))
        with self.assertRaises(FileExistsError):self.render.backup(self.path,backup)

    def test_restore_refuses_existing_file_and_removes_failed_new_target(self):
        self.render.export(self.path)
        with self.assertRaises(FileExistsError):self.render.restore(self.path.with_suffix('.sql'),self.path)
        bad=self.path.parent/'bad.sql';bad.write_text('not valid SQL')
        target=self.path.parent/'bad.sqlite3'
        with self.assertRaises((ValueError,sqlite3.Error)):self.render.restore(bad,target)
        self.assertFalse(target.exists())

    def test_readonly_query_does_not_change_data(self):
        with store.connect(self.path,readonly=True) as db:
            before=self.render.dump_sql(db)
            self.assertTrue(store.get_entry(db,'pill_yangmai')['name'])
            self.assertEqual(self.render.dump_sql(db),before)

    def test_cli_invalid_patch_does_not_change_database(self):
        from content_catalog.__main__ import main
        from contextlib import redirect_stdout,redirect_stderr
        import io
        patch=self.path.parent/'patch.json';patch.write_text('{"profile":{"unknown":"bad"}}')
        with store.connect(self.path,readonly=True) as db:before=self.render.dump_sql(db)
        with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
            result=main(['--db',str(self.path),'edit','pill_yangmai','--patch',str(patch),'--reason','测试错误输入'])
        self.assertNotEqual(result,0)
        with store.connect(self.path,readonly=True) as db:self.assertEqual(self.render.dump_sql(db),before)

if __name__ == '__main__':
    unittest.main()

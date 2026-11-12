"""Regression coverage for stopping, lineage, approval and interface failures."""
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image, ImageDraw, ImageFilter
from scene_audit import ROOT, init_run, record_review, reserve_correction, refresh, load, can_start, confirm, execute_stage
from component_checks import inspect_image, inspect_assembly


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT/'logs')
        self.directory = Path(self.temp.name)
        self.file = self.directory/'evidence.txt'
        self.file.write_text('version 1', encoding='utf-8')
        init_run(self.directory, 'component_validation')

    def tearDown(self):
        self.temp.cleanup()

    def record(self, obj='column', stage='part_detail', verdict='passed', dependencies=()):
        check = {'verdict': verdict, 'evidence': [str(self.file)]}
        return record_review(self.directory,obj,stage,[str(self.file)],check,check,dependencies)

    def test_changed_input_invalidates_downstream(self):
        self.record()
        self.record(stage='mesh',dependencies=['column:part_detail'])
        self.file.write_text('version 2',encoding='utf8')
        refresh(self.directory)
        self.assertEqual(load(self.directory)['nodes']['column:mesh']['status'],'stale')
        self.assertFalse(can_start(self.directory,'assembly',['column:mesh'])['allowed'])

    def test_two_correction_rounds_then_stop(self):
        self.record(verdict='needs_fix')
        for i in range(2):
            self.assertEqual(reserve_correction(self.directory,'column','part_detail','Fix identified blur'),i+1)
            self.record(verdict='needs_fix')
        self.assertEqual(load(self.directory)['nodes']['column:part_detail']['status'],'blocked')
        with self.assertRaises(ValueError):reserve_correction(self.directory,'column','part_detail','Try again')

    def test_targeted_correction_can_pass(self):
        self.record(verdict='needs_fix')
        reserve_correction(self.directory,'column','part_detail','Replace blurry input')
        self.assertEqual(self.record(),'passed')
        self.assertIsNone(load(self.directory)['human']['design'])

    def test_technical_pass_does_not_override_visual_failure(self):
        good={'verdict':'passed','evidence':[str(self.file)]}
        bad={'verdict':'needs_fix','evidence':[str(self.file)]}
        self.assertEqual(record_review(self.directory,'column','part_detail',[str(self.file)],good,bad),'needs_fix')

    def test_no_confirmation_is_inferred(self):
        other=self.directory/'production'
        init_run(other)
        check={'verdict':'passed','evidence':[str(self.file)]}
        record_review(other,'scene','scene_image',[str(self.file)],check,check)
        self.assertFalse(can_start(other,'part_detail')['allowed'])
        self.assertIsNone(load(other)['human']['design'])
        with self.assertRaises(ValueError):confirm(other,'design',self.file)

    def test_uniform_and_blurred_images_flagged(self):
        image=Image.new('RGB',(512,512),'white')
        draw=ImageDraw.Draw(image)
        for x in range(50,450,16):draw.line((x,30,x,480),fill='black',width=3)
        clear=self.directory/'clear.png';blur=self.directory/'blur.png'
        image.save(clear);image.filter(ImageFilter.GaussianBlur(35)).save(blur)
        self.assertEqual(inspect_image(clear)['verdict'],'passed')
        self.assertEqual(inspect_image(blur)['verdict'],'needs_fix')

    def test_missing_part_scale_and_gap_detected(self):
        spec={'expected':{'base':{'count':1,'dimensions_m':[1,1,.3]},'column':{'count':1,'dimensions_m':[.3,.3,3]}},
              'parts':[{'id':'column-1','prototype':'column','dimensions_m':[3,3,30]}],
              'mates':[{'name':'base-column','actual_a_m':[0,0,.3],'actual_b_m':[0,0,.8]}]}
        result=inspect_assembly(spec)
        self.assertEqual({i['kind'] for i in result['issues']},{'part_count','scale_mismatch','interface_gap'})

    def test_controller_executes_fix_and_preserves_both_versions(self):
        def produce(directory):
            path=directory/'component.png'
            Image.new('RGB',(512,512),'white').save(path)
            return path
        def correct(review,directory):
            path=directory/'component.png'
            image=Image.new('RGB',(512,512),'white')
            draw=ImageDraw.Draw(image)
            draw.rectangle((80,80,430,430),outline='black',width=8)
            image.save(path)
            return path
        def assess(path):
            report=inspect_image(path)
            check={'verdict':report['verdict'],'evidence':[str(path)]}
            return {'artifacts':[str(path)],'technical':check,'visual':check,
                    'issues':[{'location':'component silhouette','cause':'blank input'}] if report['issues'] else [],
                    'action':'Replace blank component image with a readable silhouette'}
        result=execute_stage(self.directory,'base','part_detail',produce,assess,correct)
        self.assertTrue(result['allowed'])
        node=load(self.directory)['nodes']['base:part_detail']
        self.assertEqual(len(node['history']),2)
        self.assertEqual(node['corrections'],1)
        self.assertEqual(len(list((self.directory/'attempts').rglob('component.png'))),2)


if __name__=='__main__':unittest.main()

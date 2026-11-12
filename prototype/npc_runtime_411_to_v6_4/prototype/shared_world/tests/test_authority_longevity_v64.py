import json
import subprocess
import sys
import unittest

from prototype.shared_world.tools import authority_longevity_diagnostic as diagnostic
from prototype.shared_world.authority_longevity_v64 import LAYER


class AuthorityLongevityTests(unittest.TestCase):
    def test_native_year_obligation_and_succession_branches(self):
        report = diagnostic.compare()
        duty = report['branches']['duty_first']
        retreat = report['branches']['retreat_first']
        self.assertEqual(360 * 86400, report['year_seconds'])
        self.assertEqual(360 * 86400, retreat['overdue']['at'] - report['start'])
        self.assertIsNone(duty['overdue'])
        self.assertEqual(2, duty['repaid']['amount'])
        self.assertEqual('life_work_active', retreat['repay_during_retreat']['reason'])
        self.assertEqual('completed', duty['retreat_end']['outcome'])
        self.assertEqual('death', retreat['retreat_end']['outcome'])
        self.assertGreater(retreat['control'], duty['control'])
        self.assertEqual(retreat['death']['at'], retreat['retreat_end']['at'])
        self.assertEqual(report['start'] + 361 * 86400, retreat['death']['at'])
        self.assertEqual(retreat['death']['at'], retreat['estate']['at'])
        self.assertEqual(diagnostic.SUCCESSOR, retreat['estate_owner'])
        self.assertIsNone(retreat['vacant_holder'])
        self.assertEqual(diagnostic.SUCCESSOR, retreat['holder'])
        self.assertGreater(retreat['incumbent_grant']['result']['until'], retreat['death']['at'] + 86400)
        self.assertFalse(retreat['vacancy_access']['allowed'])
        self.assertTrue(retreat['successor_access']['allowed'])
        self.assertEqual(retreat['incumbent_grant']['result']['office'], retreat['successor_office']['previous'])
        self.assertFalse(retreat['away']['available_records'])
        self.assertFalse(retreat['before_read']['records'])
        self.assertEqual([retreat['record']['record']], retreat['before_read']['available_records'])
        self.assertFalse(retreat['outsider']['available_records'])
        self.assertFalse(retreat['outsider']['records'])
        self.assertEqual('authority_office_required', retreat['outsider_read']['reason'])
        self.assertEqual('authority_record_unavailable', retreat['review_before_read']['reason'])
        self.assertEqual('settled', duty['record']['status'])
        self.assertEqual('overdue', retreat['record']['status'])
        self.assertEqual('recognize', retreat['review']['decision'])
        self.assertEqual('decline', report['branches']['retreat_declined']['review']['decision'])
        self.assertEqual(diagnostic.INCUMBENT, retreat['obligation']['debtor'])
        self.assertEqual(2, retreat['obligation']['remaining'])

    def test_exact_resume_in_new_process_before_due_and_death(self):
        world, context = diagnostic.prepare()
        diagnostic.begin_retreat(world, context, duty_first=False)
        saved = world.dump()
        direct = diagnostic.finish(world, context, decision='recognize')
        child = subprocess.run(
            [sys.executable, '-B', '-c',
             'import json, sys; '
             'from prototype.shared_world.tools import authority_longevity_diagnostic as d; '
             'payload = json.load(sys.stdin); world = d.AuthorityWorld(json.loads(payload["world"])); '
             'report = d.finish(world, payload["context"], decision="recognize", segmented=True); '
             'print(json.dumps(dict(world=world.dump(), report=report), ensure_ascii=True))'],
            input=json.dumps(dict(world=saved, context=context), ensure_ascii=True),
            capture_output=True, encoding='utf-8', check=True,
        )
        resumed = json.loads(child.stdout)
        self.assertEqual(direct, resumed['report'])
        self.assertEqual(world.dump(), resumed['world'])

    def test_review_is_idempotent_and_private_projection_is_validated_on_load(self):
        world, context = diagnostic.prepare()
        diagnostic.begin_retreat(world, context, duty_first=False)
        report = diagnostic.finish(world, context, decision='recognize')
        saved = world.dump()
        receipt = world.command('authority-diagnostic.review', diagnostic.SUCCESSOR,
                                'authority_review_record', record=context['record'], decision='recognize')
        self.assertEqual(report['review']['id'], receipt['reference'])
        self.assertEqual(saved, world.dump())

        edited = json.loads(saved)
        edited['actors'][diagnostic.OUTSIDER]['K'][LAYER]['records'].append(report['record'])
        with self.assertRaisesRegex(ValueError, 'authority_private_record'):
            world.restore(json.dumps(edited))
        self.assertEqual(saved, world.dump())


if __name__ == '__main__':
    unittest.main()

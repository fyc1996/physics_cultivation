import copy
import json
import unittest
from prototype.shared_world.g1_procurement import World as OldWorld
try:
    from prototype.shared_world.g1_information import World
except ImportError:World=None

DAY=86400


class InformationTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(World,'information execution missing')
        self.w=World.fixture(count=16,unknown_labels=['actor.4'])
        self.n=0

    def command(self,actor,verb,**terms):
        self.n+=1;return self.w.command('i.'+str(self.n),actor,verb,**terms)

    def lot(self,view,key='medium.4'):
        return next(l for l in view['inventory'] if l['id']==key)

    def inputs(self,key='medium.4',quantity=4):return [dict(lot=key,quantity=quantity)]

    def test_unknown_is_owned_not_absent_and_no_truth_leak(self):
        view=self.w.observe('actor.4');lot=self.lot(view)
        self.assertEqual(lot['quantity'],4);self.assertIsNone(lot['label_made_at'])
        self.assertFalse({'effective','expires','potency'}&set(lot))
        x=World(json.loads(self.w.dump()))
        x.state['lots']['medium.4']['effective']=False
        self.assertEqual(self.w.observe('actor.4'),x.observe('actor.4'))

    def test_read_is_real_body_time_and_only_delivers_at_end(self):
        self.assertTrue(self.command('actor.4','read_label',lot='medium.4')['accepted'])
        self.w.advance(59)
        self.assertIsNone(self.lot(self.w.observe('actor.4'))['label_made_at'])
        self.assertFalse(self.command('actor.4','start_with_lots',inputs=self.inputs())['accepted'])
        self.w.advance(1)
        view=self.w.observe('actor.4')
        self.assertEqual(self.lot(view)['label_made_at'],self.w.state['lots']['medium.4']['label_made_at'])
        self.assertIsNone(self.lot(self.w.observe('actor.5'),'medium.5').get('true_quality'))

    def test_cancel_and_foreign_access_do_not_reveal(self):
        self.assertFalse(self.command('actor.5','read_label',lot='medium.4')['accepted'])
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(30)
        self.assertTrue(self.command('actor.4','cancel')['accepted']);self.w.advance(60)
        self.assertIsNone(self.lot(self.w.observe('actor.4'))['label_made_at'])

    def test_read_false_mark_is_statement_not_actual_expiry_or_efficacy(self):
        real=self.w.state['lots']['medium.4'];real['effective']=False
        real['expires']=self.w.state['now']-1;real['label_made_at']=self.w.state['now']
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(60)
        row=self.lot(self.w.observe('actor.4'))
        self.assertEqual(row['label_made_at'],real['label_made_at'])
        self.assertEqual(row['label_evidence'],'observed_mark_not_quality')
        self.assertNotIn('effective',row);self.assertNotIn('expires',row)

    def test_read_loses_target_if_prior_offer_is_taken(self):
        offer=self.command('actor.4','sell',lot='medium.4',quantity=4,price=8)['reference']
        self.command('actor.4','read_label',lot='medium.4')
        self.command('actor.5','accept_set',offers=[offer]);self.w.advance(60)
        jobs=self.w.state['information']['history'].values()
        self.assertEqual(next(iter(jobs))['outcome'],'target_lost')

    def test_selected_bad_batch_is_spent_not_replaced_by_hidden_good_stock(self):
        sale=self.command('actor.2','sell',lot='medium.2',quantity=4,price=8)['reference']
        self.command('actor.4','accept_set',offers=[sale])
        self.w.state['lots']['medium.4']['effective']=False
        result=self.command('actor.4','start_with_lots',inputs=self.inputs())
        self.assertTrue(result['accepted']);self.assertEqual(self.w.state['lots']['medium.4']['quantity'],0)
        self.assertEqual(self.w.state['lots']['medium.2']['quantity'],4)
        self.w.advance(self.w.rules.gate['settling_days']*DAY)
        a=self.w.state['attempts'][result['reference']]
        self.assertEqual(a['outcome'],'material_preparation_failed')
        self.assertEqual(self.w.state['actors']['actor.4']['progress'],10000)
        self.assertIsNone(self.w.state['actors']['actor.4']['wound'])

    def test_invalid_or_duplicate_selection_is_atomic(self):
        for inputs in ([dict(lot='medium.4',quantity=2)],
                       [dict(lot='medium.4',quantity=2),dict(lot='medium.4',quantity=2)],
                       [dict(lot='medium.4',quantity=2),dict(lot='medium.5',quantity=2)]):
            before=self.w.state['lots']['medium.4']['quantity']
            self.assertFalse(self.command('actor.4','start_with_lots',inputs=inputs)['accepted'])
            self.assertEqual(self.w.state['lots']['medium.4']['quantity'],before)
        self.assertFalse(self.command('actor.4','start')['accepted'])

    def test_expired_selected_doses_fail_after_actual_preparation(self):
        self.w.state['lots']['medium.4']['expires']=self.w.state['now']-1
        result=self.command('actor.4','start_with_lots',inputs=self.inputs())
        self.assertTrue(result['accepted'])
        self.w.advance(self.w.rules.gate['settling_days']*DAY-1)
        self.assertEqual(self.w.state['attempts'][result['reference']]['phase'],'settling')
        self.w.advance(1)
        self.assertEqual(self.w.state['attempts'][result['reference']]['outcome'],'material_preparation_failed')

    def test_unknown_good_material_can_be_attempted_directly(self):
        self.assertIsNone(self.lot(self.w.observe('actor.4'))['label_made_at'])
        r=self.command('actor.4','start_with_lots',inputs=self.inputs());self.assertTrue(r['accepted'])
        self.w.advance(self.w.rules.gate['settling_days']*DAY)
        self.assertEqual(self.w.state['attempts'][r['reference']]['phase'],'condensing')

    def test_missing_mark_remains_unknown_and_is_not_zero(self):
        self.w.state['lots']['medium.4']['label_made_at']=None
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(60)
        view=self.w.observe('actor.4')
        self.assertIsNone(self.lot(view)['label_made_at'])
        self.assertEqual(view['information']['labels']['medium.4']['source'],'mark_read')

    def test_save_restore_partial_read_and_forged_knowledge_atomic(self):
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(30)
        x=World.fixture(count=16);x.restore(self.w.dump())
        for w in (x,self.w):w.advance(30)
        self.assertEqual(x.dump(),self.w.dump())
        saved=self.w.dump();data=json.loads(saved)
        data['information']['labels']['actor.4']['medium.4']['value']+=1
        with self.assertRaises(ValueError):self.w.restore(json.dumps(data))
        self.assertEqual(saved,self.w.dump())

    def test_idempotent_start_does_not_spend_twice(self):
        first=self.w.command('same','actor.4','start_with_lots',inputs=self.inputs())
        before=self.w.dump()
        self.assertEqual(first,self.w.command('same','actor.4','start_with_lots',inputs=self.inputs()))
        self.assertEqual(before,self.w.dump())

    def test_seller_statement_does_not_overwrite_direct_mark_evidence(self):
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(60)
        offer=self.command('actor.4','sell',lot='medium.4',quantity=4,price=8)['reference']
        self.command('actor.5','accept_set',offers=[offer])
        back=self.command('actor.5','sell',lot='medium.4',quantity=4,price=8)['reference']
        self.command('actor.4','accept_set',offers=[back])
        v=self.w.observe('actor.4')
        self.assertEqual(v['information']['labels']['medium.4']['source'],'mark_read')
        self.assertTrue(v['information']['statements']['medium.4'])

    def test_information_world_keeps_original_processing_quality(self):
        self.w._fund('actor.1','res.dew_herb',100,potency=100)
        self.w._fund('actor.1','res.binder',100)
        r=self.command('actor.1','make',recipe='proc.medium1',heat='controlled')
        self.assertTrue(r['accepted']);self.w.advance(4*3600+10)
        self.assertEqual(sum(l['quantity'] for l in self.w.state['lots'].values()
            if l['owner']=='actor.1' and l['item']=='res.medium_g1'),5)

    def test_runner_alias_requires_same_explicit_materials(self):
        r=self.command('actor.4','start',inputs=self.inputs())
        self.assertTrue(r['accepted'])
        self.assertEqual(self.w.state['information']['input_commits'][r['reference']]['inputs'],self.inputs())

    def test_simultaneous_reads_restore_with_same_event_order(self):
        self.command('actor.4','read_label',lot='medium.4')
        self.command('actor.10','read_label',lot='medium.10')
        self.w.advance(30);x=World.fixture(count=16);x.restore(self.w.dump())
        self.w.advance(30);x.advance(30)
        self.assertEqual(x.dump(),self.w.dump())

    def test_simultaneous_bad_preparations_restore_in_commit_order(self):
        w=World.fixture(count=16,rooms=16)
        for i in range(2,12):
            w.state['lots'][f'medium.{i}']['effective']=False
            self.assertTrue(w.command(f'bad.{i}',f'actor.{i}','start_with_lots',
                inputs=[dict(lot=f'medium.{i}',quantity=4)])['accepted'])
        w.advance(1);x=World.fixture(count=16);x.restore(w.dump())
        rest=w.rules.gate['settling_days']*DAY-1
        w.advance(rest);x.advance(rest)
        self.assertEqual(x.dump(),w.dump())

    def test_read_job_origin_actor_and_receipt_cannot_be_rewritten(self):
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(30)
        saved=self.w.dump()
        for change in ('actor','missing_receipt'):
            data=json.loads(saved);job=data['information']['jobs']['actor.4']
            if change=='actor':job['actor']='actor.5'
            else:del data['receipts'][job['command_id']]
            with self.subTest(change=change),self.assertRaises(ValueError):self.w.restore(json.dumps(data))
            self.assertEqual(self.w.dump(),saved)

    def test_material_commit_cannot_launder_spent_bad_lot_into_foreign_good_lot(self):
        self.w.state['lots']['medium.4']['effective']=False
        r=self.command('actor.4','start_with_lots',inputs=self.inputs());self.assertTrue(r['accepted'])
        saved=self.w.dump();data=json.loads(saved);commit=data['information']['input_commits'][r['reference']]
        fake=[dict(lot='medium.5',quantity=4)]
        commit['inputs']=fake;commit['snapshots']=[dict(lot=copy.deepcopy(data['lots']['medium.5']),quantity=4)]
        next(e for e in data['events'] if e['kind']=='MaterialSelected' and e['attempt']==r['reference'])['inputs']=fake
        with self.assertRaises(ValueError):self.w.restore(json.dumps(data))
        self.assertEqual(self.w.dump(),saved)

    def test_missing_read_receipt_cannot_grant_a_label(self):
        self.command('actor.4','read_label',lot='medium.4');self.w.advance(30)
        saved=self.w.dump();data=json.loads(saved)
        del data['receipts'][data['information']['jobs']['actor.4']['command_id']]
        with self.assertRaises(ValueError):self.w.restore(json.dumps(data))
        self.assertEqual(self.w.dump(),saved)

    def test_initial_knowledge_cannot_be_added_by_rewriting_two_copies(self):
        for foreign in (False,True):
            w=World.fixture(count=16,unknown_labels=['actor.4']);saved=w.dump();data=json.loads(saved)
            lot='medium.5' if foreign else 'medium.4'
            record=dict(value=data['lots'][lot]['label_made_at'],source='initial_declaration',
                at=data['now']+(3600 if foreign else 0),event=99999 if foreign else None)
            data['information']['initial_labels']['actor.4'][lot]=record
            data['information']['labels']['actor.4'][lot]=copy.deepcopy(record)
            with self.subTest(foreign=foreign):
                with self.assertRaises(ValueError):w.restore(json.dumps(data))
                self.assertEqual(w.dump(),saved)


if __name__=='__main__':unittest.main()

import copy,tempfile,unittest
from pathlib import Path
from prototype.npc_policy import unified_policy_v3 as previous
from prototype.npc_policy import unified_backend_v3 as backend
from prototype.shared_world.tests import test_foundation_practice as fixtures
try:
    from prototype.npc_policy import learning_access_audit as audit
except ImportError:audit=None

class LearningAccessAuditTests(unittest.TestCase):
    def row(self,busy=True):
        h=fixtures.FoundationPracticeTests();w=h.world();p=w.state['actors']['actor.3']
        p.update(stage=fixtures.TARGET,control=0,chapter_learned=False,source_control=80,progress=0,mana_capacity=w.rules.stages[fixtures.TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
        w.validate();h.grant(w)
        if busy:
            offer=w.command('quote','actor.1','post_reading',copy=fixtures.BOOK,price=2,expires=w.state['now']+86400)['reference']
            self.assertTrue(w.command('read','actor.3','accept_reading',offer=offer,seconds=3600)['accepted'])
        v=w.observe('actor.2');pref=dict(preparation=75,standing_access=True);plan=previous.initial_plan();selected,policy=backend.choose(v,pref,plan)
        receipt=w.command('selected','actor.2',selected['action'][0],**selected['action'][1])
        return dict(op='decision',actor='actor.2',view=v,preferences=pref,plan_before=plan,selected=selected,policy=policy,receipt=receipt,plan_after=previous.feedback(selected,receipt)),w
    def test_known_busy_actual_refusal_and_unknown_labels_are_separate(self):
        self.assertIsNotNone(audit,'sealed K-only label audit missing')
        raw,w=self.row();result=audit.analyze(raw)
        self.assertEqual(result['selected_facts']['occupancy'],'KNOWN_BUSY');self.assertTrue(result['old_selected_acceptable']);self.assertFalse(result['new_selected_acceptable'])
        other,_=self.row(False);r=audit.analyze(other);self.assertEqual(r['selected_facts']['occupancy'],'UNKNOWN');self.assertTrue(r['labels_exactly_equal'])
        changed=copy.deepcopy(other);changed['receipt']=dict(accepted=False,reason='copy_unavailable',reference=None)
        self.assertEqual(audit.analyze(changed)['selected_facts'],r['selected_facts'])
    def test_changed_candidate_feature_and_recorded_selection_are_rejected(self):
        self.assertIsNotNone(audit,'original decision binding missing');raw,_=self.row()
        for mode in ('id','selected','features','scores'):
            row=copy.deepcopy(raw)
            if mode=='id':row['selected']['id']='fabricated'
            elif mode=='selected':row['policy']['selected']+=1
            elif mode=='features':row['policy']['features']=[[0]]
            else:row['policy']['scores'][0]=float('nan')
            with self.subTest(mode=mode),self.assertRaises(ValueError):audit.analyze(row)
    def test_repeat_release_order_preserves_same_time_new_signal(self):
        self.assertIsNotNone(audit,'temporal knowledge audit missing');row,_=self.row();v=row['view'];copy_id=fixtures.BOOK;now=v['at']
        before=audit.rejection_marker(v,copy_id)
        v['responsive']['messages'].append(dict(id='new',kind='copy_available',copy=copy_id,received_at=now))
        self.assertEqual(audit.repeat_kind(before,v,copy_id),'repeat_after_new_release_signal')
        before=audit.rejection_marker(v,copy_id)
        self.assertEqual(audit.repeat_kind(before,v,copy_id),'repeat_without_new_release_signal')
        v['responsive']['messages'].append(dict(id='future',kind='copy_available',copy=copy_id,received_at=now+1))
        self.assertEqual(audit.repeat_kind(before,v,copy_id),'repeat_without_new_release_signal')
    def test_sealed_root_names_and_bound_bytes_reject_self_signed_inputs(self):
        self.assertIsNotNone(audit,'pinned provenance missing')
        with self.assertRaises(ValueError):audit.sealed_root('arbitrary-directory')
        with tempfile.TemporaryDirectory(dir='prototype/npc_policy/runs') as directory:
            p=Path(directory)/'evidence';p.write_bytes(b'first');h=audit.sha(p);self.assertEqual(audit.bound_bytes(p,h),b'first')
            p.write_bytes(b'resigned')
            with self.assertRaises(ValueError):audit.bound_bytes(p,h)

if __name__=='__main__':unittest.main()

"""Personal-state and inheritance regressions for the multi-domain brain."""
import unittest
from copy import deepcopy
import importlib.util


class Mind54Tests(unittest.TestCase):
    def test_semantic_retry_ignores_expired_busy_timestamps(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.mind_v54'), 'new personal mind is required')
        from prototype.npc_policy.mind_v54 import Mind
        from prototype.npc_policy.mind_v5 import message
        mind=Mind.create('actor.0',1)
        action=dict(verb='say',terms=dict(to='actor.1',text=message('ask','stock')))
        mind.state['evidence']=[dict(speaker='actor.1',topic='stock',value=0,known_at=100,reference=1)]
        mind.state['availability_claims']['actor.1']=dict(until=101,known_at=100,reference=1)
        mind.state['memories']=[dict(semantic=mind.semantic(action),at=102,retry_seconds=86400,
                                   basis=dict(state='negative',value=0,until=None))]
        mind.state['availability_claims']['actor.1']['until']=102
        self.assertTrue(mind.repeated(action,103))
        mind.state['evidence'].append(dict(speaker='actor.1',topic='stock',value=4,known_at=104,reference=2,supersedes=[1]))
        self.assertFalse(mind.repeated(action,104))

    def test_independent_state_and_validated_save(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.mind_v54'))
        from prototype.npc_policy.mind_v54 import Mind
        a,b=Mind.create('a',1),Mind.create('b',1)
        a.state['social_agenda'].append(dict(id='a.goal.1',status='active'))
        self.assertEqual(b.state['social_agenda'],[])
        self.assertEqual(a.dump(),Mind.load(a.dump()).dump())
        bad=deepcopy(a.dump());bad['traits']['caution']=101
        with self.assertRaises(ValueError):Mind.load(bad)


class Architecture54Tests(unittest.TestCase):
    def test_declining_contract_does_not_encode_payment_or_work_commitment(self):
        from prototype.npc_policy.course_v54 import initial
        from prototype.npc_policy.social_choices_v54 import social_options
        from prototype.npc_policy.policy_v54 import action_features,ACTION_NAMES
        r,_=initial(91000,'natural',count=4)
        proposal=r.world.command('decline.propose','actor.0','social_propose',to='actor.1',kind='service',
            terms=dict(recipe='proc.binder',heat='controlled',fee=8,duration=604800),ttl=86400)
        for actor in ('actor.1','actor.0'):
            c=r.context(actor);m=r.minds[actor];m.observe(c)
            c['observation']['inventory']=[]
            row=next(o for o in social_options(c,m) if o['action']['verb']=='social_respond' and o['action']['terms']['decision']=='decline')
            x=action_features(c,m,row)
            for key in ('income','cost','own_need'):self.assertEqual(0.,x[ACTION_NAMES.index(key)],(actor,key))
            if actor=='actor.1':
                self.assertTrue(r.world.command('decline.counter',actor,'social_respond',proposal=proposal['reference'],version=1,
                    decision='counter',terms=dict(recipe='proc.binder',heat='controlled',fee=10,duration=604800))['accepted'])

    def test_process_heat_duration_and_known_inputs_have_distinct_encodings(self):
        import numpy as np
        from prototype.npc_policy.course_v54 import initial
        from prototype.npc_policy.social_choices_v54 import social_options
        from prototype.npc_policy.policy_v54 import encode
        r,_=initial(91000,'service_accepted',count=4);c=r.context('actor.1');m=r.minds['actor.1'];m.observe(c)
        work=next(o for o in social_options(c,m) if o['action']['verb']=='service_work')
        before=encode(c,m,[work])
        changed=deepcopy(c)
        for lot in changed['observation']['inventory']:
            if lot['item']=='res.clean_water':lot['quantity']=0
        self.assertFalse(np.array_equal(before,encode(changed,m,[work])))
        rows=[o for o in social_options(c,m) if o['action']['verb']=='make' and o['action']['terms']['recipe']=='proc.binder']
        self.assertEqual(2,len(rows));self.assertFalse(np.array_equal(*encode(c,m,rows)))
        client=r.context('actor.0');other=r.minds['actor.0'];other.observe(client)
        loan=next(o for o in social_options(client,other) if o['action']['verb']=='social_propose' and o['action']['terms']['kind']=='borrow')
        longer=deepcopy(loan);longer['action']['terms']['terms']['duration']+=86400
        self.assertFalse(np.array_equal(*encode(client,other,[loan,longer])))

    def test_new_execution_failure_is_remembered_and_encoded(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.social_choices_v54 import social_options
        from prototype.npc_policy.policy_v54 import action_features,ACTION_NAMES
        w=SocialWorld.fixture(count=4,seed=91000)
        proposal=w.command('reason.propose','actor.0','social_propose',to='actor.1',kind='service',
            terms=dict(recipe='proc.medium1',heat='controlled',fee=2,duration=7*86400),ttl=86400)
        self.assertTrue(proposal['accepted'])
        self.assertTrue(w.command('reason.accept','actor.1','social_respond',proposal=proposal['reference'],version=1,decision='accept')['accepted'])
        r=MindRuntime(w,None);c=r.context('actor.1');m=r.minds['actor.1'];m.observe(c)
        row=next(o for o in social_options(c,m) if o['action']['verb']=='service_work')
        receipt=w.command('reason.work','actor.1','service_work',**row['action']['terms'])
        self.assertFalse(receipt['accepted']);m.record(c,row,receipt)
        self.assertEqual('missing_inputs',m.state['social_memory'][-1].get('reason'))
        self.assertEqual('missing_inputs',m.state['retry_index'][m.semantic(row['action'])].get('reason'))
        self.assertEqual(1.,action_features(c,m,row)[ACTION_NAMES.index('observed_failure')])

    def test_retry_evidence_survives_short_history_eviction(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000),None);c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        for value in range(140):
            row=dict(domain='information',objective='information.disclose',contact='actor.1',dependencies=[],
                     action=dict(verb='claim',terms=dict(to='actor.1',topic='money',value=value)))
            m.record(c,row,dict(accepted=True,reference='event.'+str(value)))
        first=dict(verb='claim',terms=dict(to='actor.1',topic='money',value=0))
        self.assertTrue(m.repeated(first,c['observation']['at']+1))
        self.assertTrue(type(m).load(m.dump()).repeated(first,c['observation']['at']+1))

    def test_other_ongoing_work_does_not_hide_withdrawal_from_an_unstarted_service(self):
        from prototype.npc_policy.course_v54 import initial
        from prototype.npc_policy.social_choices_v54 import social_options
        r,_=initial(91000,'service_accepted',count=4);c=r.context('actor.1');m=r.minds['actor.1'];m.observe(c)
        c['observation']['active_work']=dict(id='other.work',kind='reading',due=c['observation']['at']+60)
        verbs={o['action']['verb'] for o in social_options(c,m)}
        self.assertIn('cancel_service',verbs);self.assertNotIn('service_work',verbs)

    def test_legal_intents_are_not_removed_by_needs_or_personality(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.social_choices_v54 import social_options
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000,redistribute=False),None)
        inquiry=r.world.command('freedom.ask','actor.0','inquire',to='actor.1',topic='skills')
        self.assertTrue(inquiry['accepted'])
        self.assertTrue(r.world.command('freedom.reply','actor.1','inform',to='actor.0',topic='skills',inquiry=inquiry['reference'])['accepted'])
        c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        c['observation']['self']['money']=40
        def actions():return [o['action'] for o in social_options(c,m)]
        rich=actions()
        self.assertTrue(any(a['verb']=='social_propose' and a['terms']['kind']=='borrow' for a in rich))
        self.assertTrue(any(a['verb']=='social_propose' and a['terms']['kind']=='service' for a in rich))
        c['observation']['self']['money']=8
        poor=actions()
        self.assertTrue(any(a['verb']=='social_propose' and a['terms']['kind']=='gift' and 'amount' in a['terms']['terms'] for a in poor))
        self.assertTrue(any(a['verb']=='social_propose' and a['terms']['kind']=='gift' and 'lot' in a['terms']['terms'] for a in poor))
        self.assertTrue(any(a['verb']=='inform' and 'inquiry' not in a['terms'] for a in poor))
        self.assertTrue(any(a['verb']=='end_contact' for a in poor))

    def test_unreferenced_rejection_cannot_claim_an_unrelated_settled_debt(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000),None);c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        row=dict(domain='property',objective='property.respond',contact='actor.2',dependencies=[],
                 action=dict(verb='social_respond',terms=dict(proposal='not.accepted',version=1,decision='accept')))
        m.record(c,row,dict(accepted=False,reason='insufficient_money'))
        c['observation']['interactions']['obligations']=[dict(id='unrelated',kind='loan',creditor='actor.1',debtor='actor.0',
            status='settled',work=None,paid=3,remaining=0,due=1)]
        m.observe(c);self.assertEqual(0.,m.state['social_agenda'][0]['progress'])

    def test_same_peer_proposals_keep_their_own_threads(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000),None);c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        for i,amount in enumerate((8,16)):
            row=dict(domain='property',objective='property.borrow',contact='actor.1',dependencies=[],
                action=dict(verb='social_propose',terms=dict(to='actor.1',kind='borrow',terms=dict(amount=amount,duration=86400),ttl=86400)))
            receipt=r.world.command('thread.'+str(i),'actor.0',row['action']['verb'],**row['action']['terms'])
            self.assertTrue(receipt['accepted']);m.record(c,row,receipt)
        self.assertEqual(2,len(m.state['social_agenda']))
        self.assertNotEqual(*[g['thread'] for g in m.state['social_agenda']])

    def test_partial_service_payment_keeps_remaining_responsibility(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000),None);c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c)
        row=dict(domain='agreement',objective='agreement.fulfill',contact='actor.1',dependencies=[],
            action=dict(verb='repay',terms=dict(obligation='actual.service',amount=3)))
        m.record(c,row,dict(accepted=True,reference='actual.service'))
        c['observation']['interactions']['obligations']=[dict(id='actual.service',kind='service',creditor='actor.1',debtor='actor.0',
            status='completed',work='job.1',outputs=[dict(lot='actual.output')],paid=3,remaining=3,due=1)]
        m.observe(c);goal=m.state['social_agenda'][0]
        self.assertEqual('active',goal['status']);self.assertEqual(.5,goal['progress'])
        settlement=dict(domain='dispute',objective='dispute.settlement',contact='actor.1',dependencies=[],
            action=dict(verb='social_propose',terms=dict(to='actor.1',kind='settlement',
                terms=dict(obligation='actual.service',amount=1),ttl=86400)))
        m.record(c,settlement,dict(accepted=True,reference='settlement.proposal'))
        c['observation']['interactions']['proposals']=[dict(id='settlement.proposal',kind='settlement',status='accepted',obligation='actual.service')]
        m.observe(c);goal=m.state['social_agenda'][-1]
        self.assertEqual('active',goal['status']);self.assertEqual(.5,goal['progress'])

    def test_personal_goal_tracks_exact_proposal_and_delivery(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.policy_v54 import options
        w=SocialWorld.fixture(count=4,seed=91000,practice_source=True);r=MindRuntime(w,None)
        actor=next(a for a,p in w.state['actors'].items() if p['money']>=20)
        c=r.context(actor);m=r.minds[actor];m.observe(c);rows,_=options(c,m)
        gifts=[o for o in rows if o['action']['verb']=='social_propose' and o['action']['terms']['kind']=='gift']
        first=gifts[0];second=next(o for o in gifts if o['contact']!=first['contact'])
        for i,row in enumerate((first,second)):
            receipt=w.command('goal.gift.'+str(i),actor,row['action']['verb'],**row['action']['terms'])
            self.assertTrue(receipt['accepted']);m.record(c,row,receipt)
        self.assertEqual(2,len(m.state['social_agenda']))
        proposal=m.state['social_agenda'][0]['reference']
        self.assertEqual('active',m.state['social_agenda'][0]['status'])
        consent=w.command('goal.gift.accept',first['contact'],'social_respond',proposal=proposal,version=1,decision='accept')
        self.assertTrue(consent['accepted']);m.observe(r.context(actor))
        self.assertEqual(['completed','active'],[g['status'] for g in m.state['social_agenda']])

    def test_private_permission_survives_runtime_restore(self):
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        w=SocialWorld.fixture(count=4,seed=91000,practice_source=True)
        r=MindRuntime(w,None)
        copy_id=next(iter(w.state['continuation']['copies']))
        owner=w.state['continuation']['copies'][copy_id]['owner']
        borrower=next(a for a in sorted(r.minds) if a!=owner)
        p=w.command('permission.propose',borrower,'social_propose',to=owner,kind='permission',
                    terms=dict(copy=copy_id,seconds=60,price=0,duration=300),ttl=86400)
        self.assertTrue(p['accepted'],p)
        consent=w.command('permission.accept',owner,'social_respond',proposal=p['reference'],version=1,decision='accept')
        self.assertTrue(consent['accepted'],consent)
        saved=r.checkpoint()
        restored=MindRuntime.restore(saved,None)
        self.assertEqual(saved,restored.checkpoint())
        restored.world.validate()

    def test_known_prerequisite_reaches_all_action_encodings(self):
        import numpy as np
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.policy_v54 import options,encode
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91000,practice_source=True),None)
        c=r.context('actor.1');m=r.minds['actor.1'];m.observe(c);rows,_=options(c,m)
        before=encode(c,m,rows);changed=deepcopy(c)
        source=changed['observation']['practice']['sources'][0];source['published']=not source['published']
        after=encode(changed,m,rows)
        self.assertTrue(np.all(np.any(before[:,280:344]!=after[:,280:344],axis=1)))

    def test_hidden_cash_does_not_change_own_input_or_options(self):
        import numpy as np
        from prototype.shared_world.social_v54 import SocialWorld
        from prototype.shared_world.mind_runtime_v54 import MindRuntime
        from prototype.npc_policy.policy_v54 import options,encode
        r=MindRuntime(SocialWorld.fixture(count=4,seed=91001,practice_source=True),None)
        c=r.context('actor.0');m=r.minds['actor.0'];m.observe(c);rows,_=options(c,m)
        r.world.state['actors']['actor.1']['money']+=1
        d=r.context('actor.0');other,_=options(d,m)
        self.assertEqual([o['action'] for o in rows],[o['action'] for o in other])
        np.testing.assert_array_equal(encode(c,m,rows),encode(d,m,other))

    def test_social_retry_requires_a_meaningful_fact_change(self):
        from prototype.npc_policy.mind_v54 import Mind
        m=Mind.create('a',2);action=dict(verb='inquire',terms=dict(to='b',topic='inventory'))
        m.state['social_evidence']=[dict(subject='b',topic='inventory',value=[],at=10)]
        entry=dict(semantic=m.semantic(action),at=11,retry_seconds=86400,social_basis=m.social_basis(action,11))
        m.state['memories']=[entry]
        m.state['social_evidence'][0]['at']=12
        self.assertTrue(m.repeated(action,13))
        m.state['social_evidence'][0]['value']=[dict(item='res.medium_g1',quantity=1)]
        self.assertFalse(m.repeated(action,14))

    def test_parent_function_is_preserved_at_initialization(self):
        self.assertIsNotNone(importlib.util.find_spec('prototype.npc_policy.model_v54'))
        import numpy as np
        import torch
        from prototype.npc_policy.model_v54 import inherit,PARENT
        from prototype.npc_policy.model_v53 import Scorer
        from prototype.npc_policy.policy_v54 import WIDTH
        parent=Scorer(PARENT);model,_=inherit(64,41)
        x=np.random.default_rng(1).normal(0,.2,(7,WIDTH)).astype(np.float32)
        x[:,344]=1.
        with torch.no_grad():actual=model(torch.from_numpy(x)).numpy()
        np.testing.assert_allclose(actual,parent.score(x[:,:280]),atol=2e-6,rtol=1e-5)


if __name__=='__main__':unittest.main()

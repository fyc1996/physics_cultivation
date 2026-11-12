import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

from prototype.npc_policy.dataset import ROOT,collect_episode,read_rows
from prototype.npc_policy.candidates import build_candidates
from prototype.npc_policy.encoding import project_request
from native import NativeWorld
from knowledge import observe


class ShortlistTests(unittest.TestCase):
    def view(self):
        world=NativeWorld(8,37,1);self.addCleanup(world.close)
        view=observe(world.state(),0)
        view['self'].update(money=12,inventory=[0,0,0,0],busy=False,knows_ink=False)
        return view

    def offer(self,view,i,kind='sell',item=0,price=1):
        return dict(id=i,maker=i+100,kind=kind,item=item,quantity=100,price=price,
                    status='open',expires=view['at']+3600,declined_by_me=False)

    def test_default_profile_matches_frozen_legacy_candidates(self):
        path=ROOT/'prototype/npc_policy/runs/repair-v3-blind-39001/source_snapshot/prototype/npc_policy/candidates.py'
        spec=importlib.util.spec_from_file_location('prototype.npc_policy._legacy_shortlist_reference',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        view=self.view()
        view['offers']=[self.offer(view,i,item=i%4,price=1+i%3) for i in range(20)]
        for busy in (False,True):
            view['self']['busy']=busy
            self.assertEqual([c.to_dict() for c in build_candidates(view)],
                             [c.to_dict() for c in module.build_candidates(view)])

    def test_coverage_includes_distinct_missing_materials_and_ink(self):
        view=self.view()
        view['offers']=[self.offer(view,i,item=0) for i in range(5)]+[
            self.offer(view,20,item=1),self.offer(view,21,item=2),self.offer(view,22,item=3)]
        candidates=build_candidates(view,profile='coverage-v1')
        buys=[c for c in candidates if c.strategy in ('buy_material','buy_ink')]
        self.assertEqual({c.terms['item'] for c in buys},{0,1,2,3})
        self.assertLessEqual(len(buys),4)
        from prototype.npc_policy.behavior import candidate_offer_recall
        recall=candidate_offer_recall(view,profile='coverage-v1')
        self.assertEqual(recall['exposed_resource_items'],[0,1,2,3])

    def test_coverage_keeps_low_and_high_price_teaching_options(self):
        view=self.view()
        view['offers']=[self.offer(view,i,kind='teach',price=price) for i,price in enumerate([1,1,2,5])]
        candidates=build_candidates(view,profile='coverage-v1')
        self.assertEqual({c.terms['price'] for c in candidates if c.strategy=='seek_teaching'},{1,5})

    def test_coverage_keeps_high_payment_commission_option(self):
        view=self.view();view['self']['knows_ink']=True
        view['offers']=[self.offer(view,i,kind='commission',price=p) for i,p in enumerate([2,2,4,7])]
        candidates=build_candidates(view,profile='coverage-v1')
        self.assertEqual({c.terms['price'] for c in candidates if c.strategy=='accept_commission'},{2,7})

    def test_material_only_changes_resource_coverage_without_price_extremes(self):
        for learned in (False,True):
            view=self.view();view['self']['knows_ink']=learned
            view['offers']=[self.offer(view,i,item=0) for i in range(5)]+[
                self.offer(view,20,item=1),self.offer(view,21,item=2),self.offer(view,22,item=3)]
            view['offers'] += [self.offer(view,30+i,kind='teach',price=p) for i,p in enumerate([1,1,5])]
            view['offers'] += [self.offer(view,40+i,kind='commission',price=p) for i,p in enumerate([2,2,7])]
            options=build_candidates(view,profile='materials-v1')
            self.assertEqual({c.terms['item'] for c in options if c.strategy in ('buy_material','buy_ink')},{0,1,2,3})
            self.assertEqual([c.terms['price'] for c in options if c.strategy=='seek_teaching'],[] if learned else [1,1])
            self.assertEqual([c.terms['price'] for c in options if c.strategy=='accept_commission'],[2,2] if learned else [])

    def test_price_only_preserves_legacy_material_cap(self):
        view=self.view()
        view['offers']=[self.offer(view,i,item=0) for i in range(5)]+[
            self.offer(view,20,item=1),self.offer(view,21,item=2)]
        view['offers'] += [self.offer(view,30+i,kind='teach',price=p) for i,p in enumerate([1,1,5])]
        options=build_candidates(view,profile='prices-v1')
        self.assertEqual([c.terms['item'] for c in options if c.strategy=='buy_material'],[0,0,0])
        self.assertEqual({c.terms['price'] for c in options if c.strategy=='seek_teaching'},{1,5})

    def test_existing_profiles_match_frozen_pre_ablation_source(self):
        path=ROOT/'prototype/npc_policy/runs/n4-shortlist-paired-v1/43001-coverage-v1/source_snapshot/prototype/npc_policy/candidates.py'
        spec=importlib.util.spec_from_file_location('prototype.npc_policy._pre_ablation_reference',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        view=self.view()
        view['offers']=[self.offer(view,i,item=i%4,price=1+i%3) for i in range(20)]
        view['offers'] += [self.offer(view,100+i,kind='teach',price=1+i%4) for i in range(10)]
        for profile in ('legacy-v1','coverage-v1'):
            self.assertEqual([c.to_dict() for c in build_candidates(view,profile=profile)],
                             [c.to_dict() for c in module.build_candidates(view,profile=profile)])

    def test_closed_quote_is_excluded_but_new_quote_remains_possible(self):
        view=self.view();view['offers']=[self.offer(view,i) for i in range(5)]
        view['known_closed_offers']={'0':view['at']}
        candidates=build_candidates(view,profile='coverage-v1')
        self.assertNotIn(0,{c.terms['id'] for c in candidates if c.terms})
        self.assertTrue(any(c.strategy=='buy_material' for c in candidates))

    def test_unknown_profile_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'candidate profile'):
            build_candidates(self.view(),profile='unknown')

    def test_same_known_options_allow_different_preferences_to_choose_routes(self):
        from prototype.npc_policy.backend import NativePolicyBackend
        view=self.view()
        view['offers']=[self.offer(view,1,kind='teach',price=1),self.offer(view,2,kind='teach',price=5)]
        options=[c.to_dict() for c in build_candidates(view,profile='coverage-v1')]
        preferences=[dict(growth=100,wealth=0,learning=0,autonomy=0,patience=0),
                     dict(growth=0,wealth=0,learning=100,autonomy=0,patience=0)]
        choices=[]
        with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
            for pref in preferences:
                result=policy.choose(view,options,pref,None)
                choices.append(options[result['choice']]['strategy'])
        self.assertEqual(choices,['cultivate','seek_teaching'])

    def test_context_whitelist_and_reconstruction_are_checked(self):
        from prototype.npc_policy.shortlist import candidate_context,validate_context
        view=self.view();view['offers']=[self.offer(view,i,item=i%4) for i in range(8)]
        view['hidden_world']={'other_money':999};view['self']['hidden_root']=100
        context=candidate_context(view,'coverage-v1')
        self.assertNotIn('hidden_world',context['view'])
        self.assertNotIn('hidden_root',context['view']['self'])
        options=build_candidates(view,profile='coverage-v1')
        request=project_request(view,{'growth':50},'context',options).to_dict()
        validate_context(context,request,'coverage-v1')
        changed=copy.deepcopy(context);changed['view']['self']['money']=0
        with self.assertRaisesRegex(ValueError,'context'):validate_context(changed,request,'coverage-v1')

    def test_new_decisions_keep_context_and_audit_rejects_tampering(self):
        import gzip,json
        from prototype.npc_policy.backend import NativePolicyBackend
        from prototype.npc_policy.evaluate import audit_run
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode(dict(population=8,seed=37,rounds=2,group='shortlist-test',split='validation',
                    candidate_profile='coverage-v1',record_candidate_context=True,output=tmp),policy)
            rows=list(read_rows(Path(tmp)/'decisions.jsonl.gz'))
            self.assertTrue(all(r.get('candidate_context') for r in rows))
            self.assertEqual(audit_run(tmp)['errors'],[])
            rows[0]['candidate_context']['view']['self']['money']=0
            with gzip.open(Path(tmp)/'decisions.jsonl.gz','wt',encoding='utf-8') as stream:
                for row in rows:stream.write(json.dumps(row)+'\n')
            self.assertIn('candidate_context_binding',audit_run(tmp)['errors'])

    def test_resume_cannot_silently_change_candidate_profile(self):
        from prototype.npc_policy.backend import NativePolicyBackend
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            base=dict(population=8,seed=37,rounds=1,group='shortlist-resume',split='validation')
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode(dict(base,output=str(Path(tmp)/'cut')),policy)
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                with self.assertRaisesRegex(ValueError,'candidate_profile'):
                    collect_episode(dict(base,output=str(Path(tmp)/'resumed'),resume_from=str(Path(tmp)/'cut'),
                                         candidate_profile='coverage-v1'),policy)

    def test_resume_inherits_saved_profile_when_omitted(self):
        from prototype.npc_policy.backend import NativePolicyBackend
        from prototype.npc_policy.evaluate import audit_run
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            base=dict(population=8,seed=37,rounds=1,group='shortlist-inherit',split='validation')
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                collect_episode(dict(base,output=str(Path(tmp)/'cut'),candidate_profile='coverage-v1',
                                     record_candidate_context=True),policy)
            with NativePolicyBackend(ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json') as policy:
                report=collect_episode(dict(base,output=str(Path(tmp)/'resumed'),resume_from=str(Path(tmp)/'cut')),policy)
            self.assertEqual(report['configuration']['candidate_profile'],'coverage-v1')
            self.assertTrue(report['configuration']['record_candidate_context'])
            self.assertEqual(audit_run(Path(tmp)/'resumed')['errors'],[])


if __name__=='__main__':unittest.main()

import copy
import json
from pathlib import Path
import random
import tempfile
import unittest

from prototype.shared_world import generation
from prototype.npc_policy.backend import NativePolicyBackend
from prototype.npc_policy.dataset import collect_episode,read_rows
from prototype.npc_policy.evaluate import audit_run
from native import NativeWorld
from simulation import Simulation
from knowledge import observe

ROOT=Path(__file__).resolve().parents[3]
MODEL=ROOT/'prototype/npc_policy/checkpoints/sp1-v2/manifest.json'


class GenerationTests(unittest.TestCase):
    def test_seeded_generation_has_independent_combinations_not_number_roles(self):
        a=generation.generate(500,37,4);b=generation.generate(500,37,4)
        self.assertEqual(a,b);self.assertNotEqual(a,generation.generate(500,38,4))
        actors=a['actors']
        self.assertFalse(all(p['knows_ink']==(p['id']%2==0) for p in actors))
        self.assertGreater(len({tuple(p['roots']) for p in actors}),400)
        self.assertEqual(len({(p['knows_ink'],tuple(p['inventory'])) for p in actors}),8)
        self.assertEqual(len({(p['method_id'],tuple(p['inventory'])) for p in actors}),8)
        self.assertEqual(len(set(a['streams'].values())),len(a['streams']))
        self.assertEqual(sum(p['money'] for p in actors),30*500)

    def test_changing_knowledge_distribution_does_not_resample_other_fields(self):
        a=generation.generate(500,37,4)
        b=generation.generate(500,37,4,dict(knowledge_permille=750))
        self.assertEqual(sum(p['knows_ink'] for p in a['actors']),250)
        self.assertEqual(sum(p['knows_ink'] for p in b['actors']),375)
        for x,y in zip(a['actors'],b['actors']):
            self.assertEqual({k:v for k,v in x.items() if k!='knows_ink'},
                             {k:v for k,v in y.items() if k!='knows_ink'})

    def test_invalid_inputs_and_unknown_settings_fail_closed(self):
        for args in [(True,37,4),(1,37,4),(2001,37,4),(8,-1,4),(8,2**31,4),(8,37,0)]:
            with self.assertRaises(ValueError):generation.generate(*args)
        for settings in [dict(unknown=1),dict(knowledge_permille=True),dict(root_min=90,root_max=20)]:
            with self.assertRaises(ValueError):generation.generate(8,37,4,settings)

    def test_native_initialization_conserves_declared_t0_assets(self):
        descriptor=generation.generate(32,37,4)
        world=NativeWorld(32,37,4)
        try:
            generation.initialize(world,descriptor);state=world.state()
            self.assertEqual(state['events'],[]);self.assertEqual(state['jobs'],[])
            self.assertEqual(state['offers'],[]);self.assertEqual(state['sequence'],0)
            self.assertEqual(state['money_initial'],960)
            self.assertEqual(state['initial'],descriptor['initial_items'])
            for actor,person in zip(state['actors'],descriptor['actors']):
                self.assertEqual(actor['inventory'],person['inventory'])
                self.assertEqual(actor['knows_ink'],person['knows_ink'])
            snapshot=world.dump();world.restore(snapshot);self.assertEqual(world.dump(),snapshot)
        finally:world.close()

    def test_cannot_reset_running_or_already_generated_world(self):
        descriptor=generation.generate(8,37,4)
        for action in ('time','command','double'):
            world=NativeWorld(8,37,4)
            try:
                if action=='time':world.advance(1)
                elif action=='command':world.command('has-history',0,'wait',quantity=3600)
                else:generation.initialize(world,descriptor)
                before=world.dump()
                with self.assertRaises(ValueError):generation.initialize(world,descriptor)
                self.assertEqual(world.dump(),before)
            finally:world.close()

    def test_tampered_descriptor_rejected_before_native_mutation(self):
        descriptor=generation.generate(8,37,4);descriptor['actors'][0]['money']+=1
        world=NativeWorld(8,37,4)
        try:
            before=world.dump()
            with self.assertRaises(ValueError):generation.initialize(world,descriptor)
            self.assertEqual(world.dump(),before)
        finally:world.close()

    def test_generated_private_roots_and_other_preferences_stay_out_of_view(self):
        descriptor=generation.generate(8,37,4);world=NativeWorld(8,37,4)
        try:
            generation.initialize(world,descriptor);view=observe(world.state(),0)
            self.assertNotIn('roots',view['self']);self.assertNotIn('preferences',view['self'])
            self.assertNotIn('actors',view);self.assertNotIn('generation',view)
        finally:world.close()

    def test_explicit_preferences_do_not_consume_scheduler_rng(self):
        descriptor=generation.generate(8,37,4);world=NativeWorld(8,37,4)
        try:
            seed=descriptor['streams']['scheduler']
            prefs=[p['preferences'] for p in descriptor['actors']]
            sim=Simulation(world,None,seed=seed,initial_preferences=prefs,preference_shift=20)
            self.assertEqual(sim.rng.getstate(),random.Random(seed).getstate())
            self.assertEqual(sim.people[0]['preferences']['growth'],min(100,prefs[0]['growth']+20))
            self.assertEqual(descriptor['actors'][0]['preferences'],prefs[0])
        finally:world.close()

    def run_episode(self,root,name,**extra):
        cfg=dict(population=8,seed=37,scarcity=4,rounds=4,reevaluate_at=3,group='generation-test',
                 split='validation',feedback_profile='receipt-v1',record_candidate_context=True,
                 generation_profile='independent-t0-v1',output=str(root/name))
        cfg.update(extra)
        with NativePolicyBackend(MODEL) as backend:return collect_episode(cfg,backend)

    def test_real_generated_world_has_replay_and_initial_provenance(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run');path=Path(result['path'])
            descriptor=json.loads((path/'initial-generation.json').read_text(encoding='utf-8'))
            self.assertEqual(descriptor,generation.generate(8,37,4))
            audit=audit_run(path)
            self.assertEqual(audit['errors'],[]);self.assertTrue(audit['initial_generation_verified'])

    def test_resume_inherits_initialization_and_refuses_reallocation(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            root=Path(tmp);cut=self.run_episode(root,'cut',rounds=2,generation_settings=dict(knowledge_permille=750))
            with NativePolicyBackend(MODEL) as backend:
                resumed=collect_episode(dict(population=8,seed=37,rounds=2,reevaluate_at=3,
                    resume_from=cut['path'],output=str(root/'resumed')),backend)
            full=self.run_episode(root,'full',generation_settings=dict(knowledge_permille=750))
            self.assertEqual(resumed['configuration']['generation_profile'],'independent-t0-v1')
            self.assertEqual(list(read_rows(Path(full['path'])/'decisions.jsonl.gz')),
                             list(read_rows(Path(resumed['path'])/'decisions.jsonl.gz')))
            self.assertEqual(audit_run(resumed['path'])['errors'],[])
            for name,value in [('generation_profile','legacy-v1'),('generation_settings',dict(knowledge_permille=250))]:
                with self.assertRaisesRegex(ValueError,'generation_'):
                    self.run_episode(root,'reject-'+name,resume_from=cut['path'],allow_execution_branch=True,**{name:value})

    def test_generation_provenance_cannot_be_missing_or_tampered(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'prototype/npc_policy/runs') as tmp:
            result=self.run_episode(Path(tmp),'run');path=Path(result['path'])/'initial-generation.json'
            original=path.read_bytes();value=json.loads(original);value['actors'][0]['roots'][0]+=1
            path.write_text(json.dumps(value),encoding='utf-8')
            self.assertIn('initial_generation_binding',audit_run(result['path'])['errors'])
            path.unlink()
            self.assertIn('initial_generation_binding',audit_run(result['path'])['errors'])


if __name__=='__main__':unittest.main()

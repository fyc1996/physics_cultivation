from copy import deepcopy
import unittest
import torch
from prototype.npc_policy.train_success_v55 import linked_success,imitate,preference_loss
from prototype.npc_policy import course_v55 as course


class SuccessTests(unittest.TestCase):
    def group(self,verb='wait',busy=True):
        return dict(probability=[1,0],probability_mask=[True,False],continuous=[0]*8,continuous_mask=[False]*8,
            before=dict(active_work={'id':'real.job'} if busy else None),
            execution=dict(action=dict(verb=verb,terms={}),receipt=None))

    def test_incidental_message_success_is_not_an_imitation_label(self):
        self.assertFalse(linked_success(self.group('inform'),{}))
        self.assertFalse(linked_success(self.group(busy=False),{}))
        self.assertFalse(linked_success(self.group(),{}))
        g=self.group();g['probability_mask'][0]=False;self.assertFalse(linked_success(g,{}))

    def test_decline_is_not_successful_accept_and_work_needs_receipt(self):
        g=self.group('society_work');self.assertFalse(linked_success(g,{}))
        g['execution']['receipt']={'accepted':True};self.assertFalse(linked_success(g,{}))
        g['execution']['action']=dict(verb='society_respond',terms=dict(decision='decline'))
        self.assertFalse(linked_success(g,{}))

    def teaching(self, cancelled=False, kind='teaching'):
        runtime,_=course.initial(96000,kind+'_accepted',count=2)
        world=runtime.world;actor='actor.0';serial=0
        def command(who,verb,**terms):
            nonlocal serial
            serial+=1
            receipt=world.command('success.test.'+str(serial),who,verb,**terms)
            self.assertTrue(receipt['accepted'],receipt)
            return receipt
        before=deepcopy(runtime.context(actor)['observation'])
        agreement=before['society']['agreements'][0]
        terms=dict(agreement=agreement['id'])
        receipt=command(actor,'society_work',**terms)
        busy=deepcopy(runtime.context(actor)['observation'])
        if cancelled:
            command('actor.1','society_exit',**terms)
            proposal=command(actor,'society_propose',to='actor.1',kind=kind,
                             terms=deepcopy(agreement['terms']),ttl=3600)['reference']
            command('actor.1','society_respond',proposal=proposal,version=1,decision='accept')
            replacement=world.state['social_v55']['proposals'][proposal]['agreement']
            for who in ('actor.0','actor.1'):command(who,'society_work',agreement=replacement)
        world.advance(1800 if kind=='teaching' else 600)
        after=deepcopy(runtime.context(actor)['observation']);world.validate()
        objective='learning.skill' if kind=='teaching' else 'cooperation.produce'
        goal=dict(id='test.goal',objective=objective,baseline=0,
                  desired_state=dict(predicate=objective,target=1))
        def group(view,verb,action_terms,rec):
            return dict(before=view,goal=deepcopy(goal),
                        execution=dict(action=dict(verb=verb,terms=action_terms),receipt=rec),
                        **course.labels(view,after,goal,rec or {},horizon=600))
        return (group(before,'society_work',terms,receipt),
                group(busy,'wait',dict(seconds=300),None),after,world)

    def test_actual_cancelled_agreement_is_not_credited_for_completed_replacement(self):
        group,wait,end,world=self.teaching(cancelled=True)
        self.assertTrue(group['probability'][0])
        self.assertEqual(['cancelled','completed'],
                         [g['status'] for g in end['society']['agreements']])
        self.assertFalse(linked_success(group,end))
        self.assertFalse(linked_success(wait,end))

    def test_actual_completed_work_and_its_busy_wait_have_goal_contribution(self):
        for kind in ('teaching','cooperation'):
            with self.subTest(kind=kind):
                group,wait,end,_=self.teaching(kind=kind)
                self.assertTrue(linked_success(group,end))
                self.assertTrue(linked_success(wait,end))

    def test_unrelated_busy_wait_cannot_borrow_other_work_success(self):
        _,wait,end,_=self.teaching()
        wait['before']['active_work']['id']='unrelated.work'
        self.assertFalse(linked_success(wait,end))

    def test_wait_cannot_claim_a_job_started_after_its_decision(self):
        _,wait,end,_=self.teaching()
        for event in end['events']:
            if event['kind']=='SocietyJobStarted' and event['actor']=='actor.0':
                event['job']['started']=wait['before']['at']+1
        self.assertFalse(linked_success(wait,end))

    def test_saved_events_can_supply_evidence_missing_from_personal_window(self):
        group,wait,end,world=self.teaching()
        end['events']=[]
        self.assertFalse(linked_success(group,end))
        self.assertFalse(linked_success(wait,end))
        for row in (group,wait):
            self.assertTrue(linked_success(row,end,events=world.state['events']))

    def test_completed_teaching_cannot_borrow_exploration_goal_success(self):
        group,wait,end,world=self.teaching()
        receipt=world.command('success.test.travel','actor.0','travel',place='fields')
        self.assertTrue(receipt['accepted']);world.advance(300)
        from prototype.shared_world.mind_runtime_v55 import current_work
        after=world.observe('actor.0');after['active_work']=current_work(after)
        for row in (group,wait):
            goal=dict(id='explore',objective='exploration.discover',baseline=1,
                      desired_state=dict(predicate='exploration.discover',target=2))
            row['goal']=goal
            row.update(course.labels(row['before'],after,goal,row['execution']['receipt'] or {},horizon=600))
            self.assertTrue(row['probability'][0])
            self.assertFalse(linked_success(row,after))

    def test_cooperation_requires_actual_owned_output_gain(self):
        group,_,end,_=self.teaching(kind='cooperation')
        outputs=end['society']['agreements'][0]['outputs']
        own={o['lot'] for o in outputs if o['owner']=='actor.0'}
        end['inventory']=[r for r in end['inventory'] if r['id'] not in own]
        self.assertFalse(linked_success(group,end))

    def test_censored_success_is_excluded_without_inventing_failure(self):
        group,_,end,_=self.teaching()
        group['probability_mask']=[False,False];group['continuous_mask']=[False]*8
        self.assertFalse(linked_success(group,end))
        self.assertEqual([1,0],group['probability'])

    def test_only_actual_success_or_failure_contributes_to_choice_loss(self):
        logits=torch.zeros(2,3,requires_grad=True);valid=torch.ones_like(logits)
        chosen=torch.tensor([[0.,1.,0.],[1.,0.,0.]])
        value=imitate(logits,valid,chosen,torch.tensor([1.,0.]),torch.zeros(2));value.backward()
        self.assertLess(logits.grad[0,1],0);self.assertEqual(0.,float(logits.grad[1].abs().sum()))

    def test_actual_better_branch_margin_is_increased(self):
        good=torch.tensor([0.],requires_grad=True);bad=torch.tensor([1.],requires_grad=True)
        preference_loss(good,bad).backward();self.assertLess(good.grad.item(),0);self.assertGreater(bad.grad.item(),0)

if __name__=='__main__':unittest.main()

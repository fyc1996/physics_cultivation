import copy,json,unittest
try:
    from prototype.shared_world.foundation_practice import World
except ImportError:World=None
from prototype.shared_world.g1_execution import TARGET
H=3600;DAY=86400;BOOK='copy.foundation.1';KIT='practice.foundation.1'


class FoundationPracticeTests(unittest.TestCase):
    def world(self,source=True):
        self.assertIsNotNone(World,'practice World missing')
        w=World.fixture(count=4,seed=7,rooms=4,owner='actor.1',practice_source=source)
        for a in ('actor.1','actor.2'):
            p=w.state['actors'][a];p.update(stage=TARGET,control=0,chapter_learned=False,source_control=80,
                progress=0,mana_capacity=w.rules.stages[TARGET]['mana_capacity'],life_limit_s=w.rules.life['realm.foundation'])
        w.validate();return w

    def grant(self,w):
        r=w.command('grant','actor.1','grant_access',copy=BOOK,price=2,expires=w.state['now']+200*DAY)
        self.assertTrue(r['accepted'],r);return r['reference']

    def publish(self,w):
        r=w.command('publish','actor.1','publish_practice',source=KIT);self.assertTrue(r['accepted'],r)

    def theory(self,w,actor='actor.2'):
        license=self.grant(w)
        for i in range(20):
            r=w.command('read.'+str(i),actor,'use_access',access=license,seconds=8*H);self.assertTrue(r['accepted'],r)
            w.advance(DAY)

    def test_persistent_consent_multiple_real_uses_and_payments(self):
        w=self.world();a=self.grant(w)
        self.assertTrue(w.command('use1','actor.2','use_access',access=a,seconds=H)['accepted']);w.advance(H)
        self.assertTrue(w.command('use2','actor.2','use_access',access=a,seconds=H)['accepted']);w.advance(H)
        self.assertEqual(w.state['actors']['actor.2']['money'],36)
        self.assertEqual(w.state['actors']['actor.1']['money'],44)
        self.assertEqual(w.state['continuation']['theory']['actor.2'],2*H)

    def test_revocation_stops_new_use_but_honors_accepted_session(self):
        w=self.world();a=self.grant(w);w.command('use','actor.2','use_access',access=a,seconds=H)
        self.assertTrue(w.command('revoke','actor.1','revoke_access',access=a)['accepted']);w.advance(H)
        self.assertEqual(w.state['continuation']['theory']['actor.2'],H)
        self.assertFalse(w.command('late','actor.2','use_access',access=a,seconds=H)['accepted'])

    def test_grant_requires_owner_and_occupancy_is_real(self):
        w=self.world();self.assertFalse(w.command('fake','actor.2','grant_access',copy=BOOK,price=2,expires=w.state['now']+DAY)['accepted'])
        a=self.grant(w);w.command('use','actor.2','use_access',access=a,seconds=H)
        self.assertFalse(w.command('self','actor.1','self_study',copy=BOOK,seconds=H)['accepted'])
        self.assertFalse(w.command('third','actor.3','use_access',access=a,seconds=H)['accepted'])

    def test_access_expiry_does_not_cancel_previously_accepted_use(self):
        w=self.world();a=w.command('grant','actor.1','grant_access',copy=BOOK,price=2,expires=w.state['now']+1)['reference']
        self.assertTrue(w.command('use','actor.2','use_access',access=a,seconds=H)['accepted']);w.advance(H)
        self.assertEqual(w.state['continuation']['theory']['actor.2'],H)
        self.assertFalse(w.command('later','actor.2','use_access',access=a,seconds=H)['accepted'])

    def test_access_origin_and_reused_command_cannot_be_forged(self):
        w=self.world();a=self.grant(w);r=w.command('use','actor.2','use_access',access=a,seconds=H)
        self.assertEqual(r,w.command('use','actor.2','use_access',access=a,seconds=H))
        s=copy.deepcopy(w.state);s['practice']['uses']['use']['access']='missing'
        with self.assertRaises(ValueError):World(s,w.native)

    def test_sources_absent_private_then_actually_published(self):
        w=self.world(False);self.assertEqual(w.observe('actor.2')['practice']['sources'],[])
        self.assertFalse(w.command('publish','actor.1','publish_practice',source=KIT)['accepted'])
        w=self.world();self.assertEqual(w.observe('actor.2')['practice']['sources'],[])
        self.publish(w);self.assertEqual(len(w.observe('actor.2')['practice']['sources']),1)
        self.assertFalse(w.state['actors']['actor.1']['chapter_learned'])

    def practice(self,w,cid,exercise='gentle',seconds=8*H,pulse=None,vent=True):
        return w.command(cid,'actor.2','practice_foundation',source=KIT,exercise=exercise,seconds=seconds,
            pulse=pulse if pulse is not None else {'gentle':1,'steady':2,'strong':3}[exercise],
            route=['gather','cycle','release'],vent=vent)

    def ready(self):
        w=self.world();self.publish(w);self.theory(w);return w

    def test_no_theory_or_operational_source_no_practice(self):
        w=self.world();self.publish(w);self.assertFalse(self.practice(w,'early')['accepted'])
        w=self.world(False);self.theory(w);self.assertFalse(self.practice(w,'no-source')['accepted'])

    def test_wrong_parameters_consume_real_mana_but_no_learning(self):
        w=self.ready();before=w.state['actors']['actor.2']['mana']
        r=self.practice(w,'bad',pulse=3,vent=False);self.assertTrue(r['accepted'],r);w.advance(8*H)
        self.assertEqual(w.state['practice']['progress']['actor.2'],0)
        self.assertEqual(w.state['practice']['evidence']['actor.2'],{})
        self.assertEqual(w.state['actors']['actor.2']['mana'],before-3)

    def test_cancel_retains_real_partial_time_but_not_assessment_or_mana(self):
        w=self.ready();before=w.state['actors']['actor.2']['mana'];self.practice(w,'good');w.advance(30*60)
        self.assertTrue(w.command('cancel','actor.2','cancel')['accepted'])
        self.assertEqual(w.state['practice']['progress']['actor.2'],1800)
        self.assertEqual(w.state['practice']['evidence']['actor.2'],{})
        self.assertEqual(w.state['actors']['actor.2']['mana'],before-1)

    def test_shared_daily_budget_body_and_calibrator_exclusivity(self):
        w=self.ready();self.practice(w,'good');w.advance(8*H)
        self.assertFalse(w.command('control','actor.2','train_control',seconds=1)['accepted'])
        self.assertFalse(self.practice(w,'extra',seconds=1)['accepted'])
        w.advance(DAY-8*H);self.practice(w,'other')
        self.assertFalse(w.command('breath','actor.2','breathe',seconds=H)['accepted'])
        self.assertFalse(w.command('other-control','actor.3','train_control',seconds=H)['accepted'])

    def test_full_hours_and_three_actual_distinct_assessments_unlock_only_thirty(self):
        w=self.ready()
        for i in range(60):
            if w.state['actors']['actor.2']['mana']<3:
                self.assertTrue(w.command('rest.'+str(i),'actor.2','breathe',seconds=DAY)['accepted']);w.advance(DAY)
            r=self.practice(w,'practice.'+str(i),('gentle','steady','strong')[i%3]);self.assertTrue(r['accepted'],r);w.advance(DAY)
            self.assertEqual(w.state['actors']['actor.2']['chapter_learned'],i==59)
        self.assertEqual(w.observe('actor.2')['practice']['proficiency'],30)
        self.assertEqual(w.state['actors']['actor.2']['control'],0)
        self.assertFalse(w.command('too-soon','actor.2','cultivate',seconds=H)['accepted'])
        for i in range(20):
            self.assertTrue(w.command('train.'+str(i),'actor.2','train_control',seconds=8*H)['accepted']);w.advance(DAY)
        self.assertEqual(w.state['actors']['actor.2']['control'],20)
        self.assertTrue(w.command('growth','actor.2','cultivate',seconds=DAY)['accepted']);w.advance(DAY)
        self.assertGreater(w.state['actors']['actor.2']['progress'],0)

    def test_repeat_same_exercise_does_not_replace_three_different_assessments(self):
        w=self.ready();self.practice(w,'a');w.advance(DAY);self.practice(w,'b');w.advance(DAY)
        self.assertEqual(set(w.state['practice']['evidence']['actor.2']),{'gentle'})
        self.assertFalse(w.state['actors']['actor.2']['chapter_learned'])

    def test_guided_control_before_proficiency_uses_separate_hours(self):
        w=self.ready();self.assertTrue(w.command('train','actor.2','train_control',seconds=8*H)['accepted']);w.advance(DAY)
        self.assertEqual(w.state['actors']['actor.2']['control'],1)
        self.assertEqual(w.state['practice']['progress']['actor.2'],0)
        self.assertFalse(w.state['actors']['actor.2']['chapter_learned'])

    def test_practice_midflight_restore_and_forgery_rejection(self):
        w=self.ready();self.practice(w,'good');w.advance(H);other=World(json.loads(w.dump()),w.native)
        w.advance(7*H);other.advance(7*H);self.assertEqual(w.dump(),other.dump())
        for field in ('progress','daily','evidence'):
            s=copy.deepcopy(w.state)
            if field=='progress':s['practice'][field]['actor.2']+=1
            elif field=='daily':s['practice'][field]['actor.2'][str(s['now']//DAY)]=1
            else:s['practice'][field]['actor.2']['strong']='practice.1'
            with self.assertRaises(ValueError):World(s,w.native)

    def test_private_progress_not_projected_to_other_people(self):
        w=self.ready();self.practice(w,'good');w.advance(H);v=w.observe('actor.3')['practice']
        self.assertEqual(v['progress_seconds'],0);self.assertEqual(v['evidence'],{});self.assertIsNone(v['ongoing'])

    def test_unpublish_honors_existing_but_disallows_new_practice(self):
        w=self.ready();self.practice(w,'good');self.assertTrue(w.command('close','actor.1','unpublish_practice',source=KIT)['accepted'])
        w.advance(DAY);self.assertEqual(w.state['practice']['progress']['actor.2'],8*H)
        self.assertFalse(self.practice(w,'later')['accepted'])

    def test_same_second_republication_uses_actual_event_order(self):
        w=self.ready();w.command('close','actor.1','unpublish_practice',source=KIT)
        w.command('open-again','actor.1','publish_practice',source=KIT)
        self.assertTrue(self.practice(w,'good')['accepted']);w.advance(H);w.validate()

    def test_bad_source_type_is_rejected_atomically(self):
        w=self.ready();r=w.command('bad-source','actor.2','practice_foundation',source=[],exercise='gentle',seconds=H,pulse=1,route=['gather','cycle','release'],vent=True)
        self.assertFalse(r['accepted']);self.assertFalse(w.state['practice']['jobs'])

    def test_practice_death_no_assessment_and_time_stops_at_death(self):
        w=self.ready();self.practice(w,'good');p=w.state['actors']['actor.2'];p['birth_at']=w.state['now']-p['life_limit_s']+H
        w.advance(2*H);self.assertFalse(p['alive']);self.assertFalse(w.state['practice']['jobs'])
        self.assertEqual(w.state['practice']['progress']['actor.2'],H);self.assertFalse(w.state['practice']['evidence']['actor.2'])

    def test_training_and_reading_have_one_combined_daily_budget(self):
        w=self.world();self.publish(w);a=w.command('grant','actor.1','grant_access',copy=BOOK,price=1,expires=w.state['now']+200*DAY)['reference']
        for i in range(19):w.command('read.'+str(i),'actor.2','use_access',access=a,seconds=8*H);w.advance(DAY)
        w.command('half','actor.2','use_access',access=a,seconds=4*H);w.advance(4*H)
        w.command('finish','actor.2','use_access',access=a,seconds=4*H);w.advance(4*H)
        self.assertFalse(w.command('train','actor.2','train_control',seconds=1)['accepted'])
        self.assertEqual(w.observe('actor.2')['practice']['today_seconds'],8*H)

    def test_unearned_chapter_and_control_are_rejected(self):
        w=self.ready()
        for field,value in [('chapter_learned',True),('control',1)]:
            s=copy.deepcopy(w.state);s['actors']['actor.2'][field]=value
            with self.assertRaises(ValueError):World(s,w.native)

    def test_practice_boundary_publishes_release_after_real_end(self):
        w=self.ready();self.practice(w,'good');w.advance(8*H)
        messages=w.observe('actor.3')['responsive']['messages']
        release=[n for n in messages if n['kind']=='practice_tool_available']
        self.assertEqual(len(release),1);self.assertNotIn('actor.2',json.dumps(release))

    def test_private_derived_use_quote_is_not_publicly_posted(self):
        w=self.world();a=self.grant(w);w.command('use','actor.2','use_access',access=a,seconds=H)
        self.assertEqual(w.observe('actor.3')['continuation']['offers'],[])
        self.assertEqual(len(w.observe('actor.3')['practice']['access']),1)

    def test_unknown_body_condition_does_not_change_personal_input(self):
        w=self.ready();other=World(json.loads(w.dump()),w.native)
        other.state['actors']['actor.2']['meridians']=39;other.validate()
        self.assertEqual(w.observe('actor.2'),other.observe('actor.2'))
        self.assertTrue(self.practice(w,'attempt')['accepted'])
        rejected=self.practice(other,'attempt');self.assertFalse(rejected['accepted'])
        self.assertEqual(rejected['reason'],'body_not_ready')

if __name__=='__main__':unittest.main()

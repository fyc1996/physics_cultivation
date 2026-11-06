import copy,unittest
from prototype.shared_world import unified_window as window

class UnifiedWindowTests(unittest.TestCase):
    def test_real500_state_and_personal_controllers_exist(self):
        cp=window.initial(500,63500,'rule');s=window.json.loads(cp['world'])
        self.assertEqual(len(s['actors']),500)
        self.assertEqual(set(cp['plans']),set(s['actors']))
        self.assertEqual(sum(x['money'] for x in s['actors'].values()),40*500)
        self.assertEqual(len(s['continuation']['copies']),1)

    def test_midround_resume_preserves_all_events_and_final_state(self):
        cp=window.initial(4,63504,'rule');a=window.Machine(cp);end=cp['t0']+2*window.DAY
        a.next(end);a.next(end);cut=a.checkpoint();self.assertIsNotNone(cut['cursor'])
        b=window.Machine(cut)
        while a.world.state['now']<end or a.cursor is not None:
            self.assertEqual(a.next(end),b.next(end))
        self.assertEqual(a.checkpoint(),b.checkpoint())
        self.assertTrue(a.reevaluated)
        self.assertEqual(len(a.stats['phases']['cold']['people']),4)
        self.assertEqual(len(a.stats['phases']['reassessment']['people']),4)

    def test_tampered_cursor_rejected(self):
        m=window.Machine(window.initial(4,63504,'rule'));m.next(m.t0+2*window.DAY);cp=m.checkpoint()
        cp['cursor']['index']=-1
        with self.assertRaises(ValueError):window.Machine(cp)

    def test_neural_cannot_silently_run_rule_backend(self):
        cp=window.initial(4,63504,'neural')
        with self.assertRaises(ValueError):window.Machine(cp)

    def test_rule_decisions_do_not_count_as_model_people(self):
        m=window.Machine(window.initial(4,63504,'rule'));end=m.t0+window.DAY
        m.next(end);m.next(end)
        self.assertEqual(m.stats['model_people'],{})

if __name__=='__main__':unittest.main()

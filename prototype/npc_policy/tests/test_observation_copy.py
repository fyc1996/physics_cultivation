import copy
import unittest
from unittest.mock import patch

from prototype.npc_policy import dataset
import knowledge
from native import NativeWorld


class ObservationCopyTests(unittest.TestCase):
    def make(self):
        w=NativeWorld(4,7,1);self.addCleanup(w.close)
        for i in range(128):w.command(f'copy-fixture-{i}',0,'process')
        state=w.state();previous=knowledge.observe(state,0)
        previous['known_closed_offers']={str(i):state['now'] for i in range(128)}
        return state,previous,knowledge.ObservationIndex(state)

    def test_observation_avoids_recursive_copy_of_whole_scalar_histories(self):
        state,previous,index=self.make();original=copy.deepcopy
        def guarded(value,*args,**kw):
            if value is previous['event_memory'] or value is previous['known_closed_offers']:
                raise AssertionError('whole historical map recursively copied')
            return original(value,*args,**kw)
        with patch.object(knowledge.copy,'deepcopy',side_effect=guarded):
            current=knowledge.observe(state,0,previous,index=index,compact=True)
        self.assertEqual(current['event_memory'],previous['event_memory'])
        current['event_memory']['1']['quantity']=123
        current['known_closed_offers']['0']=-1
        self.assertNotEqual(current['event_memory'],previous['event_memory'])
        self.assertNotEqual(current['known_closed_offers'],previous['known_closed_offers'])

    def test_fast_and_reference_observations_equal_and_nested_extensions_isolated(self):
        state,previous,index=self.make()
        previous['event_memory']['1']['extra']={'witnesses':[{'id':'remembered-person'}]}
        expected=knowledge.observe(state,0,previous,index=index,compact=True,reference_copies=True)
        actual=knowledge.observe(state,0,previous,index=index,compact=True)
        self.assertEqual(actual,expected)
        actual['event_memory']['1']['extra']['witnesses'][0]['id']='changed'
        self.assertEqual(previous['event_memory']['1']['extra']['witnesses'][0]['id'],'remembered-person')
        self.assertEqual(expected['event_memory']['1']['extra']['witnesses'][0]['id'],'remembered-person')


if __name__=='__main__':unittest.main()

import unittest
from unittest.mock import patch
from prototype.shared_world.tools import validate_practice_throughput as experiment

@unittest.skipUnless((experiment.bridge.ORIGINAL/'final-verification.json').exists(),'requires retained audited400-day parents')
class PracticeExperimentTests(unittest.TestCase):
    def test_registered_parent_model_and_proof_cannot_be_replaced_after_registration(self):
        b=experiment.bridge
        pre=dict(sources=experiment.experiment_sources(),parents={n:experiment.sha(b.ORIGINAL/n/'checkpoint.json') for n in ('4-neural','16-neural','16-rule')},
            original_final_sha256=experiment.sha(b.ORIGINAL/'final-verification.json'),model_manifest_sha256=experiment.sha(b.MODEL),
            model_checkpoint_sha256=experiment.sha(b.MODEL.parent/experiment.load(b.MODEL)['checkpoint']))
        experiment.validate_registration(pre)
        original=experiment.sha
        for changed in (b.ORIGINAL/'final-verification.json',b.ORIGINAL/'16-neural/checkpoint.json',b.MODEL,b.MODEL.parent/experiment.load(b.MODEL)['checkpoint']):
            with self.subTest(changed=changed),patch.object(experiment,'sha',side_effect=lambda p:'replaced' if p==changed else original(p)):
                with self.assertRaises(ValueError):experiment.validate_registration(pre)

if __name__=='__main__':unittest.main()

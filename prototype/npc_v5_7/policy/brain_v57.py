"""Project personally observed cultivation content into the v56 model tensors."""
import numpy as np
import torch

from .brain_features_v56 import inputs as inherited_inputs, token
from .brain_v56 import Scorer as Previous
from .mind_v5 import digest


def inputs(view, mind, brain, purposes):
    result = inherited_inputs(view, mind, brain, purposes)
    content = view.get('cultivation')
    if not content:
        return result
    rows = [token('skill', flags=(1., 0.)) for _ in content.get('knowledge', [])[:8]]
    rows.extend(token('skill', age=0, flags=(0., float(s['available'])))
                for s in content.get('scrolls', [])[:8])
    rows.extend(token('place', quantity=s['quantity'] if s['available'] else 0,
                      flags=(1., float(s['available']))) for s in content.get('sources', [])[:8])
    for assay in list(content.get('assays', {}).values())[-8:]:
        rows.append(token('evidence', age=view['at']-assay['at'], quantity=assay['potency'],
                          value=assay['freshness'], confidence=1., flags=(float(assay['qualified']), 1.)))
    facility = content.get('facility', {})
    if facility.get('local'):
        rows.append(token('place', confidence=1.,
                          flags=(float(bool(facility.get('controlled_heat'))), float(not facility.get('busy')))))
    sect = content.get('sect')
    if sect:
        rows.append(token('commitment', quantity=max(0, sect['required_grams']-sect['contributed_grams'])
                          if sect['member'] else 0, confidence=1.,
                          flags=(float(sect['member']), float(sect['authorized']))))
    if rows:
        result['entities'] = np.concatenate((result['entities'], np.asarray(rows, np.float32)), axis=0)
    return result


class Scorer(Previous):
    source = 'INHERITED_CONTEXTUAL_BRAIN_V57_INITIALIZED'

    def __init__(self, manifest, **kwargs):
        super().__init__(manifest, **kwargs)
        self.identity = digest(dict(parent=self.identity, projection='cultivation-observation/1'))

    def context(self, view, mind, brain, purposes):
        encoded = {k: torch.from_numpy(v).to(self.device) for k, v in inputs(view, mind, brain, purposes).items()}
        with torch.no_grad():
            context, hidden = self.model.condition(encoded, with_recurrent=True)
            goals = self.model.goal_logits(context, encoded['goals'], encoded['plans'])
        return context, hidden.cpu().tolist(), goals.cpu().numpy()

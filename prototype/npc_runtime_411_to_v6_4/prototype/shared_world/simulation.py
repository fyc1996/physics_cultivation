"""One shared world, separate persistent K/goals/plans, no player driver."""
import copy
import hashlib
import json
import random
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from decisions import candidates
from knowledge import observe,ObservationIndex
import receipt_feedback as receipt_records


class Simulation:
    def __init__(self, world, backend, seed=1, workers=1, preference_shift=0, message_delay=0,
                 event_driven=False, candidate_factory=None, decision_observer=None,
                 retain_policy_payloads=True,compact_observations=False,
                 receipt_feedback=False,feedback_world_id='shared-simulation',initial_preferences=None):
        self.world, self.backend = world, backend
        self.rng = random.Random(seed)
        self.workers = workers
        self.round = 0
        self.traces = []
        self.decision_log = []
        self.timings = defaultdict(list)
        self.message_delay = message_delay
        self.event_driven = event_driven
        self.candidate_factory = candidate_factory
        self.decision_observer = decision_observer
        self.retain_policy_payloads = retain_policy_payloads
        self.compact_observations=compact_observations
        if type(receipt_feedback) is not bool:raise ValueError('receipt feedback flag')
        self.receipt_feedback=receipt_feedback;self.feedback_world_id=feedback_world_id
        self.people = []
        initial_state=world.state()
        preference_keys={'growth','wealth','learning','autonomy','patience'}
        if initial_preferences is not None:
            if (not isinstance(initial_preferences,list) or len(initial_preferences)!=len(initial_state['actors']) or
                any(not isinstance(p,dict) or set(p)!=preference_keys or
                    any(type(v) is not int or not 0<=v<=100 for v in p.values()) for p in initial_preferences)):
                raise ValueError('initial personal preferences binding')
        for actor in initial_state['actors']:
            prefs = (dict(initial_preferences[actor['id']]) if initial_preferences is not None else
                     {k:self.rng.randint(10,100) for k in ('growth','wealth','learning','autonomy','patience')})
            prefs['growth'] = max(0, min(100, prefs['growth'] + preference_shift))
            self.people.append({'id': actor['id'], 'preferences': prefs, 'K': None,
                                'goal': None, 'plan': None, 'decisions': 0, 'replans': 0,
                                'next_review': 0, 'model_executed': False,
                                'history': [], 'goals_history': [], 'sources': {},
                                'intent': None, 'intent_history': []})
            if self.receipt_feedback:
                self.people[-1]['receipt_feedback']=receipt_records.create(actor['id'],feedback_world_id,initial_state['now'])

    @staticmethod
    def _link_intention(p, selected, at):
        kind=selected['goal']
        old=p.get('intent')
        # Waiting/continuing/refusing need not invent a new life objective.
        if kind in ('review_later','preserve_current_work','avoid_unwanted_commitment','release_time_and_accept_loss'):
            return old['id'] if old else None
        if old and (old['kind']==kind or kind=='obtain_known_offer'):
            return old['id']
        history=p.setdefault('intent_history',[])
        if old:
            history.append({**old,'status':'suspended'})
        resumed=next((g for g in reversed(history) if g['kind']==kind),None)
        p['intent']={**resumed,'status':'active'} if resumed else {
            'id':f"intent:{p['id']}:{p['decisions']}", 'kind':kind,'created_at':at,'status':'active'}
        return p['intent']['id']

    @staticmethod
    def _visible_wakeup(state,p,index=None):
        if not p['K']:
            return False
        kinds={'Rejected','Cancelled','CommissionFailed','CommissionSettled','Learned','LessonAccepted'}
        return any(e['sequence']>p['K']['last_event'] and e['kind'] in kinds and
                   not (e['kind']=='Rejected' and p.get('plan') and
                        e['at']==p['plan'].get('last_attempt_at')) and
                   p['id'] in (e['actor'],e['other']) for e in
                   (index.events_after(p['id'],p['K']['last_event']) if index else state['events']))

    @staticmethod
    def _update_goal(p):
        goals = p['goals_history'] + ([p['goal']] if p['goal'] else [])
        for goal in goals:
            if goal['status'] in ('completed','abandoned'):
                continue
            if goal is not p['goal'] and goal['status']=='blocked' and not goal.get('commands'):
                goal.update(status='abandoned',ended_reason='no_accepted_steps',ended_at=p['K']['at'])
                continue
            me = p['K']['self']
            commands = goal.get('commands', [])
            verbs = {c['verb'] for c in commands}
            def refs(verb):return {c['reference'] for c in commands if c['verb']==verb and c['reference']>=0}
            events=list(p['K'].get('event_memory',{}).values()) or p['K']['feedback']
            kind = goal['kind']
            support=[];receipt_support=[];state_done=False
            for e in events:
                k,r=e['kind'],e['reference']
                valid=(
                    (kind=='advance_cultivation' and k=='CultivationProgress' and r in refs('cultivate') and e['actor']==me['id'] and e['quantity']>0) or
                    (kind=='learn_ink_recipe' and k=='Learned' and r in refs('accept') and e['actor']==me['id']) or
                    (kind=='obtain_crafted_ink' and k=='CommissionSettled' and r in refs('commission') and e['other']==me['id']) or
                    (kind.startswith('earn_') and ((k=='Traded' and r in refs('sell') and e['other']==me['id']) or
                       (kind=='earn_by_cooperation' and k=='CommissionSettled' and r in refs('accept') and e['actor']==me['id']) or
                       (k=='LessonAccepted' and r in refs('teach') and e['other']==me['id']))) or
                    (kind=='obtain_known_offer' and k=='Traded' and r in refs('accept') and e['actor']==me['id']) or
                    (kind=='avoid_unwanted_commitment' and k=='Declined' and r in refs('decline') and e['actor']==me['id']) or
                    (kind=='release_time_and_accept_loss' and k=='Cancelled' and r in refs('cancel') and e['actor']==me['id']))
                if valid:support.append(e)
            if kind=='prepare_crafting_inputs':
                receipt_support=[c for c in commands if c['verb']=='process' and c['reference']>=0]
                state_done=('gather' in verbs and all(me['inventory'][i]>=q for i,q in enumerate((1000,100,1))))
            if kind=='review_later' and 'wait' in verbs:
                state_done=p['K']['at']>=goal.get('review_at',2**63-1)
            done=bool(support or receipt_support or state_done)
            if done:
                goal['status'] = 'completed'
                goal['evidence'] = [{'at':p['K']['at'],'kind':'scoped_result','events':copy.deepcopy(support),
                    'receipts':copy.deepcopy(receipt_support),'observation':{k:copy.deepcopy(me[k]) for k in
                    ('progress','inventory','knows_ink','busy')}}]
            else:
                # A posted quote may end without achieving the goal. Only the
                # owner's observed terminal status/events can settle it; a
                # running accepted job is not expired with its old quote.
                posted=refs('sell')|refs('teach')|refs('commission')
                owned={o['id']:o for o in p['K']['offers'] if o['maker']==me['id']}
                terminal={ref for ref in posted if ref in owned and owned[ref]['status'] in ('expired','withdrawn','failed')}
                if posted and terminal==posted:
                    goal.update(status='abandoned',ended_reason='known_terminal_without_result',ended_at=p['K']['at'],
                        terminal_evidence=[{'offer_id':ref,'status':owned[ref]['status'],'observed_at':p['K']['observed_at']['offers']} for ref in sorted(terminal)])
                elif not posted:
                    commits=refs('cultivate')|refs('process')
                    cancellations=[e for e in events if e['kind']=='Cancelled' and e['actor']==me['id'] and
                                   e['other']==me['id'] and e['reference'] in commits]
                    # Own uncommissioned jobs use event-source references;
                    # counterpart jobs use quote references. Do not conflate
                    # the integer namespaces or infer unknown legacy sources.
                    if commits and commits<={e['reference'] for e in cancellations}:
                        goal.update(status='abandoned',ended_reason='known_cancelled_without_result',
                                    ended_at=p['K']['at'],terminal_evidence=copy.deepcopy(cancellations))

    def _decide(self, person, options, queued):
        begin = time.perf_counter()
        if hasattr(self.backend,'choose_person'):
            result=self.backend.choose_person(person,options)
        else:
            result = self.backend.choose(person['K'], options, person['preferences'], person['goal'])
        result['queue_ms'] = (begin - queued) * 1000
        return result

    def run(self, rounds, phase='steady', force_review=False):
        for _ in range(rounds):
            round_begin = time.perf_counter()
            t = time.perf_counter()
            state = self.world.state()
            observation_index=ObservationIndex(state) if self.compact_observations else None
            self.timings['native_state_ms'].append((time.perf_counter() - t) * 1000)
            at = state['now']
            order = list(range(len(self.people)))
            self.rng.shuffle(order)
            pending = []
            for actor in order:
                p = self.people[actor]
                wake=self.event_driven and self._visible_wakeup(state,p,observation_index)
                if (state['actors'][actor]['busy'] and not (force_review or wake)) or not state['actors'][actor]['alive']:
                    continue
                if p['next_review'] > at and not (force_review or wake):
                    continue
                t = time.perf_counter()
                # Self is directly observable; the public board may be revisited less often.
                read_notices=not(self.message_delay and p['K'] and self.round%(self.message_delay+1))
                fresh=observe(state,actor,p['K'],index=observation_index,compact=self.compact_observations,
                              read_notices=read_notices if self.compact_observations else True)
                if not self.compact_observations and not read_notices:
                    # Personal business/receipts remain known even when one has
                    # not reread other people's public notices.
                    fresh['offers'] = copy.deepcopy([o for o in p['K']['offers'] if o['maker']!=actor])
                    fresh['offers'] += [o for o in observe(state,actor)['offers'] if o['maker']==actor]
                    fresh['stock'] = list(p['K']['stock'])
                    fresh['evidence']['offers'] = 'previous_public_notice'
                    fresh['observed_at']['offers'] = p['K']['observed_at']['offers']
                    fresh['observed_at']['stock'] = p['K']['observed_at']['stock']
                if self.receipt_feedback:fresh['receipt_feedback']=p['receipt_feedback']
                p['K'] = fresh
                self._update_goal(p)
                self.timings['projection_ms'].append((time.perf_counter() - t) * 1000)
                plan = p['plan']
                if plan and plan['status'] == 'active' and plan['cursor'] < len(plan['steps']) and not force_review:
                    self._execute(p, plan, phase, reuse=True)
                    continue
                t = time.perf_counter()
                options = ([c.to_dict() for c in self.candidate_factory(p['K'])]
                           if self.candidate_factory else candidates(p['K'], p['preferences']))
                self.timings['candidates_ms'].append((time.perf_counter() - t) * 1000)
                if options:
                    pending.append((p, options, time.perf_counter()))
            # Snapshot K is fixed per request. Choices execute in queued order, not completion order.
            with ThreadPoolExecutor(max_workers=self.workers) as pool:
                if hasattr(self.backend,'choose_many') and pending:
                    results=self.backend.choose_many([(p,c) for p,c,q in pending])
                    if len(results)!=len(pending):
                        raise ValueError('backend batch length')
                    for r,(_,_,q) in zip(results,pending):
                        r['queue_ms']=(time.perf_counter()-q)*1000
                else:
                    futures = [pool.submit(self._decide, p, c, q) for p, c, q in pending]
                    results=[f.result() for f in futures]
                prepared=[]
                for (p, options, queued), result in zip(pending, results):
                    choice = result['choice']
                    if not isinstance(choice, int) or isinstance(choice, bool) or not 0 <= choice < len(options):
                        raise ValueError('backend violated candidate protocol')
                    selected = copy.deepcopy(options[choice])
                    p['decisions'] += 1
                    source = result['source']
                    p['sources'][source] = p['sources'].get(source, 0) + 1
                    record={'actor':p['id'],'phase':phase,'at':at,'K_version':p['K']['version'],
                            'candidate_count':len(options),'selected':selected,**result}
                    if self.decision_observer:
                        self.decision_observer(record)
                    if not self.retain_policy_payloads:
                        for field in ('request','response'):
                            if record.get(field) is not None:
                                raw=json.dumps(record[field],sort_keys=True,ensure_ascii=False).encode()
                                record[field+'_sha256']=hashlib.sha256(raw).hexdigest()
                            record[field]=None
                    decision=len(self.decision_log)
                    self.decision_log.append(record)
                    prepared.append((p,queued,result,selected,source,decision))
                # All results were actually computed as a batch. Publish their
                # request/choice evidence before an execution can stop halfway.
                # A recorded choice need not have an attempted command yet.
                for p,queued,result,selected,source,decision in prepared:
                    if selected['strategy']=='continue_plan' and p['plan']:
                        # Re-approval must not discard remaining authorized steps or
                        # reset the source plan's original cumulative limits.
                        old_goal=copy.deepcopy(p['goal'])
                        control={**selected,'cursor':0,'status':'active','source':source,
                                 'decision':decision,'created_at':at,'cash_spent':0}
                        self._execute(p,control,phase)
                        self.timings['ready_to_execution_ms'].append((time.perf_counter()-queued)*1000)
                        p['goal']=old_goal
                        self.timings['queue_ms'].append(result['queue_ms'])
                        self.timings['backend_ms'].append(result['elapsed_ms'])
                        continue
                    if p['plan'] and p['plan']['status'] == 'blocked':
                        p['replans'] += 1
                    if p['goal']:
                        old = copy.deepcopy(p['goal'])
                        if old['status'] not in ('completed', 'blocked'):
                            old['status'] = 'suspended'
                        p['goals_history'].append(old)
                    parent=self._link_intention(p,selected,at)
                    goal = {'kind': selected['goal'], 'status': 'active','parent_id':parent,
                            'evidence': [], 'created_at': at, 'before': copy.deepcopy(p['K']['self']),
                            'commands': [], 'decision': decision}
                    if selected['strategy']=='wait':goal['review_at']=at+selected['steps'][0]['quantity']
                    # Actual per-plan totals are preserved across its steps.
                    p['goal'] = goal
                    p['plan'] = {**selected, 'cursor': 0, 'status': 'active',
                                 'source': source, 'decision': decision,
                                 'request_id':result.get('request_id',f'decision:{decision}'),
                                 'K_version': p['K']['version'], 'created_at': at,
                                 'cash_spent': 0, 'blocked_reason': None}
                    self.timings['queue_ms'].append(result['queue_ms'])
                    self.timings['backend_ms'].append(result['elapsed_ms'])
                    self._execute(p, p['plan'], phase)
                    self.timings['ready_to_execution_ms'].append((time.perf_counter()-queued)*1000)
            t = time.perf_counter()
            self.world.advance(3600)
            self.timings['advance_ms'].append((time.perf_counter() - t) * 1000)
            self.timings[f'{phase}_round_ms'].append((time.perf_counter() - round_begin) * 1000)
            self.round += 1
            force_review = False
        return self.report()

    def _execute(self, p, plan, phase, reuse=False):
        at = p['K']['at']
        step = plan['steps'][plan['cursor']]
        if at - plan['created_at'] > plan['budget']['seconds']:
            plan['status'] = 'blocked'
            plan['blocked_reason'] = 'plan_time_budget'
            p['next_review'] = at + 3600
            return
        # Any quoted acceptance must remain inside the original cumulative budget.
        terms = plan.get('terms') or {}
        cost = (terms.get('price', 0) if terms.get('kind') in ('sell', 'teach') else 0) if step['verb'] == 'accept' else step.get('price', 0) if step['verb'] == 'commission' else 0
        if plan['cash_spent'] + cost > plan['budget']['cash']:
            plan['status'] = 'blocked'
            plan['blocked_reason'] = 'plan_cash_budget'
            p['next_review'] = at + 3600
            return
        cid = f'run-{self.round}-{p["id"]}-{plan["decision"]}-{plan["cursor"]}'
        t = time.perf_counter()
        receipt = self.world.command(cid, p['id'], **step)
        if self.receipt_feedback and not receipt['accepted']:
            partner=terms.get('maker') if step.get('target')==terms.get('id') and terms else None
            receipt_records.receive(p['receipt_feedback'],p['id'],cid,at,p['K']['version'],step,receipt,partner=partner)
            p['K']['receipt_feedback']=p['receipt_feedback']
        plan['last_attempt_at']=at
        if p.get('K') is not None and terms and not receipt['accepted']:
            attempt={'at':at,'reference':terms['id'],'maker':terms['maker'],
                     'reason':receipt['reason'],'verb':step['verb']}
            attempts=p['K'].setdefault('attempt_feedback',[])
            attempts.append(attempt)
            p['K']['attempt_feedback']=attempts[-16:]
            if receipt['reason']=='offer_closed':
                p['K'].setdefault('known_closed_offers',{})[str(terms['id'])]=at
        if p.get('K') is not None and receipt['accepted'] and step['verb']=='decline':
            p['K'].setdefault('known_declined_offers',{})[str(step['target'])]=at
        if p.get('K') is not None and receipt['accepted'] and step['verb']=='accept':
            p['K'].setdefault('known_closed_offers',{})[str(step['target'])]=at
        self.timings['execute_ms'].append((time.perf_counter() - t) * 1000)
        trace = {'actor': p['id'], 'at': at, 'phase': phase,
                 'command_id':cid,
                 'decision': plan['decision'], 'K_version': p['K']['version'],
                 'source': ({'MODEL_NEW':'MODEL_POLICY_REUSE','NETWORK_NEW':'NETWORK_POLICY_REUSE'}.get(plan['source'],plan['source']) if reuse else plan['source']),
                 'step': copy.deepcopy(step), 'receipt': receipt}
        self.traces.append(trace)
        p['history'].append({'at': at, 'command': cid, 'receipt': receipt})
        if receipt['accepted']:
            p['goal'].setdefault('commands', []).append({'command_id': cid, 'verb': step['verb'],
                                                       'reference': receipt['reference']})
            plan['cash_spent'] += cost
            plan['cursor'] += 1
            if plan['source'] in ('MODEL_NEW','NETWORK_NEW'):
                p['model_executed'] = True
            if plan['cursor'] >= len(plan['steps']):
                plan['status'] = 'submitted'
                # Submission is not attainment: settlement/completion must be observed.
                p['goal']['status'] = 'awaiting_result'
                if step['verb'] in ('sell', 'teach', 'commission', 'decline'):
                    p['next_review'] = at + 3 * 3600
                else:
                    p['next_review'] = at + 3600
        else:
            plan['status'] = 'blocked'
            plan['blocked_reason'] = receipt['reason']
            p['goal']['status'] = 'blocked'
            p['goal']['blocked_reason'] = receipt['reason']
            p['next_review'] = at + 3 * 3600

    def report(self):
        return {'population': len(self.people), 'rounds': self.round,
                'model_coverage': sum(p['model_executed'] for p in self.people),
                'decision_sources': dict(Counter(d['source'] for d in self.decision_log)),
                'execution_sources': dict(Counter(t['source'] for t in self.traces)),
                'replans': sum(p['replans'] for p in self.people),
                'strategies': dict(Counter(d['selected']['strategy'] for d in self.decision_log))}

    def snapshot_data(self,include_diagnostics=True):
        data={'schema':'shared-autonomy-save/0.2','native':self.world.dump(),
              'people':self.people,'round':self.round,'rng':self.rng.getstate(),
              'traces':self.traces,'decisions':self.decision_log,'message_delay':self.message_delay,
              'event_driven':self.event_driven,'compact_observations':self.compact_observations}
        if self.receipt_feedback:
            data.update(receipt_feedback=True,feedback_world_id=self.feedback_world_id)
        if not include_diagnostics:
            data['schema']='shared-autonomy-save/0.3'
            data['people']=copy.deepcopy(self.people)
            pages={}
            for p in data['people']:
                if p['K']:
                    for field in ('offers','stock'):
                        value=p['K'][field]
                        raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode()
                        ref=hashlib.sha256(raw).hexdigest()
                        pages.setdefault(ref,value)
                        p['K'][field]={'_fact_ref':ref}
            data['fact_pages']=pages
            data['traces']=[]
            data['decisions']=[{k:copy.deepcopy(v) for k,v in d.items() if k not in ('request','response')}
                               for d in self.decision_log]
        return data

    def dumps(self,include_diagnostics=True,limit_bytes=64*1024*1024):
        data=self.snapshot_data(include_diagnostics)
        text=json.dumps(data,ensure_ascii=False)
        if len(text.encode('utf-8'))>limit_bytes or len(data['native'].encode())>32*1024*1024:
            raise ValueError('save limit before write')
        # C++ has nested save bounds as well; do not return a file we cannot read.
        from native import NativeWorld
        probe=NativeWorld(2,1,1)
        try:
            probe.restore(data['native'])
        finally:
            probe.close()
        return text

    def loads(self, text):
        if isinstance(text,dict):
            # Only a verified bounded multipart checkpoint calls this path.
            return self.load_data(text)
        if len(text) > 64 * 1024 * 1024:
            raise ValueError('save limit')
        return self.load_data(json.loads(text))

    def load_data(self,data):
        # Both formats share the same atomic semantic/native validation.
        try:
            if data['schema']=='shared-autonomy-save/0.3':
                pages=data['fact_pages']
                for ref,page in pages.items():
                    raw=json.dumps(page,sort_keys=True,separators=(',',':')).encode()
                    if hashlib.sha256(raw).hexdigest()!=ref:
                        raise ValueError('fact page digest')
                for p in data['people']:
                    if p['K']:
                        for field in ('offers','stock'):
                            p['K'][field]=copy.deepcopy(pages[p['K'][field]['_fact_ref']])
                data['schema']='shared-autonomy-save/0.2'
            if data['schema'] != 'shared-autonomy-save/0.2':
                raise ValueError('save version')
            # Resolve *all* mandatory fields before publishing either half of the save.
            people, saved_round, logs, decisions, delay = (data[k] for k in ('people', 'round', 'traces', 'decisions', 'message_delay'))
            if type(saved_round) is not int or saved_round < 0 or type(delay) is not int or not 0 <= delay <= 100:
                raise ValueError('time/delay range')
            if type(data.get('event_driven',False)) is not bool:
                raise ValueError('event scheduling flag')
            if type(data.get('compact_observations',False)) is not bool:
                raise ValueError('observation scheduling flag')
            if type(data.get('receipt_feedback',False)) is not bool:raise ValueError('receipt feedback flag')
            if data.get('receipt_feedback'):receipt_records.text(data['feedback_world_id'])
            if not isinstance(logs, list) or not isinstance(decisions, list) or len(decisions) > 100000:
                raise ValueError('log range')
        except (KeyError, TypeError, json.JSONDecodeError) as e:
            raise ValueError('invalid save fields') from e
        # Validate native and Python candidates in a separate instance before replacement.
        from native import NativeWorld
        candidate = NativeWorld(2, 1, 1)
        try:
            candidate.restore(data['native'])
            state = candidate.state()
            if [p['id'] for p in people] != list(range(len(state['actors']))):
                raise ValueError('personal state binding')
            for p in people:
                try:
                    for field in ('history', 'goals_history', 'sources', 'model_executed', 'goal', 'plan', 'K', 'replans', 'decisions', 'next_review'):
                        p[field]
                    if any(type(p[k]) is not int or p[k] < 0 for k in ('id','replans','decisions','next_review')):
                        raise ValueError('personal integer fields')
                    if type(p['model_executed']) is not bool or not isinstance(p['history'], list) or not isinstance(p['goals_history'], list) or not isinstance(p['sources'], dict):
                        raise ValueError('personal collection/flag fields')
                    for intent in p.get('intent_history',[])+([p['intent']] if p.get('intent') else []):
                        if (not isinstance(intent,dict) or set(intent)!={'id','kind','created_at','status'} or
                            not isinstance(intent['id'],str) or not intent['id'].startswith(f"intent:{p['id']}:") or
                            not isinstance(intent['kind'],str) or type(intent['created_at']) is not int or
                            not 0<=intent['created_at']<=state['now'] or intent['status'] not in ('active','suspended')):
                            raise ValueError('personal intent binding')
                    if any(k not in ('MODEL_NEW','RULE_BASELINE','FAILURE_FALLBACK','NETWORK_NEW','FALLBACK_RULE') or type(v) is not int or v < 0 for k,v in p['sources'].items()):
                        raise ValueError('decision source counts')
                    if any(type(v) is not int or not 0 <= v <= 100 for v in p['preferences'].values()):
                        raise ValueError('preference range')
                    if type(p['next_review']) is not int or p['next_review'] < 0:
                        raise ValueError('review time')
                    view = p['K']
                    if data.get('receipt_feedback'):
                        receipt_records.validate(p['receipt_feedback'],p['id'],data['feedback_world_id'],state['now'])
                        if view and view.get('receipt_feedback')!=p['receipt_feedback']:
                            raise ValueError('receipt feedback personal projection binding')
                        if (view and any(r['received_after_k_version']>view['version'] or r['known_at']>view['at']
                            for r in p['receipt_feedback']['records']) or
                            not view and p['receipt_feedback']['cursor']):
                            raise ValueError('receipt feedback beyond saved personal knowledge')
                    elif 'receipt_feedback' in p or view and 'receipt_feedback' in view:
                        raise ValueError('receipt feedback missing save profile')
                    if view and any(type(view[k]) is not int for k in ('actor','at','version')):
                        raise ValueError('knowledge integer fields')
                    if view and (view['schema'] not in ('personal-view/0.1', 'personal-view/0.2') or view['actor'] != p['id'] or
                                 view['self']['id'] != p['id'] or view['at'] > state['now'] or view['version'] < 1):
                        raise ValueError('knowledge binding')
                    plan = p['plan']
                    if plan:
                        if any(type(v) is not int for v in (plan['cursor'], plan['cash_spent'], plan['created_at'], plan['decision'], plan['K_version'], plan['budget']['cash'], plan['budget']['seconds'])):
                            raise ValueError('plan integer fields')
                        if not isinstance(plan['steps'], list) or plan['status'] not in ('active','submitted','blocked'):
                            raise ValueError('plan steps/status')
                        if not (0 <= plan['cursor'] <= len(plan['steps']) <= 16 and plan['steps'] and
                                0 <= plan['cash_spent'] <= plan['budget']['cash'] <= 10000 and
                                0 <= plan['created_at'] <= state['now'] and 0 <= plan['budget']['seconds'] <= 172800 and
                                0 <= plan['decision'] < len(decisions) and decisions[plan['decision']]['actor'] == p['id'] and
                                plan['source'] in ('MODEL_NEW', 'RULE_BASELINE', 'FAILURE_FALLBACK','NETWORK_NEW','FALLBACK_RULE') and
                                view and 0 < plan['K_version'] <= view['version']):
                            raise ValueError('plan binding/range')
                        if plan['status'] == 'active' and plan['cursor'] >= len(plan['steps']):
                            raise ValueError('active plan without remaining step')
                        for step in plan['steps']:
                            if step['verb'] not in ('cultivate','process','gather','sell','teach','commission','accept','decline','withdraw','wait','continue','cancel') or set(step) - {'verb','target','item','quantity','price'}:
                                raise ValueError('unsupported saved step')
                            if any(type(v) is not int for k,v in step.items() if k != 'verb'):
                                raise ValueError('step integer fields')
                    for goal in p['goals_history'] + ([p['goal']] if p['goal'] else []):
                        if goal['before']['id'] != p['id'] or not isinstance(goal['commands'], list):
                            raise ValueError('goal binding')
                except (KeyError, TypeError, IndexError) as e:
                    raise ValueError('invalid personal state') from e
            rng = random.Random()
            def tup(x):
                return tuple(tup(i) for i in x) if isinstance(x, list) else x
            rng.setstate(tup(data['rng']))
            self.world.restore(data['native'])
            self.people = people
            self.receipt_feedback=data.get('receipt_feedback',False)
            self.feedback_world_id=data.get('feedback_world_id','shared-simulation')
            self.round, self.rng = saved_round, rng
            self.compact_observations=data.get('compact_observations',False)
            self.traces, self.decision_log = logs, decisions
            self.message_delay = delay
            self.event_driven = data.get('event_driven',False)
        finally:
            candidate.close()

'use strict';
const ui = id => document.getElementById(id);
const text = (id,value) => { ui(id).textContent = value; };
const items = {'res.g1_focus_draught':'凝神引灵液','res.g1_channel_guard':'护脉材料','res.herb_seed':'草药种子','res.medium_g1':'一品介质',
  'res.rice':'稻米','res.ash':'灰烬','res.charcoal':'木炭','res.compost':'堆肥','res.clean_water':'清水','res.binder':'黏结辅料','res.dew_herb':'凝露草'};
const reasons = {duplicate_open_proposal:'同样条款的提议尚未关闭',actor_busy:'行动者仍在忙碌',seller_stock_changed:'库存已不足',
  proposal_unavailable:'提议已不可用',buy_lot_unavailable:'这个批次不符或数量不足',insufficient_money:'买方资金不足',
  buy_request_unavailable:'求购已关闭、过期或不属于本人',duplicate_open_buy_request:'相同求购尚未关闭',environment_full:'场地已满'};
const nameOf = id => /^actor\.\d+$/.test(id) ? `修士 ${String(Number(id.slice(6))+1).padStart(2,'0')}` : id;
const routeBlocker=key=>({wrong_stage_or_method:'境界或功法不符',preparation_incomplete:'修为、已掌握内容或控制未达要求',
  unfinished_work_or_backlash:'有在途工作或伤势',material_shortage:'本人材料不足',environment_full:'场地已满'})[key] || key;
const workOutcome=key=>({cancelled:'已中止',completed:'已完成',stable:'筑基稳定',backlash:'反噬',
  material_preparation_failed:'材料准备未通过',cancelled_before_condensing:'凝结前取消'})[key] || key;
const mindGoals={growth:'成长',learning:'学习',resources:'资源',relationships:'往来',recovery:'恢复'};
const mindObjectives={'growth.advance':'推进成长','learning.theory':'完成理论学习','learning.control':'控制能力','learning.practice':'推进实修',
  'resources.materials':'取得所需材料','resources.money':'增加资金','relationships.exchange':'处理往来','recovery.restore':'恢复状态'};
let trace=[], reviews=[], index=0, timer=null, follow=null, tracking=false, generation=0;
const proposalStatus={open:'等待回应',accepted:'已交割',declined:'NPC / 玩家拒绝',superseded:'已由反提议替换',expired:'已到期'};
function setRows(rows){trace=ObserverEvents.frames(rows);reviews=ObserverReview.review(trace);}
function renderEvidence(evidence){
  const pending={unknown:'日志没有记录行动者已发的提议',none:'行动前没有尚待回应的已发提议',no_action:'在等待，但没形成有效行动',repeat:'再次选择了相同对象与条款（有效期不算新条款）',other:'没有重复选择相同提议；见当前选择'};
  text('pending-evidence',evidence?pending[evidence.pending]:'尚无日志');
  const prior=ui('prior');prior.hidden=!evidence?.previous;
  if(evidence?.previous) prior.onclick=()=>jump(evidence.previous-1);
  const facts=evidence?.facts;
  const change=evidence?.changed;
  text('change-evidence',evidence?.previous?`${facts===null?'缺少可比的个人输入':facts.length?facts.join('；'):'在比较的输入中没有新增信息或库存变化'}。${change===null?'无法比较行动':change?'本次行动或条款不同':'本次行动和条款相同'}`:'没有同一行动者的前一步可比较');
  text('proposal-counts',evidence?Object.entries(evidence.counts).map(([status,count])=>`${proposalStatus[status]} ${count}`).join('　·　'):'尚无提议');
  const list=ui('proposals');list.replaceChildren();
  for(const proposal of evidence?.proposals || []){
    const line=document.createElement('li');line.textContent=`${proposal.id} · ${nameOf(proposal.author || '?')} → ${nameOf(proposal.to || '?')} · ${proposalStatus[proposal.status] || proposal.status}`;list.append(line);
  }
}
function svg(tag,attrs,parent,content) {
  const element=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [key,value] of Object.entries(attrs)) element.setAttribute(key,value);
  if(content!==undefined) element.textContent=content;
  parent.append(element); return element;
}
function map(frame,actors) {
  const stage=ui('stage'); stage.replaceChildren();
  const defs=svg('defs',{},stage), marker=svg('marker',{id:'tip',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:5,markerHeight:5,orient:'auto'},defs);
  const ink=frame.error?'#ee9989':frame.outcome==='已交割'?'#f3d28d':'#88d8b6';
  svg('path',{d:'M0 0 L10 5 L0 10 z',fill:ink},marker);
  for(const radius of [70,112,152]) svg('ellipse',{cx:280,cy:150,rx:radius*1.5,ry:radius*.77,fill:'none',stroke:'#36524a','stroke-dasharray':'2 6'},stage);
  const coords=new Map(actors.map((id,slot)=>{const angle=2*Math.PI*slot/actors.length-Math.PI*.75;return [id,[280+199*Math.cos(angle),144+96*Math.sin(angle)]];}));
  const [fromX,fromY]=coords.get(frame.row.actor);
  if(coords.has(frame.target) && frame.target!==frame.row.actor){
    const [toX,toY]=coords.get(frame.target),length=Math.hypot(toX-fromX,toY-fromY),dx=(toX-fromX)/length,dy=(toY-fromY)/length;
    const path=`M ${fromX+32*dx} ${fromY+32*dy} L ${toX-32*dx} ${toY-32*dy}`;
    svg('path',{d:path,fill:'none',stroke:ink,'stroke-width':2.5,'stroke-dasharray':frame.error?'4 6':'none','marker-end':'url(#tip)'},stage);
    if(!frame.error && !matchMedia('(prefers-reduced-motion: reduce)').matches) svg('animateMotion',{path,dur:'1.6s',repeatCount:'indefinite'},svg('circle',{r:4,fill:ink},stage));
  }
  for(const [id,[cx,cy]] of coords){
    const active=id===frame.row.actor,other=id===frame.target,group=svg('g',{transform:`translate(${cx} ${cy})`},stage);
    if(active) svg('circle',{r:29,fill:'none',stroke:ink,'stroke-dasharray':'3 4'},group);
    svg('circle',{r:23,fill:active?'#28483f':'#213732',stroke:active?ink:other?'#d1c6a3':'#587166','stroke-width':2},group);
    svg('path',{d:'M-16 14 Q-13 4 -6 2 L0 7 L6 2 Q13 4 16 14 M-6 3 L3 12 L7 6',stroke:active?ink:'#93b6a7',fill:'none','stroke-width':2},group);
    svg('circle',{cx:0,cy:-6,r:7,fill:active?ink:'#93b6a7'},group);svg('circle',{cx:-2,cy:-14,r:3,fill:active?ink:'#93b6a7'},group);
    svg('text',{y:46,class:'portrait'},group, nameOf(id));
    if(active||other) svg('text',{y:-36,class:'maplabel'},group,active?'正在判断':'交互对象');
  }
}
function explain(frame){
  const {row,terms,outcome}=frame,verb=row.action?.verb;
  const lot=terms.lot, item=terms.item || row.context?.observation?.inventory?.find(entry=>entry.id===lot)?.item;
  const goods=items[item] || item || lot;
  if(row.receipt?.accepted===false) return `未执行：${reasons[row.receipt.reason] || row.receipt.reason}`;
  if(row.status==='planner_error') return row.reason || '未提交给世界';
  if(row.status==='deferred') return '此前反馈仍有效，本次没有提交。';
  if(verb==='say') return `消息：「${ObserverEvents.speech(terms.text)}」`;
  if(['propose','respond','buy_request','buy_respond'].includes(verb)) return [goods && `${goods} × ${terms.quantity}`,terms.price!==undefined && `总价 ${terms.price}`,outcome].filter(Boolean).join('　·　');
  if(verb==='start_with_lots')return `本人选用：${terms.inputs.map(item=>`${item.lot} × ${item.quantity}`).join('、')}；${outcome}`;
  if(lot) return `${goods}　·　批次 ${lot}`;
  if(terms.seconds) return `计划时长 ${terms.seconds} 模拟秒`;
  return JSON.stringify(terms);
}
function received(entries){
  return (entries || []).map(entry=>{
    const detail=(entry.text?ObserverEvents.speech(entry.text):null) || entry.decision || [items[entry.item] || entry.item,entry.quantity && `×${entry.quantity}`,entry.price!==undefined && `总价 ${entry.price}`].filter(Boolean).join(' ');
    return `${nameOf(entry.author || entry.buyer || entry.actor || entry.from || '?')}：${detail || entry.id || entry.proposal || entry.kind || '收到事件'}`;
  });
}
function renderDecisionPlan(row){
  if(['npc-mind/0.5.1','npc-mind/0.5.2','npc-mind/0.5.3'].includes(row.context?.mind?.schema)){
    const before=row.context.mind.goals.find(g=>g.status==='active');
    text('decision-plan',before?`此前投入：${mindGoals[before.kind]}；已作 ${before.decisions} 次判断，已支出 ${before.money_spent}。本步带入同一目标及其经历。`:'本步从本人的需要、认识和经历选择目标。');
    const after=(row.mind_after?.goals||[]).find(g=>g.status==='active');
    text('next-review',after?`保留目标：${mindGoals[after.kind]}；时间预算 ${Math.round(after.budget.seconds/86400)} 日、金钱预算 ${Math.round(after.budget.money)}。收到消息、工作结果或自选复查时间后再判断。`:'本步未继续投入某个目标；已暂挂或完成的目标仍保存在下方议程中。');
    return;
  }
  const before=row.context?.pursuit,previous=before?.previous,next=row.pursuit;
  const conditions={owned_stock_or_terms_change:'库存或条款有变化',proposal_closes_or_terms_change:'提议关闭或条款有变化',fresh_incoming_proposal:'收到新提议',new_release_or_retry_time:'新释放通知或重试时间',personal_event_or_due:'个人事件或到期',personal_event_or_review_time:'个人事件或重评时间'};
  const approach=plan=>`${plan.approach.verb} ${Object.entries(plan.approach.terms || {}).filter(([key])=>key!=='text').map(([key,value])=>`${key}=${value}`).join(' ')}`.trim();
  const facts=before?.new_evidence || {};
  const evidence=[...received(facts.social),...(facts.world || []).map(entry=>ObserverAuto.outcomes[entry.kind] || entry.kind),...(facts.notices || []).map(entry=>`${entry.kind}（已收到）`),...Object.entries(facts.stock || {}).map(([item,amount])=>`${items[item] || item}：${amount.join(' → ')}`)];
  text('decision-plan',before?[previous?`上次目标：${previous.goal}；办法：${approach(previous)}${previous.outcome.reason?'；回执：'+(reasons[previous.outcome.reason] || previous.outcome.reason):''}`:'首次记录，未带入旧计划',`新增证据：${evidence.join('；') || '无'}`].join('\n'):'该决策未提供跨步计划');
  text('next-review',next?`${approach(next)}；${conditions[next.review.condition] || next.review.condition}（参考，不是行动限制）；已登记重评时点 ${next.review.at} 秒`:'没有记录新的个人计划');
  const results=(row.world_events || []).filter(entry=>ObserverAuto.outcomes[entry.kind]);
  text('world-results',Array.isArray(row.world_events)?results.map(entry=>[
    nameOf(entry.actor),ObserverAuto.outcomes[entry.kind],workOutcome(entry.outcome),
    entry.inputs?.map(item=>`${item.lot} × ${item.quantity}`).join('、'),
    entry.medium_spent!=null?`扣除材料 ${entry.medium_spent} 份`:null,
    entry.mana_spent!=null?`扣除法力 ${entry.mana_spent}`:null,
    entry.kind==='Traded'?`${items[entry.item] || entry.item} × ${entry.quantity}，价 ${entry.money}`:null,
    Number.isFinite(entry.effective)?`有效时长 ${entry.effective} 秒`:Number.isFinite(entry.seconds)?`实际时长 ${entry.seconds} 秒`:null,
    `时点 ${entry.at} 秒`].filter(Boolean).join(' · ')).join('\n') || '没有观察到完成事件；发出提议和受理不算完成':'该日志未单列世界完成事件');
}
function renderSituation(row){
  const live=row?.context?.situation;
  const frame=live || row?.option_audit;
  if(!frame){text('situation',row?'该日志没有记录可供审计的个人局面。':'等待首个决策。');return;}
  const lines=[live?'整理后的局面已送入模型。':'根据原个人快照复算；这份整理没有送入模型。',
    `可选动作：${frame.available_verbs.map(verb=>ObserverEvents.verbs[verb] || verb).join('、')}`,
    `资金 ${frame.own_money}；修为 ${frame.growth.progress}/${frame.growth.ceiling}；${frame.growth.selectable?'动作菜单含修炼':'修炼未开放'}；今日学习余量 ${frame.study.available_learning_seconds} 秒`];
  const work={preparation:'修炼或准备',continuation:'研读',information:'查标签',practice:'实操',attempt:'突破'};
  if(frame.ongoing.length)lines.push(`已有工作在进行：${frame.ongoing.map(name=>work[name] || name).join('、')}。受理不代表完成。`);
  if(frame.study.owned_free_copies.length)lines.push(`目前持有的自有卷册：${frame.study.owned_free_copies.join('、')}；是否可自研仍取决于个人阶段。`);
  for(const entry of frame.incoming){
    const reasons={own_funds_insufficient:'自己的钱不够',own_stock_insufficient:'自己的库存不足'};
    const evidence=entry.known_acceptance_blockers.map(key=>reasons[key] || key).join('、') || '本人的已知数据未排除；对方可结算条件未知';
    lines.push(`${entry.id} · ${nameOf(entry.author)} · 本人${entry.own_role==='buyer'?'买':'卖'} ${items[entry.item] || entry.item} ×${entry.quantity} · 总价 ${entry.total_price} · 剩余 ${entry.remaining_seconds} 秒 · ${evidence}`);
  }
  if(!frame.incoming.length)lines.push('没有已收到且还有效的提议。');
  for(const entry of frame.study.visible_paid_access)lines.push(`研读 ${entry.id} · 费用 ${entry.price} · 剩余 ${entry.remaining_seconds} 秒 · 未确认资源可用`);
  text('situation',lines.join('\n'));
}
function renderWork(){
  const panel=ui('work-timeline');panel.replaceChildren();
  const jobs=ObserverWork.timeline(trace.slice(0,index+1).map(frame=>frame.row)).slice(0,8);
  if(!jobs.length){panel.textContent='截至本步，没有带工作编号的记录。';return;}
  const kinds={OpenMessage:'收到传话',OpenProposal:'收到提议',OpenResponse:'收到回应',OpenBuyRequest:'收到求购',OpenBuyResponse:'收到求购回应',
    copy_available:'收到释放通知',reading_offer:'收到阅读机会',sale_offer:'收到公开出售通知'};
  const verdicts={completed:'世界确认完成',cancelled:'已主动中止'};
  for(const job of jobs){
    const entry=document.createElement('details'),heading=document.createElement('summary'),body=document.createElement('ol');
    entry.open=Boolean(job.reviews.length);
    const kind=ObserverEvents.verbs[job.kind] || ({preparation:'修炼或准备',continuation:'研读',practice:'实操',attempt:'突破',recovery:'恢复'})[job.kind] || job.kind;
    heading.textContent=`${nameOf(job.actor)} · ${kind} · ${job.id} · ${job.end?(verdicts[job.end.outcome] || workOutcome(job.end.outcome)):'截至本步未见结束回执'}`;
    const append=(label,slot)=>{
      const line=document.createElement('li');line.textContent=label;
      if(slot!==undefined){const button=document.createElement('button');button.textContent='回看这一步';button.onclick=()=>jump(slot);line.append(' ',button);}
      body.append(line);
    };
    append(job.started==null?'起始时间未收录':`${job.started} 秒 · 开始工作${job.due==null?'':`（计划到期 ${job.due} 秒）`}`);
    for(const review of job.reviews){
      for(const event of review.stimuli)append(`${event.at} 秒 · ${kinds[event.kind] || event.kind}${event.actor?' · 来自 '+nameOf(event.actor):''}`);
      append(`${review.at} 秒 · 本次选择：${ObserverEvents.verbs[review.verb] || review.verb || '未形成动作'}${review.response?' / '+review.response:''}${review.verdict?' · '+(reasons[review.verdict] || review.verdict):''}`,review.index);
    }
    if(job.end)append(`${job.end.at} 秒 · ${verdicts[job.end.outcome] || workOutcome(job.end.outcome)}`);
    entry.append(heading,body);panel.append(entry);
  }
}
function render(){
  const current=trace[index]?.row, mind=current?.mind_after||current?.context?.mind, decision=current?.mind_decision;
  ui('mind-panel').hidden=!mind;
  if(mind){
    const labels={caution:'谨慎',sociability:'社交',patience:'耐心',assertiveness:'坚持',suspicion:'猜疑',resentment:'记怨',wealth:'财富',cultivation:'修行',integrity:'守约',reciprocity:'互惠',autonomy:'自主',reputation:'名声',survival:'生存',affiliation:'归属'};
    text('mind-personality',Object.entries({...mind.traits,...mind.values}).map(([key,value])=>`${labels[key]||key} ${value}`).join(' · '));
    const goals=mindGoals;
    const routes={legacy:'既有能力',ask:'询问',answer:'回应信息',buy:'求购',sell:'出售',respond:'回应求购',negotiate:'协商提议',start:'选材修行',wait:'等待',defer:'暂挂目标',abandon:'放弃目标'};
    text('mind-choice',decision?`本步目标：${mindObjectives[decision.objective]||goals[trace[index].row.goal]||trace[index].row.goal} · 办法：${routes[decision.route]||decision.route} · 已知说法 ${mind.evidence.length} 条 · 近期经历 ${mind.memories.length} 条 · ${trace[index].row.model_ms} 毫秒。分步选项和评分可在本步记录中查看。`:'玩家操作；这里显示玩家角色的个人状态，对方收到消息后会自行判断。');
    const statuses={active:'投入中',suspended:'暂挂',completed:'已达成',abandoned:'已放弃'};
    text('mind-agenda',['npc-mind/0.5.1','npc-mind/0.5.2','npc-mind/0.5.3'].includes(mind.schema)?'本步后的目标议程：'+(mind.goals.map(goal=>`${mindObjectives[goal.objective]||goals[goal.kind]||goal.kind} · ${goal.status==='completed'&&goal.completion_earned===false?'提出时已满足':statuses[goal.status]} · 可见进展 ${Math.round(goal.progress*100)}% · 已投入 ${goal.decisions} 次判断／${goal.money_spent} 金钱 · ${goal.id}`).join('；')||'尚未选定目标'):'');
    const states={unknown:'未知',positive:'对方称有',negative:'对方称没有',conflict:'说法矛盾',stale:'说法已过时'};
    text('mind-evidence',(current.mind_evidence||[]).map(e=>`${nameOf(e.speaker)} · ${e.topic==='stock'?'材料':'学习'}：${states[e.state]}${e.value===null?'':`（${e.value}）`}`).join('；'));
    const covered=decision?.trace?.at(-1)?.route_coverage;
    text('mind-coverage',covered?'进入完整比较的办法：'+covered.map(r=>routes[r]||r).join('、')+'。说法保持未经核验；实际结果见世界回执。':'');
    const threadStates={open:'待处理',countered:'协商中',superseded:'已修改条件',accepted:'已结算',declined:'明确拒绝',expired:'已到期'};
    const threads=Object.values(mind.threads||{}).filter(t=>t.root===t.id).slice(-8);
    const threadText=threads.map(t=>`${nameOf(t.peer)} · ${threadStates[t.status]||t.status} · ${t.quantity} 份／总价 ${t.price} · 关联目标 ${t.goal_ids.length} 项`);
    if(current.receipt?.accepted&&['buy_request','propose'].includes(current.action?.verb)&&!mind.threads?.[current.receipt.reference]){
      const terms=current.action.terms;
      threadText.push(`${nameOf(terms.to)} · 本步发出，待对方处理 · ${terms.quantity} 份／总价 ${terms.price} · 下次个人观察时归入事务索引`);
    }
    text('mind-transactions',mind.threads?'待处理事务与后续结果：'+(threadText.join('；')||'当前没有已知往来事务'):'');
    const forecast=decision?.trace?.at(-1)?.forecast;
    text('mind-forecast',forecast?`${forecast.length>=13?'即时个人后果估计':'个人后果估计'}：资金变化约 ${(forecast[0]*40).toFixed(1)}，材料变化约 ${(forecast[1]*4).toFixed(1)}，目标进展约 ${Math.round(forecast[6]*100)}%，失败分值 ${forecast[7].toFixed(2)}。这是基于经历的预期，实际结果由后续观察确认。`:'');
    const history=ui('mind-trajectory');history.replaceChildren();
    for(const event of typeof ObserverGoalHistory==='undefined'?[]:ObserverGoalHistory.lines(mind,mindObjectives)){const li=document.createElement('li');li.dataset.goal=event.id;li.textContent=`+${((event.at-(mind.trajectory?.[0]?.at||event.at))/86400).toFixed(2)} 日 · ${event.text}`;history.append(li);}
    if(forecast?.length>=13)ui('mind-forecast').append(` 后续目标价值约 ${Math.round(forecast[10]*100)}%，实操变化约 ${Math.round(forecast[11]*100)}%。即时后果与未来状态估计分别学习；后续关联不等于因果保证。`);
    text('mind-availability',Object.entries(mind.availability_claims||{}).slice(-6).map(([peer,claim])=>`${nameOf(peer)} 的说法：${claim.until>current.at?'预计还需约 '+((claim.until-current.at)/86400).toFixed(1)+' 日结束工作':'此前告知的结束时点已过，目前是否空闲未知'}；尚未核验。`).join('；'));
  }
  const frame=trace[index];
  renderEvidence(reviews[index]);
  renderSituation(frame?.row);
  renderWork();
  const route=frame?.row.context?.observation?.routes;
  ui('route-panel').hidden=!route;
  if(route){
    const incoming=frame.row.context.direct_inputs?.buy_requests || [];
    const details=[
      `筑基：${route.blockers.length?route.blockers.map(routeBlocker).join('、'):'可以尝试（不是成功预测）'}`,
      `本人已知材料：${Object.values(route.medium_lots).reduce((total,amount)=>total+amount,0)} / ${route.material_count}`,
      ...incoming.map(entry=>`${nameOf(entry.buyer)} 求购 ${items[entry.item] || entry.item} × ${entry.quantity}，总价 ${entry.price}；尚未成交`)
    ];
    text('route-evidence',details.join('；'));
  }
  const retry=frame?.row.context?.observation?.retry_rules;
  ui('retry-panel').hidden=!retry;
  const retryList=ui('retry-evidence');retryList.replaceChildren();
  if(retry){
    const describe=entry=>`${entry.id} · ${nameOf(entry.to)} · ${entry.lot} ×${entry.quantity} · 总价 ${entry.price}`;
    const retryStatus={expired:'已到期',declined:'已被拒绝',accepted:'已交割',superseded:'已有反提议'};
    const entries=[
      ...Object.entries(retry.blocked_labels).map(([lot,note])=>`${lot} 已核验标记（${note.at} 秒），无新依据，不重复读。`),
      ...retry.pending_proposals.map(entry=>`${describe(entry)}：仍待回应，不能原样重发；只改有效期不算新提议。`),
      ...Object.entries(retry.reopened_labels).map(([lot,note])=>`${lot} 收到该批次的新说法，与原标记冲突；可重新核验（事件 ${note.event}）。`),
      ...retry.released_proposals.map(entry=>`${describe(entry)}：${retryStatus[entry.status] || entry.status}，这条不再阻挡同条款。`)
    ];
    if(frame.row.feedback?.unlock)entries.unshift('这次提出的重复动作没有提交给世界。');
    for(const line of entries.length?entries:['本步没有已知的重试限制。']){
      const item=document.createElement('li');item.textContent=line;retryList.append(item);
    }
  }
  const impact=ui('player-impact');impact.replaceChildren();
  const records=ObserverImpact.interventions(trace.slice(0,index+1).map(step=>step.row)).slice(0,8);
  if(!records.length)impact.textContent='截至本步，没有玩家介入。';
  for(const record of records){
    const item=document.createElement('li'), frame=trace[record.offset];
    const next=record.next && trace[record.next.offset];
    item.textContent=`第 ${record.offset+1} 步：${frame.label} · ${frame.outcome}`;
    if(record.event)item.append(` · 对象 ${nameOf(record.event.other)} · ${next
      ?`第 ${record.next.offset+1} 步决策输入确认收到；选择「${next.label}」 · ${next.outcome}`
      :'尚未在对方决策输入中确认收到'}`);
    if(record.next?.end)item.append(` · 同一工作回执：${record.next.end.outcome==='completed'?'世界确认完成':record.next.end.outcome}`);
    if(next){const button=document.createElement('button');button.textContent='回看 NPC 决策';button.onclick=()=>jump(record.next.offset);item.append(' ',button);}
    impact.append(item);
  }
  if(!frame){ui('stage').replaceChildren();ui('timeline').replaceChildren();for(const id of ['clock','description','actor','goal','inputs','decision-plan','receipt','next-review','world-results','raw'])text(id,'');text('counter','0/0');ui('seek').max=0;text('headline','等待首个完整决策…');ui('prev').disabled=true;ui('next').disabled=true;return;}
  const {row}=frame,delta=row.at-trace[0].row.at;
  const actors=new Set(row.context?.observation?.social?.contacts || []);
  for(const step of trace.slice(0,index+1)){actors.add(step.row.actor);if(step.target)actors.add(step.target);}
  map(frame,[...actors].sort());
  text('clock',`模拟时间 +${delta} 秒　 /　 截至本步已交割 ${frame.settled} 笔`);
  text('headline',`${nameOf(row.actor)}${frame.target?' → '+nameOf(frame.target):''}：${frame.label}`); text('description',explain(frame));
  text('actor',`${nameOf(row.actor)} · ${row.source==='player'?'玩家操作':row.actor}`); text('goal',row.status==='world_event'?'世界记录，未调用模型':row.source==='player'?'玩家提交，未调用 NPC 决策模型':mindGoals[row.goal] || row.goal || '这一步没有有效目标输出');
  const inputs=row.context?.direct_inputs;
  const personalInputs=inputs?[...received(inputs.open_proposals),...received(inputs.recent_messages),...received(inputs.recent_responses),
    ...received(inputs.buy_requests),...received(inputs.buy_responses)]:[];
  text('inputs',inputs?personalInputs.join('\n') || '未记录收到的提议、消息或回应':'该日志未提供');
  text('receipt',[frame.label,frame.outcome,row.receipt?.reference,row.receipt?.reason].filter(Boolean).join(' · '));
  renderDecisionPlan(row);
  text('raw',JSON.stringify(row,null,2)); ui('seek').max=trace.length-1;ui('seek').value=index;text('counter',`${index+1}/${trace.length}`);
  ui('prev').disabled=index===0;ui('next').disabled=index===trace.length-1;
  const list=ui('timeline');list.replaceChildren();
  for(let slot=index;slot>=Math.max(0,index-99);slot--){const step=trace[slot],button=document.createElement('button'); button.className='event';button.setAttribute('aria-current',slot===index);
    for(const [value,cls] of [[String(slot+1).padStart(2,'0'),'num'],[`${step.row.source==='player'?'玩家 · ':''}${nameOf(step.row.actor)}${step.target?' → '+nameOf(step.target):''} · ${step.label}`,''],[step.outcome,step.error?'fail':'']]){const span=document.createElement('span');span.className=cls;span.textContent=value;button.append(span);}
    button.onclick=()=>jump(slot);list.append(button);}
}
function stop(){clearInterval(timer);timer=null;tracking=false;text('play','播放');}
function jump(slot){stop();index=Math.max(0,Math.min(trace.length-1,slot));render();}
function play(){stop();if(follow){tracking=true;index=Math.max(0,trace.length-1);render();text('play','暂停跟随');return;}
  if(!trace.length)return;
  if(index===trace.length-1)index=0;render();text('play','暂停');timer=setInterval(()=>{if(index<trace.length-1){index++;render();}if(index===trace.length-1)stop();},Number(ui('speed').value));}
function load(rows,source,mode){generation++;follow=null;stop();setRows(rows);index=0;ui('cycle-summary').hidden=true;text('source',source);text('mode',mode);text('notice','');render();}
const comparisons={...(typeof OBS_COMPARISONS==='undefined'?{}:OBS_COMPARISONS),
  ...(typeof OBS_SITUATIONS==='undefined'?{}:OBS_SITUATIONS),...(typeof OBS_WORK_RUNS==='undefined'?{}:OBS_WORK_RUNS),
  ...(typeof OBS_RETRY_RUNS==='undefined'?{}:OBS_RETRY_RUNS)};
const comparisonLabel=pair=>pair.study==='retry'?'按新依据重试':pair.study==='work'?'工作连续性':pair.profile?'个人局面':'跨步计划';
function renderComparison(pair){
  ui('comparison-panel').hidden=!pair;
  if(!pair)return;
  text('comparison-title',`种子 ${pair.seed} · ${comparisonLabel(pair)} · ${pair.cohort==='unseen'?'未参与开发的种子':'开发种子'} · 四 NPC，无玩家`);
  text('compare-plan',`回放${comparisonLabel(pair)}`);
  ui('comparison-panel').querySelector('thead th:last-child').textContent=comparisonLabel(pair);
  const list=ui('comparison-metrics');list.replaceChildren();
  const metrics={'counts.decisions':'决策步数',elapsed:'模拟秒',stop:'停止原因','counts.waits':'自主等待','counts.world_rejections':'世界拒绝','counts.label_rechecks':'重复查标签','counts.stock_overasks':'超现有库存','counts.open_duplicates':'重复未关闭提议','outcomes.known_labels':'新增已知标签','outcomes.theory_seconds':'有效研读秒数','outcomes.cultivation':'修炼增量','outcomes.settlements':'完成交割','proposals.open':'尚待对方回应'};
  if(pair.profile){metrics['options.respond_visible_not_selected']='可回应但没选';metrics['options.respond_selected']='选择回应';metrics['options.cultivate_selected']='选择修炼';}
  if(pair.study==='work'){
    metrics.common_at='共同检查点（模拟秒）';
    metrics['common.outcomes.cultivation']='共同检查点 · 修炼增量';
    metrics['common.ended']='共同检查点 · 确认完成数';
    metrics['common.responses']='共同检查点 · 提议回应数';
    metrics.busy_rechecks='全场 · 忙时收到往来后重评';
  }
  if(pair.study==='retry'){
    delete metrics['proposals.open'];
    metrics.common_at='共同检查点（模拟秒）';
    metrics['common.costs.repeat_ms']='共同检查点 · 重复选择的推理耗时（毫秒）';
    metrics['common.counts.waits']='共同检查点 · 等待次数';
    metrics['common.completed_physical']='共同检查点 · 真实工作完成';
    metrics['common.outcomes.known_labels']='共同检查点 · 新核验标签';
    metrics['common.outcomes.cultivation']='共同检查点 · 修为增量';
    metrics['common.outcomes.settlements']='共同检查点 · 完成交割';
    metrics['costs.guard_blocked']='全场 · 限制外选择（未提交）';
  }
  for(const [path,label] of Object.entries(metrics)){
    const row=list.insertRow();row.insertCell().textContent=label;
    for(const arm of ['baseline','plan']){
      const value=path.split('.').reduce((current,key)=>current?.[key],pair[arm].summary);
      row.insertCell().textContent=({time_window:'模拟时间上限',decision_cap:'决策步数上限'})[value] ?? value ?? (path==='proposals.open'||path.startsWith('options.')?0:'—');
    }
  }
}
function compareArm(arm){
  const pair=comparisons[ui('compare').value];if(!pair)return;
  const label=arm==='baseline'?'原基线':comparisonLabel(pair);
  ui('runs').value='';renderComparison(pair);
  for(const name of ['baseline','plan'])ui(`compare-${name}`).setAttribute('aria-pressed',String(name===arm));
  load(pair[arm].rows,`种子 ${pair.seed} · ${label} · 无玩家的短跑实测`,'前后对照');
}
function clearComparison(){ui('compare').value='';renderComparison(null);}
function demo(){
  clearComparison();
  const seed=ui('runs').value,cycle=typeof OBS_CYCLE_RUNS!=='undefined' && OBS_CYCLE_RUNS[seed];
  const route=(typeof OBS_ROUTE_RUNS!=='undefined' && OBS_ROUTE_RUNS[seed]) ||
    (typeof OBS_PURCHASE_RUNS!=='undefined' && OBS_PURCHASE_RUNS[seed]);
  if(route){
    const result=route.summary;
    const days=value=>(value/86400).toFixed(2);
    const title=result.purchase_kind==='continuation'?'沿旧档续行':result.purchase_kind==='new'?'求购机会新局':'两条开放路线';
    load(route.rows,`${title} · ${result.seed} · ${days(result.elapsed)}/${days(result.target_seconds)} 模拟日`,'无剧本实测');
    ui('cycle-summary').hidden=false;
    const count=key=>result.events[key] || 0;
    text('cycle-summary',`${result.stop==='time_window'?'达到目标时点':'达到判断上限，未跑满时间窗'} · ${result.counts.decisions} 次决策 · 开始筑基 ${count('SettlingStarted')} · 稳定筑基 ${count('FoundationStable')} · 求购 ${count('OpenBuyRequest')} · 钱物交割 ${count('Traded')}`);
    return;
  }
  if(cycle){
    const result=cycle.summary, out=result.outcomes;
    load(cycle.rows,`可持续沙盒${result.extended?'续跑':''} · 种子 ${result.seed} · ${result.elapsed}/${result.target_seconds} 模拟秒`,'新世界实测');
    ui('cycle-summary').hidden=false;
    text('cycle-summary',`${result.extended?'续跑段':'整场'}权威结算 · ${result.stop==='time_window'?'已达目标时点':'到达决策上限，时间窗未跑满'} · ${result.counts.decisions} 次决策 · 修为 +${out.cultivation} · 新核验标签 ${out.known_labels} · 研读 ${out.theory_seconds} 秒 · 交割 ${out.settlements}`);
    return;
  }
  const rows=seed==='761'?OBS_SAMPLE:OBS_RUNS[seed];load(rows,`种子 ${seed} · Qwen3-4B · 四人无玩家实测`,'实测回放');
}
function parse(contents,live){const lines=contents.split('\n');if(live)lines.pop();return lines.filter(line=>line.trim()).map((line,slot)=>{try{const row=JSON.parse(line);if(typeof row.actor!=='string'||!Number.isFinite(row.at)||typeof row.status!=='string')throw Error();return row;}catch{throw Error(`第 ${slot+1} 行不是有效的 NPC 决策记录`);}});}
const backToDemo=new Option('选择实测回放','');backToDemo.disabled=true;ui('runs').prepend(backToDemo);
for(const seed of Object.keys(typeof OBS_RUNS==='undefined'?{}:OBS_RUNS))ui('runs').add(new Option(seed,seed));
for(const [key,run] of Object.entries(typeof OBS_CYCLE_RUNS==='undefined'?{}:OBS_CYCLE_RUNS)){
  ui('runs').add(new Option(`可持续沙盒${run.summary.extended?'续跑':''} · ${run.summary.seed}`,key));
}
for(const [key,run] of Object.entries(typeof OBS_ROUTE_RUNS==='undefined'?{}:OBS_ROUTE_RUNS)){
  ui('runs').add(new Option(`两条开放路线 · ${run.summary.seed}`,key));
}
for(const [key,run] of Object.entries(typeof OBS_PURCHASE_RUNS==='undefined'?{}:OBS_PURCHASE_RUNS)){
  ui('runs').add(new Option(`${run.summary.purchase_kind==='continuation'?'沿旧档续行':'求购机会新局'} · ${run.summary.seed}`,key));
}
for(const [key,pair] of Object.entries(comparisons))ui('compare').add(new Option(`${comparisonLabel(pair)} · ${pair.seed}（${pair.cohort==='unseen'?'未见':'开发'}）`,key));
ui('compare').onchange=()=>{if(ui('compare').value)compareArm('baseline');else{ui('runs').value='761';demo();}};
for(const arm of ['baseline','plan'])ui(`compare-${arm}`).onclick=()=>compareArm(arm);
ui('runs').value='761';ui('runs').onchange=demo;ui('play').onclick=()=>timer||tracking?stop():play();ui('speed').onchange=()=>{if(timer)play();};ui('seek').oninput=()=>jump(Number(ui('seek').value));ui('prev').onclick=()=>jump(index-1);ui('next').onclick=()=>jump(index+1);
ui('import').onclick=()=>ui('file').click();ui('file').onchange=async event=>{const file=event.target.files[0],token=generation;event.target.value='';if(!file)return;try{const rows=parse(await file.text(),false);if(token!==generation)return;if(!rows.length)throw Error('日志为空');clearComparison();ui('runs').value='';load(rows,file.name,'文件回放');}catch(error){text('notice',error.message);}};
ui('follow').onclick=async()=>{
  if(!window.showOpenFilePicker){text('notice','此浏览器不提供文件跟随，请用桌面版 Edge / Chrome，或点「导入日志」。');return;}
  try{const [handle]=await showOpenFilePicker();const first=parse(await (await handle.getFile()).text(),true);
    clearComparison();ui('runs').value='';load(first,handle.name,'实时日志');follow=handle; const token=generation;play();
    let lastSize=-1; const poll=async()=>{if(token!==generation)return;try{const file=await handle.getFile();if(token!==generation)return;if(file.size!==lastSize){const rows=parse(await file.text(),true);if(token!==generation)return;if(rows.length<trace.length)throw Error('日志已被替换或截断，请重新选择');setRows(rows);if(tracking)index=Math.max(0,trace.length-1);render();lastSize=file.size;}text('notice','只读跟随中，每秒检查新记录。');setTimeout(poll,1000);}catch(error){if(token===generation){follow=null;stop();text('mode','跟随已停止');text('notice',error.message);}}};poll();
  }catch(error){if(error.name!=='AbortError')text('notice',error.message);}
};
demo();

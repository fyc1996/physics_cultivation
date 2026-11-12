/* Independent v5.5 renderer. Values are runtime records, never generated prose. */
(function (root) {
  'use strict';
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const PHASES = {
    proposed: '提议', replied: '回应', working: '进行中', completed: '完成', declined: '拒绝',
    submitted: '已提交', waiting: '等待', failed: '失败', inactive: '不可行动', accepted: '已接受',
    rejected: '拒绝', open: '待回应', cancelled: '已取消', expired: '已过期'
  };
  const KINDS = {SocialProposed: 'proposed', SocialResponded: 'replied', SocialWorkStarted: 'working',
    SocialWorkCompleted: 'completed', SocialRefused: 'declined', SocialWorkFailed: 'failed', OpenProposal: 'proposed',
    OpenResponse: 'replied', OpenWorkStarted: 'working', OpenWorkCompleted: 'completed',
    SocietyProposed: 'proposed', SocietyResponded: 'replied', SocietyReady: 'accepted',
    SocietyWorkStarted: 'working', SocietySkillLearned: 'completed', SocietyProduced: 'completed',
    SocietyJobStarted: 'working', SocietyOrganization: 'completed'};

  function phase(record) {
    const raw = record.status || record.kind || 'recorded';
    const code = ['SocialResponded','SocietyResponded'].includes(record.kind) && record.decision === 'decline' ? 'declined' :
      ['SocietyWorkEnded','SocietyJobEnded'].includes(record.kind) ? record.outcome : KINDS[record.kind] || raw;
    return {code, label: PHASES[code] || String(raw)};
  }

  function timeLabel(seconds) {
    const value = Number(seconds);
    if (!Number.isFinite(value)) return '时间未知';
    const days = Math.floor(value / 86400);
    return `第 ${days} 日 ${String(Math.floor(value % 86400 / 3600)).padStart(2, '0')}:${String(Math.floor(value % 3600 / 60)).padStart(2, '0')}`;
  }

  function factsHTML(value, depth = 0) {
    if (value === null || value === undefined) return '<span class="muted">未知 / 未记录</span>';
    if (typeof value !== 'object') return esc(String(value).slice(0, 1600));
    if (depth > 4) return '<span class="muted">展开层级已到上限</span>';
    if (Array.isArray(value)) {
      if (!value.length) return '<span class="muted">暂无记录</span>';
      return `<ul class="fact-list">${value.slice(-24).map(v => `<li>${factsHTML(v, depth + 1)}</li>`).join('')}</ul>`;
    }
    return `<dl class="facts">${Object.entries(value).slice(0, 48).map(([k, v]) =>
      `<div class="fact"><dt>${esc(k)}</dt><dd>${factsHTML(v, depth + 1)}</dd></div>`).join('')}</dl>`;
  }

  function mapHTML(actors, selected, records = []) {
    const positioned = actor => actor.position && Number.isFinite(actor.position.x) && Number.isFinite(actor.position.y);
    const schematic = actors.some(actor => !positioned(actor));
    const points = actors.map((actor, index) => {
      const angle = index / Math.max(1, actors.length) * Math.PI * 2 - Math.PI / 2;
      const position = positioned(actor) ? actor.position : {x: 400 + Math.cos(angle) * 255, y: 207 + Math.sin(angle) * 132};
      return {...actor, ...position};
    });
    const byID=new Map(points.map(p=>[p.id,p]));
    const names={SocialInquiry:'询问',SocialInformed:'告知',SocialClaimed:'声称',SocialProposed:'提议',
      SocialResponded:'回应',SocialRepaid:'还款',SocialTransfer:'交付',SocialWorkStarted:'开工',
      SocialWorkCompleted:'加工完成',SocialThanks:'感谢',SocialApology:'致歉',OpenMessage:'沟通',
      OpenProposal:'买卖提议',OpenResponse:'回应',inquire:'询问',inform:'告知',claim:'声称',
      social_propose:'提议',social_respond:'回应',repay:'还款',say:'沟通',thanks:'感谢',apology:'致歉',
      SocietyProposed:'教学／合作提议',SocietyResponded:'教学／合作回应',SocietyReady:'准备参与',
      SocietyWorkStarted:'共同开工',SocietySkillLearned:'学会技艺',SocietyWorkEnded:'共同工作结果',
      society_propose:'教学／合作提议',society_respond:'教学／合作回应',society_work:'参与工作'};
    const links=new Map();
    for(const record of [...records].sort((a,b)=>(b.at||0)-(a.at||0))) {
      const from=record.actor,to=record.other||record.action?.terms?.to,verb=record.kind||record.action?.verb;
      if(from===to||!byID.has(from)||!byID.has(to)||!names[verb])continue;
      const key=`${from}→${to}`;
      if(!links.has(key))links.set(key,{from,to,label:names[verb]});
      if(links.size>=8)break;
    }
    const arrows=[...links].map(([key,l])=>{
      const a=byID.get(l.from),b=byID.get(l.to),dx=b.x-a.x,dy=b.y-a.y,length=Math.max(1,Math.hypot(dx,dy));
      const x1=a.x+dx/length*16,y1=a.y+dy/length*16,x2=b.x-dx/length*16,y2=b.y-dy/length*16;
      const cx=(a.x+b.x)/2-dy/length*22,cy=(a.y+b.y)/2+dx/length*22;
      return `<g data-interaction="${esc(key)}"><path class="interaction-arrow" d="M ${x1} ${y1} Q ${cx} ${cy} ${x2} ${y2}" marker-end="url(#interaction-tip)"/><text class="interaction-label" x="${cx}" y="${cy-5}" text-anchor="middle">${esc(l.label)}</text><title>${esc(key+' · '+l.label+' · 实际历史记录')}</title></g>`;
    }).join('');
    let viewBox = '0 0 800 430';
    if (!schematic && points.length) {
      const xs = points.map(p => p.x), ys = points.map(p => p.y);
      const minX = Math.min(...xs), minY = Math.min(...ys);
      viewBox = `${minX - 80} ${minY - 50} ${Math.max(...xs) - minX + 160} ${Math.max(...ys) - minY + 100}`;
    }
    return `<svg viewBox="${viewBox}" role="group" aria-label="世界人物图"><defs><marker id="interaction-tip" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M 0 0 L 6 3 L 0 6 Z" fill="#e5bb72"/></marker></defs>` +
      (schematic ? '<ellipse class="site" cx="400" cy="207" rx="310" ry="167"/><text class="site-name" x="400" y="210" text-anchor="middle">人物与历史交互</text><text class="map-note" x="400" y="407" text-anchor="middle">关系示意 · 圆周排布非实际坐标，也不表示同处一地</text>' : '') +
      arrows + points.map(p => `<g><circle class="map-dot${p.player ? ' is-player' : ''}${p.id === selected ? ' is-selected' : ''}${p.alive === false ? ' inactive' : ''}" cx="${p.x}" cy="${p.y}" r="10" data-actor="${esc(p.id)}" tabindex="0" role="button" aria-label="${esc(p.name || p.id)}" aria-pressed="${p.id === selected}"><title>${esc(p.name || p.id)}</title></circle><text class="actor-label" x="${p.x}" y="${p.y + 29}" text-anchor="middle">${esc(p.name || p.id)}</text></g>`).join('') + '</svg>';
  }

  function placesHTML(society) {
    const places = society?.places || [];
    if (!places.length) return '<p class="muted">本人尚无场所记录</p>';
    const points = places.map((place, i) => ({...place,
      x: 100 + i * 600 / Math.max(1, places.length - 1), y: 60 + i % 2 * 40}));
    const byID = new Map(points.map(p => [p.id, p]));
    const edges = [], seen = new Set();
    for (const p of points) for (const target of p.adjacent || []) {
      const q = byID.get(target), key = [p.id, target].sort().join('|');
      if (!q || seen.has(key)) continue;
      seen.add(key);
      edges.push(`<line x1="${p.x}" y1="${p.y}" x2="${q.x}" y2="${q.y}" stroke="#49645c"/>`);
    }
    return '<p class="muted">本人可见场所连接示意 · 非距离或地理坐标</p>' +
      '<svg viewBox="0 0 800 150" role="img" aria-label="本人可见场所">' + edges.join('') +
      points.map(p => `<g><circle cx="${p.x}" cy="${p.y}" r="8" fill="${p.id === society.location ? '#e5bb72' : '#8fd4bd'}"/><text x="${p.x}" y="${p.y + 25}" text-anchor="middle" fill="#e6eee9" font-size="13">${esc(p.id)}${p.id === society.location ? ' · 当前位置' : ''}</text></g>`).join('') + '</svg>';
  }

  const GOALS = {'growth.advance':'推进修行','learning.theory':'学习理论','learning.practice':'进行实修',
    'resources.materials':'取得材料','resources.money':'积累资金','relationships.exchange':'发展往来',
    'recovery.restore':'恢复状态','learning.control':'练习控制','learning.skill':'学习技艺',
    'cooperation.produce':'合作生产','organization.belong':'加入组织','exploration.discover':'探索场所',
    'agreement.resolve':'履行责任'};

  function goalsHTML(goals) {
    if (!goals.length) return '<p class="muted">该人物尚未作出本轮判断；推进后可查看实际目标。</p>';
    const statuses={active:'当前追求',suspended:'暂缓',dormant:'尚未选择',completed:'已达到',abandoned:'已放弃'};
    const order={active:0,suspended:1,dormant:2,completed:3,abandoned:4};
    const sorted=[...goals].sort((a,b)=>(order[a.status]??5)-(order[b.status]??5));
    const card=g=>`<article class="goal-card"><strong>${esc(GOALS[g.objective]||g.objective)}</strong> · ${esc(statuses[g.status]||g.status)}<p>实际进展 ${Math.round((g.progress||0)*100)}% · 目标值 ${esc(g.desired_state?.target??'未知')}</p><details><summary>已知依据、预算与下一步计划</summary>${factsHTML({目标编号:g.id,目标条件:g.desired_state,依据:g.basis,预算:g.budget,计划:g.plans,依赖:g.dependencies,阻碍:g.blocked_reason,重试依据:g.retry_trigger,完成证据:g.completion_evidence})}</details></article>`;
    return card(sorted[0])+(sorted.length>1?`<details><summary>其它个人目标（${sorted.length-1}项）</summary>${sorted.slice(1).map(card).join('')}</details>`:'');
  }

  function detailHTML(selected) {
    if (!selected) return '<p>尚未选择人物</p>';
    const mind = selected.mind || {};
    const personality = Object.fromEntries(['personality', 'traits', 'values', 'interests', 'temperament']
      .filter(k => mind[k] !== undefined).map(k => [k, mind[k]]));
    const goals = mind.personal_goals || [];
    const obligations = [...(mind.obligations || []), ...(selected.observation?.interactions?.obligations || [])];
    const society = selected.observation?.society || {};
    return `<h3>个人目标与已知依据</h3>${goalsHTML(goals)}<h3>场所与旅行</h3>${placesHTML(society)}<h3>可用技能</h3>${factsHTML(society.skills)}<h3>教学 / 合作项目与在途工作</h3>${factsHTML({已接受的约定:society.agreements,本人在途工作:society.jobs,...(society.projects?{项目:society.projects}:{})})}<h3>社会认识与资源</h3>${factsHTML({本人可见资源:society.sources,组织:society.organizations,已知机会:society.opportunities})}<h3>人格</h3>${factsHTML(personality)}<h3>相关经历</h3>${factsHTML((mind.episodes || []).slice(-12))}<h3>分领域关系依据</h3>${factsHTML(mind.relation_facets || {})}<h3>义务</h3>${factsHTML(obligations)}<details><summary>个人认识原始投影</summary>${factsHTML(selected.observation)}</details>`;
  }

  function optionLabel(choice) {
    return [choice.goal || choice.objective, choice.domain, choice.route, choice.target, choice.action?.verb]
      .filter(v => v !== null && v !== undefined && v !== '').join(' · ');
  }

  function choicesHTML(player) {
    if (!player?.id) return '<option value="">纯旁观模式</option>';
    if (!player.options?.length) return '<option value="">当前无可执行候选</option>';
    return player.options.map(c => `<option value="${esc(c.key)}">${esc(optionLabel(c))}</option>`).join('');
  }

  function choiceTermsHTML(choice) {
    const terms = {...(choice?.action?.terms || {})};
    if (typeof terms.text === 'string') {
      try {
        const message = JSON.parse(terms.text);
        if (message && message.mind_v5 === 1) {
          delete terms.text;
          terms['消息类型'] = message.kind;
          terms['话题'] = message.topic;
          if ('value' in message) terms['内容'] = message.value;
        }
      } catch (_) { /* Ordinary speech remains literal text. */ }
    }
    return factsHTML(terms);
  }

  function timelineHTML(state) {
    const records = [...(state.events || []).map((e, i) => ({record: e, type: '事件', order: i})),
      ...(state.rows || []).map((r, i) => ({record: r, type: '决策', order: i}))];
    records.sort((a, b) => (Number(b.record.at) || 0) - (Number(a.record.at) || 0) || b.order - a.order);
    if (!records.length) return '<li><span></span><span class="muted">尚无事件；推进后显示实际记录。</span></li>';
    return records.slice(0, 200).map(({record, type}) => {
      const p = phase(record);
      const decision = record.mind_decision || record.decision || {};
      const identity = decision.model || record.model || record.checkpoint;
      const source = type === '决策' ? `<div class="source">来源 ${esc(record.source || '未记录')} · 检查点 ${esc(typeof identity === 'object' ? identity?.identity : identity || '未记录')}</div>` : '';
      const chosen = decision.scored_choices?.find(c => c.chosen), receipt = record.receipt;
      const flow = type === '决策' ? `<p>目标 ${esc(record.goal_id || record.goal || '未记录')} → 方案 ${esc(chosen?.route || record.route || '未记录')} ${chosen ? '· 实际评分 ' + esc(chosen.score) : ''}</p><details><summary>已知依据 → 回应 → 实际结果</summary>${factsHTML({basis:record.personal_before?.goal?.basis,receipt,work_after:record.work_after,world_events:record.world_events,goal_after:record.goal_after})}</details>` : '';
      return `<li><time>${esc(timeLabel(record.at))}</time><div class="event-main"><span class="badge ${esc(p.code)}">${esc(p.label)}</span><strong>${esc(record.actor || record.from || '世界')}</strong> <span class="muted">${esc(type)} ${esc(record.kind || record.action?.verb || record.domain || '')}</span>${source}${flow}<details><summary>开发者记录 · 实际条款 / 收据 / 决策轨迹</summary>${factsHTML(record)}</details></div></li>`;
    }).join('');
  }

  function createClient(fetcher) {
    let busy = false;
    async function request(path, body) {
      const response = await fetcher(path, body === undefined ? {cache: 'no-store'} : {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
      return result;
    }
    return {
      get busy() { return busy; },
      get: path => request(path),
      async post(path, body) {
        if (busy) throw new Error('busy：上次操作尚未完成');
        busy = true;
        try { return await request(path, body); } finally { busy = false; }
      }
    };
  }

  function init(document, fetcher) {
    const el = id => document.getElementById(id);
    const client = createClient(fetcher);
    let state, selected, running = false, timer, requestSequence = 0;
    const status = (text, error = false) => { el('status').textContent = text; el('status').classList.toggle('error', error); };
    const controls = busy => {
      for (const id of ['step', 'act', 'save', 'load']) el(id).disabled = busy || (id === 'act' && !state?.player.options?.length);
    };
    function choiceDetail() {
      const choice = state?.player.options?.find(c => c.key === el('choice').value);
      el('choice-detail').innerHTML = choice ? choiceTermsHTML(choice) : '';
    }
    function render(next) {
      if (state && next.revision < state.revision) return;
      state = next;
      selected = next.selected.id;
      el('clock').textContent = timeLabel(next.now);
      const npcs = next.actors.filter(a => !a.player).length;
      el('counts').textContent = `${npcs} 名 NPC · ${next.row_count} 条决策（最多 ${next.history_limit || 2000}）`;
      const quality=next.model.retention_gate_passed===false?'旧能力保留未过 · 诊断模型':
        next.model.retention_gate_passed===true?'旧能力保留通过 · 整体能力仍属实验':'实验观察';
      el('provenance').textContent = `${quality} | 决策来源 ${next.model.source} | 检查点 ${next.model.identity} | ${next.model.manifest || '路径未记录'}`;
      el('map').innerHTML = mapHTML(next.actors, selected, [...(next.events||[]),...(next.rows||[])]);
      el('roster').innerHTML = next.actors.map(a => `<button type="button" data-actor="${esc(a.id)}" aria-pressed="${a.id === selected}">${esc(a.name || a.id)}${a.player ? ' · 玩家' : ''}</button>`).join('');
      el('detail-heading').textContent = next.actors.find(a => a.id === selected)?.name || selected;
      el('detail').innerHTML = detailHTML(next.selected);
      el('timeline').innerHTML = timelineHTML(next);
      el('player-name').textContent = next.player.id ? `${next.player.id} · 只使用玩家本人的可选行动` : '纯旁观模式';
      const oldChoice = el('choice').value;
      el('choice').innerHTML = choicesHTML(next.player);
      if (next.player.options.some(c => c.key === oldChoice)) el('choice').value = oldChoice;
      choiceDetail();
      controls(client.busy);
    }
    async function refresh(actor = selected) {
      const sequence = ++requestSequence;
      const next = await client.get('/api/state' + (actor ? `?actor=${encodeURIComponent(actor)}` : ''));
      if (sequence === requestSequence) render(next);
    }
    function pause() {
      running = false;
      clearTimeout(timer);
      el('auto').textContent = '自动推进';
      el('auto').setAttribute('aria-pressed', 'false');
    }
    async function mutate(path, payload) {
      controls(true);
      status('执行中…');
      try {
        const result = await client.post(path, {...payload, actor: selected});
        if (result.state) { ++requestSequence; render(result.state); }
      status(result.state?.scheduler?.boundary_budget_exhausted ? '已到达事件推进预算；模拟时间未跑满，可继续推进。' : '已到达新的运行边界');
        return result;
      } catch (error) {
        pause();
        try { await refresh(); } catch (_) { /* Keep the original action error. */ }
        status(error.message, true);
        throw error;
      } finally { controls(false); }
    }
    async function step() {
      return mutate('/api/step', {count: Number(el('steps').value), seconds: Number(el('seconds').value)});
    }
    async function tick() {
      if (!running) return;
      try { await step(); } catch (_) { return; }
      if (running) timer = setTimeout(tick, 600);
    }
    const safely = task => task().catch(error => status(error.message, true));
    el('step').addEventListener('click', () => { pause(); safely(step); });
    el('auto').addEventListener('click', () => {
      if (running) { pause(); status('自动推进已暂停；在途决策会完成。'); return; }
      if (client.busy) return;
      running = true;
      el('auto').textContent = '暂停推进';
      el('auto').setAttribute('aria-pressed', 'true');
      tick();
    });
    el('refresh').addEventListener('click', () => safely(() => refresh()));
    for (const id of ['map', 'roster']) {
      const choose = event => {
        const target = event.target.closest('[data-actor]');
        if (target) safely(() => refresh(target.dataset.actor));
      };
      el(id).addEventListener('click', choose);
      el(id).addEventListener('keydown', event => {
        if (id === 'map' && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); choose(event); }
      });
    }
    el('choice').addEventListener('change', choiceDetail);
    el('action-form').addEventListener('submit', event => {
      event.preventDefault(); pause();
      if (!state) return;
      safely(async () => {
        const result = await mutate('/api/action', {key: el('choice').value, revision: state.revision});
        const row = result.state.rows.at(-1);
        el('receipt').innerHTML = `<strong>实际命令收据</strong>${factsHTML(row?.receipt)}`;
      });
    });
    el('save').addEventListener('click', () => {
      pause();
      safely(async () => {
        const result = await mutate('/api/save', {});
        const blob = new Blob([JSON.stringify(result.checkpoint)], {type: 'application/json'});
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url; anchor.download = `mind55-${state.seed}-${state.now}.json`;
        anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
        status('存档已下载，包含模型绑定与当前运行边界。');
      });
    });
    el('load').addEventListener('change', () => {
      pause();
      const file = el('load').files[0];
      if (!file) return;
      safely(async () => {
        if (file.size > 16 * 1024 * 1024) throw new Error('存档超过 16 MiB 请求上限');
        await mutate('/api/load', {checkpoint: JSON.parse(await file.text())});
        el('receipt').textContent = '已恢复存档边界。';
      });
      el('load').value = '';
    });
    safely(async () => { await refresh(); status('世界已连接；等待推进或玩家操作。'); });
    return {refresh, pause, get state() { return state; }};
  }

  const api = {esc, phase, timeLabel, factsHTML, mapHTML, placesHTML, detailHTML, choicesHTML, choiceTermsHTML, timelineHTML, createClient, init};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else { root.Mind55 = api; init(root.document, root.fetch.bind(root)); }
})(typeof window === 'undefined' ? globalThis : window);

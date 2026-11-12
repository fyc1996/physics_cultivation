/* Independent v5.4 renderer. Values are runtime records, never generated prose. */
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
    OpenResponse: 'replied', OpenWorkStarted: 'working', OpenWorkCompleted: 'completed'};

  function phase(record) {
    const raw = record.status || record.kind || 'recorded';
    const code = record.kind === 'SocialResponded' && record.decision === 'decline' ? 'declined' : KINDS[record.kind] || raw;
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
      social_propose:'提议',social_respond:'回应',repay:'还款',say:'沟通',thanks:'感谢',apology:'致歉'};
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
      (schematic ? '<ellipse class="site" cx="400" cy="207" rx="310" ry="167"/><text class="site-name" x="400" y="210" text-anchor="middle">共享场所</text><text class="map-note" x="400" y="407" text-anchor="middle">同地示意 · 排布非坐标；有位置记录的人物使用实际坐标</text>' : '') +
      arrows + points.map(p => `<g><circle class="map-dot${p.player ? ' is-player' : ''}${p.id === selected ? ' is-selected' : ''}${p.alive === false ? ' inactive' : ''}" cx="${p.x}" cy="${p.y}" r="10" data-actor="${esc(p.id)}" tabindex="0" role="button" aria-label="${esc(p.name || p.id)}" aria-pressed="${p.id === selected}"><title>${esc(p.name || p.id)}</title></circle><text class="actor-label" x="${p.x}" y="${p.y + 29}" text-anchor="middle">${esc(p.name || p.id)}</text></g>`).join('') + '</svg>';
  }

  function detailHTML(selected) {
    if (!selected) return '<p>尚未选择人物</p>';
    const mind = selected.mind || {};
    const personality = Object.fromEntries(['personality', 'traits', 'values', 'interests', 'temperament']
      .filter(k => mind[k] !== undefined).map(k => [k, mind[k]]));
    const goals = [...(mind.goals || []), ...(mind.social_agenda || [])];
    const obligations = [...(mind.obligations || []), ...(selected.observation?.interactions?.obligations || [])];
    return `<h3>人格</h3>${factsHTML(personality)}<h3>个人认识</h3>${factsHTML(selected.observation)}<h3>目标</h3>${factsHTML(goals)}<h3>义务</h3>${factsHTML(obligations)}`;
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
      return `<li><time>${esc(timeLabel(record.at))}</time><div class="event-main"><span class="badge ${esc(p.code)}">${esc(p.label)}</span><strong>${esc(record.actor || record.from || '世界')}</strong> <span class="muted">${esc(type)} ${esc(record.kind || record.action?.verb || record.domain || '')}</span>${source}<details><summary>开发者记录 · 实际条款 / 收据 / 决策轨迹</summary>${factsHTML(record)}</details></div></li>`;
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
        status('已到达新的运行边界');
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
        anchor.href = url; anchor.download = `mind54-${state.seed}-${state.now}.json`;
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

  const api = {esc, phase, timeLabel, factsHTML, mapHTML, detailHTML, choicesHTML, choiceTermsHTML, timelineHTML, createClient, init};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else { root.Mind54 = api; init(root.document, root.fetch.bind(root)); }
})(typeof window === 'undefined' ? globalThis : window);

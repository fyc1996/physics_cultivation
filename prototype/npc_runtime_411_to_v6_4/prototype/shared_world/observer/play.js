'use strict';
if (location.protocol==='http:' && location.hostname==='127.0.0.1') {
  (()=>{
    const controls=ui('player-fields');
    let personal, history=[], busy=false, background, following=true, pending=false, revision=-1;
    async function request(path,body){
      const response=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      const payload=await response.json();
      if(!response.ok)throw Error(payload.error || '本机服务未能执行');
      return payload;
    }
    function field(label,fieldName,options,attrs={}){
      const wrapper=document.createElement('label');wrapper.append(label+' ');
      const input=document.createElement(options?'select':'input');input.name=fieldName;
      for(const [key,value] of Object.entries(attrs))input.setAttribute(key,value);
      for(const [value,title] of options || [])input.add(new Option(title,value));
      wrapper.append(input);controls.append(wrapper);return input;
    }
    function populate(preserve=false){
      if(personal.actor===null)return;
      const saved=preserve?new Map([...controls.querySelectorAll('[name]')].map(input=>[input.name,input.value])):new Map();
      controls.replaceChildren();
      const menu=ui('player-verb');
      for(const option of menu.options)option.disabled=!personal.actions.includes(option.value);
      const verb=menu.value;
      const respond=verb==='respond';
      const canAct=personal.actions.includes(verb);
      ui('submit-player').disabled=busy||!canAct;
      if(!canAct){controls.textContent='当前没有符合该动作的已知条件。';return;}
      if(respond){
        if(!personal.incoming.length){controls.textContent='目前没有需要你回应的提议。';return;}
        field('收到的提议','proposal',personal.incoming.map(entry=>[entry.id,`${entry.id} · ${nameOf(entry.author)} · ${items[entry.item] || entry.item} × ${entry.quantity} · 总价 ${entry.price}`]));
        const allowed=personal.busy?[['decline','拒绝'],['counter','修改条款']]:[['accept','同意'],['decline','拒绝'],['counter','修改条款']];
        const decision=field(personal.busy?'工作进行中，暂不能交割':'选择','decision',allowed);
        const price=field('新总价','price',null,{type:'number',min:0,max:10000});
        const quantity=field('新数量','quantity',null,{type:'number',min:1,max:1000000});
        decision.onchange=()=>{for(const input of [price,quantity]){input.disabled=decision.value!=='counter';input.parentElement.hidden=input.disabled;}};
      }else if(verb==='buy_respond'){
        const offer=field('收到的求购','request',personal.buy_incoming.map(entry=>[entry.id,
          `${entry.id} · ${nameOf(entry.buyer)} · ${items[entry.item] || entry.item} ×${entry.quantity} · 总价 ${entry.price}`]));
        if([...offer.options].some(option=>option.value===saved.get('request')))offer.value=saved.get('request');
        const selected=personal.buy_incoming.find(entry=>entry.id===offer.value);
        offer.onchange=()=>populate(true);
        const stock=personal.inventory.filter(entry=>entry.item===selected.item);
        const allowed=[['decline','拒绝']];
        if(stock.length)allowed.push(['counter','另报条件']);
        if(!personal.busy&&stock.some(entry=>entry.quantity>=selected.quantity))allowed.unshift(['accept','按原条件成交']);
        const decision=field('选择','decision',allowed);
        const lot=field('自己的批次','lot',[]);
        const price=field('新总价','price',null,{type:'number',min:0,max:10000});
        const quantity=field('新数量','quantity',null,{type:'number',min:1,max:1000000});
        decision.onchange=()=>{
          const before=lot.value || saved.get('lot');
          lot.replaceChildren();
          for(const entry of stock.filter(entry=>decision.value==='counter'||entry.quantity>=selected.quantity)){
            lot.add(new Option(`${entry.id}（持有 ${entry.quantity}）`,entry.id));
          }
          if([...lot.options].some(option=>option.value===before))lot.value=before;
          for(const input of [lot,price,quantity]){
            input.disabled=input===lot?decision.value==='decline':decision.value!=='counter';
            input.parentElement.hidden=input.disabled;
          }
        };
      }else if(verb==='start_with_lots'){
        controls.append(`选取本人持有的材料，数量合计 ${personal.route.material_count}。提交成功会消耗材料，不保证突破。`);
        for(const [lot,amount] of Object.entries(personal.route.medium_lots)){
          field(`${lot}（持有 ${amount}）`,`medium:${lot}`,null,{type:'number',min:0,max:Math.min(amount,personal.route.material_count)});
        }
        if(personal.route.aids.length)field('可选辅助','assistance',[['','不使用'],...personal.route.aids.map(lot=>[lot,lot])]);
      }else if(verb==='read_label'){
        field('自有物品','lot',personal.inventory.map(entry=>[entry.id,`${items[entry.item] || entry.item}（${entry.id}）`]));
      }else if(verb==='cultivate'){
        field('持续秒数','seconds',null,{type:'number',value:86400,min:1,max:31104000,required:''});
      }else if(verb==='cancel'){
        controls.textContent='尝试结束当前工作，实际结果由世界结算。';
      }else if(verb==='resume'){
        controls.textContent='试着恢复自己的稳定阶段；席位和结果仍由世界检查。';
      }else{
        field('对象','to',personal.contacts.map(actor=>[actor,nameOf(actor)]));
        if(verb==='say')field('话语','text',null,{maxlength:480,required:''});
        else if(verb==='ask_stock'||verb==='ask_learning')controls.append('向对方询问；对方会自行决定是否告知。');
        else{
          if(verb==='buy_request')field('求购物品种类','item',personal.route.buy_items.map(item=>[item,items[item] || item]));
          else field('自有物品','lot',personal.inventory.map(entry=>[entry.id,`${items[entry.item] || entry.item}（库存 ${entry.quantity}，${entry.id}）`]));
          field('数量','quantity',null,{type:'number',value:1,min:1,max:1000000,required:''});
          field('总价（0 为赠送）','price',null,{type:'number',value:0,min:0,max:10000,required:''});
          field('有效秒数','ttl',null,{type:'number',value:3600,min:1,max:604800,required:''});
        }
      }
      for(const input of controls.querySelectorAll('[name]')){
        const value=saved.get(input.name);
        if(value!==undefined&&(!input.options||[...input.options].some(option=>option.value===value)))input.value=value;
      }
      controls.querySelector('[name="decision"]')?.onchange();
    }
    function show(){
      const mode=[personal.routes?'自行尝试／主动求购':null,personal.continuity?'工作连续性':null,personal.retry_guard?'按新依据重试（实验）':null,
        personal.situational?'个人局面（实验）':'原视野',
        personal.planning?'跨步计划（实验）':null].filter(Boolean).join(' + ');
      const profile={mixed:'部分人物可继续修炼',mature:'修炼进度已满',ready:'初始材料齐备',scarce:'初始材料分布不均',surplus:'物理预备后仍有余料',no_supply:'物理预备后材料耗尽'}[personal.profile] || '原型初态';
      ui('runs').value='';clearComparison();load(history,`种子 ${personal.seed} · ${profile} · ${mode}`,'现场');jump(history.length-1);
      const role=personal.actor===null?`纯旁观 · ${personal.npc_count} 名 NPC 自主决定`:`你是 ${nameOf(personal.actor)} · 其余 ${personal.npc_count} 名 NPC 自主决定`;
      text('player-name',`${role} · 世界时点 ${personal.at} 秒`);
      ui('player-form').hidden=personal.actor===null;
    }
    function renderControls(){
      const locked=pending||background.running||background.busy;
      busy=locked;ui('step-npc').disabled=locked;ui('player-verb').disabled=locked;
      ui('auto-npc').disabled=pending||(background.busy&&!background.running);
      ui('pause-key').disabled=background.running;
      ui('save-world').disabled=locked||!background.can_save;
      ui('load-world').disabled=locked||!background.saved;
      text('auto-npc',background.running?'暂停自动推进':'开始自动推进');
      text('auto-status',background.reason);
      const work=Object.entries(personal.workload?.counts || {}).map(([key,count])=>{
        const labels={new_input:'收到新事件',work_ended:'工作结束',repeated_choice:'重复选择',other:'其他'};
        return `${labels[key] || key} ${count} 次 / ${((personal.workload.model_ms[key] || 0)/1000).toFixed(1)} 秒`;
      });
      text('background-status',`世界时间 ${personal.at} 秒 · 最近最多 500 条记录的推理耗时：${work.join('；') || '暂无'}`);
      text('player-known',personal.actor===null?'当前为纯旁观。':`角色自己的信息：资金 ${personal.money}，修为 ${personal.progress}，待回应提议 ${personal.incoming.length} 项、求购 ${personal.buy_incoming.length} 项。${personal.route?.blockers.length?' 筑基限制：'+personal.route.blockers.map(routeBlocker).join('、') : ''}${personal.received.length?' 最近收到：'+ObserverEvents.speech(personal.received.at(-1).text):''}`);
      ui('submit-player').disabled=locked||!personal.actions?.includes(ui('player-verb').value);
    }
    async function refresh(){
      const state=await request(`/api/player?after=${history.length}&revision=${revision}`);
      if(state.background.revision<revision || (state.background.revision===revision && state.background.count<history.length))return;
      const reset=revision!==state.background.revision;
      if(reset){revision=state.background.revision;history=[];following=true;}
      const changed=reset||state.rows.length>0;
      history=history.slice(0,state.background.offset).concat(state.rows);
      personal=state.player;background=state.background;
      ui('player-panel').hidden=false;ui('background-panel').hidden=false;
      if(changed&&following)show();
      renderControls();
      if(changed)populate(true);
    }
    async function submit(path,body){
      if(pending)return;
      pending=true;renderControls();
      text('player-status',path==='/api/step'?'等待本机模型判断…':'正在提交…');
      try{
        const {row}=await request(path,body);
        await refresh();
        const frame=row?ObserverEvents.frames([row])[0]:null;
        text('player-status',frame?frame.outcome+' · '+(row.receipt?.reason || row.reason || frame.label):background.reason);
        return row;
      }catch(error){text('player-status',error.message);throw error;}
      finally{pending=false;renderControls();}
    }
    function control(command){submit('/api/control',{command,key_pause:ui('pause-key').checked}).catch(()=>{});}
    for(const verb of ['read_label','cultivate','cancel','start_with_lots','resume','buy_request','buy_respond','ask_stock','ask_learning']){
      const labels={ask_stock:'询问材料线索',ask_learning:'询问研读线索'};
      ui('player-verb').add(new Option(labels[verb]||ObserverEvents.verbs[verb],verb));
    }
    refresh().then(()=>{
      ui('player-verb').onchange=()=>populate();
      ui('auto-npc').onclick=()=>control(background.running?'pause':'start');
      ui('step-npc').onclick=()=>submit('/api/step',{}).catch(()=>{});
      ui('save-world').onclick=()=>control('save');ui('load-world').onclick=()=>control('load');
      ui('return-live').onclick=()=>{following=true;show();};
      for(const id of ['runs','compare','file','follow','compare-baseline','compare-plan','seek','prev','next','play','timeline','work-timeline','player-impact']){
        const event=['runs','compare','file'].includes(id)?'change':id==='seek'?'input':'click';
        ui(id).addEventListener(event,()=>{following=false;});
      }
      ui('player-form').onsubmit=event=>{
        event.preventDefault();
        const verb=ui('player-verb').value, terms={};
        const selected=[];
        for(const [key,value] of new FormData(event.target)){
          if(key.startsWith('medium:')){if(Number(value)>0)selected.push({lot:key.slice(7),quantity:Number(value)});}
          else if(value!=='')terms[key]=['quantity','price','ttl','seconds'].includes(key)?Number(value):value;
        }
        if(verb==='start_with_lots'){
          if(selected.reduce((total,item)=>total+item.quantity,0)!==personal.route.material_count){
            text('player-status',`请选满 ${personal.route.material_count} 份材料。`);return;
          }
          terms.inputs=selected;
        }
        if(['respond','buy_respond'].includes(verb)&&terms.decision==='counter'&&terms.quantity===undefined&&terms.price===undefined){text('player-status','请至少填写一个新条款。');return;}
        submit('/api/act',{verb,terms}).catch(()=>{});
      };
      const poll=async()=>{
        if(!pending)try{await refresh();}catch(error){text('player-status',error.message);}
        setTimeout(poll,500);
      };
      setTimeout(poll,500);
    }).catch(()=>{});
  })();
}

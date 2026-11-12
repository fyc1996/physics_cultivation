'use strict';
const ObserverAuto=(()=>{
  const outcomes={LabelRead:'读到了标签',ReadLabelEnded:'查阅标签结束',ReadingEnded:'研读结束',
    PracticeEnded:'实操练习结束',PreparationEnded:'修炼等准备工作结束',Traded:'交割完成',
    SettlingStarted:'开始筑基准备并扣除材料',MaterialSelected:'记录消耗批次',CondensingStarted:'开始凝结',
    ProvisionalFoundation:'进入待稳定阶段',FoundationStable:'筑基稳定',AttemptEnded:'本次突破结束'};
  function keyEvent(row){
    if(row.receipt?.accepted===false)return '世界拒绝了行动';
    if(row.status==='deferred')return '根据既有反馈暂缓提交';
    const event=(row.world_events || []).find(entry=>outcomes[entry.kind]);
    if(event)return `确认结果：${outcomes[event.kind]}`;
    if(row.receipt?.accepted===true && ['propose','respond','buy_request','buy_respond'].includes(row.action?.verb))return '出现提议或回应';
    return '';
  }
  function createStepper(step, shouldPause, notify, schedule=callback=>setTimeout(callback,900)){
    let active=false, busy=false, generation=0;
    function pause(reason){active=false;generation++;notify(false,reason);}
    async function advance(ticket){
      if(!active||ticket!==generation||busy)return;
      busy=true;
      let row, failure='';
      try{row=await step();}catch(error){failure=error.message || '请求失败';}finally{busy=false;}
      if(!active||ticket!==generation)return;
      if(failure)return pause(failure);
      if(!row)return pause('没有可推进的 NPC');
      if(row.status==='planner_error')return pause('模型未能形成有效行动，已暂停');
      const reason=shouldPause()?keyEvent(row):'';
      if(reason)return pause(reason);
      schedule(()=>advance(ticket));
    }
    return {get active(){return active;},start(){if(active||busy)return;active=true;notify(true,'自动推进中');advance(++generation);},pause};
  }
  return {keyEvent,createStepper,outcomes};
})();
if(typeof module!=='undefined')module.exports=ObserverAuto;

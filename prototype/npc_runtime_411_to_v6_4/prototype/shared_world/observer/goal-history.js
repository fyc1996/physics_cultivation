/* Render recorded personal predicates. No narrative or world truth is invented. */
(function(root){
  const kinds={proposed:'提出目标',transition:'改变安排',observed_progress:'亲眼确认进展',choice:'作出选择'};
  const reasons={waiting:'等待',accepted:'世界接纳行动',rejected:'世界拒绝行动',personally_proposed:'自主提出',
    personally_observed_predicate:'本人观察到目标达成',already_satisfied:'提出时已满足，未计新增成果',model_continue:'继续投入',model_defer:'暂挂',
    model_abandon:'放弃',selected_alternative_objective:'转向其他目标'};
  function lines(mind,labels={}){
    return (mind?.trajectory||[]).slice(-32).map(e=>({id:e.goal,at:e.at,
      text:`${e.goal} · ${labels[e.objective]||e.objective} · ${kinds[e.kind]||e.kind} · ${Math.round(e.progress*100)}%`+
        ` · ${reasons[e.reason]||e.reason||e.status}${e.action?' · '+e.action.verb:''}`,
      schema:e.predicate_schema}));
  }
  const api={lines};if(typeof module!=='undefined')module.exports=api;else root.ObserverGoalHistory=api;
})(globalThis);

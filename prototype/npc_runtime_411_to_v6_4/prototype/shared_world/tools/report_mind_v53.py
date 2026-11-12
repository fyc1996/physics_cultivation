"""Render the human-readable report from the verified experiment bundle."""
import json
from pathlib import Path
from prototype.npc_policy.model_v53 import sha


def run(path='docs/technical/validation/data/mind-v53-20261120.json'):
    data=json.loads(Path(path).read_text(encoding='utf8'));behavior=data['behavior'];model=data['selected_manifest']['path']
    chosen=next(e for e in data['experiments'] if e['manifest']==model)
    lines=['# 个体心智 v5.3：统一目标、连续经历训练与批评分实测','',
        '2026-11-20。三项开发、实际训练和验证已完成。自然世界尚未进入实操，后续实操／控制预测劣于恒零基线，500人总耗时未达到1秒预算；本版保留为实验权重，旧默认不切换，完整个体心智产品未验收。','',
        '## 本轮改变','',
        '- 统一八项目标谓词：成长、理论、实操、控制、材料、资金、往来、恢复。实操依据有效操作时长／证据，控制单独记账。方案和标签沿用持久起点，资金进展可回落；提出时已满足不计新增完成，退出经历保持正确目标ID。',
        '- 280维输入保留v5.2稳定263维；共享编码器输出评分及13项预测。前十项为即时个人后果，末三项为七日观察窗口内的目标／实操／控制变化。缺观察与未执行结果保持掩码；后续关联不是因果承诺。',
        '- 真正继承v5.2权重并比较256×128、320×160；训练最终融合分数和有观察的后果。新增单元可训练，旧输入的父函数等价已测试。',
        '- 对象与条款评分可成批运行；调度仍逐人提交，提交前重建个人输入核对，失效重算。预计算不写入真实个人记忆或世界K，不进入存档。2D新增目标经历和分开的即时／后续估计。','',
        '## 数据与训练前审核','',
        f"数据：`{data['dataset']['path']}`。由带探索的工程教师在真实世界执行采样，监督采用未扰动的教师排序和实际观察后果。训练18、开发9个物理世界组，各含原人格及20／80单维分支；每分支至多256判断／180日。下表实操完成属于采样课程，不是新模型的自然成绩。新世界88000—88011未参与选型。",'',
        '| 分组 | 旧复习组 | 新判断组 | 实际执行 | 有效实操完成 | 全量重放选项 |','|---|---:|---:|---:|---:|---:|']
    for split,s in data['dataset']['splits'].items():
        a=data['audit']['splits'][split]
        lines.append(f"| {split} | {s['inherited']} | {s['new']} | {s['executions']} | {a['actual_effective_practice_completions']} | {a['fast_reference_options_exact']} |")
    lines+=['',
        '三类阶段初态由真实筑基、研读及实操命令准备，不改进度或伪造证据。受控阶段按已登记种子序列取首个实际筑基世界，被排除世界和真实物理seed保留；训练／开发实际seed交集为空。自然世界不使用该筛选。',
        '本轮r5在修正目标完成记功、持久起点、当前资金进展及放弃引用后重新生成全部新记录；未承接早期错误标签。训练前已逐组完整重放特征、排序标签、实际动作、即时／后续标签和最终档，未覆盖选项不补造后果。旧课程只复习排序，不复用旧后果标签。前置r1—r4诊断及首轮未选型权重另存，不能混作本轮选中证据。','',
        '## 实际GPU训练与开发世界选型','',
        '| 容量 | 参数 | 旧复习命中 | 新多解命中 | 开发同时间推进分 | GPU训练及检验墙钟秒 |','|---|---:|---:|---:|---:|---:|']
    for e in data['experiments']:
        lines.append(f"| {'×'.join(map(str,e['hidden']))} | {e['parameters']} | {e['old_metrics']['acceptable_hit']:.2%} | {e['new_metrics']['acceptable_hit']:.2%} | {e.get('development_behavior',{}).get('score',float('nan')):.6f} | {e['wall_seconds']:.2f} |")
    lines+=['',f"选中：`{model}`。设备 `{chosen['device_name']}`，每容量4000更新、batch128、lr0.0007、初始化614、minibatch1076。参数／梯度／优化器均驻留GPU，未发现回退，GPU与CPU推理对照通过。离线门槛之后，按开发世界共同模拟截止时点的真实推进选型，未使用盲测挑选。",'',
        '开发分为理论／实操／成长的每人归一化增量，加0.25倍控制、资金和真实交易指标；权重在首次训练前固定。它不是完整效用函数，未将拒绝变少或目标完成次数当作唯一成绩。','',
        '选中模型在9组开发世界共同截止的平均分量如下。实操和控制的真实增量出现在包含受控阶段的开发分布中，尚未迁移到下文自然新世界；不能把开发集能力称为普遍自发行为。','',
        '| 分量 | 各世界平均归一化增量 |','|---|---:|']
    for key in ('learning.theory','learning.practice','growth.advance','control','money','trade'):
        worlds=chosen['development_behavior']['worlds']
        lines.append(f"| {key} | {sum(w['matched'][key] for w in worlds)/len(worlds):.6f} |")
    lines+=['',
        '## 预测误差','',
        '即时理论／实操／控制变化通常为零，因为启动工作时收益尚未产生；这些零不能当作学会工作结果的证据。后续三项另按实际观察评估，低排序错误率不表示预测已校准。','',
        '| 后续输出 | 开发MSE | 恒零基线MSE |','|---|---:|---:|']
    for key in ('future_progress','future_practice','future_control'):
        lines.append(f"| {key} | {chosen['new_metrics']['outcome_mse'][key]:.8f} | {chosen['new_metrics']['outcome_zero_mse'][key]:.8f} |")
    lines+=['','若某项劣于恒零基线，该预测能力未通过；保留原始误差，不把新头已连接等同于已学会。', '',
        '## 12组新世界配对结果','',
        '各组同物理初态、同人格，130日／512判断上限；共同时间取三版本实际达到时点的最小值。下表学习／交易按共同截止统计，封顶情况按完整场次统计。surplus／no_supply有公开登记的物理准备，所有版本相同；运行后无玩家、任务或指定交互。','',
        '| 模型 | 跑满130日 | 完整判断数 | 共同时间理论小时 | 共同时间实操小时 | 共同时间控制变化 | 共同时间交割 |','|---|---:|---:|---:|---:|---:|---:|']
    for version in ('v51','v52','v53'):
        full=[w['full'][version] for w in behavior['natural']];matched=[w['matched'][version] for w in behavior['natural']]
        lines.append(f"| {version} | {sum(s['stop']=='time_window' for s in full)}/12 | {sum(s['decisions'] for s in full)} | {sum(s['theory_seconds'] for s in matched)/3600:.2f} | {sum(s['practice_seconds'] for s in matched)/3600:.2f} | {sum(s['control_points'] for s in matched)} | {sum(s['events'].get('Traded',0) for s in matched)} |")
    lines+=['',
        '同时间下v5.3理论学习多于v5.2、少于v5.1，交割少于v5.2；三版都没有自然进入实操或控制训练，不能据受控课程完成数宣称自然成长链已走通。共同时间由最早封顶的一版限制，尤其88006仅253秒，不代表该组130日比较。', '',
        '| 世界seed | 物理初态 | 共同模拟天数 | v5.3完整天数 | v5.3停止原因 | v5.3完整聊天／等待 |','|---|---|---:|---:|---|---:|']
    for row in behavior['natural']:
        r=row['full']['v53']
        lines.append(f"| {row['seed']} | {row['profile']} | {row['common_seconds']/86400:.6f} | {r['elapsed']/86400:.6f} | {r['stop']} | {r['actions'].get('say',0)}／{r['actions'].get('wait',0)} |")
    controls=behavior['controls'];p=behavior['population500']
    lines+=['',
        f"14维人格在{controls['personality'][0]['probes']}个实际处境中做20／50／80单步对照，其中{sum(r['intent_changed']>0 for r in controls['personality'])}维至少改变一次目标／方案，{sum(r['action_changed']>0 for r in controls['personality'])}维至少改变一次实际动作；另做14维20／80的64判断纵向分支，其中{sum(r['changed'] for r in behavior['longitudinal'])}维的实际行动／目标投入统计不同。纵向组为受控世界，不能当作自然人数分化比例，也没有证明长期人格演变。",
        f"关闭全部预测调整改变{controls['forecast_ablation']['changed']}/{controls['forecast_ablation']['probes']}个选择；只关闭新增后续价值、保留父预测时改变{controls['future_value_ablation']['changed']}/{controls['future_value_ablation']['probes']}个。隐藏库存隔离、相关经历对照、神经存档恢复及忙时消息／原工作检验见完整摘要。",'',
        '## 500人首轮与持续片段','',
        '首个冻结权重测试在第189条（actor.269）发现对象评分2.38e-7差异改变了同分对象的保留次序，实际收信人也改变。失败原件保留。没有修改权重、训练来源或串行策略；另加运行器保护层，对每份批预计算按原请求形状进行串行复核，以串行答案提交，现阶段付出额外计算成本。下表包含这项成本，批评分并未作为已达成的性能提升交付。完整矩阵以同一冻结权重重跑，不作为第二批新盲测。12组自然结果除计时外完全一致，72份初末档字节摘要一致，另存重跑审核。','',
        '| 模式 | 500人首轮秒 | 推理调用 | 推理秒 | 后续128判断秒 | 首轮1秒预算 |','|---|---:|---:|---:|---:|---:|']
    for name in ('serial','batch'):
        r=p[name];lines.append(f"| {name} | {r['wall_seconds']:.3f} | {r['inference']['calls']} | {r['inference']['seconds']:.3f} | {r['continuation_seconds']:.3f} | {'通过' if r['total_budget_pass'] else '未通过'} |")
    lines+=['',f"串行／批模式首轮实际不同NPC数为{p['serial']['distinct_actors']}／{p['batch']['distinct_actors']}，后续128判断的个人输入、决定及最终状态一致，两种模式均通过额外16判断存档恢复。续跑片段实际推进{p['serial']['continuation_simulated_seconds']}模拟秒，不代表500人长季度验收。总墙钟速度比（串行÷批量）为{p['speedup']:.3f}；本次批模式增加了推理调用与总耗时。预计算、重复观察与失效重算开销计入总墙钟，batch只作为显式可选实验开关。",'',
        '## 2D现场与复现','',
        '项目根目录PowerShell：','',
        '```powershell',f'.\\prototype\\policy_learning\\round2\\.venv-gpu\\Scripts\\python.exe -B -m prototype.shared_world.observer.play --model {model} --profile surplus --seed 89021 --save-slot logs/my-mind53-world.json','```','',
        '去掉玩家介入时可追加 `--spectate`。批模式可追加 `--batch-decisions`；默认串行。点自动推进可连续运行，目标经历随同一目标ID更新，既有工作时间线显示开工、消息、选择及真实结束。暂停后保存；`--resume`须使用同一模型。','',
        f"真实Edge报告：`{data['artifacts']['browser']['path']}`；截图：`{data['browser']['screenshot']}`。实际询问送达、新模型判断、目标经历／预测面板及保存载入均验证。",'',
        '## 证据与边界','',
        f"自动测试：{sum(v['count'] for v in data['tests'].values())}项通过。完整摘要 `{path}`，SHA256 `{sha(path)}`，绑定选中模型、课程、训练、审核、行为、受控检验、页面源码、浏览器截图和测试日志。",'',
        '本轮交付是可运行和可复核的实验迭代。自然目标推进是否改善按上表逐项判断；受控阶段中的推进不能充当自然社会闭环，完成发起不等于完成工作，低错误率也不等于主动生活。尚未达到的性能预算、完整人格演变、义务追索、组织／跨地点及世界观全集交互继续保留为缺口。']
    target=Path('docs/technical/validation/MIND_V53_TRAINING_REPORT.md');target.write_text('\n'.join(lines)+'\n',encoding='utf8');print(target)


if __name__=='__main__':run()

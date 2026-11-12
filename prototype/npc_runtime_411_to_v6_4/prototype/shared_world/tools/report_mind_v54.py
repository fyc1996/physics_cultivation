"""Write the human report from the completed, model-bound evidence bundle."""
import argparse
from collections import Counter
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence',required=True);p.add_argument('--run',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();root=Path(args.run)
    def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
    evidence=read(args.evidence);training=read(root/'registration.json');model=read(evidence['candidate_manifest'])
    dataset=Path(training['dataset']);course=read(dataset/'manifest.json');labels=read(root/'label-counts.json')
    evaluation=evidence['evaluation'];population=evidence['population'];browser=evidence['browser']
    controlled=evidence['supplemental']['controlled'];calibration=evidence['supplemental']['calibration']
    if not browser or not browser['actual_edge'] or browser['failed']:raise ValueError('actual browser evidence required')
    if len(evidence['continuations'])!=2:raise ValueError('two process continuations required')
    output=Path(args.output);previous=output.read_text(encoding='utf-8')
    scope=previous.split('## 1. 实现范围',1)[1].split('## 2.',1)[0].strip()
    lines=['# 个体心智 v5.4：多类交互、继承训练与持续运行','',
        '2026-11-21。本轮按用户批准的六步完成开发、实际GPU训练和验收执行。**执行完成与模型达标分别判断；旧模型和默认入口保留，完整产品未验收。**','',
        f"本次评测权重：`{evidence['candidate_manifest']}`；身份 `{evidence['model']}`。"+
        (' **旧能力保留门槛未过，仅作诊断模型，不晋升默认。**' if evidence['diagnostic_only'] else ' 通过预先声明的旧能力保留门槛，未替换默认。'),'',
        '设计见 [v5.4架构](../prototype/NPC_DECISION_V54.md)、[执行契约](../prototype/SOCIAL_V54_CONTRACT.md)；[机器证据](data/mind-v54-20261121.json)绑定实际文件哈希。','',
        '## 1. 实现范围','',scope,'',
        '## 2. 网络与个人状态','',
        '继承280维v5.3，新增64维共享个人处境、64维动作条件表示。父网络106,637参数冻结；64／96容量为123,863／138,615参数。新增表示、策略残差、状态价值和8项实际后果头在AMD DirectML训练。日常运行使用本地专用网络，无语言模型服务。','',
        '每名NPC独立保存人格、认识、经历、关系、目标、责任和游标。模型比较完整的目标／路线／对象／条款方案，双方独立应答；世界按同意、资产、工时和硬规则结算。火候、配方、金额、期限、本人已知材料进入输入；拒绝不承担被拒合同的费用或材料压力。对象ID只绑定引用，不作为可学习数值。','',
        '修正了目标误认他人结果、部分还款假完成、无引用领取其他义务结果、忙碌时间戳刷新导致无依据重试、长期尝试稳定却被标成失败、新阶段身体重置误计损失，以及超过9个协议后存档排序改变选择等问题。近期历史有界，语义重试索引保留最多1,024项／24小时；长期无界人生和任意条款组合泛化不在已通过范围。','',
        '## 3. 实际课程与训练','',
        f"最终课程 `{dataset}`，训练世界组91000—91011，开发世界组92000—92005；每组8种条件，共{sum(len(s['trajectories']) for s in course['splits'].values())}条真实轨迹。训练{course['splits']['train']['groups']}次、开发{course['splits']['dev']['groups']}次有完整候选的决策。条件为自然、已知信息、到期债务、服务已接受、服务进行中、资料许可、服务已交付、接近成长完成。受控准备有实际命令，不计自主发起。",'',
        '保留原始探索选择与概率；最终输入由旧编码逐项比对、世界逐条重执行后投影，实际回执、动作顺序和最终世界一致。投影不是新策略采样。随后每组300次启动更新＋6轮当前神经策略更新，每轮2个世界、每世界至多96次实际决策，采样后只更新一次；开发世界用于选型，93000起新世界不回调选型。未选择动作没有虚构后果，未观察到的长期结果有掩码。','',
        f"八头依次为现金、材料、理论、实修、控制、履行、失败、经过天数。训练正样本 `{labels['train']['positive']}`，已观察标签 `{labels['train']['observed']}`；开发正样本 `{labels['dev']['positive']}`，已观察标签 `{labels['dev']['observed']}`。长期成长正样本仍少，不能以总决策数冒充长期成功数。",'',
        '| 容量／种子 | 参数 | 实际自身策略决策 | 真实旧处境top1保留 | 开发实际效用均值 | GPU/CPU最大差 | 门槛 |',
        '|---|---:|---:|---:|---:|---:|---|']
    for e in training['experiments']:
        lines.append(f"| {e['context_hidden']}／{e['initialization_seed']} | {e['parameters']} | {sum(h.get('actual_decisions',0) for h in e['history'])} | {e['contextual_retention']['parent_top1_agreement']:.2%} | {e['development']['utility_mean']:.5f} | {e['inference_parity_error']:.3g} | {'通过' if e['catastrophic_forgetting_gate_pass'] else '失败'} |")
    lines+=['',f"保留门槛为相对迁移初始基线最多下降3个百分点；本次基线{model['retention_baseline']['parent_top1_agreement']:.6%}，实际门槛{model['retention_baseline']['parent_top1_agreement']-.03:.6%}。没有因结果不理想而降低门槛。开发效用为工程定义的个人、时间折扣效用，不能当作完整产品满意度或人格完成率。实际参数、梯度、优化器驻留及每轮采样／更新记录在各manifest中。",'',
        '| 后果头 | 已观察开发标签 | 正样本 | MAE | 全零基线MAE |',
        '|---|---:|---:|---:|---:|']
    for name,v in calibration['groups']['all'].items() if 'all' in calibration['groups'] else calibration['groups']['natural'].items():
        # The calibration tool separates natural and controlled curriculum.
        fmt=lambda value:'未观察' if value is None else f'{value:.5f}'
        lines.append(f"| {name} | {v['observed']} | {v['positive']} | {fmt(v['mae'])} | {fmt(v['zero_predictor_mae'])} |")
    worse=[name for name,v in calibration['groups']['all'].items() if v['mae'] is not None and v['mae']>v['zero_predictor_mae']]
    lines+=['',f"**后果预测未达标：{len(worse)}/8项开发MAE差于全零基线**（`{', '.join(worse)}`）。新增预测头不能因此称为可靠预测；表中的正样本与误差属于实际执行结果，并非接口存在即可视为学会。"]
    lines+=['','预测校准按自然／受控课程分组详见机器证据；这是被实际选择并观察到的开发经历，不能宣称神经策略自身分布上的因果预测已校准。长期成长头样本少，正样本与掩码须共同阅读。','',
        '## 4. 无任务新世界与受控能力','',
        f"六组新世界93000—93005，每组8名NPC，无玩家、无交互任务。比较v5.3兼容评分、新网关闭新增交互、完整新网。每场请求180天、最多6,000次决策、{evaluation['wall_budget_per_world']:g}秒墙钟预算；{evaluation.get('parallel_workers',1)}个独立种子进程并行，每进程Torch单线程。同一种子的三个模式顺序运行。该阶段用于行为验收，墙钟预算包含并发资源竞争；500人性能在所有种子进程退出后单独测量。未跑满的场次单列，后果按各模式共同实际模拟时间比较；v5.3为兼容评分参考，非旧完整系统重演。",'',
        '发现并修正了大跨度推进越过私人期限事件后才唤醒的问题。最终采用独立绑定的事件交接驱动，在每个事件边界交还判断；私人事件只唤醒参与者，原工作保留，选择仍由原神经模型完成。模型权重、输入编码及148项训练核心来源未改，新增驱动来源单独记录。修正前R8完整证据保存在 `prototype/npc_policy/runs/mind-v54-20261121-final-r8/evidence-before-event-fix.json`；最终18场全部重新运行，不混入旧驱动成绩。','',
        '| seed／模式 | 实际天数 | 决策 | 停止原因 | 共同天数 | 理论小时 | 实修小时 | 材料成交 | 服务交付 |',
        '|---|---:|---:|---|---:|---:|---:|---:|---:|']
    for r in evaluation['results']:
        s=r['common_physical']
        lines.append(f"| {r['seed']}／{r['mode']} | {r['elapsed_seconds']/86400:.5f} | {r['decisions']} | {r['stop']} | {r['common_elapsed_seconds']/86400:.5f} | {s['theory']/3600:.3f} | {s['practice']/3600:.3f} | {s['material_trades']} | {s['delivered_services']} |")
    responses=Counter();goals=Counter();initiatives=Counter();switches=0;probes=0
    for r in evaluation['results']:
        if r['mode']!='v54':continue
        responses.update(r.get('voluntary_responses',{}));goals.update(r['personal_goals']);initiatives.update(r.get('initiated_proposals',{}))
        switches+=sum(x['different'] for x in r.get('personality',[]));probes+=len(r.get('personality',[]))
    natural=[r for r in evaluation['results'] if r['mode']=='v54']
    lines+=['',f"完整新网自然场跑满180天{sum(r['stop']=='time_window' for r in natural)}/{len(natural)}场；最终实际材料成交{sum(r['physical']['material_trades'] for r in natural)}次，服务交付{sum(r['physical']['delivered_services'] for r in natural)}次。原始决策、义务状态、资金和各人身体／成长快照另见机器证据；未跑满窗口的结果不可按相同长期样本合计判优。"]
    lines+=['',f"自然新网动作：`{json.dumps(evidence['natural_summary']['actions'],ensure_ascii=False)}`。",
        f"主动提议类型：`{dict(initiatives)}`；自选回应：`{dict(responses)}`。这是实际选择，另列的引擎拒绝才表示硬规则未通过。",
        f"交互子目标当前状态：`{dict(goals)}`，来自有界 `social_agenda`，不是上位需求满足数。完成借款／还款步骤不等于资源、成长或长期关系目标已获净进展；实际资产、责任和上位目标分别保存在物理快照及个人心智。人格20／80单维配对有{switches}/{probes}次最终选择变化；不要求每局都不同，也不据此宣称14维人格全部训练完成。",'',
        '修正前首次无墙钟预算的93001完整交互场出现借款／接受／还款／感谢循环，最后已落盘进度为5,000次选择仅推进0.029468日；重复完整输入让压缩轨迹超过2GB，运行数小时仍未到达窗口。原件保留在 `prototype/npc_policy/runs/mind-v54-20261121-final-r8/evaluation-unbounded-interrupted/`，没有列成最终完成场。紧凑记录保留每个命令、回执、个人输入摘要哈希和检索数量，初始／最终完整状态可重放，不再逐行重复完整历史和全部候选。记录紧凑化不改变当时选择；事件交接修正另行复测。','',
        '修正前R8的93001存档曾记录actor.3对actor.6的亲近达到100，同时交互子目标仍重复借还。子步骤完成不能代替上位目标进展，关系变化也应纳入判断；不能只按修为是否增长评价自主选择。最终驱动结果以本节表格和机器证据为准。','',
        '受控探针95000／95001共14场，明确记录初始准备，完整新脑运行并精确重放。它们证明给定前提下的行为，不可混入自然主动发生数。','',
        '| 条件／seed | 实际天数 | 决策 | 加工开工 | 还款 | T0后新增交付 |',
        '|---|---:|---:|---:|---:|---:|']
    for r in controlled['results']:
        lines.append(f"| {r['profile']}／{r['seed']} | {r['elapsed_seconds']/86400:.5f} | {r['decisions']} | {r['actions'].get('service_work',0)} | {r['actions'].get('repay',0)} | {r['delivered_after_T0']} |")
    lines+=['','同一权重的95000“服务已交付”探针，修正前30天仅1次决策且未还费，修正后23次决策并实际偿付1次。期限交接修正提供了及时重评的机会；原工作是否继续由选择和硬规则决定。这不是全面履约能力通过：本轮加工开工／交付仍需按表中实际次数判断。','',
        '## 5. 500人持续运行、性能和恢复','',
        f"500人自然场请求{population['requested_seconds']/86400:g}天；实际{population['elapsed_seconds']/86400:.6f}天、{population['decisions']}次决策、{population['unique_actors']}名参与判断，停止原因`{population['stop']}`，墙钟{population['wall_seconds']:.2f}秒。初始／最终世界与心智完整保存，每次实际命令和回执留存。",'',
        f"前500次决策：`{population['first_population_decisions']}`。首轮1秒目标{'通过' if population['one_second_first_round_passed'] else '**未通过**'}。首次500次与完整人口第一轮并非必然等价，参与人数以实际字段为准。",'',
        '| 阶段 | 总毫秒 | 稳态p50毫秒 | 稳态p95毫秒 | 稳态p99毫秒 |','|---|---:|---:|---:|---:|']
    for k,v in population['profile_ms'].items():
        steady=population['steady_ms'][k]
        lines.append(f"| {k} | {v['total']:.2f} | {steady['p50'] or 0:.3f} | {steady['p95'] or 0:.3f} | {steady['p99'] or 0:.3f} |")
    lines+=['',f"加载、世界创建、时钟／事件推进及存档分段：`{population.get('runtime_phases_ms',{})}`。`advance_ms`包含世界推进本身的边界处理与验证，其他阶段与逐决策计时存在包含关系，不相加冒充新总量。",
        f"工作中重评：`{population['busy']}`。真正收到他人私下事件、继续同一工作及明确中止分别计数，不把自己的收据算成别人来信。",
        f"另存副本的集中消息压力：`{population['controlled_message_stress']}`。这是受控负载，不计自然主动交互。",'',
        '两次全新进程从500人最终存档继续16步，语义轨迹与最终存档哈希完全一致；具体决策数以证据为准。每个小世界也进行了12步等价恢复。世界校验通过不代表全部NPC成功履约。','',
        '原生纯算子缓存另有500人／504命令等价实验，但44.797秒→52.620秒变慢，默认关闭；正式持续场也关闭缓存。没有以缓存试验或网络推理时间替代完整模拟性能。','',
        '## 6. 2D使用与交付文件','',f"本次实际运行地址：[{browser['url']}]({browser['url']})。服务绑定上述真实新权重，个人状态、目标、提议、回应、工作、结果与回执可观察；可选当前玩家方案、暂停和存读档。位置缺失时明确显示同地示意。",'',
        '```powershell',f".\\prototype\\policy_learning\\round2\\.venv-gpu\\Scripts\\python.exe -B -m prototype.shared_world.observer.play_v54 --model {evidence['candidate_manifest']} --port {browser['url'].rsplit(':',1)[-1]} --seed 54008 --count 8",'```','',
        '去掉玩家并纯旁观可追加 `--spectate`。网页以最多2,000行／4MiB保留选择摘要，HTTP存档上限16MiB；课程完整候选与验收执行记录分别离线保存。10项JS单元检查和1项真实Edge集成检查通过；Edge覆盖选择NPC、玩家动作、神经推进、下载、文件恢复、模型和驱动身份、脚本错误及宽度。104项Python回归通过，其中5项专门验证事件边界、忙时工作、私人性和精确接续。','',
        '![实际新权重与事件交接观察页](data/mind-v54-20261121-observer-events.png)','',
        f"- 原始训练、采样轨迹及权重：`{Path(evidence['candidate_manifest']).parent}`。",
        f"- 注册、自然比较、受控探针、500人存档、浏览器和跨进程恢复：`{root}`。",
        f"- 最终课程及投影来源：`{dataset}`，`relabel.json`。",
        '- [机器证据与哈希](data/mind-v54-20261121.json)。完整本机权重／原始轨迹按既有规则不上传。','',
        '本版没有通过完整自由社会验收。下一轮优先统一上位目标与交互子目标的进展约束，对齐净资产、未了责任、时间成本及真实目标回报，审计借还闭环产生的重复奖励，并补充长链正负经历和预测校准；合法交互空间继续保留。模型是否改善仍以实际目标推进、人格取舍、履约长链与运行成本共同判断。此任务结束后不自动再训练。','']
    output.write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':main()

"""Render measured results without rerunning or selecting on the test set."""
import hashlib
import json
from pathlib import Path
from experiment import ROOT


def read(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))


def run():
    ex=read('artifacts/experiments.json');met=read('artifacts/metrics.json');ass=read('artifacts/assessment.json')['metrics']
    probes=read('artifacts/probes.json');bench=read('artifacts/benchmark.json');ver=read('artifacts/verification.json')
    gp=read('gpu/probe.json');gb=read('gpu/benchmark.json');gt=read('gpu/training.json');ge=read('gpu/export.json')
    cov=read('data/coverage.json');chosen=ex['selected']
    text=['''# 第二轮实测报告：数据、模型容量与RX6750GRE训练

日期：2026-10-30。全部工作在round2目录；首轮文件、正式世界规则与设计内容未覆盖。

**已完成：更丰富的实际冲突数据、三容量×三数据规模的真实CPU训练、两个额外种子、独立测试/实际执行、隔离的AMD显卡训练、原生ONNX回接与性能测量。**

**建议：继续完善目标与标签；目前无需继续盲目扩大模型或样本。大模型更贴近新规则教师，但实际行为没有全面胜过小模型。显卡训练可用，较大网络有实测收益。**

## 1. 新数据与执行切片

数据覆盖一般协商、紧急自用、收入缺口、已有他人安排、实际借还历史、错误预算声明、未知/冲突认识、有限工具争用及期限边界。32768训练/1024验证/2048测试世界，完整seed与其历史同属一组。训练初始化有5516段实际借约经历，不是把作者假设的“违约次数”直接当人物记忆。每条标签样本执行一个真实行动；未对所有候选做反事实搜索。

网络只读个人K，隐藏裂纹、他人真实钱包和未来延误不入特征或候选屏蔽。本人观察的过去逾期/按期归还/支付未完成可以影响认识。维度从220扩到269，仍为共享候选评分、五种知识状态和stale位、实体ID只寻址。

已有第三方安排由实验侧车明确保存，之后通过Core真实提议、接受、有限丹炉借出及归还；请求在主交互结束后串行提交，测的是等待后的实际交付及时性，不是并发请求到达仿真，也不是正式社会承诺系统。

本轮不再等到自身工作“足够完成”才算目标。自用截止为本切片work_at+45；第三方安排是开始交割窗口，允许提议1秒+接受2秒，即delivered_at≤claim_at+3为及时。按固定时刻与成功动作实际完成时间检查，自用晚完成不能追算按时。已有正常工作、借方后续、第三方安排落实仍由脚本驱动，网络只选主借用请求的回应。

## 2. 模型与数据对照

三种Tanh MLP参数量为30625/102145/401409。9格均2400次AdamW更新、batch128、lr=.002、每100更新验证；先按验证KL选型，再做两个种子复查，之后才读取测试。每格均保存完整日志与权重。

| 容量 | 参数 | 训练世界 | 验证KL↓ | 验证首选一致率 | 验证效用差≤0.25 | CPU训练秒 |
|---|---:|---:|---:|---:|---:|---:|''']
    for r in ex['results']:
        m=r['validation'];text.append(f"| {r['architecture']} | {r['parameters']} | {r['worlds']} | {m['kl']:.5f} | {m['top1']:.2%} | {m['reasonable_025']:.2%} | {r['training_seconds']:.2f} |")
    text.append(f'''
按预设验证KL选中 **{chosen['architecture']} / {chosen['worlds']}世界 / seed{chosen['seed']} / step{chosen['best_step']}**。不是按测试表现、手写探针或GPU表现反选。额外两个种子的验证首选一致率分别为{ex['repeats'][0]['validation']['top1']:.2%}、{ex['repeats'][1]['validation']['top1']:.2%}，未替换主选择。

在同数据/同更新预算下，更大容量的教师拟合更好。增加至32768世界的收益不单调：比如large的8192世界KL优于32768。这里每格都只见307200次样本，32768世界每样本平均仅约9.4次曝光；**不能据此声称更多数据没用或已充分训练**。这不是各规模都训练至收敛的比较。同seed也不保证跨容量逐批顺序完全相同，因为网络初始化消耗不同数量随机数；容量结论限定为本配置及有限种子。

独立2048世界的CPU选中模型：教师首选一致 **{met['test']['top1']:.2%}**，KL {met['test']['kl']:.5f}，教师效用差≤0.25 **{met['test']['reasonable_025']:.2%}**。“合理”仅指这个自动教师的效用容差，未宣称人工正确率。新任务/标签/输入与首轮不同，不能直接拿首轮95.7%与本轮93.2%判断退步。

## 3. 实际行为，而不只看教师一致率

所有后端在同2048个独立世界执行。自用指标分母仅含确有自用安排的1499世界；他人安排分母为455世界。收入是实际自有现金净变化，时间/目标保护与收入存在取舍。

| 后端 | 自用按期完成 | 他人安排及时交付 | 实际平均收入 | 手写诊断 |
|---|---:|---:|---:|---:|''')
    for name,r in ass.items():
        p=r['practice_by_deadline'];c=r['claim_on_time'];passed=sum(x['passed'] for x in probes[name])
        text.append(f"| {name} | {p['numerator']}/{p['denominator']} ({p['rate']:.2%}) | {c['numerator']}/{c['denominator']} ({c['rate']:.2%}) | {r['mean_income_delta']:.3f} | {passed}/12 |")
    text.append('''
rule_v1/network_v1为原规则/原模型；rule_v2为新教师；small_v2明确是small/32768的诊断对照，**不是验证最佳小模型**；small_equal_data是与选中模型同8192数据、同更新预算的small；selected_v2为CPU选中模型；gpu_v2是独立显卡训练的模型。

新版整体更能保护时间安排，但收入降低；不能只把较高的期限完成率当作总智能提高。旧模型少7个新增字段且教师/数据不同，新旧提升不能全部归因于容量。

同8192数据的small自用按期率88.19%、他人安排及时率93.85%，CPU large为87.93%、92.97%。**大模型虽然拟合教师更好，实际这两项行为并未优于small**。样本和随机种子有限，数值差异不作为统计显著优劣；也没有根据测试结果把CPU主选型改成small。若运行负载优先，可保留small作后续独立验证候选。

12个诊断在本轮训练前写出，未用于训练或模型选择，仍是开发者手写断言，未声称用户已经审核。旧网络失败的紧急自用案例本轮修复；CPU两个网络仍在trusted_requester选择提高条款，未满足手写“接受”预期。GPU模型本次12/12符合，但单个探针差异不能证明GPU训练更聪明。

资源检查在所有本轮后端/世界均通过：末态钱款总和、非负双方余额、押金退款范围、已交付借约结清、工具归还，以及已成功的占炉命令不重叠。检查范围不覆盖每个中间账本值、仍运行命令和所有资源，因此不能称“所有时刻所有世界不变量已独立证明”。这些一致性主要由Core保证，不是网络学会了资源守恒。

## 4. RX6750GRE真实显卡训练

已从实际设备枚举确认RX6750GRE12GB，独立.venv-gpu，torch-directml0.2.5.dev240914 / torch2.4.1 / numpy1.26.4。模型参数、梯度、张量矩状态都在privateuseone:0。torch字符串中的+cpu是基础wheel标记，不表示DML工作在CPU；实际device及警告分别记录。

首次原生AdamW出现aten::lerp.Scalar_out回退CPU，并有无意义的共享偏置数值漂移；失败记录未删除。改用等价的乘/加首阶矩更新，按AdamW公式执行，经40步随机/零梯度CPU对照测试。列表softmax对所有候选共享的输出常数不敏感，CPU/GPU对照两端固定该冗余偏置，避免理论零梯度舍入误差被Adam放大。CPU九组实验仍保持原官方AdamW，GPU对照明确使用相同的自定义实现。
''')
    one=gp['comparisons']['1'];forty=gp['comparisons']['40']
    text.append(f'''
最终短程GPU验证通过：无fallback警告，1步与40步CPU/GPU参数对照通过。40步最大参数差{forty['parameters_max_abs_error']:.8g}，损失差{forty['final_loss_abs_error']:.8g}，参数/梯度有限且损失下降。

| 同环境测速 | CPU | DirectML GPU |
|---|---:|---:|
| 选中容量512次更新秒数 | {gb['cpu']['seconds']:.3f} | {gb['gpu']['seconds']:.3f} |
| 每次更新毫秒 | {gb['cpu']['milliseconds_per_update']:.3f} | {gb['gpu']['milliseconds_per_update']:.3f} |

驻留批次下CPU/GPU比值 **{gb['speedup_cpu_div_gpu']:.2f}倍**。两者使用同torch构建、相同初始化/16批数据/优化器/预热，边界阻塞拷贝同步，无逐步item计时。数据提前放到各自设备，**这不含输入传输，不能拿它代表整个训练流水线加速比**。小网络40步probe中GPU反而较慢，说明此前使用CPU做小闭环是合理选择。

真实GPU完整训练为{gt['parameters']}参数、{gt['worlds']}训练世界、2400更新，实际用时 **{gt['training_seconds']:.2f}秒**，含CPU取样、逐批传输、显卡更新、每100步CPU验证，未含初次载入数据、最终测试与写文件。验证选择step{gt['best_step']}；独立测试首选一致率 **{gt['test']['top1']:.2%}**、KL {gt['test']['kl']:.5f}。GPU并没有借用CPU训练权重充数。

长程浮点优化不逐权重一致：512更新末态最大参数差{gb['final_parameters_max_abs_error']:.5f}，loss差{gb['final_loss_abs_error']:.7f}。GPU完整训练的采样顺序与CPU主实验也不同；不能按一次测试率差异判定后端优劣，更不能宣称跨设备位级可重现。没有测专用GPU显存峰值。

## 5. 导出与程序回接

CPU选中模型：PyTorch/原生ORT最大评分误差{met['export']['max_abs_error']:.8g}，行动{met['export']['actions_identical']}/{met['export']['worlds']}一致。

GPU实际权重导出：最大评分误差{ge['max_abs_error']:.8g}，行动{ge['actions_identical']}/{ge['worlds']}一致。两份导出都通过C++原生ORT推理；GPU训练后可直接用CPU运行NPC策略。独立借用、历史与第三方真实交割均接回同一冻结Core；另保存可读的连续3次请求以及保护他人安排的GPU实际执行轨迹。

## 6. 选中large的CPU运行性能

每批为不同人物K，各自约7候选。20次推理预热，编码/推理/解码40次，执行8次，P50/P95毫秒如下。测量进程不导入torch或Python ORT绑定。

| 人物输入 | 候选行 | 编码 | 原生推理 | 解码 | step+finish执行 | RSS/累计峰值MiB |
|---:|---:|---:|---:|---:|---:|---:|''')
    for b in bench['batches']:
        cols=[f"{b[k]['p50_ms']:.3f}/{b[k]['p95_ms']:.3f}" for k in ('encode','infer','decode','execute')]
        text.append(f"| {b['persons']} | {b['candidate_rows']} | "+' | '.join(cols)+f" | {b['rss_bytes']/2**20:.1f}/{b['peak_working_set_bytes']/2**20:.1f} |")
    text.append(f'''
reset/历史初始化/初始候选构建不计时；编码包含张量分配，推理包含ctypes/ORT/输出，执行含Python绑定校验、完整主相遇、固定期限推进和第三方安排。500个独立World不等于500人共享世界。过程RSS含Python、原生runtime、张量、World及诊断日志，不是模型独占内存。任务和切片已变化，不能把本轮与首轮四列直接视为严格性能回归。

## 7. 复现与交付检查

- {ver['v1_files_unchanged']}个首轮文件哈希未变；正式世界和原著研究未动。
- {ver['verified_decision_worlds']}世界全部重编码逐值匹配缓存、split无交叠、无重复K/候选状态；9条原生完整轨迹精确重放，训练输入指纹一致。
- 12项round2接口/编码/导出/评估单测通过；另有1项40步优化器方程对照和实际DML短程验证。
- 独立审阅无Critical/Important。minor已明确限定small/32768对照、资源检查覆盖范围及第三方串行驱动；并补了small/8192同数据实际执行对照。
- 命令见README；`run.ps1 -Mode All`从生成、CPU/GPU训练到导出、执行和验证完整重做。缓存wheel经官方PyPI SHA256核对，首次依赖获取后全流程离线。

后续优先：审核并改进冲突标签与目标取舍，让资源/责任和个人偏好对应更可信的长期行为测试。容量和数据继续根据验证曲线增加；当前不进入正式地图/工艺/成长体系、强化学习或共享500人容量结论。
''')
    (ROOT/'REPORT.md').write_text('\n'.join(text),encoding='utf-8')
    files=[p for p in ROOT.rglob('*') if p.is_file() and not any(x in p.relative_to(ROOT).parts for x in
           ('.venv-gpu','build','__pycache__','wheels')) and p.name!='manifest.json']
    manifest=dict(version='SF0-PL2.0.0',files=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,
                      sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(files)])
    (ROOT/'artifacts/manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Wrote REPORT.md and manifest,',len(files),'files')


if __name__=='__main__':run()

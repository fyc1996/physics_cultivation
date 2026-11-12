"""Build the experiment report from retained measurements, then hash deliverables."""
import hashlib
import json
from pathlib import Path
from policy import ROOT


def load(name):
    return json.loads((ROOT/'artifacts'/name).read_text(encoding='utf-8'))


def run():
    m, curve, rollout, b, q = [load(x) for x in
                             ('metrics.json','learning_curve.json','rollout_metrics.json','benchmark.json','qwen_comparison.json')]
    cfg, verify = load('config.json'), load('verification.json')
    probes = load('behavior_probes.json')
    parts = ['''# SF0-PL1 实测报告

日期：2026-10-30。实验目录独立于正式内容工作；冻结源规则、编码、数据、权重、执行轨迹及分段基准均已保留。

**结论：实现闭环与实际训练成功；学到了起步规则教师的候选偏好。部分行为诊断有效，仍有明确失败。没有证明复杂人物智能、长期规划或共享500人世界，未设定或宣称完整游戏性能达标。**

## 1. 实现与模型

数据来自原生适配器实际生成并执行的独立世界；没有读取设计JSON。个人视图只给自身与已收到的认识，hidden crack、他人实际余额及未来归还延误在独立执行调试文件。训练只读取K编码张量及规则软标签。

模型为共享候选MLP，220→96→48→1，Tanh，25,921参数；PyTorch CPU训练，ONNX导出，C++调用ONNX Runtime CPU执行。每个候选一行，候选变长、可逆序，不编码人物ID。详细字段和知识状态规范见README及artifacts/encoding.json。

冻结Core负责真实提议、同意、交割、消费、归还、退款与守恒；网络只选择借用回应。环境step推进一段相遇和脚本后续，拒绝/受阻后的停止、后续条款及个人工作恢复由脚本规定。完整个人认知与通用社会承诺尚未实现。

## 2. 数据划分与学习曲线

8192训练、512验证、768测试，按完整世界seed划分，一世界一条初始决定；连续执行另用128个400000起的新种子。验证用于选模，测试只在选模完成后打开。测试是同一生成器下的未见参数组合，不是未知规则或地图的泛化验证。

标签来源全部是rule_utility_v1，以温度0.7形成软标签；不是人工正确答案，也未使用Qwen标签或执行后真相反标。每条数据实际执行一个按标签抽样的候选，没有对每个候选执行反事实搜索。

| 训练世界数 | 验证KL↓ | 验证首选一致率 | 验证效用差≤0.25 | 训练秒数 |
|---:|---:|---:|---:|---:|''']
    for row in curve:
        v=row['validation']
        parts.append(f"| {row['train_worlds']} | {v['kl']:.6f} | {v['top1']:.2%} | {v['reasonable_025']:.2%} | {row['seconds']:.2f} |")
    t=m['test']; ex=m['export']
    parts.append(f'''
未训练初始化的验证首选一致率为{curve[0]['untrained_validation']['top1']:.2%}。学习曲线仍随样本和训练改善，本轮8192只是阶段预算，不代表数据已经足够。

最后模型采用{cfg['train_worlds']}世界、第{cfg['epoch']}轮。独立测试：KL **{t['kl']:.6f}**，教师首选一致率 **{t['top1']:.2%}**，教师效用差≤0.25为 **{t['reasonable_025']:.2%}**，平均效用损失{t['regret']:.6f}。这里“合理”仅是规则教师定义的容差，不能解释为人类判断准确率。

ONNX与PyTorch：{ex['worlds']}个测试世界全部重新计算，最大绝对评分误差 **{ex['max_abs_error']:.9g}**，首选 **{ex['identical_action_count']}/{ex['worlds']}**一致。1/16/64/500动态候选行的独立导出测试另有覆盖。

## 3. 连续回接与行为边界

| 后端 | 世界 | 决定 | 实际交付/结清 | 非拒绝但未交付 | 自用工作延后世界 | 借期逾期历史 | 资金/归属错误 |
|---|---:|---:|---:|---:|---:|---:|---:|''')
    for name,r in rollout.items():
        parts.append(f"| {name} | {r['worlds']} | {r['decisions']} | {r['delivered']}/{r['settled']} | {r['failed_deliveries']} | {r['own_schedule_delays']} | {r['observed_overdue']} | {r['conservation_errors']}/{r['custody_errors']} |")
    parts.append('''
逾期包含短借期仍需完成加工/研习、以及脚本真实延迟归还的后果；执行器不为模型自动改期限。所有已交付借约最终结清，责任及逾期历史没有因结清删除。资源流水明确列出原料消失、药粉生成/消耗、工具归属/状态及双方现金变化。

两后端个人工作最终完成都是102/128。这由已安排工作且工具无隐藏裂纹、以及驱动器等待归还后推进到足够完成的时间共同决定，**不证明网络保护了个人目标**。自用延后仍有20个网络世界；与规则21个的差异不足以证明质量提升。

每个世界最多三轮；无交付（包括合理拒绝）后驱动器结束该段交互。因此driver_stopped_after_no_delivery是驱动计数，不能宣称模型学会避开循环受阻。相同视图重复推理的零翻转只验证确定性，不证明变化情境中的稳定计划。当前没有自主改约、冷却或反复改主意的长期智能指标。

手写诊断结果（独立于训练样本，不是已获用户审核的标签）：

| 诊断 | 网络选择 | 断言结果 |
|---|---|---|''')
    for p in probes:
        c=p['candidates'][p['network_selected']]
        result='通过' if p['passed'] is True else '未通过' if p['passed'] is False else '仅观察，无通过断言'
        parts.append(f"| {p['name']} | {c['kind']}，租费{c['fee']}/押金{c['deposit']}/借期{c['duration']} | {result} |")
    parts.append('''
目标对照出现accept/decline差异；仅修改隐藏裂纹或他人余额时评分和行动完全相同，实际结算可以不同。关系对照虽然评分变化，两例都选择同一反建议，本轮**没有证明关系改变了行动**。

urgent_self_work预期拒绝但规则和网络均提出4/14/60反建议。该人物仍有较高收入目标，教师允许收入压过紧急自用；保留为基线与模型共同的失败诊断，没有调整标签掩盖此例。更强人格取舍需要重新设计和审核教师，并在新的保留测试上验证。

## 4. 相同输入的规则 / Qwen / 专用网络

Qwen沿用本机Qwen3-4B Q4_K_M、llama-server Vulkan。新的比较接口向三者提供同一K语义和可执行候选；不是用旧候选过滤器给某个后端减少难题。Qwen没有收到规则效用公式或标签。报告教师一致率自然有利于模仿该教师的网络，不能据此推断一般人物智能谁更强。

| 后端 | 同32世界有效决定 | 教师首选一致 | 效用差≤0.25 | 实际结清借约 | 最终完成自用 | 资金错误 |
|---|---:|---:|---:|---:|---:|---:|''')
    for name,r in q['summary'].items():
        parts.append(f"| {name} | {r['valid']}/{r['worlds']} | {r['teacher_top1']}/{r['worlds']} | {r['reasonable_025']}/{r['worlds']} | {r['settled']} | {r['own_goal_complete']} | {r['conservation_errors']} |")
    parts.append('''
另有8个相同种子世界的三后端连续轨迹、8个手写探针。共56次直连请求、8次PowerShell复测，原始prompt/响应/usage/timings和服务端日志保留于qwen_requests。技术失败0次，未用规则回退冒充Qwen。

| 调用方式 | 请求数 | 客户端P50/P95 ms | 服务端prompt中位ms | 服务端生成中位ms | 客户端减两段计算中位ms | 缓存token中位 |
|---|---:|---:|---:|---:|---:|---:|''')
    for name,r in q['latency'].items():
        parts.append(f"| {name} | {r['requests']} | {r['client_p50_ms']:.2f}/{r['client_p95_ms']:.2f} | {r['server_prompt_median_ms']:.2f} | {r['server_generation_median_ms']:.2f} | {r['client_minus_server_compute_median_ms']:.2f} | {r['cached_tokens_median']:.0f} |")
    parts.append('''
PS复测紧跟同一prompt的直连请求，提示缓存命中更多，样本量/组成也不同。**不能用两组端到端中位数判断PS更快，或相减计算桥接成本**。逐请求扣除服务器prompt+generation的残差另列，其中仍含序列化、HTTP及服务调度等开销；不是纯进程启动的精密剖析。PS采用与旧原型相同的逐次启动模式，但使用本次同语义payload，不是旧UI整体计时。

Qwen决策完成后，为补齐新的资源诊断字段，原始选择曾离线重放一次；断言决定前K及执行后K完全相同，原模型响应与耗时未覆盖或伪造。

## 5. 分段CPU性能

设备按用户报告为Ryzen 5 7500F、RX 6750 GRE 12GB；推理/训练均CPU，只有Qwen对照使用Vulkan。机器环境另存environment.json。MSVC /O2，原生ORT单线程；测量进程不导入torch或Python ORT绑定，仅定位wheel并由C++载入onnxruntime.dll。

每批是不同人物视图、各自候选，每人约7个候选；20次推理预热，编码/推理/解码60次、执行8次。下表为整批P50/P95毫秒：

| 人物输入 | 候选行 | 编码 | 原生推理 | 解码 | 执行 | 测后RSS MiB / 进程峰值MiB |
|---:|---:|---:|---:|---:|---:|---:|''')
    for r in b['batches']:
        cols=[f"{r[k]['p50_ms']:.3f}/{r[k]['p95_ms']:.3f}" for k in ('encode','infer','decode','execute')]
        parts.append(f"| {r['persons']} | {r['candidate_rows']} | "+' | '.join(cols)+f" | {r['rss_after_bytes']/2**20:.1f}/{r['process_peak_working_set_bytes']/2**20:.1f} |")
    parts.append(f'''
进程载入runtime前RSS {b['rss_before_runtime_bytes']/2**20:.1f} MiB，载入后{b['rss_after_runtime_bytes']/2**20:.1f} MiB。峰值为进程累计工作集，包含Python、原生runtime、张量、独立World与诊断日志；不是模型独占内存。模型ONNX文件{(ROOT/'artifacts/scorer.onnx').stat().st_size:,}字节，PT权重{(ROOT/'artifacts/scorer.pt').stat().st_size:,}字节。

编码包括K特征派生与numpy张量分配；推理包括ctypes/原生ORT/输出分配；解码选择绑定候选。执行包括Python候选校验、C++完整相遇、脚本后续及K反馈；每轮重置不计时。reset/投影/初始候选构建未计入编码栏。因此四列不是完整游戏帧时间，也未测500人共享世界的竞争、调度或渲染。

当前显著瓶颈是Python编码与相遇执行，不是这个小MLP。曾去除候选派生中的无用深复制，编码值不变，完整数据缓存已核对；旧版测量仅作诊断留存，不能视为严格受控前后性能实验。未把任何编码成本隐藏为网络加速。

## 6. 验证、复现和剩余工作

- 新增9/9接口/编码/导出测试通过；旧交互原型31+15+11+4=61项回归通过，源文件未修改。
- {verify['verified_worlds']}个样本全部重编码与缓存逐值一致，seed组无交叠，无重复个人状态；冻结5文件哈希验证。
- 三个split各首/中/尾共9条真实轨迹精确重放，资源流水完全相同；原生32例候选逆序评分一致。
- 训练随机种子、完整划分、权重、编码、训练输入张量哈希、依赖锁和训练日志均保留；冻结原型规则不随正式设计变化。
- 完整命令见README；`run.ps1 -Mode All`可以离线重做主闭环，`run_qwen.ps1`复做本地大模型对照。没有改动文学研究、W1—W3或地图→资源工艺→联合校准顺序，没有提交/覆盖用户原有修改。

独立审阅未发现Critical问题；三项Important均通过更正指标口径处理：停止由驱动器负责、最终目标完成受脚本保证、失败/未断言的探针如实保留。Minor项Qwen缓存不匹配已披露，未追加全量匹配缓存的性能实验。

剩余：更可信且经人工审核的冲突偏好标签、受阻后自主更新认识与重规划、真实第三方承诺、异步共享500人世界及其公平调度、长期行为目标与性能预算。当前阶段停留在冻结小切片的规则模仿验证，不进入强化学习或正式成长系统。
''')
    (ROOT/'REPORT.md').write_text('\n'.join(parts),encoding='utf-8')
    paths=[p for directory in ('artifacts','data','frozen','vendor/ort') for p in (ROOT/directory).rglob('*')
           if p.is_file() and p.name != 'manifest.json' and not p.name.endswith('.bak')]
    paths += [p for p in ROOT.iterdir() if p.is_file()]
    manifest={'experiment':'SF0-PL1.0.0','files':[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,
                       sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(set(paths))]}
    (ROOT/'artifacts/manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Wrote REPORT.md and manifest.json')


if __name__ == '__main__':
    run()

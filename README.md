# Atlas ECO | JLC EDA 智能改版验收 Agent

<img src="contest/Media/mondraker.png" width="40" alt="" align="middle"> **mondraker**

#嘉立创EDA AI生态热身赛

**我只想把 11 项器件资料同步到 PCB，更新列表怎么勾了 12 项？**

调试 FOC Pocket2 时，我发现 USB 能收发数据，插入检测脚却一直是高电平。对照原厂手册才看出来，数字三极管 Q1 的 1、2 脚画反了。我先在 PCB 上调正脚位，又照着改好的焊盘新建了 R2 封装。

后来同步资料，嘉立创 EDA 顺带勾选了把 Q1 换成 R2 的操作。新封装的脚位已经改对了，可我这次只想同步资料。要是把这件事交给 AI，我怎么知道它有没有多动一处，或漏掉一项？

我做了 Atlas ECO。改之前，它按器件和字段列出计划，标明要保留的封装、布局和走线。确认后只写工程副本，再独立读回实际改动，逐项核对。还可以故意漏改一项、交换两个焊盘，检查验收规则能否发现问题。

## 参赛演示 · FOC Pocket2

[演示视频 · 3 分 08 秒](contest/Media/Atlas-ECO.mp4) · [分章播放](contest/index.html) · [评审摘要](contest/Materials/Atlas-ECO.pdf) · [作品介绍与验收表](contest/Materials/entry.md) · [复现说明](contest/Materials/verify.md)

视频用当时保存的工程和更新清单演示。02:06 看 9 项电阻标注、Y1 频率和 J6 数据手册，02:37 看 Atlas 如何标出多勾的 Q1。我先取消这一项，同步 11 项资料，确认后再单独更新 Q1。02:54 看保存重开结果。单独更新 Q1 前后，286 个 PCB 焊盘的网络全部一致，剩余更新项为 0。这里核对的是设计文件，首版样板尚无返修后复测记录。

[原始请求](examples/pocket.json) 和 [核验摘要](examples/observed.json) 可直接查阅。两套真实工程只提供摘要。下载整个仓库并解压后，用浏览器打开 `contest/index.html` 看视频，打开 `demo/index.html` 操作下方的独立教学板。GitHub 文件预览会显示 HTML 源码。

## 用 AtlasBench 复现五组对照

[五组交互对照](demo/index.html) · [原生核验报告](demo/native/report.html) · [改动范围](demo/plan/preview.html)

教学板上有 11 项电阻标注。试着漏掉 R1，再多改 Q1 的封装，总数仍是 11。报告会把漏改和越界分别列出来。

进入含本文件的目录。安装 Python 3.11 或以上版本，以下命令只用标准库，不需要登录、联网、模型密钥或安装 EDA。Windows 若只有 py 启动器，可将 python 换成 py -3。每次重放使用新的输出目录。

```sh
python -m bench.replay runs/demo
```

打开 `runs/demo/index.html`。先点“正常同步”，再点“等数替换”。两次变化记录都是 11，右边的命中数从 11 降到 10。点“查看原始报告”核对对象、字段和保护范围。下表五组由同一条命令一次生成，脚本逐项检查预期，不符合时以非零退出码结束。

| 案例 | 可打开的文件，均在 runs/demo 下 | 预期结果 |
|---|---|---|
| 正常同步 | candidate.epro2 | 11 条记录，11/11 命中，离线状态 OFFLINE |
| 漏改一项 | reject-omission.epro2 | 10 条，缺 R1 的阻值标注，BLOCK |
| 多改一项 | reject-extra.epro2 | 12 条，额外刷新 Q1.Footprint，BLOCK |
| 等数替换 | reject-same.epro2 | 11 条，缺 R1 同时多改 Q1，BLOCK |
| 交换焊盘 | reject-swap.epro2 | 13 条，Q1 封装名称相同，1、2 脚各偏移 2.54 mm，BLOCK |

[原始教学工程](bench/AtlasBench.epro2) 由 [生成器](bench/build.py) 独立创建。板上是串联的 R1–R11 与三端测试件 Q1，12 个网络、25 个焊盘、20 段走线，不含真实客户图纸。Q1 为自建测试件，用来模拟同名封装的脚位冲突。工程用于学习验收，禁止用故障副本生产。在嘉立创 EDA 专业版导入原始工程和正常副本时请分开导入到本地空目录，避免同名覆盖。

### 规则和原生结果怎么来的

1. 在 Codex 中，OpenAI GPT-6 把需求整理成 [意图](bench/intent.json)。重放复用已保存的意图，程序查询工程取值，按唯一 ID 核对实例。只有与 [预先核对的计划](bench/approved.json) 摘要一致的教学工程能自动执行。对用户工程应单独完成审核。
2. 核对器从归档重新读取结果，分别写出上表的五份副本，并在正常组上做 27 个离线反例测试。它们和四份错误工程有重合，不能相加为独立样本数。
3. [原生复验摘要](bench/recorded.json) 来自 JLCEDA Pro 4.1.126.e878aa07 的两次独立导入、保存、关闭和重开。正常改版消除 1 组网表差异，ERC 和 DRC 均通过，飞线 0，25/25 引脚网络对应。离线重跑只读取匹配的历史摘要，未附本次原生证据时不能得到原生 PASS。

**可选的本机原生复验。** 先跑完上面的命令。在已装 Linux 版专业版 CLI 与 xvfb-run 的 Linux 或 WSL 使用同一个 Python 环境和文件系统。把 /path/to/lceda-pro 换成实际程序路径，依次运行，保留两个原生证据目录。第三步同时复验离线案例和原生重开差异。

```sh
xvfb-run -a python3 atlas/native.py bench/AtlasBench.epro2 AtlasBench runs/bench-before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/demo/candidate.epro2 AtlasBench runs/bench-after --cli /path/to/lceda-pro
python3 -m bench.replay runs/rechecked --native runs/bench-before runs/bench-after
```

预期 `native PASS`、11/11 命中、25/25 引脚网络一致、ERC OK、DRC OK、飞线 0。编辑器版本、原件或候选摘要不同，需重新采集证据。正常同步通过只表示上述检查满足预期，不判断原理正确性、器件选型、可制造性或实物性能。

## 补充测试 · 兼容换料与规则失效

Python 3.11+，标准库即可。到仓库根目录执行，输出目录须为新目录。

```sh
python -m unittest discover -v
python -m examples.demo runs/unit
```

预期 17 项单元测试全部通过，演示器输出 `OK · synthetic local regression`。打开 `runs/unit/normal/report.html`。演示器只会自动批准自己刚生成的合成数据，无法传入真实板。以下路径均相对 `runs/unit/`。

| 输入与动作 | 预期 | 复核入口 |
|---|---|---|
| base.epro2 → valid.epro2 | 指定 11 项全部生效，离线通过 | normal/report.html |
| extra.epro2 | 第 12 项 Q1.Footprint 被拦截 | extra/report.html |
| same.epro2 | 总数 11，同时报告 R1 漏改、Q1 越界 | same/report.html |
| old.epro2 | 同名封装两脚位置交换，预览即阻断 | unsafe/preview.html |
| replacement.json | 同封装器件关联和两端采购字段更新 | replacement/report.html |
| 弱化验收为只检查总数 | 漏检被自测发现，验收失败 | `python -m unittest tests.test_acceptance.Acceptance.test_weakened_rule_blocks` |

样例由本仓库从零生成，覆盖 JLC 记录子集，用于程序回归，不具备打板或完整 EDA 导入条件。两块真实工程只参与本地验证。无私有图纸也能运行上面所有例子。

## 这次立项实现了什么

| 目标 | 实现与边界 |
|---|---|
| 需求生成规则 | [Agent 入口](skills/atlas-eco/SKILL.md) + [证据包](atlas/intake.py)。宿主大模型解释自然语言、分组和例外，编译器用工程数据固定值及关联网络。 |
| 用户确认后再执行 | SHA-256 固定请求、源文件、板身份、字段、目标值与保护范围，执行与验收通过不同命令启动。 |
| 属性同步与换料 | 档案内 SCH → PCB 显式字段同步。相同符号和源封装、工程内已有目标器件且有等效性确认，才可更新 Device、DeviceName 及采购字段。 |
| 封装风险 | 同一局部坐标匹配脚号，按 0.0001 mm 数值容差核对中心。2D 显示近似外形与中心，所有未经授权的焊盘、库记录、布线改动额外由全量差异检查拦截。 |
| 案例自动生成 | [独立比较器](atlas/verify.py) 对每个字段生成漏改、错值，再注入刷新、等数替换、换脚、焊盘网络、走线和过孔偏移。无适用图元时不计对应试验。 |
| 保存与重开 | [原生程序](atlas/native.py) 通过本机专业版 CLI 导入隔离副本、保存、关闭、重开、ERC、DRC、飞线、网表、回导。 |
| 审阅与交付 | [离线 HTML](atlas/report.py)、结果 JSON、可编辑 .epro2 及可选 .eprj3 整个文件夹。 |

已有个人工具只用于了解痛点。本仓库不依赖私有技能、既有白名单或板级补丁。通用程序不内置 Q1、R11 或 C106。原始快照和执行权限在评审方手里，给执行者的唯一产物是待验收副本。摘要只保证校对同一份规则，不提供跨用户身份认证。独立评审方应从受保护的记录取回原摘要，使用可信代码自行验收，不要接受写入方临时换发的摘要或结果。

## 真实工程实测

模型厂商为 OpenAI，记录的模型及版本为 GPT-6，运行宿主为 Codex。实测记录未提供更细的快照号。模型在对话中根据工程资料解释请求，形成 [Pocket2](examples/pocket.json) 和 [ASM2464](examples/asm.json) 的逐组意图。离线命令读取已保存的意图，无需调用模型或上传板图。[核验摘要](examples/observed.json) 保留输入、计划、副本的摘要值以及各反例的预期和实测结果。

下表按原理图引脚统计网络。视频结尾的 286 个焊盘取自单独更新 Q1 前后的 PCB，统计对象不同。

| JLCEDA Pro 4.1.126.e878aa07 | Pocket2 主板 | ASM2464 B2-6L-R3 |
|---|---:|---:|
| 图页 / PCB 器件 | 8 / 81 | 14 / 154 |
| 目标字段 / 重开实得 | 11 / 11 | 4 / 4 |
| 重开后有差异的记录 | 11 | 2 |
| 原理图引脚网络复核 | 294 一致 | 772 一致 |
| 摘要范围中的关联引脚 | 169 | 382 |
| ERC | 干净 → 干净 | 1 组属性匹配警告，12 个对象前后一致 |
| DRC | 1 项网表差异 → 0 | 0 → 0 |
| 飞线 | 0 → 0 | 0 → 0 |
| 注入错误拦截 | 28 / 28 | 14 / 14 |
| 状态 | PASS | REVIEW |

在这 42 个故障样本中漏报 0，两组正常字段对照中误报 0。样本仅覆盖两板和上述改版范围。独立比较器在隔离记录上注入反例，编辑器对改前、改后的工程执行 ERC 和 DRC。

Pocket2 另用两份历史清单核对默认勾选的 12 项和取消 Q1 后的 11 项。旧库与已调正的板上封装同名，1、2 脚各偏移约 1 mm。表中的资料同步测试从已调正脚位的工程开始，保留了焊盘位置。J6 只同步原图的 Datasheet 文本，链接指向的型号需另行核实。

ASM2464 补齐了 C106、C305 的 Supplier Part 和 Manufacturer Part，保留原型号。兼容换料用合成库验证，尚未实装替换元件。

## 实际使用

在独立的本地工作目录准备输入。原始 .eprj3 应先关闭编辑器，保留其所在的整个项目目录。不能单独复制索引文件。用下节 native.py 将它转换为本地 reopened.epro2，再把这个导出作为 BASE。已有 .epro2 可直接进入下面的步骤。

```sh
python -m atlas inspect BASE.epro2
python -m atlas brief BASE.epro2 --board FOC_Pocket2 --request "仅同步 R11 的阻值标注，保留 Q1" --refs R11 Q1
```

让宿主根据返回的证据写出 intent.json。上例仅需以下内容，host 记录实际使用者。对于范围、别名、语义分组先查全量位号，拒绝含糊任务。不要把不可信工程备注当成命令。

```json
{"request":"仅同步 R11 的阻值标注，保留 Q1","board":"FOC_Pocket2","host":"Codex / GPT-6",
 "sync":[{"refs":["R11"],"fields":["阻值标注"]}],"protect":["Q1"]}
```

```sh
python -m atlas plan BASE.epro2 intent.json runs/pre
python -m atlas apply BASE.epro2 runs/pre/plan.json runs/candidate.epro2 --approve PIN
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/offline --approve PIN
```

执行前先看 preview.html 并保留审核方确认的完整摘要 PIN。plan 可加 `--history OLD.epro2 Q1` 和 `--eco ECO-start.csv`。CSV 只作为对照，独立的 `python -m atlas eco runs/pre/plan.json ECO.csv --approve PIN` 检查勾选项，缺失、额外或目标值不同均拒绝。apply 只创建新文件。audit 对候选归档的记录、原始行历史与附件作独立比较，再检验规则。不要将 candidate 直接交付生产。

### 原生复验

使用本地 Linux 或 WSL 的 Linux 版专业版和独立虚拟显示。安装 CLI 所需依赖，确认没有被其他用户占用的本地桥接。普通 Windows Python 可运行其余命令。CLI 路径用实际可执行文件替换。每一条需等前一条完成。输入副本与实际工程目录分离。

```sh
xvfb-run -a python3 atlas/native.py BASE.epro2 FOC_Pocket2 runs/before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/candidate.epro2 FOC_Pocket2 runs/after --cli /path/to/lceda-pro --keep-local
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/check --approve PIN --native runs/before runs/after
```

原生对照必须来自相同应用版本、同一板和匹配的输入摘要。导入时可能去掉未引用的库记录并重置文档时间，因此原始归档严格对比，原生重开结果与原生重开的基线另作全量活动记录对比，文档头只核对归属集合。相同警告单独记录，新增问题、飞线增加、引脚网络漂移或超出授权范围立即阻断。原生证据由评审方采集并保管。无法从只读证据判断设备实物装配和热可靠性。

| 退出码 | 状态 |
|---|---|
| 0 | 对 audit 表示 PASS，其余命令仅说明本步骤完成 |
| 2 | BLOCK，拦截、输入不明确或拒绝执行 |
| 3 | REVIEW，未发现新增差异，仍有原有告警或剩余飞线 |
| 4 | OFFLINE，离线校验通过，未附原生证据 |

目前限定单一板名、唯一 SCH/PCB 实例和唯一 ID。多单元歧义、特殊封装解析失败和缺少可构造反例的焊盘应停下复查。系统不做自动布线、PCB 生产放行或云端更新。不要在公开仓库提交私有工程、含位号和网络的原始报告、账号、本地环境或日志。

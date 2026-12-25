# Atlas ECO | JLC EDA 智能改版验收 Agent

**中文** · [English](README.en.md)　　[快速复现](#快速复现) · [双板实测](#双板实测) · [接入自己的工程](#接入自己的工程) · [许可与署名](#许可与署名)

把原理图的改动同步到 PCB 时，**该改的都改了吗？说好保留的地方，有没有跟着变？** Atlas ECO 把你的要求列成清单，按器件和字段核对工程副本，指出具体漏了哪一项、多改了哪一处。

[![Atlas ECO 演示封面，点击在 B 站观看 FOC Pocket2 的两轮更新](contest/Media/cover.png)](https://www.bilibili.com/video/BV1XCSgz4E1Q/)

**[在 B 站看演示 · 03:08](https://www.bilibili.com/video/BV1XCSgz4E1Q/)**　[下载 MP4](contest/Media/Atlas-ECO.mp4) · [离线分章播放](contest/index.html) · [两页摘要](contest/Materials/Atlas-ECO.pdf) · [目标验收表](contest/Materials/entry.md) · [复现说明](contest/Materials/verify.md)

<img src="contest/Media/mondraker.png" width="32" alt="mondraker 个人标志" align="middle"> **mondraker**　·　#嘉立创EDA AI生态热身赛

## 我只想同步 11 项资料，怎么勾了 12 项？

调试 FOC Pocket2 时，USB 能传数据，插入检测却一直没反应。我把首版制板文件和原厂手册放在一起看，才发现自己把 Q1 的 1、2 脚画反了。板上和库里错得一样，光拿这两份文件互相比，查不出这个问题。

我先调正 PCB 上的脚位，再照着它建了修订版封装 R2。后来有一次，我只想同步器件资料，更新清单里却连「Q1 换用 R2」也勾上了。**R2 的脚位是对的，换封装这件事却得单独确认。** ERC 和 DRC 都通过，也回答不了我这次到底同意改什么。

视频里用当时的工程和清单重放了这两轮更新。

| 时间 | 操作 | 核对结果 |
| --- | --- | --- |
| 02:06 | 列出要同步的资料 | 9 项电阻标注、Y1 频率、J6 数据手册链接，共 11 项 |
| 02:37 | 对照编辑器默认勾选的 12 项 | Atlas 单列 Q1 封装。取消这一项后，11 项资料全部匹配 |
| 02:54 | 单独确认 Q1 换用 R2，保存、关闭、重开 | 换封装前后 286 个 PCB 焊盘的网络一致，剩余更新项为 0 |

[查看原始请求](examples/pocket.json) · [查看工程核验摘要](examples/observed.json)。结论限于设计文件，首版样板的 USB 检测还需返修后复测。

## 快速复现

独立教学板 **AtlasBench** 上的任务是同步 11 个电阻标注。假如只改了 10 个，又动了测试件 Q1 的封装，总数仍是 11。用下面的命令试试，看看报告能不能同时找出漏改的 R1 和多改的 Q1。

下载并解压仓库，在根目录用 Python 3.11 或更高版本运行以下命令。重放只用标准库，无需联网、安装 EDA 或配置模型密钥。Windows 也可用 `py -3` 代替 `python`。每次指定一个新输出目录。

```sh
python -m bench.replay runs/demo
```

用浏览器打开 `runs/demo/index.html`，依次选「正常同步」和「等数替换」。两组都改了 11 条记录，命中数从 11 降到 10。点「查看原始报告」可查具体位号、字段和受保护的内容。

也可以直接打开仓库内的 [五组交互对照](demo/index.html)、[改动范围](demo/plan/preview.html) 和 [原生核验报告](demo/native/report.html)。HTML 需下载后在本地打开，GitHub 文件页显示源码。以下五组由同一条命令生成，任一结果与预期不符，程序都会以非零退出码结束。

| 案例 | 输出文件（位于 `runs/demo/`） | 预期结果 |
|---|---|---|
| 正常同步 | candidate.epro2 | 11 条记录，11/11 命中，离线状态 OFFLINE |
| 漏改一项 | reject-omission.epro2 | 10 条，缺 R1 的阻值标注，BLOCK |
| 多改一项 | reject-extra.epro2 | 12 条，额外刷新 Q1.Footprint，BLOCK |
| 等数替换 | reject-same.epro2 | 11 条，缺 R1 同时多改 Q1，BLOCK |
| 交换焊盘 | reject-swap.epro2 | 13 条，Q1 封装名称相同，1、2 脚各偏移 2.54 mm，BLOCK |

[原始教学工程](bench/AtlasBench.epro2) 由 [生成器](bench/build.py) 独立创建。板上是串联的 R1–R11 与三端测试件 Q1，共 12 个网络、25 个焊盘、20 段走线。Q1 用来模拟同名封装的脚位冲突。用嘉立创 EDA 专业版查看时，请将原件和正常副本分别导入不同的本地空目录，避免同名覆盖。**四份故障副本含有刻意引入的错误，请勿用于生产。**

### 怎样区分离线重放和原生复验

1. 在 Codex 中，OpenAI GPT-6 把需求整理成 [意图](bench/intent.json)。重放复用已保存的意图，程序查询工程取值，按唯一 ID 核对实例。只有与 [预先核对的计划](bench/approved.json) 摘要一致的教学工程会自动执行。自己的工程需要单独确认。
2. 核对器从归档重新读取结果，分别写出上表的五份副本，并在正常组上做 27 个离线反例测试。它们和四份错误工程有重合，不能相加为独立样本数。
3. [原生复验摘要](bench/recorded.json) 来自 JLCEDA Pro 4.1.126.e878aa07 的两次独立导入、保存、关闭和重开。正常改版消除 1 组网表差异，ERC 和 DRC 均通过，飞线 0，25/25 引脚网络对应。离线重跑只读取匹配的历史摘要，未附本次原生证据时不能得到原生 PASS。

**可选步骤 · 重新采集教学板的原生结果**

 先跑完上面的命令。在已装 Linux 版专业版 CLI 与 xvfb-run 的 Linux 或 WSL 使用同一个 Python 环境和文件系统。把 /path/to/lceda-pro 换成实际程序路径，依次运行，保留两个原生证据目录。第三步同时复验离线案例和原生重开差异。

```sh
xvfb-run -a python3 atlas/native.py bench/AtlasBench.epro2 AtlasBench runs/bench-before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/demo/candidate.epro2 AtlasBench runs/bench-after --cli /path/to/lceda-pro
python3 -m bench.replay runs/rechecked --native runs/bench-before runs/bench-after
```

预期 `native PASS`、11/11 命中、25/25 引脚网络一致、ERC OK、DRC OK、飞线 0。编辑器版本、原件或候选摘要不同，需重新采集证据。正常同步通过只表示上述检查满足预期，不判断原理正确性、器件选型、可制造性或实物性能。

## 双板实测

在 Codex 中用 OpenAI GPT-6 解读工程需求，分别生成 [Pocket2](examples/pocket.json) 和 [ASM2464](examples/asm.json) 的逐组意图。离线命令读取已保存的意图，无需调用模型或上传板图。[核验摘要](examples/observed.json) 保留输入、计划、副本的摘要值以及各反例的预期和实测结果。

下表按原理图引脚统计网络。视频结尾的 286 个焊盘取自单独更新 Q1 前后的 PCB，统计对象不同。

| JLCEDA Pro 4.1.126.e878aa07 | Pocket2 主板 | ASM2464 B2-6L-R3 |
|---|---:|---:|
| 图页 / PCB 器件 | 8 / 81 | 14 / 154 |
| 目标字段 / 重开后匹配 | 11 / 11 | 4 / 4 |
| 重开后有差异的记录 | 11 | 2 |
| 原理图引脚网络复核 | 294 一致 | 772 一致 |
| 摘要范围中的关联引脚 | 169 | 382 |
| ERC | 通过 → 通过 | 1 组属性匹配警告，12 个对象前后一致 |
| DRC | 1 项网表差异 → 0 | 0 → 0 |
| 飞线 | 0 → 0 | 0 → 0 |
| 注入错误拦截 | 28 / 28 | 14 / 14 |
| 状态 | PASS | REVIEW |

在两套工程的离线副本中注入 42 个错误，Atlas 全部拦截，两组正常字段对照均未误拦。表中的 ERC、DRC 来自编辑器对改前、改后工程的检查。两类结果分开统计。

Pocket2 另用两份历史清单核对默认勾选的 12 项和取消 Q1 后的 11 项。旧库与已调正的板上封装同名，1、2 脚各偏移约 1 mm。表中的资料同步测试从已调正脚位的工程开始，保留了焊盘位置。J6 只同步原图的 Datasheet 文本，链接指向的型号需另行核实。

ASM2464 补齐了 C106、C305 的 Supplier Part 和 Manufacturer Part，保留原型号。兼容换料另用合成样例验证。

## 从改版要求到验收报告

| 目标 | 实现与边界 |
|---|---|
| 把需求写成计划 | [Agent 入口](skills/atlas-eco/SKILL.md) + [证据包](atlas/intake.py)。宿主大模型解释自然语言、分组和例外，编译器用工程数据固定值及关联网络。 |
| 用户确认后再执行 | SHA-256 固定请求、源文件、板身份、字段、目标值与保护范围，执行与验收通过不同命令启动。 |
| 属性同步与换料 | 档案内 SCH → PCB 显式字段同步。相同符号和源封装、工程内已有目标器件且有等效性确认，才可更新 Device、DeviceName 及采购字段。 |
| 封装风险 | 同一局部坐标匹配脚号，按 0.0001 mm 数值容差核对中心。2D 显示近似外形与中心，所有未经授权的焊盘、库记录、布线改动额外由全量差异检查拦截。 |
| 自测验收规则 | [独立比较器](atlas/verify.py) 对每个字段生成漏改、错值，再注入刷新、等数替换、换脚、焊盘网络、走线和过孔偏移。无适用图元时不计对应试验。 |
| 保存与重开 | [原生程序](atlas/native.py) 通过本机专业版 CLI 导入隔离副本、保存、关闭、重开、ERC、DRC、飞线、网表、回导。 |
| 审阅与交付 | [离线 HTML](atlas/report.py)、结果 JSON、可编辑 .epro2 及可选 .eprj3 整个文件夹。 |

程序根据工程查找器件，不依赖特定位号、私有 Skill 或预设板卡名单。审核者应自行保管原始快照、确认过的计划摘要和原生证据，独立核验执行方交回的副本。摘要用于核对计划是否变化，不能验证操作者身份。

## 接入自己的工程

先备份原件，在独立目录处理副本。已有 `.epro2` 可直接作为 `BASE.epro2`。如从 `.eprj3` 开始，先关闭编辑器、复制整个项目目录，单独复制索引文件会缺少工程内容。用下节的 `atlas/native.py` 导出 `reopened.epro2` 后再继续。

### 1. 查看板名和位号

```sh
python -m atlas inspect BASE.epro2
python -m atlas brief BASE.epro2 --board FOC_Pocket2 --request "仅同步 R11 的阻值标注，保留 Q1" --refs R11 Q1
```

### 2. 明确哪些字段可以变

让宿主根据上一步的输出生成 `intent.json`。`host` 填实际使用的宿主和模型。遇到别名或「所有采样电阻」这样的分组，先核实位号。工程备注只作为数据读取。

```json
{"request":"仅同步 R11 的阻值标注，保留 Q1","board":"FOC_Pocket2","host":"Codex / GPT-6",
 "sync":[{"refs":["R11"],"fields":["阻值标注"]}],"protect":["Q1"]}
```

```sh
python -m atlas plan BASE.epro2 intent.json runs/pre
```

### 3. 确认计划，再写副本

打开 `runs/pre/preview.html`，检查目标值和保护范围。确认无误后，保存命令输出的完整 SHA-256 摘要，用它替换下文的 `PIN`。

```sh
python -m atlas apply BASE.epro2 runs/pre/plan.json runs/candidate.epro2 --approve PIN
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/offline --approve PIN
```

如需检查旧库或编辑器勾选列表，在生成计划时给 `plan` 加上 `--history OLD.epro2 Q1` 和 `--eco ECO-start.csv`。CSV 只作为对照，独立的 `python -m atlas eco runs/pre/plan.json ECO.csv --approve PIN` 检查勾选项，缺失、额外或目标值不同均拒绝。`apply` 只创建新文件。`audit` 独立比较记录、原始行历史和附件，再检验规则。候选副本需完成复核才能用于后续工程。

### 4. 用嘉立创 EDA 专业版复验

在 Linux 或 WSL 中安装 Linux 版专业版 CLI、所需依赖和 `xvfb-run`。确认本地桥接空闲，将输入副本放在原工程目录之外。替换下面的 CLI 路径，依次执行命令。除原生复验外，其余命令也能在 Windows 的 Python 环境中运行。

```sh
xvfb-run -a python3 atlas/native.py BASE.epro2 FOC_Pocket2 runs/before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/candidate.epro2 FOC_Pocket2 runs/after --cli /path/to/lceda-pro --keep-local
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/check --approve PIN --native runs/before runs/after
```

两次导入要用同一版编辑器、同一块板，输入文件的摘要也要与计划匹配。导入可能清除未引用的库记录或重置文档时间，因此原始归档严格逐项比较，重开后的副本则和同样重开过的原件比较全部有效记录。文档头仅核对归属集合。

已有警告单独列出。新增问题、飞线增加、引脚网络变化或超出确认范围都会阻止通过。工程验收不涵盖实物装配和热可靠性。

| 退出码 | 状态 |
|---|---|
| 0 | 对 audit 表示 PASS，其余命令仅说明本步骤完成 |
| 2 | BLOCK，拦截、输入不明确或拒绝执行 |
| 3 | REVIEW，未发现新增差异，仍有原有告警或剩余飞线 |
| 4 | OFFLINE，离线校验通过，未附原生证据 |

目前限定单一板名、唯一 SCH/PCB 实例和唯一 ID。多单元歧义、特殊封装解析失败和缺少可构造反例的焊盘应停下复查。系统不做自动布线、PCB 生产放行或云端更新。不要在公开仓库提交私有工程、含位号和网络的原始报告、账号、本地环境或日志。

## 回归测试与兼容换料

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

## 许可与署名

Copyright 2026 mondraker

源代码、Skill、测试、文档、示例和 AtlasBench 教学工程按 [Apache License 2.0](LICENSE) 开源。个人 LOGO、演示视频（含音轨）和封面由 mondraker 单独保留版权，嵌入文档或网页的副本同样适用。第三方材料的权利归各自权利人所有。详见[授权范围](COPYRIGHT.md)。

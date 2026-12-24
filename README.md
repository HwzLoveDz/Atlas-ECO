# Atlas ECO · 硬件改版验收 Agent

#嘉立创EDA AI生态热身赛

**只同步 11 个字段，却出现第 12 个封装刷新，怎么办？** Atlas ECO 先生成逐字段验收规则，再在本地副本改版。即使漏改一个属性又混入一个封装刷新，总数仍为 11，也要分别抓到漏改和越界。

## 一分钟跑样例

Python 3.11+，标准库即可。到仓库根目录执行，输出目录须为新目录。

```sh
python -m unittest discover -v
python -m examples.demo runs/demo
```

打开 `runs/demo/normal/report.html`。演示器只会自动批准自己刚生成的合成数据，无法传入真实板。以下路径均相对 `runs/demo/`。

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

输入由当前 Codex 宿主（GPT-6，未取得更细的模型快照号）根据立项案例和两板实例提出。归一化请求和模型给出的逐组意图见 [Pocket2](examples/pocket.json) 和 [ASM2464](examples/asm.json)。[自测记录](examples/observed.json) 含输入/计划/副本摘要、每个反例的预期和实测。模型解释发生在交互宿主中，命令行重放已保存的决策，无需 API Key。运行不上传板图。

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

在这 42 个故障样本中漏报 0，两组正常字段对照中误报 0。样本仅覆盖两板和上述改版范围。反例由独立比较器在隔离记录上注入，原生 ERC/DRC 针对改前、改后工程。Pocket2 另用实存的 12 项、取消 Q1 后的 11 项历史清单对照，并写出两份错误工程重新读取。历史 Q1 的脚 1、2 各偏移 0.999999 mm。实际同步使用随后已经修正 Q1 的基线，不能据此声称本次属性写入修复过焊盘。J6 同步原图的 Datasheet 文本，不判定链接型号。ASM2464 是显式补齐 C106、C305 的 Supplier Part 和 Manufacturer Part，未换型号。兼容换料用合成库验证，未实装替换元件。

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

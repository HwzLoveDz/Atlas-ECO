# 如何核对 Atlas ECO 的演示结果

[B 站演示](https://www.bilibili.com/video/BV1XCSgz4E1Q/) · [分章播放](../index.html) · [讲解稿](../Media/script.md) · [五组交互对照](../../demo/index.html) · [完整使用说明](../../README.md)

## 在视频里核对 FOC Pocket2 的两次更新

视频采用 FOC Pocket2 历史工程与更新清单。下载仓库后，用浏览器打开 `contest/index.html`，按时间跳转。

| 时间 | 看什么 | 核对要点 |
|---|---|---|
| 00:17 | 原厂手册与首版 PCB | USB 数据收发正常，插入检测脚一直为高。对照手册发现 Q1 的 1、2 脚画反。 |
| 00:58 | 板上封装和旧库 | 板上脚位已调正。旧库与板上封装同名，1、2 脚各相差约 1 mm。R2 根据调正的脚位新建。 |
| 02:06 | 本轮计划 | 9 项电阻标注、Y1 频率和 J6 数据手册，共 11 项。保留封装、布局、走线。 |
| 02:37 | 默认勾选的第 12 项 | 更换 Q1 为 R2 超出本轮范围。取消这一项后，先同步 11 项资料，再单独确认并更新 Q1。 |
| 02:54 | 保存、关闭、重开 | 单独更新 Q1 前后，286 个 PCB 焊盘网络一致。重开后剩余更新项为 0。 |

可直接查看 [计划输入](../../examples/pocket.json) 和 [历史核验摘要](../../examples/observed.json)。在仓库根目录执行下面的命令，读取已记录的两份勾选结果。

~~~sh
python -c "import json; print(json.load(open('examples/observed.json', encoding='utf-8'))['pocket']['eco'])"
~~~

预期 `start` 勾选 12 项，`extra` 含 `Q1:封装`，`ok` 为 `False`。`applied` 勾选 11 项，`unchecked` 含 `Q1:封装`，`ok` 为 `True`。这两条记录都属于资料同步阶段。后续单独更新 Q1 的结果见视频末段。这里复核的是设计文件，首版样板尚无返修后复测记录。

## 用独立教学板 AtlasBench 动手复现

真实工程保留在本地。仓库提供自建的 [AtlasBench 工程](../../bench/AtlasBench.epro2)，可从头生成五份对照副本。解压后进入含 README.md 的目录，使用 Python 3.11 或以上版本。只需标准库，每次都要给脚本一个新的输出目录。

~~~sh
python -m unittest discover -v
python -m bench.replay runs/demo
python -m examples.demo runs/unit
~~~

第一条预期 17 项测试全部通过。第二条生成 `runs/demo/index.html`。打开页面，先看正常同步，再切到等数替换。两组都改了 11 条，命中数从 11 降到 10。每组可打开原始报告，核对位号、字段和焊盘。

| 案例 | 变化记录数 | 预期结果 |
|---|---:|---|
| 正常同步 | 11 | 11/11 命中，OFFLINE |
| 漏改一项 | 10 | 缺 R1 的阻值标注，BLOCK |
| 多改一项 | 12 | 多改 Q1 的封装，BLOCK |
| 等数替换 | 11 | 同时定位 R1 漏改和 Q1 越界，BLOCK |
| 交换焊盘 | 13 | Q1 同名封装的 1、2 脚各移了 2.54 mm，BLOCK |

教学板正常组另做 27 次故障注入，预期全部拦截。这些样本与四份错误副本有重叠。第三条命令用合成记录回归验证兼容换料、封装冲突等场景，预期输出 `OK · synthetic local regression`。可查看 `runs/unit/normal/report.html` 和 `runs/unit/replacement/report.html`。故障副本仅供分析。

## 哪些步骤需要模型和编辑器

- **模型。** 在 Codex 中使用 OpenAI GPT-6 理解需求。原记录只提供 GPT-6 这一版本标识。离线重放读取 [已保存的意图](../../bench/intent.json) 与 [确认计划](../../bench/approved.json)，不发起模型请求。
- **编辑器。** OFFLINE 表示本次只完成离线检查。[原生报告](../../demo/native/report.html) 来自嘉立创 EDA 专业版 4.1.126.e878aa07，分别导入、保存、关闭、重开教学原件和正常副本。比较了 385 条记录，实际变化 11 条。25 个引脚网络全部一致，网表差异从 1 项降为 0，ERC 和 DRC 通过，飞线为 0。若要自己取得原生 PASS，按 [README](../../README.md) 的原生复验命令重新采集两份证据。
- **实板工程。** FOC Pocket2 与 ASM2464 的原理图引脚网络分别核对了 294、772 个。两组工程各拦截 28、14 个离线注入错误，两组正常字段对照均无误拦。ASM2464 保留 1 组 ATTRMATCHCODE 告警，涉及 12 个对象，状态为 REVIEW。结果仅覆盖所列样本，器件选型、可制造性和实物性能仍需单独确认。

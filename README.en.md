# Atlas ECO | An AI agent for reviewing PCB changes in JLC EDA

[中文](README.md) · **English**

**Did the PCB change exactly as approved?** Atlas ECO turns an engineering change order (ECO) into a list of component IDs, fields and target values. It writes a separate project copy and independently checks what changed, including the footprints, nets and routing you asked it to preserve.

[![Atlas ECO demo on the FOC Pocket2 motor controller](contest/Media/cover.png)](https://www.bilibili.com/video/BV1XCSgz4E1Q/)

[Watch the demo on Bilibili](https://www.bilibili.com/video/BV1XCSgz4E1Q/) · [MP4 · 3:08, Mandarin](contest/Media/Atlas-ECO.mp4) · [Chapter player](contest/index.html) · [Project brief](contest/Materials/Atlas-ECO.pdf) · [Acceptance criteria](contest/Materials/entry.md) · [Reproduction guide](contest/Materials/verify.md)

<img src="contest/Media/mondraker.png" width="40" alt="" align="middle"> **mondraker** · #嘉立创EDA AI生态热身赛

## Run five cases offline

Download and extract the repository. From its root, run the following command with **Python 3.11+**. The replay uses only the standard library and works offline without an EDA installation, account or model key. On Windows, you can substitute `py -3` for `python`. Use a fresh output directory each time.

```sh
python -m bench.replay runs/demo
```

Open `runs/demo/index.html` and compare **正常同步** (approved changes) with **等数替换** (same count, wrong edits). Both change 11 records. In the second case, the report identifies the missing R1 value label and the extra Q1 footprint change. Only 10 of the 11 approved edits match.

| Case | File under `runs/demo/` | Expected result |
|---|---|---|
| Approved changes | `candidate.epro2` | 11 records, 11/11 matched, `OFFLINE` |
| Omission | `reject-omission.epro2` | 10 records, R1 label missing, `BLOCK` |
| Extra change | `reject-extra.epro2` | 12 records, unexpected `Q1.Footprint`, `BLOCK` |
| Same count | `reject-same.epro2` | 11 records, both faults above, `BLOCK` |
| Swapped pads | `reject-swap.epro2` | 13 records, unchanged footprint name, Q1 pads 1 and 2 each displaced by 2.54 mm, `BLOCK` |

The replay checks all five results and exits with a nonzero code if any differ from expectations. The normal case also tests the verifier against 27 injected faults. These overlap with the four faulty archives.

The [AtlasBench generator](bench/build.py) builds an [independent teaching board](bench/AtlasBench.epro2) with 11 resistors in series, a three-terminal test part, 12 nets, 25 pads and 20 track segments. The faulty copies contain deliberate design errors and are unsafe to fabricate. Import the original and the candidate into separate, empty local directories.

For a quick look, open the bundled [case comparison](demo/index.html), [plan preview](demo/plan/preview.html) or [recorded native report](demo/native/report.html) locally. GitHub displays HTML as source.

## Why 11 edits became 12 on Pocket2

When I tested my FOC Pocket2 motor controller, USB data worked once the cable was wired correctly, but the insertion detector stayed high. Comparing the PCB with the manufacturer's drawing revealed that I had swapped pins 1 and 2 of Q1. I corrected their positions on the board, then created a revised library footprint, R2. The old footprint shared the board footprint's name, yet the two pin positions differed by about 1 mm each.

Later, I wanted to sync component data. JLC EDA also selected the corrected R2 footprint. It was a valid change that needed separate approval.

| Video | What happened |
|---|---|
| 02:06 | The plan covered nine resistor labels, Y1's frequency and J6's datasheet field. The editor selected 12 changes. |
| 02:37 | Atlas flagged Q1. I deselected it, synced the 11 fields and then approved Q1 separately. |
| 02:54 | All 286 PCB pads retained their net assignments across the separate Q1 update. After saving and reopening, the update list was empty. |

The video replays the archived project and ECO selections. The field sync started with the corrected pad positions. J6's datasheet text was copied as written, so the linked part number still needs checking. The records cover design files. A repaired first-run board has yet to be retested.

### Results from two real projects

OpenAI GPT-6 in Codex interpreted the requests for [Pocket2](examples/pocket.json) and [ASM2464](examples/asm.json). The [archived results](examples/observed.json) include digests and individual fault outcomes. The original board projects remain private. The pin counts below refer to schematic pins. The video's 286 figure counts PCB pads.

| JLCEDA Pro 4.1.126.e878aa07 | FOC Pocket2 | ASM2464 B2-6L-R3 |
|---|---:|---:|
| Schematic sheets / PCB components | 8 / 81 | 14 / 154 |
| Approved fields matched after reopening | 11/11 | 4/4 |
| Changed records after reopening | 11 | 2 |
| Schematic pins with unchanged nets | 294 | 772 |
| Pins linked to the approved scope | 169 | 382 |
| ERC | Clean before and after | Existing attribute warning on 12 objects |
| DRC issues | 1 netlist mismatch → 0 | 0 → 0 |
| Unrouted connections | 0 → 0 | 0 → 0 |
| Injected faults caught offline | 28/28 | 14/14 |
| Result | `PASS` | `REVIEW` |

The verifier caught all 42 injected faults and accepted both valid field updates. These results cover the two tested change sets. ASM2464 kept its original components and gained the supplier and manufacturer part numbers for C106 and C305. Compatible part replacement has only been tested on synthetic data.

## Review your own change

The [agent skill](skills/atlas-eco/SKILL.md) uses [project evidence](atlas/intake.py) to resolve the user's request. The CLI reads the actual values from the archive and identifies instances by unique ID. Offline replay reuses the [saved intent](bench/intent.json) and checks it against the [approved teaching plan](bench/approved.json). Your own plan requires separate review.

### 1. Inspect the board and describe the scope

Work in a separate local directory. Use a `.epro2` archive as `BASE.epro2`. For a `.eprj3` project, close the editor, preserve the entire project directory and use [the native runner](atlas/native.py) to export `reopened.epro2` first.

```sh
python -m atlas inspect BASE.epro2
python -m atlas brief BASE.epro2 --board FOC_Pocket2 --request "仅同步 R11 的阻值标注，保留 Q1" --refs R11 Q1
```

This example syncs only the R11 resistance label and protects Q1. Keep the project's exact field names. Resolve ambiguous references before proceeding and treat project notes as data. Have the host save `intent.json` with the actual host and model used.

```json
{"request":"仅同步 R11 的阻值标注，保留 Q1","board":"FOC_Pocket2","host":"Codex / GPT-6",
 "sync":[{"refs":["R11"],"fields":["阻值标注"]}],"protect":["Q1"]}
```

### 2. Approve the plan, then audit a copy

```sh
python -m atlas plan BASE.epro2 intent.json runs/pre
```

Review `runs/pre/preview.html`. Keep the full SHA-256 plan digest in a reviewer-controlled record and replace `PIN` below with that digest. It binds the request, input, board, target values and protected scope. It does not authenticate the reviewer.

Optional plan flags include `--history OLD.epro2 Q1` to inspect an earlier footprint and `--eco ECO-start.csv` to compare the editor's selections. For a separate check, run `python -m atlas eco runs/pre/plan.json ECO.csv --approve PIN`. Missing, extra or mismatched selections fail the check. Atlas only reads the CSV.

```sh
python -m atlas apply BASE.epro2 runs/pre/plan.json runs/candidate.epro2 --approve PIN
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/offline --approve PIN
```

`apply` creates a fresh archive. The [independent verifier](atlas/verify.py) checks records, raw edit history and attachments, then injects faults to test the rules. Review the [HTML report](atlas/report.py) and `result.json` in the audit directory. An offline audit normally exits with code 4.

### 3. Verify with the native editor

Use Linux or WSL with the Linux JLCEDA Pro CLI, its dependencies and `xvfb-run`. Use the same Python environment and filesystem throughout. Make sure the local bridge is free, replace `/path/to/lceda-pro` and run each command to completion. Keep the baseline and candidate evidence directories separate.

```sh
xvfb-run -a python3 atlas/native.py BASE.epro2 FOC_Pocket2 runs/before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/candidate.epro2 FOC_Pocket2 runs/after --cli /path/to/lceda-pro --keep-local
python -m atlas audit BASE.epro2 runs/pre/plan.json runs/candidate.epro2 runs/check --approve PIN --native runs/before runs/after
```

Atlas compares the reopened candidate against the reopened baseline because the editor can normalize metadata and discard unused library records on import. Regenerate both sets of evidence if the editor version, board or input digests change. The reviewer should collect the evidence independently.

| Audit exit code | Result | Meaning |
|---:|---|---|
| 0 | `PASS` | Native checks passed. For other commands, 0 only confirms that step completed. |
| 2 | `BLOCK` | Invalid input, unauthorized change or failed check. |
| 3 | `REVIEW` | Existing warnings or unrouted connections still need review. |
| 4 | `OFFLINE` | Archive checks passed without fresh native evidence. |

**To reproduce the native AtlasBench check**, first run the five-case replay above.

```sh
xvfb-run -a python3 atlas/native.py bench/AtlasBench.epro2 AtlasBench runs/bench-before --cli /path/to/lceda-pro
xvfb-run -a python3 atlas/native.py runs/demo/candidate.epro2 AtlasBench runs/bench-after --cli /path/to/lceda-pro
python3 -m bench.replay runs/rechecked --native runs/bench-before runs/bench-after
```

Expected output matches the [recorded check](bench/recorded.json) with `native PASS`, 11/11 fields, 25/25 pin nets, clean ERC and DRC, and zero unrouted connections. A local offline replay alone cannot establish a fresh native pass.

## Regression tests and limits

```sh
python -m unittest discover -v
python -m examples.demo runs/unit
```

Expect 17 passing tests and `OK · synthetic local regression`. The synthetic suite generates its own inputs. Inspect `runs/unit/normal/report.html` and compare it with `extra/report.html`, `same/report.html`, `unsafe/preview.html` and `replacement/report.html` under the same output root. Run `python -m unittest tests.test_acceptance.Acceptance.test_weakened_rule_blocks` to see how the self-test catches a verifier that checks only the change count.

- Each operation requires one unambiguous board and unique schematic and PCB instances. Stop for manual review if identifiers, multi-unit parts or pad geometry cannot be resolved.
- Footprint checks compare centers by pad number in local coordinates with a 0.0001 mm numerical tolerance. The 2D outline is approximate. The full comparison also checks library records, pad nets, tracks and vias.
- A compatible replacement requires matching symbols and source footprints, a target device already present in the project and explicit confirmation of equivalence.
- Atlas works on local copies. Routing, cloud updates, electrical design review, manufacturing release and hardware validation remain separate tasks. Keep private archives and detailed logs out of public repositories.

## License

Copyright 2026 mondraker. Original code, the agent skill, documentation, tests and teaching examples are available under the [Apache License 2.0](LICENSE). mondraker reserves all rights to the personal logo, demo video (including audio) and cover artwork, including copies embedded in other files. Third-party materials remain subject to their owners' terms. See [copyright and scope](COPYRIGHT.md).

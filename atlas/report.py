"""Local, self-contained inspection sheets. No remote assets, no active board content."""
from html import escape
from pathlib import Path
from .contract import token
from .archive import need


def h(s):
    return escape(str(s), quote=True)


def board_view(b,plan):
    pts={r:(p.body["x"],-p.body["y"]) for r,p in b.parts.items()}
    marks=set(plan["intent"].get("protect",[]))
    active=set(plan["linked"])-marks
    xx,yy=zip(*pts.values())
    k=min(520/max(max(xx)-min(xx),1),315/max(max(yy)-min(yy),1))
    def xy(x,y):
        return (x-(max(xx)+min(xx))/2)*k+320,(y-(max(yy)+min(yy))/2)*k+200
    out=['<svg viewBox="0 0 640 400" aria-label="PCB 顶视投影" role="img">']
    for (kind,_),row in b.arc.docs[b.pcb].items():
        if kind=="LINE":
            x,y=xy(row["startX"],-row["startY"])
            z,w=xy(row["endX"],-row["endY"])
            color="#327c82" if row.get("netName") in plan["nets"] else "#283f52"
            out.append(f'<path stroke="{color}" stroke-width="1" d="M{x:.2f},{y:.2f} L{z:.2f},{w:.2f}"/>')
    for r,pos in pts.items():
        x,y=xy(*pos)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.8" fill="#6d8195"><title>{h(r)}</title></circle>')
    for j,side in enumerate((False,True)):
        ordered=sorted([r for r in active|marks if (xy(*pts[r])[0]>320)==side],
                       key=lambda r:xy(*pts[r])[1])
        for n,r in enumerate(ordered):
            x,y=xy(*pts[r])
            v=200+(n-(len(ordered)-1)/2)*min(40,360/len(ordered))
            a,d=(586,613) if side else (54,27)
            col="#ffc16d" if r in marks else "#56e5bd"
            out.append(f'<path d="M{x:.1f},{y:.1f} L{a},{v}" fill="none" stroke="{col}" opacity=".62"/>'
                       f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{col}" stroke="#081b28" stroke-width="2"/>'
                       f'<rect x="{d-25}" y="{v-11}" width="50" height="22" rx="5" fill="#122532" stroke="{col}"/>'
                       f'<text x="{d}" y="{v+5}" text-anchor="middle" font-size="14" fill="{col}">{h(r)}</text>')
    return "".join(out)+"</svg>"


def overlay(b,ref):
    r=b.risk(ref)
    pairs=[b.pads(r[k]) for k in ("instance","source")]
    allpads=pairs[0]+pairs[1]
    extent=max(max(abs(p["centerX"]),abs(p["centerY"]))+
               max((p.get("defaultPad") or {}).get("width",0),(p.get("defaultPad") or {}).get("height",0))/2
               for _,_,p in allpads)
    scale=115/max(1,extent)
    out=['<svg viewBox="0 0 600 300" role="img" aria-label="同一局部坐标的封装焊盘中心及外接框">']
    for i,pads in enumerate(pairs):
        x0=150+i*300
        out.append(f'<text x="{x0}" y="23" text-anchor="middle" font-size="15" fill="#a8c3d9">'
                   +("板上实例" if i==0 else "原理图源封装")+'</text>')
        out.append(f'<path d="M{x0},36v237 M{x0-120},156h240" stroke="#34495e" stroke-dasharray="4 4"/>')
        for num,_,p in pads:
            x,y=x0+p["centerX"]*scale,156-p["centerY"]*scale
            box=p.get("defaultPad") or {}
            w,d=box.get("width",5)*scale,box.get("height",5)*scale
            angle=-(p.get("padAngle") or 0)
            color="#ffa16f" if num in r["padDelta"] else "#52dfc1"
            out.append(f'<rect x="{x-w/2}" y="{y-d/2}" width="{w}" height="{d}" rx="4" '
                       f'transform="rotate({angle} {x} {y})" fill="{color}" fill-opacity=".16" stroke="{color}"/>'
                       f'<text x="{x}" y="{y+6}" text-anchor="middle" fill="{color}" font-size="17">{h(num)}</text>')
    tip=" · ".join(f'{h(n)} 脚偏移 {p["mm"]:.3f} mm' if p["mm"]!=None else h(n)+" 脚数量不同"
                   for n,p in r["padDelta"].items()) or "同号焊盘中心一致"
    return "".join(out)+f'</svg><p>{tip}　{"绑定异常" if r["bindingMismatch"] else ""}</p>'


def card(label,val,sub):
    return f'<section><small>{h(label)}</small><strong>{h(val)}</strong><small>{h(sub)}</small></section>'


def table(headers,lines):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+h(x)+'</th>' for x in headers)+\
           '</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+h(v)+'</td>' for v in row)+'</tr>'
                                          for row in lines)+'</tbody></table></div>'


def write_html(path,b,plan,result=None,history=None,eco=None):
    data=result or {}
    mode=data.get("status","BLOCK" if plan["hazards"] else "PREVIEW")
    native=data.get("native") or {}
    mutation=data.get("mutation") or {}
    stats=plan["stats"]
    verdict={"PASS":"原生复验通过","BLOCK":"已拦截","PREVIEW":"等待确认","REVIEW":"保留原有告警 · 待复核",
             "OFFLINE":"离线通过 · 未做原生复验"}[mode]
    tone={"PASS":"#56dfbb","BLOCK":"#ffa086"}.get(mode,"#ffc16d")
    sections=[f'<header><b>ATLAS <em> / </em> ECO</b><span style="color:{tone}">{verdict}</span></header>',
              f'<h1>{h(plan["board"])}</h1><p>{h(plan["intent"]["request"])}</p>']
    match=str(len(data["diff"]["passed"])) if "diff" in data else "—"
    sections+=['<div class="metrics">',card("字段实改 / 要求",match+" / "+str(len(plan["changes"])),str(stats["pages"])+" 页原理图"),
               card("器件实例",stats["components"],f'{stats["padNets"]} 条焊盘网络映射'),
               card("保护范围",f'{stats["lines"]} 段线',f'{stats["vias"]} 个过孔 · 全量差异检查'),
               card("故障注入",mutation.get("positives","—"),"漏报 "+str(mutation["falseNegatives"])+"  /  误报 "+str(mutation["falsePositives"])
                    if mutation else "等待改版副本"),'</div>']
    for msg in data.get("errors",[]):
        sections.append('<p class="warning">'+h(msg)+'</p>')
    ref=(plan["intent"].get("protect") or list(plan["linked"]))[0]
    sections+=['<div class="pair"><section><h2>01　改动位置</h2>',board_view(b,plan),
               '<small>顶视投影 · 绿色为改动，橙色为保留。显示器件中心和直线段，非制造底图。</small></section>',
               f'<section><h2>02　{h(ref)} 封装核对</h2>',overlay(b,ref),
               '<small>同一封装局部坐标系 · 焊盘中心与近似外形。未套用板底镜像。</small></section></div>']
    if eco:
        sections+=['<section><h2>编辑器勾选清单 · 仅对照，不直接执行</h2>',
                  '<p class="warning">'+h(f'共 {eco["checked"]} 项。越界 {", ".join(eco["extra"]) or "无"}。漏改 {", ".join(eco["missing"]) or "无"}。')+'</p>',
                  '<p>仅下方明确列出的字段可进入副本。额外的封装刷新不在本次授权范围。</p></section>']
    if history:
        old,h_ref=history
        need(old.name==b.name and h_ref in plan["linked"],"history outside scope")
        sections+=['<section><h2>历史对照　'+h(h_ref)+'</h2><div class="split"><div>'+overlay(old,h_ref)+'</div>',
                   '<p>此处使用较早的独立快照。橙色表示同一脚号在源封装和板上实例中的位置不同。'
                   '本轮基线与历史快照分开验收。<br><br><small>'+h(old.arc.digest)+'</small></p></div></section>']
    if plan["hazards"]:
        sections+=['<section><h2>未授权风险</h2>']+[f'<h3>{h(x["ref"])}</h3>'+overlay(b,x["ref"]) for x in plan["hazards"]]+['</section>']
    sections+=['<section><h2>03　确认范围</h2>',table(["位号","文档","字段","原显式值","目标值","关联网络"],
            [(x["ref"],x["record"][0],x["field"],x["old"][1] if x["old"][0] else "未单列",x["value"],
              " · ".join(str(net or "NC") for _,net in plan["linked"][x["ref"]]["pins"])) for x in plan["changes"]]),
            '<p>未单列表示实例未显式填写，器件库可能已有默认值。仅放行表内字段。</p></section>']
    if "diff" in data:
        d=data["diff"]
        if d["extra"] or d["missing"]:
            sections+=['<section><h2>已拦截的差异</h2>',table(["类型","对象"],[(k,x) for k,v in [("漏改",d["missing"]),("越界",d["extra"])] for x in v]),'</section>']
    if native:
        def describe(x,k):
            return "通过" if x[k] else " / ".join(
                (f'{r["rule"]} · {r["severity"]} × {r["objects"]}' if isinstance(r,dict) else r)
                for r in x[k+"Rules"]) or "未通过"
        sections+=['<section><h2>04　保存、关闭、重开</h2>',
                   table(["版本","ERC","DRC","飞线"],[(label,describe(native[k],"erc"),describe(native[k],"drc"),native[k]["ratlines"])
                       for label,k in [("原始基线","before"),("改版副本","after")]]),
                   f'<p>{h(native["version"])} · {native["records"]:,} 条重开记录 · {native["schematicPins"]} 个原理图引脚'
                   f' · 其中关联网络 {native["protectedPins"]} 个引脚 · 新增检查项 {len(native["new"])}</p></section>']
    else:
        sections+=['<section><h2>04　原生复验</h2><p>没有成对的原生证据，ERC、DRC 和重开后的网络尚未核实。</p></section>']
    if mutation:
        sections+=['<section><h2>05　规则自检</h2><p>每行独立注入一次。正常对照 1 组，反例 '+str(mutation["positives"])+' 组。</p>',
                   table(["场景","期望","实测","定位"],[(t["name"],"放行" if t["expected"] else "拦截",
                         "放行" if t["accepted"] else "拦截"," · ".join(t["missing"]+t["extra"]) or "—") for t in mutation["trials"]]),'</section>']
    sections+=['<footer>输入 SHA-256　'+h(plan["source"])+'<br>规则 SHA-256　'+token(plan)+'<br>宿主　'+h(plan["intent"]["host"])+'</footer>']
    with Path(path).open("x",encoding="utf8") as f:
        f.write(HEAD+"".join(sections)+'</main></body></html>')


HEAD="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Atlas ECO · 改版验收</title><style>
*{box-sizing:border-box}body{margin:0;background:#09121c;color:#ecf3fc;font:15px/1.7 system-ui,'Microsoft YaHei',sans-serif}
main{max-width:1250px;margin:auto;padding:30px 4%}header{display:flex;justify-content:space-between;gap:12px;padding:10px 0 24px;border-bottom:1px solid #294359}
b{letter-spacing:3px}em,strong{color:#56dfbb}h1{font-size:clamp(30px,5vw,50px);line-height:1.15;letter-spacing:-1.3px;margin:36px 0 12px}
h2{font-size:18px;margin:0 0 12px}p{color:#b3c8dc;margin:10px 0}.metrics,.pair,.split{display:grid;gap:14px;grid-template-columns:1fr 1fr;margin:18px 0}
.metrics{grid-template-columns:repeat(4,1fr);margin-top:26px}section{min-width:0;background:#101f2e;border:1px solid #21394c;padding:20px;border-radius:14px;margin:16px 0}
.metrics section,.pair section{margin:0}strong{display:block;font-size:27px;letter-spacing:-.6px}small,footer{font-size:12px;color:#94afc6;overflow-wrap:anywhere}
footer{padding:28px 0}table{border-collapse:collapse;width:100%;text-align:left;font-size:14px}.scroll{overflow:auto}
th{color:#a2bbd1;white-space:nowrap}td,th{padding:10px 12px;border-bottom:1px solid #233b4f;overflow-wrap:anywhere}td:first-child{color:#7de0ca;white-space:nowrap}
tr:hover{background:#1c3246}svg{width:100%;display:block;max-height:380px}svg text{font-family:Consolas,monospace}
.warning{color:#ffac84}.split{align-items:center}@media(max-width:790px){.metrics{grid-template-columns:1fr 1fr}.pair,.split{grid-template-columns:1fr}
section{padding:13px}table{min-width:620px}strong{font-size:23px}}@media print{section,tr{break-inside:avoid}body{print-color-adjust:exact}}
</style><body><main>"""


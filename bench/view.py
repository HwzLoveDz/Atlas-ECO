"""Build one offline review page from parsed, independently audited archives."""
from pathlib import Path
from html import escape
import json
from atlas.archive import Archive,Board,load,sha,need

def render(out,b,cases,plan):
    root=Path(__file__).parent
    receipt=out/"native-check.json"
    if not receipt.exists():
        receipt=root/"recorded.json"
    run=load(receipt) if receipt.exists() else None
    if run:
        need(run["source"]==b.arc.digest and run["candidate"]==cases["normal"]["diff"]["candidate"],
             "reference run belongs to another board")
    links=[]
    for (t,k),v in b.arc.docs[b.pcb].items():
        if t=="LINE":
            links.append([round(v["startX"]),540-round(v["startY"]),round(v["endX"]),540-round(v["endY"])])
    states={}
    for name,result in cases.items():
        path=out/("candidate.epro2" if name=="normal" else "reject-"+name+".epro2")
        board=Board(Archive(path),b.name)
        parts=[]
        for ref,it in board.parts.items():
            fp=it.link("Footprint")
            dots=[[num,x["centerX"],-x["centerY"]] for num,_,x in board.pads(fp)]
            parts.append([ref,it.body['x'],540-it.body['y'],it.body['angle'],dots,
                          it.attributes.get("阻值标注"),board.arc.meta("FOOTPRINT",fp)["title"]])
        states[name]=dict(diff=result['diff'],status=result['status'],parts=parts,
                          delta=board.risk("Q1")["padDelta"])
    data=dict(states=states,tracks=links,approval=cases["normal"]["plan"],run=run,
              current=(out/"native-check.json").exists(),plan=plan["intent"]["request"],
              probes=cases["normal"]["mutation"]["positives"])
    html=(root/"viewer.html").read_text("utf8").replace("/*EVIDENCE*/null",
           json.dumps(data,ensure_ascii=False).replace("<",r"\u003c"))
    (out/"index.html").write_text(html,"utf8")

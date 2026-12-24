"""python -m examples.demo runs/demo. Auto-approval ONLY for freshly generated test records."""
from pathlib import Path
import sys
from copy import deepcopy
from atlas.archive import Board,Archive,dump,load,need
from atlas.contract import token
from atlas.__main__ import main
from .fixture import build,intent,replacement


def demo(root):
    root.mkdir(parents=True,exist_ok=False)
    source=root/"base.epro2"
    old=root/"old.epro2"
    build(source)
    build(old,mirrored=True)
    dump(root/"intent.json",intent())
    dump(root/"replacement.json",replacement())
    def run(status,*args):
        code=main(list(map(str,args)))
        need(status==code,f"expected exit {status}, got {code}")
    run(2,"plan",old,root/"intent.json",root/"unsafe")
    run(0,"plan",source,root/"intent.json",root/"planned","--history",old,"Q1")
    plan=root/"planned/plan.json"
    approval=token(load(plan))
    good=root/"valid.epro2"
    run(0,"apply",source,plan,good,"--approve",approval)
    def verify(name,path,code):
        run(code,"audit",source,plan,path,root/name,"--approve",approval,"--history",old,"Q1")
        return load(root/name/"result.json")
    res=verify("normal",good,4)
    need(res["mutation"]["ok"] and len(res["diff"]["passed"])==11,"must detect faults")
    arc=Archive(good)
    key=("PCB","pcb","ATTR","Q1-fp")
    edits={key:dict(arc.rows[key],value="sot")}
    arc.write(edits,root/"extra.epro2")
    need(verify("extra",root/"extra.epro2",2)["diff"]["extra"],"extra must be reported")
    drop=("PCB","pcb","COMPONENT","R1")
    edits[drop]=Archive(source).rows[drop]
    arc.write(edits,root/"same.epro2")
    d=verify("same",root/"same.epro2",2)["diff"]
    need(d["missing"] and d["extra"] and d["records"]==11,"equal-count regression")
    run(0,"plan",source,root/"replacement.json",root/"switch")
    rep=root/"switch/plan.json"
    approved=token(load(rep))
    run(0,"apply",source,rep,root/"changed.epro2","--approve",approved)
    run(4,"audit",source,rep,root/"changed.epro2",root/"replacement","--approve",approved)
    print("OK · synthetic local regression")


if __name__=="__main__":
    demo(Path(sys.argv[1]))


"""Make disposable copies of AtlasBench. Do not accept external input boards here."""
from pathlib import Path
from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import sys, json, argparse
from atlas.__main__ import main as atlas
from atlas.archive import Archive, Board, need, load, dump, sha, canonical
from atlas.contract import token
from atlas.verify import net_map

HOME=Path(__file__).resolve().parent
PIN="aff8720848310b5051758cec432a5c40f4f17ed7d3d78fc6155232608bcd32cd"
def run(out,native=None):
    board=HOME/"AtlasBench.epro2"
    approved=load(HOME/"approved.json")
    need(token(approved)==PIN and approved["source"]==sha(board.read_bytes()),"not the approved demo")
    out.mkdir(exist_ok=False,parents=True)
    def command(*args):
        with redirect_stdout(StringIO()):
            return atlas(list(map(str,args)))
    print("01   INPUT   AtlasBench    /    "+approved["intent"]["request"],flush=True)
    need(command("plan",board,HOME/"intent.json",out/"plan")==0,"unresolved hazards")
    plan=out/"plan/plan.json"
    need(token(load(plan))==PIN,"review this plan again")
    print("02   PLAN    "+PIN[:16]+"   11 fields    Q1 protected",flush=True)
    good=out/"candidate.epro2"
    need(command("apply",board,plan,good,"--approve",PIN)==0,"apply failed")
    arc=Archive(good)
    base=Board(Archive(board),"AtlasBench")
    def audit(case,file,expect,extra=()):
        code=command("audit",board,plan,file,out/case,"--approve",PIN,*extra)
        need(code==expect,case+" unexpected status "+str(code))
        result=load(out/case/"result.json")
        diff=result["diff"]
        print(f'     {case:10s} {result["status"]:9s} records {diff["records"]:2d}  '
              f'matched {len(diff["passed"]):2d}/11  '+
              "  ".join([*diff["missing"],*diff["extra"][:1]]),flush=True)
        return result
    print("03   AUDIT   read back each archive",flush=True)
    ok=audit("normal",good,4)
    need(ok["mutation"]["ok"] and len(ok["diff"]["passed"])==11,"positive control")
    # Keep the number of changed records at eleven by undoing exactly one edit.
    q=base.parts["Q1"].fields["Footprint"][0]
    r=base.parts["R1"].key
    undo={r:base.arc.rows[r]}
    # An intentionally wrong package already in this teaching library.
    refresh={q:dict(arc.rows[q],value=base.parts["R2"].link("Footprint"))}
    pads=base.pads(base.parts["Q1"].link("Footprint"))
    pads=sorted(pads,key=lambda v:v[0])
    swap={}
    for i,j in [(0,1),(1,0)]:
        key=("FOOTPRINT",base.parts["Q1"].link("Footprint"),"PAD",pads[i][1])
        swap[key]=dict(pads[i][2],centerX=pads[j][2]["centerX"],centerY=pads[j][2]["centerY"])
    cases={"normal":ok}
    for name,edits in [("omission",undo),("extra",refresh),("same",{**refresh,**undo}),("swap",swap)]:
        path=out/("reject-"+name+".epro2")
        arc.write(edits,path)
        cases[name]=audit(name,path,2)
    d=cases["same"]["diff"]
    need(d["records"]==11 and d["missing"]==["R1.阻值标注@PCB"] and any("Q1.Footprint" in a for a in d["extra"]),"same-count diagnostic")
    need(cases["extra"]["diff"]["records"]==12,"extra")
    need(sum("pin " in v for v in cases["swap"]["diff"]["extra"])==2,"swap")
    need(cases["omission"]["diff"]["missing"]==["R1.阻值标注@PCB"],"omission")
    if native:
        result=audit("native",good,0,("--native",*native))
        check=result["native"]
        for folder in native:
            mapping=net_map(load(Path(folder)/"erc.json"))
            need(len(mapping)==25 and all(mapping[ref,p.uid,n]==net for ref,p in base.parts.items()
                 for n,_,net in base.nets[p.key[-1]]),"pin-to-pad mismatch")
        print(f'04   NATIVE  {check["version"]}  25/25 pins  ERC OK  DRC OK  ratlines {check["after"]["ratlines"]}')
        dump(out/"native-check.json",dict(source=approved["source"],candidate=arc.digest,
             plan=PIN,matchingPads=25,**{k:check[k] for k in ["version","before","after","schematicPins","stable","records","resolved"]}))
    else:
        print("04   OFFLINE   native checks require fresh paired CLI evidence")
    need(approved["source"]==sha(board.read_bytes()),"original changed")
    print("05   DONE    1 positive control  /  4 rejected archives  /  baseline unchanged",flush=True)
    from .view import render
    render(out,base,cases,approved)
    print("     "+str(out/"index.html"),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--native",nargs=2,metavar=("BASE","EDITED"))
    args=p.parse_args()
    run(args.out,args.native)

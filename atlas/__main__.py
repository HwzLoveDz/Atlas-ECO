"""Run with python -m atlas. Each operation has a separate process and output."""
from pathlib import Path
import argparse
import json
import sys
from zipfile import BadZipFile
from .archive import Archive, Board, load, dump, need, canonical, sha
from .contract import resolve, execute, compile_plan, eco_diff, token
from .verify import compare, mutate, native_diff
from .report import write_html


def history(args,b,plan):
    if not args.history:
        return None
    old,ref=args.history
    other=Board(Archive(old),b.name)
    need(ref in plan["linked"] and other.parts[ref].uid==b.parts[ref].uid,
         "historical part not linked by UID")
    return other,ref


def audit(args,b,plan):
    out=args.output
    out.mkdir(parents=True,exist_ok=False)
    archive=Archive(args.candidate)
    result=dict(plan=token(plan),source=b.arc.digest,status="BLOCK",errors=[])
    diff,delta=compare(b,plan,archive)
    result["diff"]=diff
    old=history(args,b,plan)
    if old:
        result["history"]=old[0].risk(old[1])
    if not diff["ok"]:
        result["errors"].append("副本存在未授权差异或漏改。")
    else:
        try:
            probe=mutate(b,plan,delta)
            result["mutation"]=probe
            need(probe["ok"], "规则未识别已知反例 "+str(probe["failed"]))
            if args.native:
                evidence=native_diff(plan,archive.digest,*args.native)
                result["native"]=evidence
                need(evidence["ok"], "重开差异、连通或新增违规，需人工复核。")
                result["status"]="PASS" if evidence["clean"] else "REVIEW"
            else:
                result["status"]="OFFLINE"
        except (ValueError,KeyError,IndexError,TypeError,OSError,BadZipFile) as ex:
            result["errors"].append(str(ex))
    dump(out/"result.json",result)
    write_html(out/"report.html",b,plan,result,old)
    print(result["status"],out/"report.html",*result["errors"])
    return {"PASS":0,"BLOCK":2,"REVIEW":3,"OFFLINE":4}[result["status"]]


def main(argv=None):
    parser=argparse.ArgumentParser(prog="atlas")
    subs=parser.add_subparsers(dest="cmd", required=True)
    for cmd in ["inspect","brief","plan","eco","apply","audit"]:
        p=subs.add_parser(cmd)
        if cmd!="eco":
            p.add_argument("source",type=Path)
        if cmd=="brief":
            p.add_argument("--board",required=True)
            p.add_argument("--request",required=True)
            p.add_argument("--refs",nargs="+")
        elif cmd=="inspect":
            p.add_argument("--board")
            p.add_argument("--refs",nargs="+")
        elif cmd=="plan":
            p.add_argument("intent",type=Path)
            p.add_argument("--eco",type=Path,help="compare suggested ECO selections; never execute the CSV")
        else:
            p.add_argument("plan",type=Path)
            p.add_argument("--approve",required=True,help="exact SHA-256 kept by reviewer")
        if cmd=="eco":
            p.add_argument("csv",type=Path)
        if cmd=="audit":
            p.add_argument("candidate",type=Path)
            p.add_argument("--native",type=Path,nargs=2,metavar=("BASE","AFTER"))
        if cmd in ("plan","audit"):
            p.add_argument("--history",nargs=2,metavar=("EARLIER","REF"))
        if cmd in ("plan","apply","audit"):
            p.add_argument("output",type=Path)
    args=parser.parse_args(argv)
    if args.cmd=="brief":
        from .intake import brief
        print(json.dumps(brief(Board(Archive(args.source),args.board),args.request,args.refs),ensure_ascii=False,indent=2))
    elif args.cmd=="inspect":
        arc=Archive(args.source)
        result={"boards":arc.boards(),"source":arc.digest}
        if args.board:
            b=Board(arc,args.board)
            result.update(stats=b.stats(),references=sorted(b.parts))
            if args.refs:
                result["parts"]=b.inventory(args.refs)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    elif args.cmd=="plan":
        req=load(args.intent)
        b=Board(Archive(args.source),req["board"])
        plan=compile_plan(b,req)
        old=history(args,b,plan)
        args.output.mkdir(parents=True,exist_ok=False)
        dump(args.output/"plan.json",plan)
        selection=eco_diff(args.eco,plan) if args.eco else None
        if selection:
            dump(args.output/"selection.json",selection)
        write_html(args.output/"preview.html",b,plan,history=old,eco=selection)
        print(args.output/"preview.html",token(plan))
        if plan["hazards"]:
            print("STOP",canonical(plan["hazards"]))
            return 2
    elif args.cmd=="eco":
        plan=load(args.plan)
        need(token(plan)==args.approve,"unapproved plan")
        diff=eco_diff(args.csv,plan)
        print(canonical(diff))
        return 0 if diff["ok"] else 2
    else:
        b,plan=resolve(args.source,args.plan,args.approve)
        if args.cmd=="apply":
            need(args.output.suffix.lower()==".epro2","expected fresh .epro2 path")
            execute(b,plan,args.output)
            print("UNVERIFIED",args.output,sha(args.output.read_bytes()))
        else:
            return audit(args,b,plan)
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except (OSError,KeyError,ValueError,TypeError,IndexError,BadZipFile) as exc:
        print("STOP",str(exc),file=sys.stderr)
        sys.exit(2)


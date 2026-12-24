"""Independent comparator. No writer imports. An absent field differs from null."""
from copy import deepcopy
from collections import Counter
from .archive import Board, Archive, canonical, sha, load, need
from pathlib import Path
import json


def changed(before, after):
    return {k:after.get(k) for k in before.keys()|after.keys()
            if k not in before or k not in after or canonical(before[k])!=canonical(after[k])}


def judge(b, plan, actual):
    """Remove ONLY contracted differences from the observation. Every residual is illegal."""
    missing, extra, passed = [], [], []
    residue = dict(actual)
    labels = {i.key:r for r,i in b.parts.items()}
    for r,i in b.parts.items():
        for field, keys in i.fields.items():
            labels.update({k:r+"."+field for k in keys})
    for sub in plan["changes"]:
        k = tuple(sub["record"])
        label = sub["ref"]+"."+sub["field"]+"@"+k[0]
        if k not in residue or not isinstance(residue[k],dict):
            missing.append(label)
            continue
        diff = deepcopy(residue[k])
        row = diff.get("attrs") if len(sub["path"])==2 else diff
        key = sub["path"][-1]
        if not isinstance(row,dict) or row.get(key)!=sub["value"]:
            missing.append(label)
            continue
        passed.append(label)
        exists,old = sub["old"]
        if exists:
            row[key] = old
        else:
            del row[key]
        residue[k]=diff
    for k,v in sorted(residue.items(),key=lambda p:str(p[0])):
        old = b.arc.rows.get(k)
        if canonical(old)==canonical(v):
            continue
        label=labels.get(k, "/".join(map(str,k)))
        if k[2]=="PAD":
            label += " pin "+str((old or v).get("num"))
        if isinstance(v,dict) and isinstance(old,dict):
            keys=[field for field in old.keys()|v.keys()
                  if (field in old)!=(field in v) or canonical(old.get(field))!=canonical(v.get(field))]
            if "attrs" in keys and isinstance(v.get("attrs"),dict) and isinstance(old.get("attrs"),dict):
                keys.remove("attrs")
                keys += ["attrs."+field for field in changed(old["attrs"],v["attrs"])]
            label += " ("+", ".join(sorted(keys))+")"
        extra.append(label)
    return dict(ok=not (missing or extra), passed=passed, missing=missing, extra=extra)


def check_bytes(a,c,plan):
    """Check line history, header, trailing markers and non-record files on the pre-import copy."""
    if a.other!=c.other or a.entry!=c.entry or len(a.lines)!=len(c.lines):
        return ["archive envelope or attachment changed"]
    edits = {a.line[tuple(s["record"])] for s in plan["changes"]}
    for n,(old,new) in enumerate(zip(a.lines,c.lines)):
        if old==new:
            continue
        if n not in edits or old.partition(b"||")[0]!=new.partition(b"||")[0]:
            return [f"unexpected raw record at line {n+1}"]
        if old[len(old.rstrip(b'|\r\n')):]!=new[len(new.rstrip(b'|\r\n')):]:
            return [f"record terminator {n+1}"]
    return []


def compare(b,plan,c,raw=True):
    delta = changed(b.arc.rows,c.rows)
    result = judge(b,plan,delta)
    if raw:
        result["extra"] += check_bytes(b.arc,c,plan)
    elif b.arc.heads.keys()!=c.heads.keys() or b.arc.other!=c.other:
        result["extra"].append("native doc membership or attachment mismatch")
    result.update(ok=not (result["missing"] or result["extra"]), records=len(delta),
                  candidate=c.digest)
    return result,delta


def mutate(b,plan,delta,grader=judge):
    """Copy-on-write mutants operate on live parsed records, not on a list of expected labels."""
    trials = []
    def trial(name,patch,expect_miss=False,expect_extra=False):
        answer=grader(b,plan,patch)
        expected=not (expect_miss or expect_extra)
        trials.append(dict(name=name, expected=expected, accepted=answer["ok"],
            diagnosed=bool(answer["missing"])==expect_miss and bool(answer["extra"])==expect_extra,
            missing=answer["missing"], extra=answer["extra"]))
    trial("control",delta)
    drop=None
    for i,s in enumerate(plan["changes"]):
        k=tuple(s["record"])
        if k not in delta:
            raise ValueError("fail primary diff before mutation")
        patch=deepcopy(delta)
        row=patch[k]
        for field in s["path"][:-1]:
            row=row[field]
        name=s["path"][-1]
        exists,old=s["old"]
        if exists:
            row[name]=old
        else:
            del row[name]
        if patch[k]==b.arc.rows[k]:
            del patch[k]
        label=s["ref"]+"."+s["field"]+"@"+k[0]
        trial("omit "+label,patch,True)
        if i==0:
            drop=patch
        wrong=deepcopy(delta)
        target=wrong[k]
        for field in s["path"][:-1]:
            target=target[field]
        target[name]=s["value"]+" [wrong]"
        trial("wrong "+label,wrong,True,True)
    guards=plan["intent"].get("protect") or []
    ref=(guards or list(plan["linked"]))[0]
    part=b.parts[ref]
    fid=plan["linked"][ref]["package"]
    src=plan["linked"][ref]["source"]
    replacement=src if src!=fid else next((u for t,u in b.arc.docs
                                          if t=="FOOTPRINT" and u!=fid and b.pads(u)),fid+"-other")
    key=next(iter(part.fields.get("Footprint",[])),part.key)
    mod=deepcopy(delta.get(key,b.arc.rows[key]))
    if key==part.key:
        mod["attrs"]["Footprint"]=replacement
    else:
        mod["value"]=replacement
    trial("refresh "+ref, {**delta,key:mod},False,True)
    if key in drop and key==part.key:
        mod=deepcopy(drop[key])
        mod["attrs"]["Footprint"]=replacement
    elif key not in drop and key==part.key:
        mod=deepcopy(b.arc.rows[key])
        mod["attrs"]["Footprint"]=replacement
    trial("same-count "+ref, {**drop,key:mod},True,True)
    pads=b.pads(fid)
    x=pads[0]
    y=next((a for a in pads if a[0]!=x[0] and any(a[2][f]!=x[2][f]
            for f in ("centerX","centerY"))),None)
    need(y, "mutation requires two distinct pads on first protected part")
    swap=dict(delta)
    for u,v in ((x,y),(y,x)):
        swap["FOOTPRINT",fid,"PAD",u[1]]=dict(u[2],centerX=v[2]["centerX"],centerY=v[2]["centerY"])
    trial("swap "+ref+" "+x[0]+"/"+y[0],swap,False,True)
    for kind,field in [("PAD_NET","padNet"),("LINE","endX"),("VIA","centerX")]:
        candidates=[(k,row) for k,row in b.arc.rows.items()
                    if k[:2]==b.pcb and k[2]==kind and field in row]
        if candidates:
            k,v=next(((k,v) for k,v in candidates if v.get("netName",v.get("padNet")) in plan["nets"]),
                     candidates[0])
            value="__unapproved__" if kind=="PAD_NET" else v[field]+1
            trial("alter "+kind,{**delta,k:dict(v,**{field:value})},False,True)
    fn=sum(1 for x in trials if x["accepted"] and not x["expected"])
    fp=sum(1 for x in trials if not x["accepted"] and x["expected"])
    failed=[x["name"] for x in trials if not x["diagnosed"] or x["expected"]!=x["accepted"]]
    return dict(ok=not failed, positives=len(trials)-1, negatives=1,
                falseNegatives=fn,falsePositives=fp,failed=failed,trials=trials)


def net_map(native):
    result={}
    for cid,item in json.loads(native["netlist"])["components"].items():
        props=item["props"]
        ref=props["Designator"]
        uid=props.get("Unique ID",cid)
        for n,pin in item["pinInfoMap"].items():
            key=(ref,uid,n)
            need(key not in result, "nonunique schematic pin")
            result[key]=pin.get("net")
    need(result, "empty schematic mapping")
    return result


def evidence(folder,plan,expected):
    root=Path(folder)
    flags=load(root/"evidence.json")
    need(flags["input"]==expected and flags["board"]==plan["ids"], "native project mismatch")
    need(flags["reopened"] and flags["finished"] and flags["originalUnchanged"]
         and flags["remaining"]==[], "incomplete native run")
    arc=Archive(root/"reopened.epro2")
    need(arc.digest==flags["export"], "reopened copy drift")
    erc,drc=[load(root/(k+".json")) for k in ("erc","drc")]
    for k,data in [("erc",erc),("drc",drc)]:
        need(flags[k]["clean"]==data["clean"] and flags[k]["count"]==len(data["details"]),
             f"inconsistent {k} evidence")
        if "evidenceHashes" in flags:
            need(flags["evidenceHashes"][k]==sha((root/(k+".json")).read_bytes()),"tampered native detail")
    need(erc["pages"]==plan["stats"]["pages"] and drc["ratlines"]==flags["drc"]["ratlines"],
         "page or ratline mismatch")
    return arc,erc,drc,flags


def native_diff(plan,candidate,pre,post):
    a,ae,ad,af=evidence(pre,plan,plan["source"])
    c,ce,cd,cf=evidence(post,plan,candidate)
    need(af["version"]==cf["version"], "CLI mismatch")
    b=Board(a,plan["board"])
    result,_=compare(b,plan,c,raw=False)
    pins=net_map(ae)
    stable=pins==net_map(ce)
    def rules(e,d):
        notices=Counter()
        for v in e["details"]:
            for p in v.get("primitives") or [{}]:
                notices[canonical([v["type"],v["rule"],p])]+=1
        for group in d["details"]:
            for sub in group.get("list",[group]):
                for item in sub.get("list",[sub]):
                    notices[canonical({k:v for k,v in item.items()
                                       if k not in ("globalIndex","parentId","visible")})]+=1
        return notices
    before,after=rules(ae,ad),rules(ce,cd)
    new=list((after-before).elements())
    clean=ce["clean"] and cd["clean"] and not after and cd["ratlines"]==0
    def stats(erc,drc):
        return dict(erc=erc["clean"],drc=drc["clean"],ratlines=drc["ratlines"],
                    ercRules=[dict(rule=e["rule"],severity=e["type"],objects=len(e.get("primitives",[])))
                              for e in erc["details"]],
                    drcRules=[d["name"] for d in drc["details"]])
    consistent=all(v["clean"]== (not v["details"]) for v in (ae,ce,ad,cd))
    return dict(ok=result["ok"] and stable and not new and consistent and cd["ratlines"]<=ad["ratlines"],
                clean=clean,version=cf["version"],before=stats(ae,ad),after=stats(ce,cd),
                diff=result,schematicPins=len(pins),stable=stable,new=new,
                resolved=sum((before-after).values()),protectedPins=sum(n in plan["nets"] for n in pins.values()),
                documents=len(c.docs), records=len(c.rows))


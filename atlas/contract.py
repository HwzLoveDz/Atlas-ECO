"""Compile the host's intent into a closed-world contract bound to the actual board."""
import csv
import io
from copy import deepcopy
from pathlib import Path

from .archive import Archive, Board, canonical, need, sha, load

SYNC = {"阻值标注", "频率标注", "容量标注", "原设计标注", "Datasheet", "Description",
        "Supplier Part", "Manufacturer Part", "Manufacturer", "Supplier"}
BOM = {"Supplier Part", "Manufacturer Part", "Manufacturer", "Supplier", "Datasheet"}
GUARDS = ("all other rows and fields", "schematic pins", "PCB pad nets", "device and footprint",
          "copper, geometry and stack", "attachments", "other boards")


def token(plan):
    return sha(canonical(plan).encode())


def names(values):
    need(isinstance(values, list) and values and all(isinstance(v,str) and v.strip() for v in values)
         and len(values) == len(set(values)), "expected unique nonempty strings")
    return values


def address(instance, field):
    """Allow one storage address only. Reject overrides with ambiguous ownership."""
    keys = instance.fields.get(field, [])
    if keys:
        need(len(keys) == 1 and field not in (instance.body.get("attrs") or {}),
             f"{instance.ref}: ambiguous storage for {field}")
        return keys[0], ["value"]
    need(isinstance(instance.body.get("attrs"),dict), "no attribute map")
    return instance.key, ["attrs",field]


def read(row, path):
    for key in path[:-1]:
        row = row[key]
    return [path[-1] in row, row.get(path[-1])]


def compile_plan(b, intent):
    need(set(intent) <= {"request","board","host","sync","protect","replace"}, "unknown instruction")
    need(b.name == intent["board"] and all(isinstance(intent[k], str) and intent[k].strip()
         for k in ("request","host")), "missing request provenance")
    protected = set(names(intent['protect'])) if intent.get('protect') else set()
    changes, scope, used = [], set(), set()

    def add(item, field, value):
        ref = item.ref
        need(ref not in protected and not item.body.get("locked"), f"{ref} protected or locked")
        need(isinstance(value,str) and value.strip() and len(value) <= 2048, f"{ref} invalid {field}")
        key, path = address(item, field)
        need(not b.arc.rows[key].get("locked"), f"{ref} attribute locked")
        old = read(b.arc.rows[key], path)
        need(old != [True,value], f"{ref}.{field} already set")
        slot = key, tuple(path)
        need(slot not in used, f"{ref}.{field} duplicate")
        used.add(slot)
        changes.append({"ref":ref, "field":field, "record":list(key), "path":path,
                        "old":old, "value":value})
        scope.add(ref)

    for g in intent.get("sync", []):
        need(set(g)=={"refs","fields"}, "bad sync group")
        for ref in names(g["refs"]):
            s,p = b.pair(ref)
            for field in names(g["fields"]):
                need(field in SYNC, f"unsupported field {field}")
                value = s.attributes.get(field)
                if field in BOM - {"Datasheet"}:
                    for item in (s, p):
                        need(item.attributes.get("BOM_"+field) in (None,"",value),
                             f"{ref} BOM conflict in {field}")
                add(p, field, value)

    for sub in intent.get("replace", []):
        need(set(sub)=={"ref","from","to","package","approval","evidence","device"}, "bad replacement request")
        ref, old, new = sub["ref"],sub["from"],sub["to"]
        need(ref not in scope and set(old)==set(new) and
             {"Supplier Part","Manufacturer Part"} <= set(new) <= BOM, "incomplete BOM substitution")
        need(sub["approval"] == "same-pinout-and-electrical-approved" and
             isinstance(sub["evidence"], str) and sub["evidence"].strip(), "compatibility evidence required")
        s,p = b.pair(ref)
        need(s.link("Device")==p.link("Device") and bool(s.link("Device")), "different device links")
        need(sub["package"] and sub["package"]==b.risk(ref)["source"], "package not as approved")
        # Resolve an actual library device already present in this private project.
        # A part-number override that silently leaves Device pointing at the old part is unsafe.
        device_id=sub["device"]
        device=b.arc.meta("DEVICE",device_id)
        attrs=device.get("attributes",{})
        prev=b.arc.meta("DEVICE",s.link("Device")).get("attributes",{})
        need(device_id!=s.link("Device") and device.get("title") and prev, "no distinct candidate device")
        need(attrs.get("Footprint")==sub["package"] and
             attrs.get("Symbol")==s.link("Symbol") and attrs.get("Symbol"),"symbol or footprint differs")
        need(all(attrs.get(f)==v for f,v in new.items()),"candidate device metadata mismatch")
        for key in ("Value","Resistance","Capacitance","Inductance","Pin Count"):
            existing=s.attributes.get(key,prev.get(key))
            if existing or key in attrs:
                need(existing and attrs.get(key)==existing,f"{ref} unequal {key}")
        for key in BOM:
            if key not in new:
                need(prev.get(key)==attrs.get(key),f"{ref} unlisted device field {key}")
        for item in (s,p):
            add(item,"Device",device_id)
            if "DeviceName" in item.attributes:
                add(item,"DeviceName",canonical(dict(uuid=device_id,name=device["title"],source="")))
        for field, target in new.items():
            need(old[field] and s.attributes.get(field)==old[field], f"{ref} wrong source for {field}")
            for item in (s,p):
                for k in (field,"BOM_"+field):
                    if k!=field and k not in item.attributes:
                        continue
                    need(item.attributes.get(k) in (None, "", old[field]), f"{ref} ambiguous {k}")
                    if item.attributes.get(k)!=target:
                        add(item,k,target)
    need(changes, "empty task")
    linked, nets, hazards = {}, set(), []
    for ref in sorted(scope | protected):
        s,p = b.pair(ref)
        risk = b.risk(ref)
        if risk["bindingMismatch"] or risk["padDelta"]:
            hazards.append(risk)
        pins = sorted([[str(n), net] for n,_,net in b.nets[p.key[-1]]], key=canonical)
        need(pins, f"{ref}: no PCB pin map")
        linked[ref] = dict(uid=p.uid, page=b.arc.meta(*s.key[:2])["title"], pins=pins,
                           package=risk["instance"], source=risk["source"])
        nets.update(net for _,net in pins if net)
    return dict(schema=1, source=b.arc.digest, board=b.name, ids=[b.bid,b.sch[1],b.pcb[1]],
                intent=intent, guards=list(GUARDS), changes=changes, linked=linked,
                nets=sorted(nets), hazards=hazards, stats=b.stats())


def resolve(source, frozen, approval):
    plan = load(frozen)
    need(approval == token(plan), "approval does not match signed-off digest")
    b = Board(Archive(source), plan["board"])
    need(token(compile_plan(b,plan["intent"])) == approval, "source or rule drift")
    need(not plan["hazards"], "unresolved pad or binding hazard")
    return b,plan


def execute(b, plan, destination):
    edits = {}
    for c in plan["changes"]:
        key = tuple(c["record"])
        item = edits.setdefault(key, deepcopy(b.arc.rows[key]))
        for name in c["path"][:-1]:
            item = item[name]
        item[c["path"][-1]] = c["value"]
    b.arc.write(edits, destination)


def eco_diff(path, plan):
    """Compare checked actions only, including field values, without trusting row counts."""
    data = Path(path).read_bytes()
    text = data.decode("utf-16" if data.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
    reader = csv.reader(io.StringIO(text), delimiter="\t")
    need(next(reader)[:5]==["变更","动作","对象","导入前","导入后"], "unrecognized ECO header")
    expected = {(c["ref"],c["field"]):c["value"] for c in plan["changes"]}
    need(len(expected)==len(plan["changes"]) and not plan["intent"].get("replace"),
         "ECO table mode requires schematic-to-PCB sync")
    extra, unchecked, count = [], [], 0
    for row in reader:
        if not row:
            continue
        need(len(row)>=5, "short ECO row")
        mark, action, obj, _, value = row[:5]
        if not action and not obj and mark not in ("✓","√"):
            continue
        if not mark:
            unchecked.append(obj)
            continue
        need(mark in ("✓","√"), "unknown selection")
        count += 1
        ref,_,field = obj.partition(":")
        key = ref, {"数据手册":"Datasheet"}.get(field,field)
        if action in ("新增属性","修改属性") and key in expected and expected[key]==value:
            del expected[key]
        else:
            extra.append(obj)
    return dict(checked=count, missing=[r+":"+f for r,f in expected], extra=extra,
                unchecked=unchecked, ok=not (expected or extra))


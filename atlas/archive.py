"""Read JLC Pro archive records and preserve untouched lines, attachments and document order."""
from __future__ import annotations
from collections import defaultdict, Counter
from pathlib import Path
from zipfile import ZipFile
import json
import hashlib
import io
import math


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    obj = {}
    for k, v in pairs:
        need(k not in obj, f"duplicate key: {k}")
        obj[k] = v
    return obj


def load(path):
    return json.loads(Path(path).read_text("utf-8-sig"), object_pairs_hook=unique)


def dump(path, obj):
    with Path(path).open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


class Archive:
    def __init__(self, path):
        self.path = Path(path)
        self.contents = self.path.read_bytes()
        self.digest = sha(self.contents)
        self.rows, self.line, self.heads, self.other = {}, {}, {}, {}
        with ZipFile(io.BytesIO(self.contents)) as z:
            need(len(set(z.namelist())) == len(z.namelist()), "duplicate archive entry")
            need(sum(i.file_size for i in z.infolist()) <= 350_000_000, "oversized input")
            self.entry, = [k for k in z.namelist() if k.lower().endswith(".epru")]
            for name in z.namelist():
                need(".." not in name.replace("\\", "/").split("/") and
                     not name.startswith(("/", "\\")) and ":" not in name, "unsafe member name")
                if name != self.entry:
                    self.other[name] = sha(z.read(name))
            raw = z.read(self.entry)
        self.lines = raw.splitlines(keepends=True)
        doc = None
        for n, record in enumerate(self.lines):
            if not record.strip():
                continue
            left, sep, right = record.rstrip(b"\r\n").partition(b"||")
            need(sep, "invalid record")
            header = json.loads(left, object_pairs_hook=unique)
            typ = header["type"]
            body = json.loads(right.removesuffix(b"|") or b"null", object_pairs_hook=unique)
            if typ == "DOCHEAD":
                doc = body["docType"], body["uuid"]
                self.heads[doc] = body
                continue
            need(doc, "missing DOCHEAD")
            key = (*doc, typ, header.get("id"))
            if body is None:
                self.rows.pop(key, None)
                self.line.pop(key, None)
            else:
                self.rows[key], self.line[key] = body, n
        self.deleted = {k[:2] for k in self.rows if k[2] == "DELETE_DOC"}
        self.docs = defaultdict(dict)
        for k, v in self.rows.items():
            if k[:2] not in self.deleted:
                self.docs[k[:2]][k[2:]] = v

    def write(self, edits, destination):
        """Replace only the final live record at each approved address; never extract."""
        target = Path(destination)
        lines = list(self.lines)
        for key, value in edits.items():
            n = self.line[key]
            old = lines[n]
            end = old[len(old.rstrip(b"\r\n")):]
            tail = b"|" if old.rstrip(b"\r\n").endswith(b"|") else b""
            lines[n] = old.partition(b"||")[0] + b"||" + canonical(value).encode() + tail + end
        with ZipFile(io.BytesIO(self.contents)) as src, ZipFile(target, "x") as out:
            for member in src.infolist():
                data = b"".join(lines) if member.filename == self.entry else src.read(member)
                out.writestr(member, data)

    def meta(self, kind, uid):
        return self.docs.get((kind, uid), {}).get(("META", "META"), {})

    def boards(self):
        return {uid:self.meta(t, uid)["title"] for t, uid in self.docs if t == "BOARD"}


class Instance:
    def __init__(self, doc, cid, body, records):
        self.key = (*doc, "COMPONENT", cid)
        self.body = body
        self.attributes = dict(body.get("attrs") or {})
        self.fields = defaultdict(list)
        for aid, row in records:
            name, value = row["key"], row.get("value")
            self.fields[name].append((*doc, "ATTR", aid))
            if value not in (None, ""):
                prev = self.attributes.get(name)
                if name in ("Unique ID", "Designator", "Footprint", "Device"):
                    need(prev in (None, "", value), f"conflicting {name} {cid}")
                self.attributes[name] = value
        self.ref = self.attributes.get("Designator")
        self.uid = self.attributes.get("Unique ID")

    def link(self, field):
        raw = self.attributes.get(field + "Name") or {}
        named = (json.loads(raw) if isinstance(raw, str) else raw).get("uuid")
        plain = self.attributes.get(field)
        need(not (plain and named and plain != named), f"{self.ref}: ambiguous {field}")
        return plain or named


class Board:
    def __init__(self, archive, name):
        self.arc, self.name = archive, name
        self.bid, = [i for i, title in archive.boards().items() if title == name]
        def children(kind, field, parent):
            return [d for d in archive.docs if d[0] == kind and archive.meta(*d).get(field) == parent]
        self.pcb, = children("PCB", "board", self.bid)
        sch, = children("SCH", "board", self.bid)
        self.sch = sch
        self.pages = children("SCH_PAGE", "schematic", sch[1])
        need(self.pages, "no schematic pages")
        self.parts, self.symbols = {}, defaultdict(list)
        self.nets = defaultdict(list)
        for doc in [self.pcb, *self.pages]:
            data = archive.docs[doc]
            attrs = defaultdict(list)
            for (t, k), row in data.items():
                if t == "ATTR":
                    attrs[row.get("parentId")].append((k, row))
                if t == "PAD_NET" and doc == self.pcb:
                    _, cid, num, pad = json.loads(k)
                    self.nets[cid].append((num, pad, row["padNet"]))
            for (t, k), row in data.items():
                if t != "COMPONENT":
                    continue
                item = Instance(doc, k, row, attrs[k])
                if doc == self.pcb:
                    need(item.ref and item.ref not in self.parts, f"PCB designator collision {item.ref}")
                    self.parts[item.ref] = item
                elif item.ref:
                    self.symbols[item.ref].append(item)

    def pair(self, ref):
        part = self.parts.get(ref)
        need(part and part.uid and len(self.symbols.get(ref, [])) == 1,
             f"{ref}: need one schematic and PCB instance")
        symbol, = self.symbols[ref]
        need(part.uid == symbol.uid, f"{ref}: Unique ID mismatch")
        return symbol, part

    def pads(self, fid):
        return [(p["num"], k, p) for (t,k),p in self.arc.docs.get(("FOOTPRINT",fid),{}).items() if t=="PAD"]

    def risk(self, ref, tolerance=0.0001):
        symbol, part = self.pair(ref)
        device = self.arc.meta("DEVICE", symbol.link("Device")).get("attributes", {})
        sid = symbol.link("Footprint") or device.get("Footprint")
        pid = part.link("Footprint") or self.arc.meta("DEVICE", part.link("Device")).get("attributes", {}).get("Footprint")
        need(sid and pid and self.pads(sid) and self.pads(pid), f"{ref}: no resolvable pads")
        binding = (self.arc.meta("FOOTPRINT",pid).get("source") or "").split("|")[0]
        def centers(fid):
            result = defaultdict(list)
            for number, _, pad in self.pads(fid):
                xy = [pad["centerX"], pad["centerY"]]
                need(all(math.isfinite(v) for v in xy), "invalid center")
                result[number].append(xy)
            return {n:sorted(ps) for n,ps in result.items()}
        a, b = centers(sid), centers(pid)
        delta = {}
        for number in sorted(a.keys() | b.keys()):
            x, y = a.get(number, []), b.get(number, [])
            dist = max((math.dist(i,j)*0.0254 for i,j in zip(x,y)), default=0)
            if len(x) != len(y) or dist > tolerance:
                delta[number] = dict(sourceMil=x, instanceMil=y,
                                     mm=round(dist,6) if len(x)==len(y) else None)
        return dict(ref=ref, padDelta=delta, source=sid, instance=pid,
                    bindingMismatch=sid != pid and binding != sid, tolerance_mm=tolerance)

    def inventory(self, refs):
        result = {}
        for ref in sorted(refs):
            symbol, part = self.pair(ref)
            sch, pcb = symbol.attributes, part.attributes
            result[ref] = dict(uid=part.uid, page=self.arc.meta(*symbol.key[:2])["title"],
                sch={k:v for k,v in sch.items() if isinstance(v,str) and
                     (k in FIELDS or k.startswith("BOM_"))},
                pcb={k:v for k,v in pcb.items() if isinstance(v,str) and
                     (k in FIELDS or k.startswith("BOM_"))},
                nets=sorted([str(n),v] for n,_,v in self.nets[part.key[-1]]),
                risk=self.risk(ref))
        return result

    def stats(self):
        kinds = Counter(t for t,_ in self.arc.docs[self.pcb])
        return dict(board=self.name, pages=len(self.pages), components=len(self.parts),
                    lines=kinds["LINE"], vias=kinds["VIA"], padNets=kinds["PAD_NET"])


FIELDS = {"阻值标注","频率标注","容量标注","原设计标注","Datasheet","Description",
          "Supplier Part","Manufacturer Part","Manufacturer","Value","Supplier","Package"}


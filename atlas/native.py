"""Real JLCEDA Pro CLI runner. Linux/Xvfb only. No shared bridge, no cloud writes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def project_files(index):
    check(index.is_file() and not index.is_symlink(), "need regular project file")
    if index.suffix.lower()==".epro2":
        return [index]
    root=index.parent
    check(len(list(root.glob("*.eprj3")))==1,"ambiguous project folder")
    paths=[index]
    for directory in ("pcb","sch","panel"):
        top=root/directory
        check(not top.is_symlink(), "no linked EDA folders")
        for path in sorted(top.rglob("*")):
            check(not path.is_symlink(), "no linked project members")
            if path.is_file():
                paths.append(path)
    check(len(paths)>1 and sum(p.stat().st_size for p in paths)<450_000_000,"missing or oversized native data")
    return paths


def input_digest(index):
    if index.suffix.lower()==".epro2":
        return digest(index)
    return hashlib.sha256(json.dumps([(p.relative_to(index.parent).as_posix(),digest(p))
        for p in project_files(index)]).encode()).hexdigest()


class Bridge:
    def __init__(self, exe, root, out):
        self.exe, self.root, self.out = exe, root, out
        self.env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1", LANG="C.UTF-8",
                        ELECTRON_OZONE_PLATFORM_HINT="x11", ATLAS_RUN=str(root))
        for name in ("WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"):
            self.env.pop(name, None)
        for key in ("CONFIG_HOME", "DATA_HOME", "CACHE_HOME", "RUNTIME_DIR"):
            d = root / key
            d.mkdir(mode=0o700)
            self.env["XDG_" + key] = str(d)
        self.sessions = set()
        self.info = {"pid": os.getpid(), "sessions": [], "calls": []}

    def record(self):
        (self.out / "evidence.json").write_text(json.dumps(self.info, ensure_ascii=False, indent=2))

    def owned(self):
        match = ("ATLAS_RUN=" + str(self.root)).encode()
        for d in Path("/proc").glob("[0-9]*"):
            try:
                if match in (d / "environ").read_bytes().split(b"\0"):
                    yield int(d.name)
            except OSError:
                pass

    def call(self, *args, raw=False):
        self.info["calls"].append(args[0])
        self.record()
        f = self.root / "cli"
        # The bridge keeps inherited descriptors open. Never use a shared pipe here.
        with f.open("wb") as stream, (self.out / "client.log").open("ab") as log:
            result = subprocess.run([self.exe, *args], cwd=self.root, env=self.env,
                                    stdout=stream, stderr=log, timeout=185)
        data = f.read_text(errors="replace")
        if raw:
            return data
        try:
            message = json.loads(data)
        except ValueError:
            raise RuntimeError(f"{args[0]} exit {result.returncode}: {data[:260]}")
        check(result.returncode == 0 and message.get("ok"), str(message)[:600])
        return message.get("value")

    def open(self, path=None):
        args = ["--path", str(path)] if path else []
        result = self.call("open", *args, "--headless", "false" if path else "true")
        check(list(self.owned()), "cannot establish isolated process ownership")
        self.sid = result["sessionId"]
        self.sessions.add(self.sid)
        self.info["sessions"].append(self.sid)
        self.info["pids"] = list(self.owned())
        self.record()

    def close(self):
        self.call("session", "close", "--session", self.sid, "--destroy")
        self.sessions.remove(self.sid)

    def invoke(self, js):
        f = self.root / "call.js"
        f.write_text(js)
        return self.call("invoke", "--session", self.sid, "--code-file", str(f), "--timeout", "150000")

    def cleanup(self):
        for sid in list(self.sessions):
            self.sid = sid
            try:
                self.close()
            except Exception as exc:
                self.info["closeWarning"] = str(exc)
        # Only processes that inherited this fresh per-run environment qualify.
        for sig in [signal.SIGTERM, signal.SIGKILL]:
            for pid in list(self.owned()):
                try:
                    os.kill(pid, sig)
                except ProcessLookupError:
                    pass
            for _ in range(20):
                if not list(self.owned()):
                    break
                time.sleep(0.15)
        self.info["remaining"] = list(self.owned())
        self.record()
        check(not self.info["remaining"], "isolated client still running")

    def start(self):
        help_text = self.call("--help", raw=True)
        self.info["version"] = next(x.strip() for x in help_text.splitlines() if "EDA Pro" in x)
        for cmd in ("open", "invoke", "session"):
            check(cmd in self.call(cmd, "--help", raw=True).lower(), "missing " + cmd)
        for api in ("SCH_Drc", "PCB_Drc", "DMT_EditorControl", "SYS_FileManager"):
            (self.out / (api + ".txt")).write_text(self.call("doc", "api", api, raw=True))
        doctor = self.call("doctor")
        self.info["initial"] = doctor
        check(doctor.get("connected") is False, "shared bridge active")
        print(self.info["version"], flush=True)

    def import_copy(self, source):
        local = self.root / "input.epro2"
        shutil.copyfile(source, local)
        folder = self.root / "offline"
        folder.mkdir()
        self.open()
        result = self.invoke(f"""
const f=await eda.sys_FileSystem.readFileFromFileSystem({json.dumps(str(local))});
if(!f) throw Error("no copy");
return eda.sys_FileManager.importProjectByProjectFile(f,"JLCEDA Pro",undefined,
  {{operation:"Offline Client Local Path", folderPath:{json.dumps(str(folder))}}});""")
        self.info["project"] = result["uuid"]
        time.sleep(3)
        self.close()
        path, = folder.rglob("*.eprj3")
        return path

    def select(self, path, board):
        self.open(path)
        time.sleep(5)
        for _ in range(55):
            data = self.invoke("""return {project:(await eda.dmt_Project.getCurrentProjectInfo())?.uuid,
                                   boards:await eda.dmt_Board.getAllBoardsInfo()};""")
            target = [b for b in data.get("boards") or [] if b.get("name") == board]
            if data.get("project") and data["project"] == self.info.get("project",data["project"]) and len(target) == 1:
                b = target[0]
                if (b.get("pcb") or {}).get("uuid") and (b.get("schematic") or {}).get("page"):
                    break
            time.sleep(1)
        else:
            raise RuntimeError("target not ready " + str(data)[:350])
        self.info.setdefault("project",data["project"])
        ids = [b["uuid"], b["schematic"]["uuid"], b["pcb"]["uuid"]]
        check(ids == self.info.setdefault("board", ids), "board changed")
        self.setup = "const P=" + json.dumps(data["project"]) + ", ids=" + json.dumps(ids) + ";\n" + PRELUDE
        self.record()
        print("loaded", board, ids, flush=True)

    def verify(self, path, board):
        self.select(path, board)
        saved = self.invoke(self.setup + """
await activate(ids[2]);
return await eda.pcb_Document.save();""")
        check(saved is True, f"save failed: {saved}")
        time.sleep(2)
        self.close()
        time.sleep(2)
        self.select(path, board)
        self.info["reopened"] = True
        for kind, code in (("erc", ERC), ("drc", DRC)):
            value = self.invoke(self.setup + code)
            (self.out / (kind + ".json")).write_text(json.dumps(value, ensure_ascii=False))
            self.info.setdefault("evidenceHashes",{})[kind] = digest(self.out / (kind + ".json"))
            check(isinstance(value["details"], list) and type(value["clean"]) is bool, kind)
            self.info[kind] = {k:v for k,v in value.items() if k not in ("details","netlist")}
            self.info[kind]["count"] = len(value["details"])
            print(kind, self.info[kind], flush=True)
        blob = self.invoke(self.setup + """
await activate(ids[2]);
const f=await eda.sys_FileManager.getProjectFile('Atlas',undefined,'epro2');
if(!f?.size) throw Error("export failed");
return new Promise((resolve,reject)=>{let r=new FileReader();r.onload=()=>resolve(r.result.split(',')[1]);
r.onerror=reject;r.readAsDataURL(f)});""")
        file = self.out / "reopened.epro2"
        file.write_bytes(base64.b64decode(blob, validate=True))
        self.info["export"] = digest(file)
        self.close()


PRELUDE = """
if((await eda.dmt_Project.getCurrentProjectInfo())?.uuid!==P)throw Error("identity");
const matches=(await eda.dmt_Board.getAllBoardsInfo()).filter(b=>b.uuid===ids[0]&&
  b.schematic?.uuid===ids[1]&&b.pcb?.uuid===ids[2]);
if(matches.length!==1)throw Error("board");
const dt=eda.dmt_EditorControl, pages=matches[0].schematic.page;
async function activate(id){
 const tab=await dt.openDocument(id);
 if(tab!==id+'@'+P)throw Error("unexpected tab "+tab);
 await dt.activateDocument(tab);
 if(!await dt.waitForDocumentReady(id))throw Error("document loading");
 const d=await eda.dmt_SelectControl.getCurrentDocumentInfo();
 if(d?.tabId!==tab||d.parentProjectUuid!==P||d.uuid!==id||d.readOnly)throw Error("wrong scope");
}
"""
ERC = """
for(const page of pages)await activate(page.uuid);
if(!(await eda.sch_Document.waitForAllDocsConsistent()).ok)throw Error("pages inconsistent");
const netlist=await eda.sch_Netlist.getNetlist('JLCEDA');
if(!JSON.parse(netlist)?.components)throw Error("missing netlist");
return {pages:pages.length,netlist,details:await eda.sch_Drc.check(true,false,true),
        clean:await eda.sch_Drc.check(true,false,false)};
"""
DRC = """
await activate(ids[2]);
const details=await eda.pcb_Drc.check(true,false,true), clean=await eda.pcb_Drc.check(true,false,false);
const rat=await eda.pcb_Document.getRatlines();
if(!Number.isFinite(rat?.total))throw Error("missing ratlines");
return {details,clean,ratlines:rat.total};
"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("board")
    p.add_argument("out", type=Path)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--keep-local",action="store_true",help="retain the closed .eprj3 copy")
    args = p.parse_args()
    check(args.source.suffix.lower() in (".epro2",".eprj3"), "need .epro2 or closed .eprj3")
    if args.source.suffix.lower()==".eprj3":
        check(args.source.resolve().parent not in args.out.resolve().parents, "use a separate output directory")
    before = input_digest(args.source)
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="atlas-") as tmp:
        runner = Bridge(args.cli.resolve(), Path(tmp), args.out.resolve())
        runner.info["input"] = before
        try:
            runner.start()
            if args.source.suffix.lower() == ".eprj3":
                check(not any(Path(str(args.source)+x).exists() for x in ("-wal","-journal","-shm")),
                      "close the source before copying")
                path = Path(tmp) / "offline" / args.source.stem / args.source.name
                for member in project_files(args.source):
                    dest = path.parent/member.relative_to(args.source.parent)
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(member,dest)
                check(before==input_digest(path),"source changed during copy")
            else:
                path = runner.import_copy(args.source)
            runner.verify(path, args.board)
            if args.keep_local:
                time.sleep(2)
                check(not any(Path(str(path)+x).exists() and Path(str(path)+x).stat().st_size
                              for x in ("-wal","-journal")), "uncheckpointed native copy")
                isolated = path.parents[0]
                copied = args.out / "project"
                shutil.copytree(isolated,copied)
                runner.info["local"]=dict(name=path.name,digest=input_digest(copied/path.name), files=sum(x.is_file() for x in copied.rglob("*")))
            runner.info["finished"] = True
        except Exception as exc:
            runner.info["error"] = str(exc)
            raise
        finally:
            runner.cleanup()
            runner.info["originalUnchanged"] = before == input_digest(args.source)
            runner.record()
            check(runner.info["originalUnchanged"], "source changed externally")


if __name__ == "__main__":
    main()


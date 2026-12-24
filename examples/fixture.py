"""Original synthetic JLC record fixtures. Not fabrication files. No third-party designs."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo
from atlas.archive import canonical

REFS=["R"+str(i) for i in range(1,10)]+["Y1","J6","Q1"]


def build(file, mirrored=False):
    records=[]
    def row(kind,rid,**body):
        records.append(canonical(dict(type=kind,id=rid,ticket=len(records)+1))+"||"+canonical(body)+"|\n")
    def doc(kind,uid,**meta):
        row("DOCHEAD",None,docType=kind,uuid=uid)
        row("META","META",**meta)
    doc("BOARD","board",title="Bench")
    doc("SCH","sch",title="Control",board="board")
    for d,supplier,mpn in [("dev-R1","EX-R1","DEMO-R1"),("dev-alt","EX-ALT","DEMO-ALT")]:
        doc("DEVICE",d,title=mpn,attributes={"Supplier Part":supplier,"Manufacturer Part":mpn,
            "Symbol":"res","Footprint":"fp","Value":"1 kΩ"})
    doc("SYMBOL","res",title="R")
    doc("SCH_PAGE","sheet",schematic="sch",title="01 / Signals")
    for i,ref in enumerate(REFS):
        attrs={"Designator":ref,"Unique ID":"ref-"+ref,"Footprint":"fp" if ref!="Q1" else "sot",
               "Device":"dev-"+ref,"Supplier Part":"EX-"+ref,"Manufacturer Part":"DEMO-"+ref,
               "BOM_Supplier Part":"EX-"+ref}
        if ref=="R1":
            attrs["Symbol"]="res"
            attrs["Value"]="1 kΩ"
        if ref.startswith("R"):
            attrs["阻值标注"]=str(i+1)+" kΩ"
        elif ref=="Y1":
            attrs["频率标注"]="16 MHz"
        elif ref=="J6":
            attrs["Datasheet"]="https://example.invalid/data"
        row("COMPONENT",ref,attrs=attrs)
    doc("PCB","pcb",title="Control",board="board")
    for i,ref in enumerate(REFS):
        attrs={"Designator":ref,"Unique ID":"ref-"+ref,"Device":"dev-"+ref,
               "BOM_Supplier Part":"EX-"+ref}
        if ref=="R1":
            attrs["DeviceName"]=canonical(dict(uuid="dev-R1",name="DEMO-R1",source=""))
        x,y=(i%4)*100,(i//4)*80
        row("COMPONENT",ref,attrs=attrs,x=x,y=y,angle=0,layerId=1,locked=False)
        row("ATTR",ref+"-fp",key="Footprint",value="sot-local" if ref=="Q1" else "fp",parentId=ref)
        for n in range(1,4 if ref=="Q1" else 3):
            row("PAD_NET",canonical(["PAD_NET",ref,str(n),"pad"+str(n)]),padNet="GND" if n==2 else "SIG")
        row("LINE","l"+ref,netName="SIG",startX=x,startY=y,endX=x+100,endY=y,width=6)
    row("VIA","test",centerX=12,centerY=0,netName="SIG")
    for lib in ("fp","sot","sot-local"):
        doc("FOOTPRINT",lib,source="sot|v1" if lib=="sot-local" else "",title="0402" if lib=="fp" else "SOT")
        for n in range(1,3 if lib=="fp" else 4):
            x=[-20,20,0][n-1]
            if mirrored and lib=="sot":
                x=-x
            row("PAD","pad"+str(n),num=str(n),centerX=x,centerY=22 if n==3 else -18,
                defaultPad=dict(width=18,height=20))
    with ZipFile(file,"x") as z:
        z.writestr(ZipInfo("Bench.epru"),"".join(records).encode())
        z.writestr(ZipInfo("KEEP.txt"),b"protected\n")


def intent():
    return dict(board="Bench",host="Codex / GPT-6 · synthetic replay",
        request="把 R1 到 R9 的阻值标注、Y1 的频率标注和 J6 的数据手册同步到 PCB。保留 Q1。",
        sync=[dict(refs=REFS[:9],fields=["阻值标注"]),dict(refs=["Y1"],fields=["频率标注"]),
              dict(refs=["J6"],fields=["Datasheet"])],protect=["Q1"])


def replacement():
    return dict(board="Bench",host="Codex / GPT-6 · synthetic replay",protect=["Q1"],
        request="R1 已确认兼容，只改双端采购字段，保留 Q1。",
        replace=[{"ref":"R1","from":{"Supplier Part":"EX-R1","Manufacturer Part":"DEMO-R1"},
            "to":{"Supplier Part":"EX-ALT","Manufacturer Part":"DEMO-ALT"},
            "package":"fp","device":"dev-alt","approval":"same-pinout-and-electrical-approved",
            "evidence":"Synthetic fixture: identical two-pad 0402, 1 kΩ, matching ratings and tolerances."}])


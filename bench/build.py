"""Write an original 11-resistor, 3-terminal teaching coupon. No source board needed."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib,json,sys

def code(s):
    return hashlib.sha256(("atlas.edu.01/"+s).encode()).hexdigest()[:16]

def js(v):
    return json.dumps(v,ensure_ascii=False,separators=(",",":"))

def create(destination):
    stream=[]
    def rec(t,id=None,**v):
        n=len(stream)+1
        header=dict(type=t,ticket=n)
        if id is not None:
            header.update(id=id,firstTicket=n)
        stream.append(js(header)+"||"+js(v)+"|\n")
    def doc(kind,name,title,**kw):
        rec('DOCHEAD',docType=kind,client=code("atlas"),uuid=code(name),updateTime=1798100000000,
            version='1798100000000',editVersion='4.1.126',user=dict(uuid=code("atlas")))
        rec("META","META",title=title,**kw)
    def attr(parent,k,val,x=None,y=None,visible=False,**opt):
        rec("ATTR",code(parent+"/"+k),parentId=parent,key=k,value=val,keyVisible=False,
            valueVisible=visible,x=x,y=y,rotation=0,color="#163852",fillColor="#163852",
            fontFamily="Arial",fontSize=14,fontWeight=False,italic=False,underline=False,
            strikeout=False,align="CENTER_MIDDLE" if visible else None,locked=False,zIndex=len(stream),**opt)
    def layers():
        rec("CANVAS","CANVAS",originX=0,originY=0,unit="mil",gridXSize=5,gridYSize=5,
            snapXSize=5,snapYSize=5,gridType="NONE",multiGridType="NONE",highlightValue=.5)
        for i,t in enumerate("TOP BOTTOM TOP_SILK BOT_SILK TOP_SOLDER_MASK BOT_SOLDER_MASK TOP_PASTE_MASK BOT_PASTE_MASK TOP_ASSEMBLY BOT_ASSEMBLY OUTLINE MULTI DOCUMENT MECHANICAL".split(),1):
            color={1:"#cc3333",2:"#337edd",3:"#ffcc66",11:"#d02cd0"}.get(i,"#a7c6cc")
            rec('LAYER',js(["LAYER",i]),layerId=i,layerType=t,layerName=t.replace("_"," ").title(),
                use=True,show=True,locked=False,activeColor=color,activateTransparency=1,
                inactiveColor=color,inactiveTransparency=.45)
        rec("ACTIVE_LAYER","ACTIVE_LAYER",layerId=1)
    def named(t,name):
        return js(dict(name=name,source="",uuid=code(t)))
    def p_attr(parent,k,val,x,y,show=False):
        rec("ATTR",code(parent+"/"+k),partitionId="",groupID=0,parentId=parent,layerId=3,
            x=x-24 if show else None,y=y-10 if show else None,key=k,value=val,keyVisible=False,valueVisible=show,fontFamily="default",
            fontSize=23,strokeWidth=4,bold=0,italic=0,origin="LEFT_BOTTOM",angle=0,reverse=False,
            expansion=0,mirror=False,locked=False,zIndex=len(stream),specialColor=None)
    def net(n):
        rec('NET',js(['NET',n]),netType=None,specialColor=None,retLine=True,
            differentialName=None,isPositiveNet=False,equalLengthGroupName=None)
    def poly(points,layer,width,outline=False):
        rec("POLY",code(str(points)),partitionId="",groupId=0,netName="",layerId=layer,width=width,
            path=points,locked=False,zIndex=len(stream),specialColor=None,
            polyType="BOARD_OUTLINE" if outline else "NORMAL")
    def symbol(q):
        family="TAP" if q else "LINK"
        part=family+".1"
        doc('SYMBOL',family,family,tags=[],docType=2,source="",description="")
        rec("CANVAS","CANVAS",originX=0,originY=0)
        rec("PART",part,BBOX=[-30,-26,30,26],title=part)
        meta=dict(partId=part,groupId="",locked=False)
        for i,(x,y,angle) in enumerate(([(-30,15,0),(-30,-15,0),(30,0,180)] if q else [(-30,0,0),(30,0,180)]),1):
            pid="e"+str(i)
            rec('PIN',pid,**meta,zIndex=i,display=True,x=x,y=y,length=12,rotation=angle,color=None,pinShape="NONE")
            for key,val in [('Pin Name',str(i)),('Pin Number',str(i)),('Pin Type','Passive')]:
                attr(pid,key,val,partId=part,groupId="",version="2.0")
        height=24 if q else 8
        rec("RECT","e8",**meta,zIndex=8,dotX1=-18,dotY1=height,dotX2=18,dotY2=-height,
            radiusX=0,radiusY=0,rotation=0,strokeColor="#08635f",strokeStyle="SOLID",
            fillColor=None,strokeWidth=2,fillStyle="NONE")
        attr("","Designator","Q?" if q else "R?",partId=part,groupId="",version="2.0")
    pins={"LINK":[(-35,0),(35,0)],"TAP":[(-50,50),(-50,-50),(50,0)]}
    rec('DOCHEAD',docType="CONFIG",client=code("atlas"),uuid="CONFIG",updateTime=1798100000000,
        version='1798100000000',editVersion='4.1.126',user=dict(uuid=code("atlas")))
    rec("UNIVERSAL","UNIVERSAL",allowLibRename=True,defaultNetName=True,wireMultipleNet=True,
        netFlagCrossLayerConnection=True,netLabelCrossPageConnection=True,busGenerateNetClass=True,
        relevanceDisplayRow="SINGLE",relevanceBelongSchPage="NAME",relevanceLocation="ZONE",
        multipartCrossLayer=True,nonElectronicAddIntoBom=False,nonElectronicUpdatePcb=False)
    rec("META","META",defaultSheet=code("page"))
    for typ in pins:
        symbol(typ=="TAP")
        doc("FOOTPRINT","fp"+typ,"ATLAS_"+typ,description="",tags=[],source="")
        layers()
        net("")
        for i,(x,y) in enumerate(pins[typ],1):
            rec("PAD","e"+str(i),groupId=0,layerId=1,netName="",num=str(i),centerX=x,centerY=y,padAngle=0,
                hole=None,defaultPad=dict(padType="RECT",width=40,height=44,radius=15),specialPad=[],
                padOffsetX=0,padOffsetY=0,relativeAngle=None,plated=False,padType="NORMAL",
                topSolderExpansion=None,bottomSolderExpansion=None,topPasteExpansion=None,bottomPasteExpansion=None,
                locked=False,zIndex=i,connectMode=None,spokeSpace=None,spokeWidth=None,spokeAngle=None,
                unusedInnerLayers=[],padLen=0,attrsMap={})
        ht=86 if typ=="TAP" else 34
        w=90 if typ=="TAP" else 68
        poly([-w,-ht,"L",w,-ht,"L",w,ht,"L",-w,ht,"L",-w,-ht],3,4)
        if typ=="TAP":poly([-69,8,"L",-44,8],3,6)
        doc('DEVICE','dev'+typ,'ATLAS_'+typ,tags=[],source="",images=[],attributes={
            "Name":"ATLAS_"+typ,"Symbol":code(typ),"Footprint":code("fp"+typ),
            "Add into BOM":"yes","Convert to PCB":"yes","Designator":"Q?" if typ=="TAP" else "R?"})
    doc("BOARD","board","AtlasBench",zIndex=1)
    doc("SCH","sch","SCH_AtlasBench",source="",board=code("board"),zIndex=None)
    doc("SCH_PAGE","page","01_Resistor_ladder",source="",schematic=code("sch"),zIndex=1)
    rec("CANVAS","CANVAS",originX=0,originY=0)
    def wire(n,points):
        parent=code("wire"+n)
        rec('WIRE',parent,zIndex=len(stream),locked=False)
        for j,((x,y),(u,v)) in enumerate(zip(points,points[1:])):
            rec("LINE",code(n+"wire"+str(j)),fillColor=None,fillStyle=None,strokeColor="#148067",
                strokeStyle="SOLID",strokeWidth=2,startX=x,startY=y,endX=u,endY=v,lineGroup=parent)
        x,y=points[0]
        if n.startswith("N"):
            x=(x+points[-1][0])/2
        elif n in ("HIGH","LOW"):
            x=115
        elif n=="MIDtap":
            x=350
        attr(parent,"NET",n.removesuffix("tap"),x,y+10)
    names=['HIGH']+['N%02d'%i if i!=6 else 'MID' for i in range(1,11)]+['LOW']
    comps=[]
    for i in range(12):
        r="R"+str(i+1) if i<11 else "Q1"
        kind="LINK" if i<11 else "TAP"
        uid=code('uid'+r)
        x,y,rot=(300+125*i,-160,0) if i<6 else ((925-125*(i-6),-440,180) if i<11 else (175,-300,0))
        value="TAP" if i==11 else str(i+1)+" kOhm"
        cid=code("sch"+r)
        dn=named("dev"+kind,"ATLAS_"+kind)
        fn=named("fp"+kind,"ATLAS_"+kind)
        rec("COMPONENT",cid,partId=kind+".1",x=x,y=y,rotation=rot,isMirror=False,
            zIndex=len(stream),locked=False,attrs=dict(DeviceName=dn,FootprintName=fn))
        for key,val in {"Symbol":code(kind),"Device":code("dev"+kind),"Footprint":code("fp"+kind),
                "Add into BOM":"yes","Convert to PCB":"yes","Unique ID":uid,"Name":"ATLAS_"+kind}.items():
            attr(cid,key,val)
        attr(cid,"Designator",r,x,y+(45 if i==11 else 26),True)
        if i<11:
            attr(cid,"阻值标注",value,x,y-26,True)
        coords=(350+i*170,440,0) if i<6 else ((1200-170*(i-6),100,180) if i<11 else (160,270,0))
        comps.append((r,uid,kind,dn,*coords,names[i:i+2] if i<11 else ["HIGH","LOW","MID"]))
    wire("HIGH",[(145,-285),(90,-285),(90,-160),(270,-160)])
    wire("LOW",[(145,-315),(90,-315),(90,-440),(395,-440)])
    for i in range(1,6):
        x=300+(i-1)*125
        wire(names[i],[(x+30,-160),(x+95,-160)])
    wire("MID",[(955,-160),(1030,-160),(1030,-300),(1030,-440),(955,-440)])
    wire("MIDtap",[(205,-300),(1030,-300)])
    for i in range(7,11):
        x=925-(i-7)*125
        wire(names[i],[(x-30,-440),(x-95,-440)])
    doc("PCB","pcb","PCB_AtlasBench",board=code("board"),parent="",source="",zIndex=None)
    layers()
    for name in [""]+names:net(name)
    poly([0,0,"L",1350,0,"L",1350,540,"L",0,540,"L",0,0],11,1,True)
    for ch,(r,uid,kind,dn,x,y,rot,nets) in enumerate(comps,1):
        cid=code("pcb"+r)
        rec("COMPONENT",cid,partitionId="",groupId=0,layerId=1,x=x,y=y,angle=rot,locked=False,
            zIndex=len(stream),specialColor=None,pinSwap=False,pinSwapInfo={cid+'e'+str(k+1):dict(pinClass='',differentialPairClass='') for k in range(len(nets))},footprintPrimitives=True,
            attrs={"Unique ID":uid,"DeviceName":dn,"Designator":r,"Reuse Block":"","Group ID":"","Channel ID":"$1I"+str(ch)})
        for name,val in {"Device":code("dev"+kind),"Footprint":code("fp"+kind),"Designator":r}.items():
            p_attr(cid,name,val,x,y+(108 if r=="Q1" else 56),name=="Designator")
        for i,name in enumerate(nets,1):
            rec("PAD_NET",js(["PAD_NET",cid,str(i),"e"+str(i)]),partitionId="",padNet=name,padLen=0,
                propagationDelay=None,attrsMap={})
    def track(n,points):
        for j,((x,y),(u,v)) in enumerate(zip(points,points[1:])):
            rec('LINE',code("track"+n+str(j)+str(x)),partitionId="",groupId=0,netName=n,layerId=1,startX=x,startY=y,
                endX=u,endY=v,width=12,locked=False,zIndex=len(stream),specialColor=None)
    track('HIGH',[(110,320),(110,400),(150,440),(315,440)])
    track('LOW',[(110,220),(110,140),(150,100),(485,100)])
    for i in range(1,6):
        x=350+170*(i-1)
        track(names[i],[(x+35,440),(x+135,440)])
    for i in range(7,11):
        x=1200-170*(i-7)
        track(names[i],[(x-35,100),(x-135,100)])
    track("MID",[(1235,440),(1275,400),(1275,270),(1275,140),(1235,100)])
    track("MID",[(210,270),(1275,270)])
    with ZipFile(destination,"x") as z:
        z.writestr(ZipInfo("project2.json"),js(dict(title="AtlasBench",cbb_project=False,editorVersion="4.1.126",
            introduction="",description="",custom_tags="[]")))
        data="".join(stream)
        z.writestr(ZipInfo("AtlasBench.epru"),data.encode(),compress_type=ZIP_DEFLATED)

if __name__=="__main__":
    create(Path(sys.argv[1]))

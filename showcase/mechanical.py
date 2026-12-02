"""Create original mechanical and process-system showcase projects."""
from math import cos, pi, sin


PALE = "f3eadc"
MINT = "a4f5da"


def mat(color, roughness=.35, metallic=.0):
    return {"color":color,"roughness":roughness,"metallic":metallic}


def item(shape, material, coord=(0,0,0), rotation=None, parent=None):
    result = {"geometry":shape}
    if material:
        result["material"] = material
    result["transform"] = {"position":list(coord)}
    if rotation is not None:
        result["transform"]["rotation"] = list(rotation)
    if parent:
        result["parent"] = parent
    return result


def box(size, b=.045):
    return {"op":"box","size":size,"bevel":b}


def cylinder(radius, length, segments=56):
    return {"op":"cylinder","radius":radius,"length":length,"segments":segments,"bevel":min(.03,radius*.18)}


def tube(points, radius):
    return {"op":"tube","points":points,"radius":radius}


def gear(teeth, pitch, half, internal=False):
    # These are readable schematic teeth. Relative speeds are calculated from tooth counts.
    radii = (pitch+.057,pitch-.052,pitch-.052,pitch+.057) if internal else (
        pitch-.042,pitch+.048,pitch+.048,pitch-.042)
    count = teeth * 4
    profile = [(2*pi*(k+f)/teeth,radii[j]) for k in range(teeth) for j,f in enumerate((.02,.22,.68,.9))]
    if not internal:
        return {"op":"extrude", "outline":[[round(cos(a)*r,6),round(sin(a)*r,6)] for a,r in profile],
                "depth":2*half,"bevel":.009}
    return rim(profile, pitch+.20, half, count)


def rim(profile, radius, half, count=None):
    closed = count is not None
    count = len(profile)
    vertices = [[round(cos(a)*r,6),round(sin(a)*r,6),z]
                for z in (-half,half) for edge in (0,1) for a,inner in profile
                for r in (radius if edge else inner,)]
    faces = []
    for k in range(count if closed else count-1):
        n = (k+1) % count
        faces.extend([[n,k,2*count+k,2*count+n],[count+k,count+n,3*count+n,3*count+k],
                      [2*count+k,3*count+k,3*count+n,2*count+n],
                      [count+k,k,n,count+n]])
    if not closed:
        faces.extend([[0,count,3*count,2*count],[count-1,3*count-1,4*count-1,2*count-1]])
    return {"op":"mesh","vertices":vertices,"faces":faces,"bevel":.012}


def track(target, prop, points, easing="smooth"):
    return {"target":target,"property":prop,"easing":easing,
            "keys":[{"frame":frame,"value":value} for frame,value in points]}


def camera(pos, target, lens=46):
    return {"position":list(pos),"target":list(target),"lens":lens}


def annotation(shoot, label, y, x=.06, size=.028, color=PALE, leader=None):
    result = {"camera":shoot,"text":label,"screen":[x,y],"font":"semibold","size":size,"color":color}
    if leader:
        result["leader"] = leader
    return result


def compositions(cameras, shots, captions, poster, portrait, frames):
    result = {}
    intervals = {tag:{"start":first,"end":shots[index+1][0]-1 if index+1 < len(shots) else frames}
                 for index, (first,tag,_,_) in enumerate(shots)}
    captions = [{**caption,"range":intervals[caption["camera"]]} for caption in captions]
    for key, aspect, cam in (("landscape","16:9",cameras),("portrait","9:16",portrait)):
        result[key] = {"aspect":aspect,"cameras":cam,
                       "shots":[{"start":first,"camera":tag,"sample":sample,"title":label}
                                for first,tag,sample,label in shots],
                       "poster":poster,"annotations":captions}
    return result


def production(id_, title, summary, seconds, objects, materials, tracks, compositions_, cues, flows=None):
    frames = round(seconds*30)
    doc = {"format":"stickloom_3d_v1","id":id_,"title":title,"summary":summary,
           "timeline":{"fps":30,"frames":frames},
           "studio":{"world":{"color":"30414b","strength":.35},"lights":{
               "key":{"position":[-4,-5,8],"target":[0,0,.8],"power":1620,"size":5.0},
               "rim":{"position":[3,4,5],"target":[0,0,1.1],"power":1330,"size":3.8,"color":"badefa"},
               "fill":{"position":[2,-6,3],"target":[0,0,1.1],"power":600,"size":4.5,"color":"ffe6ba"}}},
           "materials":materials,"objects":objects,"tracks":tracks,"compositions":compositions_,
           "profiles":{"preview":{"long_edge":640,"samples":6,"crf":18,"narration":False},
                       "showcase":{"long_edge":1280,"samples":15,"crf":17,"narration":True}}}
    if flows:
        doc["flows"] = flows
    if cues:
        doc["audio"] = {"voice":"puck","cues":[{"start":first,"end":last,"text":words}
                                             for first,last,words in cues]}
    return doc


def planetary(excerpt=False):
    seconds = 12 if excerpt else 26
    duration = seconds*30
    sections = (1,121,241) if excerpt else (1,261,521)
    _, assembly_end, cutaway = sections
    mats = {"stage":mat("223746",.52),"steel":mat("597281",.39,.62),
            "copper":mat("e6a45c",.31,.55),"cyan":mat("44b9b3",.3,.45),
            "bearing":mat("b5ced6",.25,.76),"dark":mat("233b42",.4,.6),
            "highlight":mat("89dbcc",.34,.2)}
    parts = {"floor":item(box([15,13,.22]),"stage",(0,0,-.18)),
             "base":item(cylinder(1.92,.17,96),"steel",(0,0,.16)),
             "drive":item(cylinder(.19,.82),"bearing",(0,0,.63)),
             "carrier":item({"op":"empty"},None,(0,0,.84)),
             "carrier-disk":item(cylinder(1.12,.09,80),"dark",(0,0,-.16),parent="carrier"),
             "sun":item(gear(12,.57,.10),"copper",(0,0,1.01)),
             "ring":item(gear(28,1.33,.13,True),"cyan",(0,0,1.01))}
    partial = [(2*pi*(.11+.78*i/46),1.33) for i in range(47)]
    parts["cut-housing"] = item(rim(partial,1.68,.13),"steel",(0,0,1.30))
    for i in range(3):
        a = 2*pi*i/3 + .1
        x,y = round(.95*cos(a),6),round(.95*sin(a),6)
        parts[f"planet-{i}"] = item(gear(8,.38,.10),"bearing",(x,y,.17),rotation=(0,0,9+i*6),parent="carrier")
        parts[f"pin-{i}"] = item(cylinder(.083,.44),"copper",(x,y,-.03),parent="carrier")
    for i in range(10):
        a = 2*pi*i/10
        parts[f"fastener-{i}"] = item(cylinder(.057,.08,12),"bearing",(1.52*cos(a),1.52*sin(a),.35))
    assembly = [
        track("ring","position",[(1,[0,0,1.68]),(round(assembly_end*.66),[0,0,1.01])]),
        track("sun","position",[(1,[0,0,1.54]),(round(assembly_end*.56),[0,0,1.01])]),
        track("cut-housing","position",[(1,[0,0,2.29]),(assembly_end-15,[0,0,1.30])]),
    ]
    for i in range(3):
        x,y,z = parts[f"planet-{i}"]["transform"]["position"]
        assembly.append(track(f"planet-{i}","position",[(1,[x,y,z+.76]),(round(assembly_end*(.51+i*.08)),[x,y,z])]))
    rotation = 530 if excerpt else 960
    motion = [track("sun","rotation",[(assembly_end,[0,0,0]),(duration,[0,0,rotation])],"linear"),
              track("carrier","rotation",[(assembly_end,[0,0,0]),(duration,[0,0,round(rotation*.3,1)])],"linear")]
    motion.extend(track(f"planet-{i}","rotation",[(assembly_end,[0,0,9+i*6]),
                   (duration,[0,0,9+i*6-rotation*1.05])],"linear") for i in range(3))
    shots = [(1,"assemble",min(67,assembly_end-8),"Assembly"),
             (assembly_end,"drive",assembly_end+30,"Carrier in motion"),
             (cutaway,"cutaway",cutaway+29,"Housing cutaway")]
    broad = {"assemble":camera((4.9,-7.3,5.2),(0,0,.96),48),
             "drive":camera((4.0,-5.7,4.8),(0,0,.84),46),
             "cutaway":camera((2.3,-3.9,7.2),(0,0,.72),49)}
    tall = {"assemble":camera((5.1,-8.7,6.0),(0,0,.95),41),
            "drive":camera((4.6,-7.7,5.8),(0,0,.87),41),
            "cutaway":camera((2.4,-4.8,8.8),(0,0,.72),44)}
    labels = [annotation("assemble","A planetary gearbox",.89,size=.045),
              annotation("assemble","12-tooth sun",.21,leader="sun"),
              annotation("drive","Ring fixed / carrier rotating",.89,size=.035),
              annotation("drive","Output carrier",.20,leader="carrier"),
              annotation("cutaway","Looking inside the housing",.90,size=.036),
              annotation("cutaway","28-tooth ring",.17,leader="ring"),
              annotation("cutaway","8-tooth planet",.30,leader="planet-0",color=MINT)]
    lines = [(1,assembly_end-1, "The central sun gear drives three planet gears." if excerpt else
              "The sun sits in the middle. Three planet gears fit around it, inside the fixed ring."),
             (assembly_end,cutaway-1,"The planets roll around a fixed ring." if excerpt else
              "As the sun turns, the planets spin, and their shafts carry the output around the centre."),
             (cutaway,duration,"A cutaway shows both motions together." if excerpt else
              "Look through the cutaway. The carrier turns at three tenths of the sun's speed in this arrangement.")]
    return production("planetary-excerpt" if excerpt else "planetary-gearbox","Inside a planetary gearbox",
                      "Original schematic gear geometry, assembly motion and cutaway. Speeds follow the tooth counts.",
                      seconds,parts,mats,assembly+motion,compositions(broad,shots,labels,cutaway+29,tall,duration),lines)


def transfer_loop():
    seconds=25
    frames=30*seconds
    matl={"rack":mat("486675",.43,.65),"stage":mat("1d313b",.55),"steel":mat("95b0b5",.28,.62),
          "cut":mat("e6e2cf",.38),"liquid":mat("37aebc",.22,.3),
          "valve":mat("d78750",.29,.45),"band":mat("547b81",.44,.5),
          "accent":mat("9ad1c2",.2,.39)}
    objs={"floor":item(box([15,13,.22]),"stage",(0,0,-.19)),
          "skid":item(box([5.75,2.4,.21],.065),"rack",(0,.05,.09))}
    # The tank shells expose the front face for a readable sectional view.
    for name,x in (("supply",-2.01),("receiver",2.01)):
        objects={f"{name}-base":item(cylinder(.76,.13,72),"steel",(x,0,.27)),
                 f"{name}-shell":item(rim([(2*pi*(.03+.53*i/45),.70) for i in range(46)],.77,.83),
                                      "cut",(x,0,1.15)),
                 f"{name}-foot":item(cylinder(.72,.12,72),"band",(x,0,.47)),
                 f"{name}-lip":item(rim([(2*pi*(.03+.53*i/44),.64) for i in range(45)],.79,.045),
                                     "steel",(x,0,1.97)),
                 f"{name}-water":item(cylinder(.675,1,72),"liquid",(x,0,.85))}
        for i in range(6):
            objs[f"{name}-tick-{i}"] = item(box([.15,.035,.026],.004),"accent",(x-.68,-.16,.62+i*.20))
        objs.update(objects)
    # Stainless pipes rise behind the sight sections. A deliberate open run exposes flow markers.
    for name,pts in {
        "supply-riser":[[-2.02,.06,.59],[-2.02,-.38,.51],[-1.72,-.6,.51],[-.72,-.6,.51]],
        "receiving-riser":[[.72,-.6,.51],[1.48,-.6,.51],[1.70,-.56,.57],[1.74,-.56,1.96],
                            [1.82,-.48,2.12],[2.02,-.18,2.12]],
        "rear-drain":[[-2.03,.46,.28],[-2.03,1,.28],[2.05,1,.28],[2.05,.51,.28]],
    }.items():
        objs[name]=item(tube(pts,.085),"steel")
    objs["valve-body"]=item(cylinder(.20,.46),"valve",(0,-.60,.52),(0,90,0))
    objs["valve-stem"]=item(cylinder(.05,.35),"steel",(0,-.6,.74))
    objs["lever"]=item(box([.46,.092,.062],.026),"valve",(0,-.60,.92),(0,0,90))
    for j in range(6):
        x=-.61+j*.24
        objs[f"glass-support-{j}"]=item(cylinder(.117,.034,36),"band",(x,-.60,.52),(0,90,0))
    stages=[(1,"system",92,"The transfer loop"),(251,"valve",365,"The valve opens"),
            (501,"transfer",643,"The receiver fills")]
    cams={"system":camera((.65,-8.3,4.4),(0,0,1.1),46),
          "valve":camera((2.8,-5.9,3.45),(.05,-.2,.93),46),
          "transfer":camera((.8,-7.25,4.8),(.25,0,1.02),43)}
    portrait={"system":camera((2.9,-11.6,6.9),(0,0,1.03),40),
              "valve":camera((2.6,-7.6,4),(.02,-.15,.95),44),
              "transfer":camera((3.9,-10.9,6.9),(.1,0,1.03),38)}
    notes=[annotation("system","A transfer loop",.90,size=.045),
           annotation("system","Supply",.16,leader="supply-shell"),
           annotation("system","Receiver",.23,x=.67,leader="receiver-shell"),
           annotation("valve","Quarter-turn valve",.90,size=.036),
           annotation("valve","Handle turns inline",.18,leader="lever"),
           annotation("transfer","Flow / left to right",.89,size=.037),
           annotation("transfer","Receiver level rises",.15,leader="receiver-water")]
    tracks=[track("lever","rotation",[(1,[0,0,90]),(268,[0,0,90]),(363,[0,0,0]),(frames,[0,0,0])])]
    for id_,volumes in (("supply-water",(1.24,.49)),("receiver-water",(.26,1.01))):
        a,b=volumes
        tracks += [track(id_,"scale",[(1,[1,1,a]),(365,[1,1,a]),(frames,[1,1,b])],"linear"),
                   track(id_,"position",[(1,[objs[id_]["transform"]["position"][0],0,.40+a/2]),
                   (365,[objs[id_]["transform"]["position"][0],0,.40+a/2]),
                   (frames,[objs[id_]["transform"]["position"][0],0,.40+b/2])],"linear")]
    paths={"transfer": {"points":[[-1.40,-.6,.53],[-.7,-.60,.53],[.0,-.60,.53],[.75,-.60,.53],
                                  [1.5,-.6,.53],[1.72,-.56,.6],[1.74,-.56,1.99],[2.02,-.16,2.10],
                                  [2.02,-.16,1.7]],"radius":.029,"color":"58e1c7","start":350,"end":frames,
                        "travel_frames":132,"count":10,"marker_size":.096}}
    cues=[(1,250,"A transfer loop carries liquid from a supply tank to a receiver. Cutaway walls let us see the levels."),
          (251,500,"The quarter turn brings the handle in line with the pipe. Its open passage allows flow through the valve."),
          (501,frames,"The arrows trace the route into the receiver. As the supply falls, an equal volume builds up on the other side.")]
    return production("transfer-loop","A transfer loop in motion",
                      "A cutaway process animation. Direction marks and tank levels are explanatory, with no fluid simulation.",
                      seconds,objs,matl,tracks,compositions(cams,stages,notes,643,portrait,frames),cues,paths)

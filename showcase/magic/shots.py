"""Landscape and portrait staging for Save Me a Seat."""
from showcase.illustration import circle, ellipse, group, line, rect, text
from showcase.magic.artwork import (
    COPPER, DEEP, INK, MOSS, OCHRE, PAPER, RAIN, SCARF, SLATE, bench, bird, casing, ground, keeper,
    key, motion, paper, path, placed, rainfall, toy, workroom,
)


def strike(w, h):
    tall = h > w
    art = ground(w,h,h*(.64 if tall else .82))
    art += path(f"M0 0 H{w*.37} L{w*.44} {h} H0Z","#84554f")
    art += path(f"M0 0 H{w*.27} L{w*.36} {h} H0Z","#cb875e")
    art += path(f"M{w*.28} 0 H{w*.39} L{w*.44} {h} H{w*.36}Z","#252c45")
    art += line(w*.386,0,w*.436,h,"#bdb7af",3,'opacity=".63"')
    art += line(w*.48,0,w*.54,h,"#a4b0bc",2,'opacity=".32"')
    rain, track = rainfall(w,h)
    art += rain
    art += path(f"M{w*.06} 0 H{w*.095} L{w*.18} {h} H{w*.12}Z", "#663f46",'opacity=".55"')
    art += line(w*.12,h*.18,w*.17,h*.79,"#ffe1ac",3,'opacity=".32"')
    art += path(f"M0 {h*.89} L{w} {h*.83} V{h} H0Z","#3f3650")
    x,y = w*(.60 if tall else .57), h*(.48 if tall else .48)
    art += bird("sparrow",x-9,y,2.0 if tall else 2.55)
    drops = circle(-34,-56,3.3,PAPER) + circle(-3,-22,2.3,PAPER)+circle(-64,-61,4.3,RAIN)
    drops += line(-64,-14,-88,-28,RAIN,3) + line(-42,1,-66,13,RAIN,2)
    art += placed("impact",w*.43,h*.50,1.5,drops)
    flare = ellipse(w*.424,h*.48,w*.14,h*.125,"url(#lamp-glow)")
    art += group("contact-flare",flare)
    return art, [track, motion("sparrow","translate_x",(0,126),(.10,47),(.20,-27),(.25,-2),(.53,83),(1,93)),
                 motion("sparrow","translate_y",(0,-112),(.20,-3),(.29,15),(.53,94),(1,120)),
                 motion("sparrow","rotate",(0,15),(.19,-11),(.25,12),(.53,31),(1,33)),
                 motion("sparrow-wing","rotate",(0,21),(.15,-23),(.24,12),(.36,-37),(.53,13),(1,-26)),
                 motion("impact","opacity",(0,0),(.18,0),(.20,.9),(.43,0),(1,0)),
                 motion("impact","translate_y",(0,-15),(.30,-15),(.65,27),(1,53)),
                 motion("contact-flare","opacity",(0,0),(.18,0),(.204,.62),(.30,0),(1,0))]


def room(w, h, ending=False):
    tall = h > w
    y = h*(.64 if tall else .73)
    tx = w*(.53 if tall else .66)
    ty = y-(23 if tall else 33)
    art = workroom(w,h,dawn=ending)
    window_w = w*(.79 if tall else .47)
    art += casing(w*(.095 if tall else .45),h*(.104 if tall else .108),window_w,h*.39,ending)
    if ending:
        wx, wy = w*(.095 if tall else .45), h*(.104 if tall else .108)
        sun_x, sun_y = wx+window_w*.70, wy+h*.19
        art += ellipse(sun_x,sun_y,window_w*.48,h*.17,"url(#lamp-glow)")
        art += circle(sun_x,sun_y,31 if tall else 34,"#ffdf99")
        horizon = wy+h*.35
        for i in range(7):
            rx = wx+37+i*(window_w-76)/7
            rise = (i*37)%53 + 12
            art += rect(rx,horizon-rise,(window_w-80)/7-3,rise,"#8d5a65",'opacity=".64"')
        art += line(wx+38,horizon,wx+window_w-40,horizon,"#f6c18a",4,'opacity=".56"')
    if not ending:
        wx = w*(.10 if tall else .45)
        for yy in range(int(h*.14),int(h*.43),32):
            art += line(wx+45,yy,wx+window_w-49,yy-22,RAIN,1.4,'opacity=".25"')
        art += path(f"M0 0 H{w*.13} L{w*.24} {h*.62} L0 {h*.72}Z","#342b42")
    if ending:
        art += path(f"M{w*.47} {h*.31} L{w*.82} {h*.38} L{w*.98} {y+98} L{w*.39} {y+50}Z",
                    "#e6a276",'opacity=".35"')
    art += bench(w,h,y)
    art += ellipse(w*.10,y+51,w*.24,12,"#ffb778",'opacity=".13"')
    art += ellipse(tx,ty+64,160 if tall else 220,25,"#2c253e",'opacity=".28"')
    actor_x = w*(.24 if tall else .37)
    actor_y = h*(.52 if tall else .54)
    art += keeper("keeper",actor_x,actor_y,1.34 if tall else 1.51)
    art += toy("dancer",tx,ty,1.73 if tall else 1.9,with_key=not ending)
    art += path(f"M{tx*.28} {y+75} H{tx*.53} L{tx*.42} {y+111} H{tx*.14}Z","#603849",'opacity=".72"')
    art += line(tx*.20,y+85,tx*.44,y+84,"#d68c67",3,'opacity=".54"')
    # Label-free prop clutter locates the bench without competing with the story.
    for x in [w*.12,w*.20,w*.84,w*.92]:
        art += path(f"M{x} {y+42} l21 -14 37 6 -17 15Z","#d08765",'opacity=".46"')
    if ending:
        gx = tx+(91 if tall else 114)
        gy = ty-(50 if tall else 55)
        scale = 1.38 if tall else 1.54
        rail = gy+43*scale
        art += path(f"M{gx-37} {rail+19} h74 l20 20 h-114Z","#594050")
        art += rect(gx-7,rail+2,15,25,"#9e614f",'rx="3"')
        art += line(gx-47,rail,gx+39,rail,"#e6ad71",11,'stroke-linecap="round"')
        art += bird("guest",gx,gy,scale,fold=True)
        return art, [motion("guest","translate_y",(0,-76),(.11,-27),(.18,4),(.24,0),(.44,0),(.48,-5),(.52,0),
                            (.59,0),(.63,-7),(.67,0),(1,0)),
                     motion("guest-turn","rotate",(0,-15),(.24,0),(.38,0),(.48,-11),(.52,0),(.59,0),(.63,-16),(.67,1),(1,1)),
                     motion("keeper-head","rotate",(0,15),(.21,12),(.31,-8),(.47,-8),(.57,-12),(.76,-7),(1,-7)),
                     motion("keeper","translate_y",(0,3),(.3,3),(.47,-1),(1,-1))]
    return art, [motion("dancer-top","rotate",(0,-9),(.11,-9),(.20,8),(.31,-9),(.47,-9),(.55,8),(.68,-9),(.84,-9),(1,-4)),
                 motion("dancer-top","translate_y",(0,0),(.10,0),(.20,-8),(.31,0),(.45,0),(.55,-8),(.68,0),(1,0)),
                 motion("dancer-key","rotate",(0,4),(1,364),easing="linear"),
                 motion("keeper-head","rotate",(0,11),(.53,9),(.68,4),(.83,-12),(1,-12)),
                 motion("keeper-tail","rotate",(0,2),(.72,3),(.86,-11),(1,-4))]


def deck(w,h,phase):
    tall = h > w
    opening = phase == "open"
    at_door = phase == "enter"
    deck_y = h*(.76 if tall else .80)
    hx = w*(.51 if tall else .65)
    hw = w*(.44 if tall else .30)
    bottom = deck_y + h*.046
    top = h*(.30 if tall else .25)
    stature = 1.21 if tall else 1.13
    actor_y = deck_y-95*stature
    lx, ly = hx+hw*.24, actor_y-5
    art = ground(w,h,h*(.65 if tall else .66),sunrise=at_door)
    art += path(f"M0 {deck_y+39} L{w} {deck_y-31} V{h} H0Z","url(#roof)")
    for i in range(-2,10):
        xx = i*w/8
        art += line(xx,deck_y+41,(xx-w*.44)*1.55+w*.52,h,"#536079",2,'opacity=".5"')
    art += path(f"M{hx-19} {top+13} L{hx+hw*.52} {top-59} L{hx+hw+18} {top+9} L{hx+hw+11} {top+30} L{hx+hw*.51} {top-36} L{hx-19} {top+35}Z",
                "#ac655a")
    art += rect(hx,top+9,hw,bottom-top-9,"#40485e",'rx="5"')
    art += rect(hx+11,top+27,hw-20,bottom-top-29,"#5f5261",'rx="4"')
    art += path(f"M{hx+18} {top+27} L{hx+hw*.51} {top-36} L{hx+hw-14} {top+28}Z","#715662")
    for y in range(int(top+53),int(bottom),29):
        art += line(hx+14,y,hx+hw-13,y,"#302f46",2.6,'opacity=".68"')
    door_x, door_w = hx+hw*.41, hw*.43
    art += rect(door_x, top+124, door_w,bottom-top-124, "#242b44", 'rx="10"')
    art += rect(door_x+8,top+132,door_w-16,bottom-top-138,"#dc8b5f",'rx="5"')
    spill=path(f"M{door_x+9} {deck_y-9} L{door_x+door_w} {deck_y+8} L{w*.15} {h*.97} L{w*.035} {h*.92}Z",
               OCHRE,'opacity=".26"')
    spill += ellipse(door_x+door_w*.4,deck_y-8,hw*.63,h*.27,"url(#lamp-glow)")
    art += group("spill",spill)
    slats = rect(0,0,door_w-11,bottom-top-133,"#405872",'rx="5"')
    slats += rect(5,5,door_w-20,bottom-top-148,"#536681",'rx="5"')
    for y in range(13,round(bottom-top-137),21):
        slats += line(2,y,door_w-14,y,"#283e58",3)
        slats += line(4,y+3,door_w-16,y+3,"#8697a8",1)
    panel = placed("shutter",door_x+6,top+130,1,slats)
    if at_door:
        panel = f'<g opacity="0">{panel}</g>'
    art += (f'<clipPath id="door-mask"><rect x="{door_x:.3f}" y="{top+130:.3f}" '
            f'width="{door_w:.3f}" height="{bottom-top-130:.3f}"/></clipPath>'
            f'<g clip-path="url(#door-mask)">{panel}</g>')
    # Layer the lintel over the rising shutter.
    art += path(f"M{door_x-8} {top+114} H{door_x+door_w+7} V{top+136} H{door_x-8}Z","#332f48")
    art += line(door_x-8,top+117,door_x+door_w+9,top+117,"#c18c78",3)
    art += ellipse(lx,ly,27 if tall else 33,30,"#292f46")+circle(lx,ly,18 if tall else 22,"#926358")
    handle = line(0,0,27,22,"#d58d61",8,'stroke-linecap="round"')+circle(32,27,9,PAPER)
    art += placed("handle",lx,ly,1.18,handle)
    art += keeper("keeper",lx-81*stature,actor_y,stature,reach=True)
    bx = w*(.25 if tall else (.38 if opening else .32))
    art += bird("outside",bx,deck_y-41,1.16 if tall else 1.22,fold=True,face=1)
    art += line(0,deck_y+94,w,deck_y+60,"#647088",2,'opacity=".55"')
    rain, rain_key = rainfall(w,h,strength=.51 if at_door else 1)
    art += rain
    if phase == "stuck":
        return art, [rain_key,motion("spill","opacity",(0,0),(1,.05)),
                     motion("handle","rotate",(0,0),(.25,0),(.38,-64),(.49,-11),(.65,-71),(.78,2),(1,0)),
                     motion("keeper-arm","rotate",(0,8),(.23,8),(.39,-19),(.52,5),(.64,-24),(.80,7),(1,10)),
                     motion("keeper-head","rotate",(0,0),(.38,-8),(.71,-8),(.86,18),(1,18)),
                     motion("outside-wing","rotate",(0,-3),(.56,-7),(.8,12),(1,0))]
    lift = (bottom-top-142)*.78
    if opening:
        return art, [rain_key,motion("spill","opacity",(0,0),(.23,.03),(.52,.89),(.89,1),(1,1)),
                     motion("handle","rotate",(0,0),(.19,-17),(.48,-266),(.61,-315),(.85,-355),(1,-356)),
                     motion("shutter","translate_y",(0,0),(.20,4),(.52,-lift*.74),(.68,-lift),(.81,-lift+5),(1,-lift)),
                     motion("keeper-arm","rotate",(0,0),(.2,-9),(.47,17),(.67,28),(1,40)),
                     motion("outside-turn","rotate",(0,8),(.49,8),(.64,-10),(1,-10))]
    # The raised shutter is hidden in the lintel in the entry shot.
    # Push closer as the bird gathers itself, with different portrait framing.
    focus_x,focus_y = w*(.56 if tall else .62),h*(.72 if tall else .67)
    centered = f'<g transform="translate({-focus_x} {-focus_y})">{art}</g>'
    art = group("entry-camera",centered,f"translate({focus_x} {focus_y})")
    step = door_x-bx+door_w*.35
    return art, [rain_key,motion("entry-camera","scale",(0,1.0),(.85,1.19 if tall else 1.35),(1,1.21 if tall else 1.36)),
                 motion("spill","opacity",(0,.94),(.46,1),(1,.98)),
                 motion("outside","translate_x",(0,0),(.25,4),(.39,57),(.49,67),(.78,step),(1,step+34)),
                 motion("outside","translate_y",(0,0),(.25,-8),(.38,-52),(.49,-12),(.78,-9),(1,-12)),
                 motion("outside","opacity",(0,1),(.89,1),(1,.02)),
                 motion("outside-wing","rotate",(0,0),(.25,-45),(.39,-80),(.51,11),(.76,-9),(1,9)),
                 motion("keeper-head","rotate",(0,13),(.75,4),(1,-8))]


def sacrifice(w,h):
    tall = h > w
    x,y = w*(.52 if tall else .54),h*(.57 if tall else .52)
    art = workroom(w,h)
    art += bench(w,h,h*.70 if tall else h*.64)
    art += toy("workbench-toy",x,y,2.9 if tall else 3.30,with_key=False)
    art += key("spring",x+(76 if tall else 82),y+8,1.29 if tall else 1.52)
    arm = path("M199 -154 Q113 -118 68 -58 L35 -26 Q18 -13 32 -5 Q34 4 46 3 L80 -15 Q117 -43 200 -26Z","#3b5c76")
    arm += path("M75 -60 Q55 -43 27 -30 Q5 -20 3 -4 Q-1 10 10 15 Q22 22 30 11 L51 -1 L68 -8 L92 -39Z","#e2a487")
    arm += path("M27 -17 Q41 -31 54 -33", "none",'stroke="#f9c8a2" stroke-width="4" stroke-linecap="round"')
    arm += path("M74 -58 L95 -79 L111 -67 L87 -43Z",SCARF)
    art += placed("hand",x+115,y-52,1.35 if tall else 1.52,arm)
    return art, [motion("hand","translate_x",(0,159),(.22,49),(.36,-9),(.46,-12),(.55,-10),(.74,33),(1,35)),
                 motion("hand","translate_y",(0,-118),(.22,-55),(.37,23),(.53,24),(.76,-18),(1,-18)),
                 motion("spring","translate_x",(0,0),(.55,0),(.75,48),(1,53)),
                 motion("spring","translate_y",(0,0),(.55,0),(.75,-53),(1,-59)),
                 motion("spring","rotate",(0,2),(.53,2),(.65,-20),(.77,32),(1,34)),
                 motion("workbench-toy-top","rotate",(0,-5),(.14,10),(.28,-6),(.37,9),(.52,-3),(.55,-3),(.59,4),(.65,0),(1,0))]


def credit(w,h):
    art = rect(0,0,w,h,INK)
    cx,cy = w*.5,h*.47
    art += rect(cx-38,cy-155,76,76,MOSS,'rx="20"')
    art += text(cx,cy-96,"S",60,INK,700,"middle")
    art += text(cx,cy+3,"StickLoom",63,PAPER,700,"middle")
    art += text(cx,cy+74,"An animated film made with StickLoom.",30,"#b5c8ca",400,"middle")
    art += text(cx,cy+120,"Explore the open-source project.",24,MOSS,400,"middle")
    art = rect(0,0,w,h,INK)+group("titles",art)
    return art,[motion("titles","opacity",(0,0),(.31,1),(1,1))]


SHOTS = (
    ("A tap at the glass", "An ivory bird hits a window in the storm.", 4, strike),
    ("His small dancer", "The keeper watches his brass toy dance on the bench.", 5.5, room),
    ("The stuck shutter", "The keeper tries the outside latch twice, and it slips back.", 5.5, lambda w,h: deck(w,h,"stuck")),
    ("The cost", "He removes the toy's brass spring and it falls quiet.", 6, sacrifice),
    ("The latch", "The spring meets the rooftop latch.", 3, None),
    ("Room in the rain", "The brass latch raises the shutter and warm light reaches the bird.", 7.5, lambda w,h: deck(w,h,"open")),
    ("The threshold", "The wet bird takes a leap into the shelter.", 5.5, lambda w,h: deck(w,h,"enter")),
    ("A seat at dawn", "The living bird takes the place of the toy's dance and taps twice.", 7, lambda w,h: room(w,h,True)),
    ("End credit", "The film was produced in StickLoom.", 4, credit),
)


def illustration(index,w,h):
    art, tracks = SHOTS[index][3](w,h)
    return art+paper(w,h,index+105, index in (1,3,7)),tracks

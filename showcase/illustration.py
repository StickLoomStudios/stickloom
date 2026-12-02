"""Author original editable 2D showcase artwork without external assets."""
from html import escape
from math import cos, pi, sin
from random import Random


SIZES = {"horizontal": (1280, 720), "vertical": (720, 1280)}
WARM = "#ffc687"
PAPER = "#fff0d9"
TEAL = "#79d8c9"


def svg(w, h, content):
    return f'<svg viewBox="0 0 {w} {h}">{content}</svg>'


def rect(x, y, w, h, color, opts=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" {opts}/>'


def circle(x, y, r, color, opts=""):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" {opts}/>'


def ellipse(x, y, rx, ry, color, opts=""):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{color}" {opts}/>'


def line(x, y, xx, yy, color, width=1, opts=""):
    return f'<line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" stroke="{color}" stroke-width="{width}" {opts}/>'


def text(x, y, label, size, color=PAPER, weight=600, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-family="Segoe UI" font-size="{size}"'
            f' font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')


def group(name, content, transform=""):
    return f'<g id="{name}" transform="{transform}">{content}</g>'


def gradient(name, colors, radial=False):
    tag = "radialGradient" if radial else "linearGradient"
    axis = "" if radial else ' x2="0" y2="1"'
    stops = "".join(f'<stop offset="{offset}" stop-color="{color}" stop-opacity="{alpha}"/>'
                    for offset, color, alpha in colors)
    return f'<{tag} id="{name}"{axis}>{stops}</{tag}>'


def animation(target, property_, values, easing="smooth"):
    return {"target": target, "property": property_, "easing": easing,
            "keyframes": [{"at": point, "value": value} for point, value in values]}


def scene(title, dialogue, seconds, drawing):
    art = {}
    for orientation, (w, h) in SIZES.items():
        graphics, animations = drawing(w, h)
        art[orientation] = {"svg": svg(w, h, graphics), "animations": animations}
    return {"renderer":"fframes", "title":title, "line":dialogue, "speaker":"Puck",
            "explanation":f"Illustrate the beat in {title}.", "duration_frames":round(seconds * 30), "artwork":art}


def story(title, summary, scenes, fiction=False):
    return {"format":"stickloom_mixed_v1","composition":"full_canvas","title":title,"summary":summary,
            "fiction":fiction,"pacing":"natural","assets":[],"scenes":scenes}


def ferry(w, h, shot):
    tall = h > w
    horizon = int(h * (.47 if tall else .58))
    dawn = shot >= 4
    sky_top = "#101b2e" if not dawn else "#2d3557"
    sky_low = "#637987" if not dawn else "#ed9a67"
    water_low = "#43727d" if not dawn else "#a07573"
    sky = gradient("sky", [(0,sky_top,1),(.76,sky_low,1),(1,"#b3a492",1)])
    water = gradient("water", [(0,water_low,1),(1,"#142a3c",1)])
    glow = gradient("glow", [(0,"#fff1be",1),(.3,"#ffb154",.56),(1,"#ffb154",0)], True)
    fog = gradient("fog", [(0,"#e5e9e1",.3),(1,"#d5dfe1",0)], True)
    art = f"<defs>{sky}{water}{glow}{fog}</defs>"
    art += rect(0,0,w,h,'url(#sky)') + rect(0,horizon,w,h-horizon,'url(#water)')
    rng = Random(66 + shot)
    if not dawn:
        for _ in range(77):
            art += circle(rng.randrange(w),rng.randrange(int(horizon*.86)),rng.choice((.6,.9,1.2,1.65)),
                          rng.choice(("#d8e1dd","#b8c8dc","#ffdeb3")), f'opacity="{rng.uniform(.22,.79):.3f}"')
    else:
        art += circle(round(w*.76),round(horizon*.72),round(w*.06),"#ffe0a1")
    for n, (color, dy, ripple) in enumerate((("#4c6674",28,34),("#344f63",12,57),("#294755",4,35))):
        ridge = [f"M0 {horizon+dy}"] + [f"L{x} {horizon-rng.randrange(2,ripple)+dy}" for x in range(0,w+130,115)]
        art += f'<path d="{" ".join(ridge)} L{w} {horizon+dy+32} L0 {horizon+dy+32} Z" fill="{color}"/>'
    lines = []
    for _ in range(140):
        y = rng.randrange(horizon+30, h)
        x = rng.randrange(-35,w)
        length = rng.randrange(4, max(5, round(14+(y-horizon)*.21)))
        lines.append(line(x,y,x+length,y,rng.choice(("#a8b6a2","#fce0ac","#274c57")),
                          rng.choice((.7,1.3,1.8)),f'opacity="{rng.uniform(.10,.38):.3f}"'))
    art += group("waterlines","".join(lines))
    art += group("mist", ellipse(w*.62,horizon+20,w*.48,h*.13,"url(#fog)") +
                 ellipse(w*.20,horizon+55,w*.3,h*.1,"url(#fog)"))
    # The pier is in the foreground, the ferry has its own anchor and movement.
    if shot in (0,1,5):
        start = round(w * (.04 if tall else .11))
        pier = [f'<path d="M0 {h-64} L{start+172} {horizon+128} L{start+271} {horizon+149} L0 {h-13}Z" fill="#213642"/>']
        for m in range(7):
            px, py = start+m*29, horizon+129+m*9
            pier.append(rect(px,py-31,7,72,"#192a32",'rx="2"'))
        art += "".join(pier)
    scale = [1.02,1.52,.93,1.15,1.45,1.0][shot] * (.85 if tall else 1.0)
    boat_x = int(w * [0.39,.43,.31,.54,.49,.53][shot])
    boat_y = horizon + (160 if tall else 100) + (28 if shot == 3 else 0)
    local = '<path d="M-125 17 Q0 32 127 17 L91 52 L-78 52 Q-110 42 -125 17Z" fill="#1b2734"/>'
    local += '<path d="M-116 22 Q5 30 114 22" fill="none" stroke="#a5795e" stroke-width="3"/>'
    local += rect(-60,-14,103,33,"#353a45",'rx="4"')
    local += '<path d="M-74 -14 L-58 -38 L36 -38 L56 -14Z" fill="#233244"/>'
    local += rect(-43,-3,27,14,"#ffd29b",'rx="2"') + rect(-8,-3,28,14,"#fff0ba",'rx="2"')
    local += rect(25,-2,10,14,"#dc9d69")
    local += line(68,-20,68,18,"#313b41",6) + circle(68,-24,9,"#f5ba69")
    local += ellipse(68,-24,46,45,"url(#glow)") + ellipse(-9,66,68,8,"#ffca8a",'opacity=".2"')
    art += group("boat",group("hull",local,f"translate({boat_x} {boat_y}) scale({scale:.3f})"))
    # Close silhouette and berth lamp make the last image register as a new location.
    if shot in (3,5):
        lx = int(w*(.20 if shot == 1 else .78))
        ly = int(h*(.56 if tall else .61))
        art += line(lx,ly,lx,ly+118,"#17252d",9)
        art += circle(lx,ly,64,"url(#glow)") + rect(lx-11,ly-14,22,26,"#ffe3b9",'rx="4"')
        art += f'<path d="M{lx-19} {ly-15} L{lx} {ly-27} L{lx+19} {ly-15}Z" fill="#293745"/>'
    if shot == 1:
        # Cut inside the cabin for the story's tangible object.
        edge = round(h*.49)
        desk = round(h*.73)
        art += rect(0,edge,w,h-edge,"#202b35")
        art += rect(0,desk,w,h-desk,"#7c534b")
        art += rect(0,desk,w,7,"#bd8d67")
        wx, wy = round(w*.50), round(h*.27)
        art += ellipse(wx,wy,round(w*.29),round(h*.205),"none",'stroke="#2b343e" stroke-width="28"')
        px,py = round(w*.46),round(h*.68)
        parcel = ellipse(1,64,119,18,"#151d2c",'opacity=".48"')
        parcel += '<path d="M-115 -36 L78 -48 L123 -8 L93 56 L-102 60Z" fill="#bd9066"/>'
        parcel += '<path d="M-115 -36 L78 -48 L123 -8 L-71 9Z" fill="#efd0a0"/>'
        parcel += '<path d="M-71 9 L123 -8 L93 56 L-102 60Z" fill="#c39a69"/>'
        parcel += '<path d="M-72 -40 L-25 5 L-50 58 M20 -42 L64 51 M-111 -22 L102 9" fill="none" stroke="#9a343e" stroke-width="5" stroke-linecap="round"/>'
        parcel += circle(-25,5,8,"#89374b")
        art += group("parcel",group("paper",parcel,f"translate({px} {py}) scale({1.5 if tall else 1.86})"))
    if shot in (0,5):
        x, y = round(w*.075), round(h*.143)
        art += group("title", text(x,y-25,"STICKLOOM ORIGINAL" if shot == 0 else "THE END",16,WARM,730) +
                     text(x,y+35,"The Last Ferry" if shot == 0 else "Across the water",51 if tall else 65))
    travel = round(w * (.25 if shot in (2,3,4) else .11))
    motion = [animation("boat","translate_x",[(0,-travel),(1,travel)],"linear"),
              animation("boat","translate_y",[(0,1),(.35,-4),(.68,2),(1,-1)]),
              animation("mist","translate_x",[(0,-66),(1,64)],"linear"),
              animation("waterlines","translate_x",[(0,-12),(1,13)],"linear")]
    if shot in (0,5):
        motion.append(animation("title","opacity",[(0,0),(.18,1),(.82,1),(1,.65)]))
    if shot == 1:
        motion.append(animation("parcel","translate_x",[(0,-15),(.5,1),(1,15)]))
    return art, motion


def last_ferry():
    beats = [
        ("The harbour", "By the time the last ferry left, the village lamps were already blinking into the fog."),
        ("The parcel", "There was one parcel on board, wrapped in paper with a red thread tied around it."),
        ("The crossing", "Out on the water the wind fell away, and the ferry made its own narrow road of light."),
        ("A lamp answers", "Then a lamp on the far pier answered. Someone had been waiting through the night."),
        ("Landfall", "As the sky began to warm, the ferry turned and the harbour came back into view."),
        ("A promise kept", "The parcel was a letter. It had crossed a very small sea, and kept a very big promise."),
    ]
    return story("The Last Ferry","An illustrated crossing in fog, indigo and amber, with a spoken story.",
                 [scene(title, line_, 7, lambda w,h,i=i: ferry(w,h,i))
                  for i,(title,line_) in enumerate(beats)], fiction=True)


def moon_panel(w, h, phase):
    tall = h > w
    center_x, center_y = (round(w*.55),round(h*.46)) if tall else (round(w*.53),round(h*.54))
    orbit = 176 if tall else 171
    x0, y0 = round(w*.075), (125 if tall else 96)
    star_rng = Random(297)
    art = '<defs>' + gradient("bg",[(0,"#091823",1),(1,"#193149",1)]) + "</defs>"
    art += rect(0,0,w,h,"url(#bg)")
    for _ in range(53):
        art += circle(star_rng.randrange(w),star_rng.randrange(h),star_rng.choice((.6,1,1.4)),"#becdd4",'opacity=".42"')
    art += text(x0,y0-28,"A STICKLOOM EXPLAINER",17,TEAL,730)
    heading = ["One side stays lit","New Moon","First quarter","Full Moon","Last quarter","A repeating cycle"][phase]
    art += text(x0,y0+29,heading,46 if tall else 61)
    if tall:
        sun_x,sun_y = 64, center_y
    else:
        sun_x,sun_y = 127, center_y
    art += circle(sun_x,sun_y,41,"#ffd299")
    art += text(sun_x,sun_y+70,"SUN",16,"#ffe2b8",700,"middle")
    for offset in (-52,0,52):
        ax, ay = sun_x+55,sun_y+offset
        bx = center_x-orbit-36
        art += line(ax,ay,bx,ay,"#e8b573",2,'stroke-dasharray="5 7"')
        art += f'<path d="M{bx} {ay} l-8 -5 v10Z" fill="#e8b573"/>'
    art += circle(center_x,center_y,orbit,"none",'stroke="#6e8a97" stroke-width="2" stroke-dasharray="4 8"')
    art += circle(center_x,center_y,45,"#358c9f") + ellipse(center_x-10,center_y-7,23,15,"#8fd2b0")
    art += ellipse(center_x+15,center_y+8,10,19,"#8fd2b0")
    art += text(center_x,center_y+72,"EARTH",16,TEAL,700,"middle")
    # A small marker follows the orbital direction and the enlarged Moon shows the selected phase.
    marker = circle(orbit,0,7,TEAL) + circle(orbit,0,12,"none",'stroke="#5daaaa"')
    art += group("orbitMarker",group("orbitGuide",marker),f"translate({center_x} {center_y})")
    angles = [pi,pi,pi/2,0,-pi/2,pi]
    angle = angles[phase]
    px,py = round(center_x+cos(angle)*orbit),round(center_y+sin(angle)*orbit)
    moon = circle(px,py,32,"#3b536e",'stroke="#c5d4de" stroke-width="2"')
    moon += f'<path d="M{px} {py-32} A32 32 0 0 0 {px} {py+32}Z" fill="#ffe2b8"/>'
    moon += circle(px,py,43,"none",'stroke="#84dbca" stroke-width="2"')
    art += group("orbitalMoon", moon)
    ix, iy = (round(w*.5),980) if tall else (round(w*.84),center_y)
    card_w,card_h = (456,182) if tall else (248,220)
    art += rect(ix-card_w//2,iy-card_h//2,card_w,card_h,"#132633",'rx="20" stroke="#446371"')
    art += text(ix,iy-card_h//2+27,"VIEW FROM EARTH",15,TEAL,700,"middle")
    art += circle(ix,iy+10,49,"#263b50",'stroke="#7e99a7" stroke-width="1"')
    my = iy+10
    if phase == 3:
        art += circle(ix,my,48,"#ffe2b8")
    elif phase in (2,4):
        arc = int(phase == 2)
        art += f'<path d="M{ix} {my-48} A48 48 0 0 {arc} {ix} {my+48}Z" fill="#ffe2b8"/>'
    art += text(ix,iy+card_h//2-14,["New Moon","New Moon","First quarter","Full Moon","Last quarter","New Moon"][phase],
                16,PAPER,600,"middle")
    return art, [animation("orbitalMoon","opacity",[(0,.4),(.17,1),(.65,1),(1,.8)]),
                 animation("orbitGuide","rotate",[(0,round(angle*180/pi)+40),(1,round(angle*180/pi)+8)],"linear")]


def moon_phases():
    beats = [
        ("Sunlight on the Moon", "Half the Moon is lit by the Sun. From Earth, we see different portions of that lit half."),
        ("New Moon", "At new moon, the Moon is roughly between Earth and the Sun. The bright half faces away from us."),
        ("First quarter", "A week later, we see half of the sunlit face. This is first quarter, one quarter of the way round."),
        ("Full Moon", "When the Moon is opposite the Sun in our sky, the side facing Earth looks fully lit."),
        ("Last quarter", "At last quarter we again see half a disk, but the opposite side is bright."),
        ("The pattern repeats", "The Moon returns to the new phase after about twenty-nine and a half days. Then the pattern begins again."),
    ]
    return story("Why the Moon changes shape","An overhead diagram and an Earth-view inset explain lunar phases. Sizes and distances are schematic.",
                 [scene(title,line_,7.5,lambda w,h,i=i: moon_panel(w,h,i)) for i,(title,line_) in enumerate(beats)])


def title_card(w, h, shot, slate=False):
    tall = h > w
    left, mid = round(w*.085), round(h*.46)
    art = '<defs>' + gradient("launchBg",[(0,"#111b1d",1),(1,"#23413c",1)]) + '</defs>'
    art += rect(0,0,w,h,"url(#launchBg)")
    for x in range(0,w,32):
        art += line(x,0,x,h,"#9adabc",1,'stroke-opacity=".11"')
    for y in range(0,h,32):
        art += line(0,y,w,y,"#9adabc",1,'stroke-opacity=".11"')
    layers = "".join(rect(round(w*.6)+j*26,mid+40+j*18,170 if tall else 275,80,
                          ("#47877b","#62a398","#90be8b","#c8f099")[j],'rx="17" fill-opacity=".8"')
                     for j in range(4))
    art += group("layers",layers)
    heading = "Project → Preview → MP4" if slate and not shot else ["StickLoom","Make your first film."][shot]
    content = text(left,mid-65,["OPEN SOURCE ANIMATION","EDITABLE BY DESIGN"][shot],20,WARM,730)
    content += text(left,mid,heading,48 if slate and tall else 62 if tall or slate else 86,PAPER,750)
    content += text(left,mid+49,["Draw a scene. Render a film.","Open an example and press Render."][shot],
                    26 if tall else 34,TEAL,620)
    art += group("words",content)
    return art, [animation("layers","translate_x",[(0,-29),(1,58)]),
                 animation("words","opacity",[(0,0),(.23,1),(1,1)])]


def launch_bookend(end=False):
    lines = ("Meet StickLoom. Start with a storyboard, animate your scenes, and render the film on your computer.",
             "Open an example. Make it your own. Keep the editable project and export the film.")
    cuts = [scene("A frame begins", lines[end], 7.5, lambda w,h: title_card(w,h,int(end))),
            scene("Delivery", "See the motion. Keep the source.", 3.5, lambda w,h:title_card(w,h,int(end),True))]
    return story("StickLoom closing" if end else "Meet StickLoom",
                 "Original 2D launch cards for an ordered StickLoom montage.",cuts)

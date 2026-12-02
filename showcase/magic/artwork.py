"""Original cut-paper art for Save Me a Seat."""
from math import cos, pi, sin
from random import Random

from showcase.illustration import animation, circle, ellipse, gradient, group, line, rect, text

INK = "#131e35"
DEEP = "#18253e"
SLATE = "#415370"
RAIN = "#a4b7c4"
PAPER = "#fbecd2"
OCHRE = "#ffcc78"
COPPER = "#ad6043"
SCARF = "#e88767"
MOSS = "#d9eb9d"


def path(shape, fill, extra=""):
    return f'<path d="{shape}" fill="{fill}" {extra}/>'


def placed(name, x, y, scale, body):
    return group(name, body, f"translate({x:.2f} {y:.2f}) scale({scale:.3f})")


def motion(name, attribute, *keys, easing="smooth", repeat=1):
    return {**animation(name, attribute, keys, easing), "repeat": repeat}


def paper(w, h, seed, light=False):
    rng = Random(seed)
    tint = PAPER if light else RAIN
    marks = []
    for _ in range(118):
        x, y = rng.randint(0, w), rng.randint(0, h)
        marks.append(line(x, y, x + rng.randint(1, 9), y + rng.randint(-2, 3), tint, rng.choice((.55, 1, 1.35)),
                          f'opacity="{rng.uniform(.08, .23):.2f}"'))
    return "".join(marks)


def ground(w, h, line_y, sunrise=False):
    sky = gradient("sky", [(0, "#20253d" if sunrise else INK, 1), (.85, "#905b67" if sunrise else "#3c4e70", 1),
                           (1, "#bb7d6d" if sunrise else "#556784", 1)])
    shadow = gradient("roof", [(0, "#303c54", 1), (1, "#151e31", 1)])
    glow = gradient("lamp-glow", [(0, OCHRE, .7), (.38, "#eb8a57", .29), (1, "#c87a50", 0)], True)
    art = f"<defs>{sky}{shadow}{glow}</defs>" + rect(0, 0, w, h, "url(#sky)")
    rng = Random(227)
    for depth, color in enumerate(("#354563", "#2a3955", "#212f4a")):
        x = -40
        while x < w + 120:
            breadth = rng.randint(34, 138)
            base = line_y + depth*34
            rise = rng.randint(26, 125) * (1.05 + .12 * depth)
            y = base - rise
            art += rect(x, y, breadth, h - y, color)
            art += path(f"M{x-3} {y+3} l{breadth/2:.1f} -22 l{breadth/2+4:.1f} 22Z", color)
            if depth != 0 and breadth > 45:
                for n in range(1, min(4, breadth//19)):
                    art += rect(x+n*18, y+19, 7, 13, OCHRE, f'rx="1" opacity="{.16 + .07*n}"')
            x += breadth + rng.randint(4, 17)
    return art


def rainfall(w, h, name="rain", strength=1):
    rng = Random(71)
    droplets = []
    for _ in range(74):
        x, y = rng.randrange(-115, w+115), rng.randrange(-130, h+85)
        length = rng.randint(12, 68)
        droplets.append(line(x, y, x-length*.38, y+length, RAIN, rng.choice((1, 1.6, 2.5)),
                             f'stroke-linecap="round" opacity="{rng.uniform(.15,.53)*strength:.3f}"'))
    art = group(name, "".join(droplets))
    keys = motion(name, "translate_y", (0, 0), (1, 73), repeat=5, easing="linear")
    return art, keys


def casing(x, y, w, h, warm=False):
    body = rect(0, 0, w, h, "#283145" if not warm else "#503446", 'rx="10"')
    body += rect(14, 15, w-28, h-30, "#141e30" if not warm else "#9b5d53", 'rx="7"')
    body += rect(31, 28, w-62, h-58, "#3b4f71" if not warm else "#e6a26a", 'rx="3"')
    body += path(f"M38 31 H{w-42} L{w-72} 42 H42Z", PAPER, 'opacity=".27"')
    body += path(f"M36 {h-45} H{w-35} V{h-29} H36Z", "#2e2c3c", 'opacity=".85"')
    for xx, yy in [(15, 15), (15, h-15), (w-15, 15), (w-15, h-15)]:
        body += circle(xx, yy, 4, "#8491a1")
        body += line(xx-2, yy+2, xx+3, yy-2, DEEP, 1.1)
    return placed("window",x,y,1,body)


def bird(prefix, x, y, size, *, fold=False, face=-1):
    # The angled tail and small torn notch identify the living bird in every composition.
    wing = (path("M-19 8 Q-5 -29 35 -6 L65 16 L42 18 L56 24 Q16 41 -17 20Z", "#8498a0")
            + path("M-17 6 Q2 -22 35 0 L56 16 Q14 32 -15 19Z", "#d6dfd5")) if fold else (
                path("M-16 14 Q-9 -33 65 -69 L54 -49 L73 -58 L64 -38 Q28 8 6 24Z", "#8195a4")
                + path("M-15 10 Q-2 -21 64 -65 Q32 -21 2 20Z", "#d6dfd6"))
    body = path("M22 8 L77 5 L68 14 L79 21 L39 27Z", "#6b839a")
    body += path("M-48 11 Q-43 -5 -31 -10 Q-24 -20 -12 -19 Q2 -17 5 -6 Q30 -4 43 12 Q26 39 -1 39 Q-27 38 -41 21Z", PAPER)
    body += path("M-48 11 L-65 16 L-43 22Z", "#f7b274")
    body += path("M-37 21 Q-18 31 9 32 Q-4 44 -28 33Z", "#e4c5aa")
    body += circle(-31, 8, 3.8, INK) + circle(-32, 7, 1.1, PAPER)
    shadow = line(-38, 42, 38, 42, "#050e24", 9, 'stroke-linecap="round" opacity=".22"')
    facing = group(prefix+"-turn", body+group(prefix+"-wing",wing), f"scale({-face} 1)")
    feet = path("M-18 34 l-1 9 h9 M-2 35 l1 8 h8","none",'stroke="#af745b" stroke-width="2.4" stroke-linecap="round"')
    return placed(prefix, x, y, size, (shadow+feet if fold else "") + facing)


def keeper(prefix, x, y, size, *, reach=False, face=1):
    body = path("M-45 48 Q-39 2 -17 -7 L25 -10 Q44 18 53 64 L44 83 Q-11 100 -53 66Z", "#2e4961")
    body += path("M-34 28 Q-39 47 -45 69 L-25 77 L-2 39Z", "#426580")
    body += path("M4 44 Q13 59 30 64 L23 72 Q12 69 2 60Z", "#1a293f")
    body += circle(10, 45, 3, "#d99766") + circle(13, 54, 3, "#d99766")
    boots = path("M-36 69 L-16 74 L-16 98 L-39 98 Q-45 94 -37 88Z", INK)
    boots += path("M15 77 L33 75 L35 91 L49 95 Q53 102 38 104 L13 103Z", INK)
    scarf = path("M-19 -4 Q4 6 23 -8 L25 5 Q8 21 -17 12Z", SCARF)
    tail = path("M-15 8 Q-39 18 -59 15 L-55 36 Q-34 35 -8 13Z", "#c37560")
    head = ellipse(4,-32,34,35,"#d99c82") + ellipse(-3,-39,26,23,"#efc099")
    head += path("M-27 -36 Q-26 -68 -1 -68 Q22 -69 33 -49 L45 -45 L35 -38 L-31 -37Z", "#2a3e57")
    head += path("M-20 -59 Q-5 -68 14 -63 L25 -55 Q2 -59 -21 -50Z", "#617a8d")
    head += circle(23,-32,3.2,INK) + circle(9,-31,2.8,INK)
    head += path("M27 -22 Q19 -16 12 -21", "none", 'stroke="#8a5153" stroke-width="2" stroke-linecap="round"')
    arm = (path("M15 15 Q44 12 72 -9 L85 -4 Q80 14 38 41 L18 39Z", "#41627b") +
           ellipse(81,-3,11,8,"#e9af91")) if reach else (
               path("M19 19 Q44 32 32 56 L20 62 L13 48Z", "#41627b") + circle(28,57,6,"#e9af91"))
    local = boots + body + group(prefix+"-arm", arm) + group(prefix+"-tail",tail) + scarf
    local += group(prefix+"-head",head)
    return placed(prefix,x,y,size,group(prefix+"-facing",local,f"scale({face} 1)"))


def key(prefix, x, y, size=1):
    colors = [OCHRE, "#b9764b", "#e9a766"]
    art = rect(-6,-1,12,41,colors[1],'rx="3"') + rect(-6,26,22,9,colors[2],'rx="3"')
    art += ellipse(-12,-8,15,10,colors[0]) + ellipse(12,-8,15,10,colors[0])
    art += ellipse(-12,-8,7,4,"#694a43") + ellipse(12,-8,7,4,"#694a43")
    art += line(-23,-13,-8,-16,PAPER,2,'stroke-linecap="round" opacity=".78"')
    return placed(prefix,x,y,size,art)


def toy(prefix, x, y, size, *, with_key=True):
    plinth = ellipse(0,50,80,13,"#472d40") + rect(-69,28,138,22,"#8f5551",'rx="5"')
    plinth += ellipse(0,28,70,15,"#d59165") + ellipse(0,25,68,12,"#e6a879")
    bird_shape = path("M-28 -4 Q-30 -24 -45 -25 Q-62 -26 -65 -10 L-78 -5 L-65 3 Q-56 34 -9 26 L59 1 L24 -3 Q6 -13 -28 -4Z",COPPER)
    bird_shape += path("M-30 0 Q-8 -9 19 6 L8 18 Q-17 25 -34 14Z","#efac68")
    bird_shape += line(1,12,32,5,"#925242",2)
    bird_shape += circle(-53,-12,4,OCHRE)+circle(-53,-12,2,INK)
    bird_shape += line(-24,18,-23,28,INK,5) + line(9,19,9,29,INK,5)
    bird_shape += key(prefix+"-key",28,1,.5) if with_key else circle(25,6,7,"#5c3b43")
    return placed(prefix,x,y,size,plinth+group(prefix+"-top",bird_shape))


def workroom(w, h, *, dawn=False):
    wall = gradient("wall", [(0, "#574653" if dawn else "#4a354b", 1),
                             (1, "#ab6d60" if dawn else "#6d4953", 1)])
    glow = gradient("lamp-glow", [(0,"#ffd894",.65),(.5,"#eaa46a",.34),(1,"#dd895e",0)], True)
    art = f"<defs>{wall}{glow}</defs>"+rect(0,0,w,h,"url(#wall)")
    seam = round(h*.74)
    art += path(f"M0 {seam} H{w} V{h} H0Z", "#503743")
    art += line(0,seam+9,w,seam+9,"#694955",13)
    for x in range(-50,w+120,94):
        art += line(x,0,x,seam,"#302941",1.3,'opacity=".26"')
        art += line(x+2,0,x+2,seam,"#d39475",1,'opacity=".18"')
    art += ellipse(w*.56,h*.37,w*.63,h*.50,"url(#lamp-glow)")
    return art


def bench(w,h,y):
    art = path(f"M{-.08*w} {y+49} L{w*.24} {y-15} L{w*1.1} {y-15} V{y+76} H0Z", "#ac6959")
    art += path(f"M0 {y+52} H{w} V{h} H0Z", "#583b4b")
    art += line(0,y+53,w,y+53,"#d3916a",5)
    art += line(0,y+76,w,y+76,"#362b41",4)
    for offset in (26,48,86,169,230,310,404,510):
        art += line(w*.05,y+offset,w*.94,y+offset,"#d68d67",1,'opacity=".28"')
    return art

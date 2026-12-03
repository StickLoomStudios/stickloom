"""Bounded SVG validation and Factories keyframe interpolation."""
import math
import re
import xml.etree.ElementTree as ET
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TAGS = {'svg','g','rect','circle','ellipse','line','polyline','polygon','path','text','tspan',
        'defs','linearGradient','radialGradient','stop','clipPath','mask'}
ATTRS = {'id','x','y','width','height','rx','ry','r','cx','cy','x1','y1','x2','y2','d','points',
         'fill','stroke','stroke-width','stroke-linecap','stroke-linejoin','stroke-dasharray',
         'stroke-dashoffset','opacity','fill-opacity','stroke-opacity','transform','font-family',
         'font-size','font-weight','text-anchor','dominant-baseline','viewBox','preserveAspectRatio',
         'offset','stop-color','stop-opacity','gradientUnits','gradientTransform','clip-path','mask'}
PROPERTIES = {'translate_x','translate_y','rotate','scale','opacity','x','y','width','height',
              'cx','cy','r','rx','ry','x1','x2','y1','y2','stroke-dashoffset'}
NUMBER = re.compile(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?')
ID = re.compile(r'[A-Za-z][A-Za-z0-9_-]{0,63}\Z')
# Only these attributes carry numbers. Colour strings such as #112938 are
# colours, not coordinates; gradient stops use the same strict colour grammar.
NUMERIC_ATTRS = {'x','y','width','height','rx','ry','r','cx','cy','x1','y1','x2','y2',
                 'stroke-width','stroke-dasharray','stroke-dashoffset','opacity','fill-opacity','stroke-opacity',
                 'font-size','font-weight','offset','stop-opacity','viewBox','d','points','transform','gradientTransform'}


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Keyframe(Contract):
    at: float = Field(ge=0, le=1)
    value: float = Field(ge=-10000, le=10000)


Coordinate = Annotated[float, Field(ge=-10000, le=10000, strict=True)]


class Animation(Contract):
    target: str = Field(min_length=1, max_length=64)
    property: str = Field(json_schema_extra={"enum": sorted(PROPERTIES)})
    keyframes: list[Keyframe] = Field(min_length=2, max_length=30)
    easing: Literal['linear','smooth'] = 'smooth'
    repeat: int = Field(default=1, ge=1, le=20)
    pivot: tuple[Coordinate, Coordinate] | None = Field(
        default=None, description="Optional rotation centre [x, y] in the target's local SVG coordinates."
    )

    @model_validator(mode='after')
    def supported(self):
        if self.property not in PROPERTIES:
            raise ValueError('Unsupported animation property; use '+', '.join(sorted(PROPERTIES)))
        if self.pivot is not None and self.property != 'rotate':
            raise ValueError('Only a rotate track can have a pivot')
        points=[k.at for k in self.keyframes]
        if points[0]!=0 or points[-1]!=1 or any(a>=b for a,b in zip(points,points[1:])):
            raise ValueError('Keyframes must start at0, end at1, and increase strictly')
        for k in self.keyframes:
            if self.property=='opacity' and not 0<=k.value<=1:raise ValueError('Opacity must be0–1')
            if self.property=='scale' and not .01<=k.value<=10:raise ValueError('Scale must be0.01–10')
            if self.property in {'width','height','r','rx','ry'} and k.value<0:raise ValueError('Shape sizes cannot be negative')
        if all(k.value==self.keyframes[0].value for k in self.keyframes):
            raise ValueError('Animation needs a visible change, not identical keyframes')
        return self


def clean_svg(source, canvas=(420, 590)):
    if len(source.encode('utf-8'))>150_000:raise ValueError('Scene SVG exceeds150KB')
    if '<!' in source or '<?' in source:raise ValueError('SVG must contain graphics only; declarations/entities are unsupported')
    try:root=ET.fromstring(source)
    except ET.ParseError as e:raise ValueError('Scene SVG is not valid XML: '+str(e)) from e
    ids = {}
    references = {}
    nodes = list(root.iter())
    if len(nodes)>2500:raise ValueError('Scene SVG exceeds2500 elements')
    for node in nodes:
        if node.tag.startswith('{') and not node.tag.startswith('{http://www.w3.org/2000/svg}'):
            raise ValueError('Only SVG elements are supported')
        node.tag=node.tag.removeprefix('{http://www.w3.org/2000/svg}')
        if node.tag not in TAGS:raise ValueError('Unsupported SVG element: '+node.tag)
        for key,value in node.attrib.items():
            if key not in ATTRS:raise ValueError('Unsupported SVG attribute: '+key)
            if len(value)>40000:raise ValueError('SVG attribute is too long')
            if key=='id':
                if not ID.fullmatch(value) or value in ids:raise ValueError('SVG IDs must be unique simple names')
                ids[value] = node
            if key in {'fill','stroke','stop-color','clip-path','mask'}:
                if value.startswith('url('):
                    if key=='stop-color':raise ValueError('SVG stop-color must be a colour, not a resource reference')
                    match=re.fullmatch(r'url\(#([A-Za-z][A-Za-z0-9_-]{0,63})\)',value)
                    if not match:raise ValueError('SVG references must point to IDs in this scene')
                    references.setdefault(node, []).append(match[1])
                elif not re.fullmatch(r'#[0-9a-fA-F]{3,8}|[A-Za-z]+|(?:rgb|rgba|hsl|hsla)\([0-9.,% +\-]+\)',value):
                    raise ValueError('Unsupported SVG color/reference')
            if key in {'transform','gradientTransform'}:
                remainder=re.sub(r'(?:translate|rotate|scale|matrix|skewX|skewY)\([0-9eE., +\-]+\)','',value)
                if remainder.strip():raise ValueError('Unsupported SVG transform')
            if key in {'x','y','width','height','rx','ry','r','cx','cy','x1','y1','x2','y2',
                       'stroke-width','stroke-dashoffset','opacity','fill-opacity','stroke-opacity',
                       'font-size','offset','stop-opacity'} and not re.fullmatch(r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?%?',value):
                raise ValueError('SVG '+key+' must be a finite number (or percentage)')
            if key in {'d','points'} and re.search(r'[^MmZzLlHhVvCcSsQqTtAaEe0-9., +\-\r\n\t]',value):
                raise ValueError('Invalid SVG path/points data')
            if key in NUMERIC_ATTRS:
                for num in NUMBER.findall(value):
                    if not math.isfinite(float(num)) or abs(float(num))>10000:
                        raise ValueError(f'SVG <{node.tag}> {key} coordinate exceeds supported bounds [-10000, 10000]')
        if node.text and len(node.text)>1000:raise ValueError('Use short readable text in SVG; narration belongs in line')
    width, height = canvas
    view_box = f'0 0 {width} {height}'
    if root.tag != 'svg' or root.get('viewBox') != view_box:
        raise ValueError(f'Scene artwork needs <svg viewBox="{view_box}">')
    root.set('width', str(width))
    root.set('height', str(height))
    root.set('x', '0')
    root.set('y', '0')
    check_references(root, ids, references)
    return ET.tostring(root, encoding='unicode'), ids.keys()


def check_references(root, ids, references):
    # Bound expanded work as well as the submitted tree. A mask or clip can
    # refer to another subtree, including one that contains the original node.
    visiting = set()
    measured = {}

    def measure(node, depth):
        if depth > 48 or node in visiting:
            raise ValueError("SVG clip, mask or group nesting is too deep or cyclic")
        if node not in measured:
            visiting.add(node)
            children = list(node)
            for name in references.get(node, ()):
                if name not in ids:
                    raise ValueError("SVG references a missing local ID")
                children.append(ids[name])
            size, height = 1, 1
            for child in children:
                child_size, child_height = measure(child, depth + 1)
                size += child_size
                height = max(height, child_height + 1)
                if size > 12_000:
                    raise ValueError("Expanded SVG exceeds the rendering limit")
            visiting.remove(node)
            measured[node] = size, height
        size, height = measured[node]
        if depth + height - 1 > 48:
            raise ValueError("SVG clip, mask or group nesting is too deep")
        return size, height

    measure(root, 1)


def validate_artwork(svg, animations, canvas=(420, 590)):
    svg, ids = clean_svg(svg, canvas)
    tracks = set()
    for animation in animations:
        if animation.target not in ids:
            raise ValueError('Animation target is missing from SVG: '+animation.target)
        key = (animation.target, animation.property)
        if key in tracks:
            raise ValueError('Use one keyframe track per target/property')
        tracks.add(key)
    return svg


class SceneText(Contract):
    title: str = Field(min_length=3,max_length=72)
    line: str = Field(min_length=4,max_length=2500)
    speaker: Literal['Puck','Nex','Aria'] = 'Puck'
    explanation: str = Field(min_length=10,max_length=600)
    duration_frames: int | None = Field(default=None, strict=True, ge=2, le=3600)

    @field_validator("title", "line")
    @classmethod
    def xml_text(cls, value):
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", value):
            raise ValueError("Use valid XML text in titles and narration.")
        return value


class Scene(SceneText):
    svg: str = Field(min_length=30)
    animations: list[Animation] = Field(min_length=1,max_length=100)

    @model_validator(mode='after')
    def artwork(self):
        self.svg = validate_artwork(self.svg, self.animations)
        return self


def value_at(track,u):
    keys=track['keyframes']
    for a,b in zip(keys,keys[1:]):
        if u<=b['at']:
            t=max(0,(u-a['at'])/(b['at']-a['at']))
            if track.get('easing','smooth')=='smooth':t=t*t*(3-2*t)
            return a['value']+(b['value']-a['value'])*t
    return keys[-1]['value']


def animated_transform(base, values, pivot):
    parts = [base]
    if "translate_x" in values or "translate_y" in values:
        parts.append(f"translate({values.get('translate_x', 0)} {values.get('translate_y', 0)})")
    if "rotate" in values:
        centre = f" {pivot[0]} {pivot[1]}" if pivot is not None else ""
        parts.append(f"rotate({values['rotate']}{centre})")
    if "scale" in values:
        parts.append(f"scale({values['scale']})")
    return " ".join(parts).strip()


def draw(scene,u):
    root=ET.fromstring(scene['svg']);ids={n.get('id'):n for n in root.iter() if n.get('id')};transforms={}
    pivots = {}
    for a in scene['animations']:
        q=(u*a.get('repeat',1))%1 if u<1 else 1;v=value_at(a,q);node=ids[a['target']];prop=a['property']
        if prop in {'translate_x','translate_y','rotate','scale'}:
            transforms.setdefault(a['target'], {})[prop] = v
            if prop == 'rotate':
                pivots[a['target']] = a.get('pivot')
        else:node.set(prop,str(v))
    for key,attrs in transforms.items():
        node = ids[key]
        node.set('transform', animated_transform(node.get('transform', ''), attrs, pivots.get(key)))
    return root



def compile_svg(scene, root_attributes=None):
    """Prepare SVG serialization once and evaluate only animated attributes."""
    svg = scene["svg"]
    root = ET.fromstring(svg)
    ids = {node.get("id"): node for node in root.iter() if node.get("id")}
    prefix = "STICKLOOMANIMATION"
    while prefix in svg or any(prefix in v for v in (root_attributes or {}).values()):
        prefix += "X"
    slots = []
    transforms = {}

    def add_slot(node, attr, evaluator):
        node.set(attr, f"{prefix}{len(slots)}{prefix}")
        slots.append(evaluator)

    def number(track, at):
        position = (at * track.get("repeat", 1)) % 1 if at < 1 else 1
        return value_at(track, position)

    def make_transform(base, tracks):
        pivot = tracks.get("rotate", {}).get("pivot")

        def interpolate(at):
            values = {attr: number(track, at) for attr, track in tracks.items()}
            return animated_transform(base, values, pivot)
        return interpolate

    for track in scene["animations"]:
        target = ids[track["target"]]
        prop = track["property"]
        if prop in {"translate_x", "translate_y", "rotate", "scale"}:
            transforms.setdefault(target, {})[prop] = track
        else:
            add_slot(target, prop, lambda at, track=track: str(number(track, at)))
    for target, tracks in transforms.items():
        add_slot(target, "transform", make_transform(target.get("transform", ""), tracks))
    if root_attributes:
        root.attrib.update(root_attributes)

    prepared = ET.tostring(root, encoding="unicode")
    split = re.split(rf"{prefix}(\d+){prefix}", prepared)
    first = split[0]
    parts = tuple((slots[int(index)], tail) for index, tail in zip(split[1::2], split[2::2], strict=True))

    def render(at):
        return first + "".join(evaluate(at) + tail for evaluate, tail in parts)

    return render

"""Small helper kit for the final pitch deck: colours, text fitting, shapes, pictures, shadows, transitions and native animations.

Everything produced here is an ordinary editable PowerPoint object. Animations and transitions are written as real OOXML
(`<p:transition>` and `<p:timing>`), not GIFs or videos. `scripts/build_final_pitch.py` uses this module.
"""
from __future__ import annotations

import itertools
from pathlib import Path

from PIL import Image, ImageFont
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.util import Emu, Inches, Pt

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"

ORANGE, YELLOW, CYAN = "F26B21", "FFC83D", "16B8C5"
STEEL, CHARCOAL, OFFWHITE, WHITE = "343D47", "171D24", "F4F6F7", "FFFFFF"
MUTED = "5C6772"          # steel-grey text on light backgrounds (contrast >= 4.5:1 on #F4F6F7)
HEAD_FONT, BODY_FONT = "Bahnschrift", "Segoe UI"

_FONT_FILES = {  # for fit checks only (PowerPoint does the real layout)
    (HEAD_FONT, False): r"C:\Windows\Fonts\bahnschrift.ttf", (HEAD_FONT, True): r"C:\Windows\Fonts\bahnschrift.ttf",
    (BODY_FONT, False): r"C:\Windows\Fonts\segoeui.ttf", (BODY_FONT, True): r"C:\Windows\Fonts\segoeuib.ttf",
}
_FONT_CACHE: dict = {}


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


def _font(name: str, bold: bool):
    key = (name, bold)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(_FONT_FILES[key], 200)
    return _FONT_CACHE[key]


def text_lines(text: str, font: str, size: float, bold: bool, width_in: float) -> int:
    """Estimated wrapped line count (conservative: Bahnschrift bold is ~8 % wider than its regular master)."""
    f = _font(font, bold)
    fudge = 1.09 if font == HEAD_FONT and bold else (1.04 if bold else 1.02)
    limit = width_in * 72
    n = 0
    for para in text.split("\n"):
        cur, lines = "", 1
        for w in para.split(" "):
            trial = (cur + " " + w).strip()
            if f.getlength(trial) * size / 200 * fudge <= limit or not cur:
                cur = trial
            else:
                lines += 1
                cur = w
        n += lines
    return n


# ------------------------------------------------------------------------------------------ shapes
def no_shadow(shape):
    sp = shape._element.spPr
    for e in sp.findall(f"{{{NS_A}}}effectLst"):
        sp.remove(e)
    sp.append(parse_xml(f'<a:effectLst xmlns:a="{NS_A}"/>'))


def soft_shadow(shape, blur=18, dist=5, alpha=26):
    sp = shape._element.spPr
    for e in sp.findall(f"{{{NS_A}}}effectLst"):
        sp.remove(e)
    sp.append(parse_xml(
        f'<a:effectLst xmlns:a="{NS_A}"><a:outerShdw blurRad="{blur * 12700}" dist="{dist * 12700}" dir="5400000" algn="t" rotWithShape="0">'
        f'<a:srgbClr val="000000"><a:alpha val="{alpha * 1000}"/></a:srgbClr></a:outerShdw></a:effectLst>'))


def set_alpha(shape, pct: float):
    """Fill transparency: pct = opacity 0-100."""
    clr = shape._element.spPr.find(f".//{{{NS_A}}}solidFill/{{{NS_A}}}srgbClr")
    for a in clr.findall(f"{{{NS_A}}}alpha"):
        clr.remove(a)
    clr.append(parse_xml(f'<a:alpha xmlns:a="{NS_A}" val="{int(pct * 1000)}"/>'))


def rect(slide, x, y, w, h, fill=None, line=None, lw=1.0, kind=MSO_SHAPE.RECTANGLE, radius=None, shadow=False, dash=False,
         name=None, alpha=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            set_alpha(s, alpha)
    else:
        s.fill.background()
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(lw)
        if dash:
            s.line.dash_style = MSO_LINE.DASH
    else:
        s.line.fill.background()
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / min(w, h))
    soft_shadow(s) if shadow else no_shadow(s)
    if name:
        s.name = name
    s.text_frame.text = ""
    return s


def grad_rect(slide, x, y, w, h, stops, angle=0, name=None):
    """Gradient rectangle. stops = [(pos 0-100, hex, opacity 0-100)], angle in degrees (0 = left to right)."""
    s = rect(slide, x, y, w, h, fill=CHARCOAL, name=name)
    sp = s._element.spPr
    for e in sp.findall(f"{{{NS_A}}}solidFill"):
        sp.remove(e)
    gs = "".join(f'<a:gs pos="{int(p * 1000)}"><a:srgbClr val="{c}"><a:alpha val="{int(a * 1000)}"/></a:srgbClr></a:gs>' for p, c, a in stops)
    grad = parse_xml(f'<a:gradFill xmlns:a="{NS_A}" rotWithShape="1"><a:gsLst>{gs}</a:gsLst><a:lin ang="{int(angle * 60000)}" scaled="0"/></a:gradFill>')
    geom = sp.find(f"{{{NS_A}}}prstGeom")
    geom.addnext(grad)
    return s


def txt(slide, x, y, w, h, paras, size=18, bold=False, color=CHARCOAL, font=BODY_FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
        name=None, line_spacing=1.0, space_after=0, spc=None, check=True):
    """Editable text box. ``paras`` = str | list of str | list of list-of-runs; a run is (text, {size,bold,color,font,spc}).
    The estimated wrapped height is checked against the box and a ValueError stops the build on overflow."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    need = 0.0
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        runs = [(para, {})] if isinstance(para, str) else para
        plain = "".join(t for t, _ in runs)
        r_size = max([o.get("size", size) for _, o in runs] + [size if not runs else 0]) or size
        r_bold = any(o.get("bold", bold) for _, o in runs) if runs else bold
        r_font = runs[0][1].get("font", font) if runs else font
        need += text_lines(plain, r_font, r_size, r_bold, w) * r_size * 1.2 * line_spacing / 72 + space_after / 72
        for t, o in runs:
            r = p.add_run()
            r.text = t
            r.font.size = Pt(o.get("size", size))
            r.font.bold = o.get("bold", bold)
            r.font.name = o.get("font", font)
            r.font.color.rgb = rgb(o.get("color", color))
            sp_ = o.get("spc", spc)
            if sp_:
                r._r.get_or_add_rPr().set("spc", str(sp_))
    if check and need > h + 0.04:
        raise ValueError(f"text overflows its box ({need:.2f} in needed, {h:.2f} in available): {str(paras)[:70]}")
    if name:
        tb.name = name
    return tb


def pic(slide, path, x, y, w, h, rounded=None, name=None, focus=(0.5, 0.5)):
    """Add a picture filling (x,y,w,h) like CSS object-fit: cover; ``focus`` picks which part is kept when cropping."""
    iw, ih = Image.open(path).size
    box_ar, img_ar = w / h, iw / ih
    p = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if img_ar > box_ar:                                   # image wider than the box: crop left/right
        keep = box_ar / img_ar
        p.crop_left = (1 - keep) * focus[0]
        p.crop_right = (1 - keep) * (1 - focus[0])
    else:                                                  # image taller: crop top/bottom
        keep = img_ar / box_ar
        p.crop_top = (1 - keep) * focus[1]
        p.crop_bottom = (1 - keep) * (1 - focus[1])
    if rounded:
        p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
    if name:
        p.name = name
    return p


def crop_image(src, box, out):
    """Crop a screenshot to a pixel box (left, top, right, bottom) and save it as PNG."""
    Image.open(src).crop(box).save(out)
    return out


def line(slide, x1, y1, x2, y2, color=STEEL, lw=2.0, arrow=False, dash=False, name=None):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(lw)
    if dash:
        c.line.dash_style = MSO_LINE.DASH
    if arrow:
        ln = c.line._get_or_add_ln()
        ln.append(parse_xml(f'<a:tailEnd xmlns:a="{NS_A}" type="triangle" w="med" len="med"/>'))
    if name:
        c.name = name
    return c


def group(slide, shapes, name=None):
    g = slide.shapes.add_group_shape(shapes=shapes)
    if name:
        g.name = name
    return g


def set_background(slide, hex_):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(hex_)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ---------------------------------------------------------------------------- transitions + animations
def add_transition(slide, kind="fade", speed="med"):
    """Real slide transition. kind: fade (smooth fade) | push | wipe."""
    el = {"fade": "<p:fade/>", "push": '<p:push dir="l"/>', "wipe": '<p:wipe dir="r"/>'}[kind]
    tr = parse_xml(f'<p:transition xmlns:p="{NS_P}" spd="{speed}">{el}</p:transition>')
    slide._element.append(tr)
    return tr


_EFFECTS = {   # name -> (presetID, subtype, filter)
    "fade": (10, 0, "fade"), "wipe_left": (22, 8, "wipe(left)"), "wipe_down": (22, 4, "wipe(down)"),
}


def add_animations(slide, groups):
    """Native animation timeline that plays by itself when the slide appears (no clicks needed).

    ``groups`` is a list of steps; a step is a list of dicts {shape, effect ('fade'|'wipe_left'|'wipe_down'|'grow'), dur (ms),
    delay (ms, relative to the step)}. Steps run one after another (After Previous); entries inside a step start together
    (With Previous). 'grow' is a gentle Grow/Shrink emphasis (108 %) on a shape that is already visible.
    """
    ids = itertools.count(4)
    bld = []
    inner = []
    cursor = 0
    for step in groups:
        pid = next(ids)
        parts = []
        for k, e in enumerate(step):
            shape, eff, dur, delay = e["shape"], e["effect"], e.get("dur", 600), e.get("delay", 0)
            node = "afterEffect" if k == 0 else "withEffect"
            spid = shape.shape_id
            is_sp = shape._element.tag.endswith("}sp")
            grp = ' grpId="0"' if is_sp else ""
            if is_sp and spid not in [b[0] for b in bld]:
                bld.append((spid,))
            cid = next(ids)
            if eff == "grow":
                a, b = next(ids), next(ids)
                parts.append(
                    f'<p:par><p:cTn id="{cid}" presetID="6" presetClass="emph" presetSubtype="0" fill="hold"{grp} nodeType="{node}">'
                    f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
                    f'<p:animScale><p:cBhvr><p:cTn id="{a}" dur="{dur}" autoRev="1" fill="hold"/><p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr>'
                    f'<p:by x="108000" y="108000"/></p:animScale></p:childTnLst></p:cTn></p:par>')
                continue
            preset, sub, filt = _EFFECTS[eff]
            s1, s2 = next(ids), next(ids)
            parts.append(
                f'<p:par><p:cTn id="{cid}" presetID="{preset}" presetClass="entr" presetSubtype="{sub}" fill="hold"{grp} nodeType="{node}">'
                f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
                f'<p:set><p:cBhvr><p:cTn id="{s1}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
                f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
                f'<p:to><p:strVal val="visible"/></p:to></p:set>'
                f'<p:animEffect transition="in" filter="{filt}"><p:cBhvr><p:cTn id="{s2}" dur="{dur}"/>'
                f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>')
        span = max(e.get("delay", 0) + e.get("dur", 600) for e in step)
        inner.append(f'<p:par><p:cTn id="{pid}" fill="hold"><p:stCondLst><p:cond delay="{cursor}"/></p:stCondLst>'
                     f'<p:childTnLst>{"".join(parts)}</p:childTnLst></p:cTn></p:par>')
        cursor += span
    bld_xml = "".join(f'<p:bldP spid="{b[0]}" grpId="0" animBg="1"/>' for b in bld)
    xml = (f'<p:timing xmlns:p="{NS_P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
           f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
           f'<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst>'
           f'<p:childTnLst>{"".join(inner)}</p:childTnLst></p:cTn></p:par>'
           f'</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
           f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
           f'</p:childTnLst></p:cTn></p:par></p:tnLst>' + (f'<p:bldLst>{bld_xml}</p:bldLst>' if bld_xml else '') + '</p:timing>')
    slide._element.append(parse_xml(xml))
    return cursor

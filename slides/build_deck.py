#!/usr/bin/env python3
"""주차별 강의안(.pptx) 생성기.

사용: python slides/build_deck.py week05        # slides/content/week05.yaml -> slides/out/week05.pptx
      python slides/build_deck.py _sample --pdf # 견본 + 미리보기 PDF(soffice)

디자인: 꾸준 강의안(PART 3 이후) 규칙. 상자·아이콘·그림자 없이 선과 글자 크기로만 위계. 1280x720 기준(px)으로 쓰고 EMU로 바꾼다.
모든 글자는 편집 가능한 텍스트 상자(또는 실제 표)다. 배경 빛 번짐만 슬라이드 레이아웃의 배경 그림이다.
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parent
SOFFICE = "/usr/local/bin/soffice"

# ---- 글꼴: 여기서만 바꾼다 (Pretendard를 설치했다면 FONT_SANS = "Pretendard") ------------------
FONT_SANS = "Noto Sans CJK KR"
FONT_MONO = "Menlo"          # 영문·숫자. 한글은 FONT_SANS로 대체된다.

# ---- 색 (deck.css :root) ---------------------------------------------------------------
BG, INK, TEXT, MUTED, DIM = "060A1E", "FFFFFF", "E6E9F7", "9AA3C4", "6F789A"
LAV, HOT, OK, BAD = "B3B6FF", "FFB63D", "8FE6B5", "F4A0A8"
LINE = "2A3052"      # rgba(160,172,230,.22)을 바탕 위에 얹은 값
CODE_BG, CODE_FG, CODE_CMT = "02040F", "DCE2FF", "7A84A6"

W, H = 1280, 720
MX = 64                      # 좌우 여백
CW = W - 2 * MX              # 본문 폭 1152
DECK_NAME = "꾸준 · AI로 만드는 나만의 투자 시스템"


def px(v: float) -> Emu:
    return Emu(int(round(v * 9525)))


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---- 배경 그림 ---------------------------------------------------------------------------
def make_background(path: Path) -> None:
    import numpy as np
    from PIL import Image

    w, h = 1920, 1080
    k = w / W
    yy, xx = np.mgrid[0:h, 0:w].astype("float32")
    img = np.zeros((h, w, 3), "float32") + np.array([0x06, 0x0A, 0x1E], "float32")

    def glow(cx, cy, rx, ry, col, a):
        d = np.sqrt(((xx - cx) / (rx * k)) ** 2 + ((yy - cy) / (ry * k)) ** 2)
        al = np.clip(1 - d / 0.7, 0, 1)[..., None] * a
        return al, np.array(col, "float32")

    for (cx, cy, rx, ry, col, a) in [(0, 0, 520, 300, (70, 88, 214), .55), (w, h, 620, 380, (50, 70, 196), .50)]:
        al, c = glow(cx, cy, rx, ry, col, a)
        img = img * (1 - al) + c * al
    Image.fromarray(img.clip(0, 255).astype("uint8")).save(path, optimize=True)


def install_background(prs: Presentation, layout) -> None:
    bg = ROOT / "assets" / "bg.png"
    if not bg.exists():
        bg.parent.mkdir(exist_ok=True)
        make_background(bg)
    _, rid = layout.part.get_or_add_image_part(str(bg))
    cSld = layout._element.find(qn("p:cSld"))
    for old in cSld.findall(qn("p:bg")):
        cSld.remove(old)
    xml = (
        '<p:bg xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<p:bgPr><a:blipFill dpi="0" rotWithShape="1"><a:blip r:embed="{rid}"/><a:srcRect/>'
        '<a:stretch><a:fillRect/></a:stretch></a:blipFill><a:effectLst/></p:bgPr></p:bg>'
    )
    cSld.insert(0, etree.fromstring(xml))
    # 안내 자리표시자(제목·본문 상자)는 쓰지 않는다
    for ph in list(layout.placeholders):
        ph._element.getparent().remove(ph._element)


# ---- 글자 도구 -----------------------------------------------------------------------------
_INLINE = re.compile(r"(\*\*.+?\*\*|==.+?==|\+\+.+?\+\+|~~.+?~~)")
_CODE = re.compile(r"(\[\[[+-]?.+?\]\])")


def strip_markup(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*|==(.+?)==|\+\+(.+?)\+\+|~~(.+?)~~", lambda m: next(g for g in m.groups() if g), s)
    return re.sub(r"\[\[[+-]?(.+?)\]\]", r"\1", s)


def parse_inline(s: str, code: bool = False):
    """[(text, kind)] kind: None | b | hot | ok | bad"""
    out = []
    if code:
        s = s.replace("\\[[", "\x01")  # \[[ 는 글자 그대로의 [[ (코드 안의 이중 대괄호)
        for part in _CODE.split(s):
            if not part:
                continue
            if part.startswith("[[") and part.endswith("]]"):
                body = part[2:-2]
                kind = "hot"
                if body.startswith("+"):
                    kind, body = "ok", body[1:]
                elif body.startswith("-"):
                    kind, body = "bad", body[1:]
                out.append((body, kind))
            else:
                out.append((part.replace("\x01", "[["), None))
        return out
    for part in _INLINE.split(s):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append((part[2:-2], "b"))
        elif part.startswith("==") and part.endswith("==") and len(part) > 4:
            out.append((part[2:-2], "hot"))
        elif part.startswith("++") and part.endswith("++") and len(part) > 4:
            out.append((part[2:-2], "ok"))
        elif part.startswith("~~") and part.endswith("~~") and len(part) > 4:
            out.append((part[2:-2], "bad"))
        else:
            out.append((part, None))
    return out


def est_lines(text: str, size: float, width: float, em_mono: bool = False) -> int:
    """글자 수로 줄 수를 어림한다(배치 계산용)."""
    n = 0
    for line in strip_markup(str(text)).split("\n"):
        wsum = 0.0
        for c in line:
            if em_mono:
                wsum += 1.0 if ord(c) > 0x2E80 else 0.6
            elif ord(c) > 0x2E80:
                wsum += 1.0
            elif c == " ":
                wsum += 0.3
            else:
                wsum += 0.58
        n += max(1, math.ceil(wsum * size / (width * 0.94)))
    return n


def set_font(rPr, name: str) -> None:
    for tag in ("a:latin", "a:ea", "a:cs"):
        for el in rPr.findall(qn(tag)):
            rPr.remove(el)
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


def set_mono(rPr) -> None:
    for tag in ("a:latin", "a:ea", "a:cs"):
        for el in rPr.findall(qn(tag)):
            rPr.remove(el)
    for tag, name in (("a:latin", FONT_MONO), ("a:ea", FONT_SANS), ("a:cs", FONT_MONO)):
        el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


KIND_COLOR = {"hot": HOT, "ok": OK, "bad": BAD}


class P:
    """문단 한 개의 서식 + 내용."""

    def __init__(self, text="", size=21, color=TEXT, bold=False, lh=1.5, mono=False, align="l",
                 after=0, before=0, spc=0.0, code=False, runs=None):
        self.text, self.size, self.color, self.bold, self.lh = str(text), size, color, bold, lh
        self.mono, self.align, self.after, self.before, self.spc, self.code = mono, align, after, before, spc, code
        self.runs = runs   # 직접 지정한 [(text, dict(color,bold,size,mono,spc))]


def add_text(slide, x, y, w, h, paras, anchor="t", name=None, shape=None, fill=None, border=None, pad=(0, 0, 0, 0)):
    if shape is None:
        shp = slide.shapes.add_textbox(px(x), px(y), px(w), px(h))
    else:
        shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px(x), px(y), px(w), px(h))
        shp.shadow.inherit = False
        if fill:
            shp.fill.solid(); shp.fill.fore_color.rgb = rgb(fill)
        else:
            shp.fill.background()
        if border:
            shp.line.color.rgb = rgb(border); shp.line.width = Pt(0.75)
        else:
            shp.line.fill.background()
    if name:
        shp.name = name
    tf = shp.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = (px(v) for v in pad)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    first = True
    for p in paras:
        para = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        para.alignment = {"l": PP_ALIGN.LEFT, "r": PP_ALIGN.RIGHT, "c": PP_ALIGN.CENTER}[p.align]
        para.line_spacing = Pt(p.size * p.lh * 0.75)
        para.space_after = Pt(p.after * 0.75)
        para.space_before = Pt(p.before * 0.75)
        runs = p.runs
        if runs is None:
            runs = []
            for t, kind in parse_inline(p.text, code=p.code):
                o = {}
                if kind == "b":
                    o = {"bold": True, "color": INK}
                elif kind in KIND_COLOR:
                    o = {"color": KIND_COLOR[kind], "bold": True}
                runs.append((t, o))
        for t, o in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.size = Pt(o.get("size", p.size) * 0.75)
            f.bold = o.get("bold", p.bold)
            f.color.rgb = rgb(o.get("color", p.color))
            rPr = r._r.get_or_add_rPr()
            if o.get("mono", p.mono):
                set_mono(rPr)
            else:
                set_font(rPr, FONT_SANS)
            spc = o.get("spc", p.spc)
            if spc:
                rPr.set("spc", str(int(round(spc * o.get("size", p.size) * 0.75 * 100))))
    return shp


def add_rect(slide, x, y, w, h, color, name="선"):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, px(x), px(y), px(w), px(h))
    s.shadow.inherit = False
    s.fill.solid(); s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    s.name = name
    return s


def hline(slide, x, y, w=CW, color=LINE):
    return add_rect(slide, x, y, w, 1, color)


# ---- 쪽 공통 틀 ----------------------------------------------------------------------------
class Ctx:
    def __init__(self, deck, n, total):
        self.deck, self.n, self.total = deck, n, total


def frame(slide, ctx: Ctx, spec: dict, cover=False):
    d = ctx.deck
    add_rect(slide, MX, 40, 44, 4, LAV, "머리말 막대")
    wk = d.get("week_label") or f"{d['week']}주차"
    section = spec.get("section") or d["title"].replace("\n", " ")
    add_text(slide, MX, 52, 800, 24, [P(size=15, color=MUTED, spc=.04, runs=[(wk, {"bold": True, "color": LAV}), (f" · {section}", {})])], name="머리말")
    tag = spec.get("tag")
    if tag:
        add_text(slide, W - MX - 400, 50, 400, 24, [P(tag, size=15, color=HOT, bold=True, align="r")], name="오른쪽 위 표시")
    foot = "AI INVESTMENT SYSTEM" if cover else DECK_NAME
    add_text(slide, MX, 676, 700, 18, [P(foot, size=11, color=DIM, spc=.22 if cover else .06)], name="꼬리말")
    add_text(slide, W - MX - 200, 668, 200, 28, [P(size=18, color=INK, align="r", runs=[
        (f"{ctx.n:02d}", {"bold": True, "color": INK, "size": 18}), (f" / {ctx.total}", {"size": 12, "color": DIM})])], name="쪽 번호")
    if spec.get("notes"):
        slide.notes_slide.notes_text_frame.text = str(spec["notes"]).strip()


def title_box(slide, text, y=92, size=40, w=CW, color=INK):
    n = est_lines(text, size, w)
    lh = 1.28
    h = n * size * lh + 6
    add_text(slide, MX, y, w, h, [P(text, size=size, color=color, bold=True, lh=lh, spc=-.02)], name="제목")
    return y + n * size * lh


def caption(slide, text, y=620, size=15):
    if text:
        add_text(slide, MX, y, CW - 160, 30, [P(text, size=size, color=MUTED, lh=1.45)], name="덧붙임")


def source(slide, text):
    if text:
        add_text(slide, MX, 644, CW - 220, 28, [P(text, size=12, color=DIM, lh=1.4)], name="출처")


# ---- 블록(두 단·흐름 아래 칸에서 재사용) ----------------------------------------------------
def code_height(lines: int, size: float, file: bool) -> float:
    return 16 + lines * size * 1.55 + 18 + (size + 10 if file else 0)


def add_code_box(slide, x, y, w, code: str, size=17, file=None, command=None):
    lines = code.rstrip("\n").split("\n")
    paras = []
    if file:
        paras.append(P(file, size=13, color=DIM, spc=.04, lh=1.3, after=8))
    if command:
        paras.append(P(runs=[("$ ", {"color": LAV, "mono": True, "bold": True}), (command, {"color": INK, "mono": True, "bold": True})],
                       size=size, lh=1.55, mono=True, after=6))
    for ln in lines:
        if ln.lstrip().startswith("#") and not command:
            paras.append(P(runs=[(ln, {"color": CODE_CMT, "mono": True})], size=size, lh=1.55, mono=True))
        else:
            paras.append(P(ln, size=size, color=CODE_FG, lh=1.55, mono=True, code=True))
    n = len(lines) + (1 if command else 0)
    h = 16 + n * size * 1.55 + 18 + ((13 * 1.3 + 8) if file else 0) + (6 if command else 0)
    add_text(slide, x, y, w, h, paras, shape=True, fill=CODE_BG, border=LINE, pad=(20, 16, 20, 14), name="코드 상자")
    return h


def add_simple_table(slide, x, y, w, head, rows, widths=None, right=(), hot_rows=(), size=21, name="표"):
    nc = len(head) if head else len(rows[0])
    widths = widths or [1] * nc
    tot = sum(widths)
    cws = [w * v / tot for v in widths]
    row_h = size * 1.45 + 24
    head_h = 34
    nr = len(rows) + (1 if head else 0)
    gs = slide.shapes.add_table(nr, nc, px(x), px(y), px(w), px(head_h * (1 if head else 0) + row_h * len(rows)))
    gs.name = name
    tbl = gs.table
    tblPr = tbl._tbl.tblPr
    for a in ("firstRow", "bandRow", "firstCol", "lastRow", "lastCol", "bandCol"):
        tblPr.set(a, "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None:
        sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # No Style, No Grid
    for i, cw in enumerate(cws):
        tbl.columns[i].width = px(cw)
    r0 = 0
    if head:
        tbl.rows[0].height = px(head_h)
        for ci, t in enumerate(head):
            _cell(tbl.cell(0, ci), t, 15.5, LAV, True, ci in right, bottom_line=True, pad_b=10, pad_t=0)
        r0 = 1
    for ri, row in enumerate(rows):
        tbl.rows[r0 + ri].height = px(row_h)
        hot = ri in hot_rows
        for ci, t in enumerate(row):
            color = HOT if hot else (INK if ci == 0 else TEXT)
            _cell(tbl.cell(r0 + ri, ci), str(t), size, color, hot or ci == 0, ci in right, bottom_line=True, pad_b=13, pad_t=13)
    return head_h * (1 if head else 0) + row_h * len(rows)


def _cell(cell, text, size, color, bold, right, bottom_line, pad_b, pad_t):
    cell.margin_left, cell.margin_right = px(0), px(16)
    cell.margin_top, cell.margin_bottom = px(pad_t), px(pad_b)
    cell.vertical_anchor = MSO_ANCHOR.TOP
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
    p.line_spacing = Pt(size * 1.4 * 0.75)
    for t, kind in parse_inline(text):
        r = p.add_run(); r.text = t
        r.font.size = Pt(size * 0.75)
        r.font.bold = bold or kind == "b"
        r.font.color.rgb = rgb(KIND_COLOR.get(kind, INK if kind == "b" else color))
        set_font(r._r.get_or_add_rPr(), FONT_SANS)
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for el in tcPr.findall(qn(tag)):
            tcPr.remove(el)
    for tag in ("a:lnL", "a:lnR", "a:lnT"):
        ln = etree.SubElement(tcPr, qn(tag)); ln.set("w", "0"); etree.SubElement(ln, qn("a:noFill"))
    ln = etree.SubElement(tcPr, qn("a:lnB")); ln.set("w", "9525")
    sf = etree.SubElement(ln, qn("a:solidFill")); c = etree.SubElement(sf, qn("a:srgbClr")); c.set("val", LINE)
    # 채움 없음은 선 뒤에 와야 한다
    etree.SubElement(tcPr, qn("a:noFill"))


def block_height(b: dict, w: float) -> float:
    """블록이 차지할 높이 어림."""
    h = 0
    if b.get("label"):
        h += 16 * 1.4 + 6
    if b.get("strong"):
        h += est_lines(b["strong"], 25, w) * 25 * 1.38 + 5
    if b.get("sub"):
        h += est_lines(b["sub"], 19.5, w) * 19.5 * 1.5
    for t in b.get("bullets", []) or []:
        h += est_lines(t, 21, w - 20) * 21 * 1.5 + 10
    if b.get("text"):
        for t in _as_list(b["text"]):
            h += est_lines(t, 23, w) * 23 * 1.6 + 12
    if b.get("code") is not None:
        n = len(str(b["code"]).rstrip("\n").split("\n"))
        h += code_height(n, b.get("size", 16), bool(b.get("file")))
    if b.get("table"):
        t = b["table"]
        h += 34 + len(t["rows"]) * (21 * 1.45 + 24)
    return h


def _as_list(v):
    return v if isinstance(v, list) else [v]


def render_block(slide, b: dict, x, y, w) -> float:
    """블록을 그리고 쓴 높이를 돌려준다."""
    start = y
    paras = []
    if b.get("label"):
        paras.append(P(b["label"], size=16, color=LAV, bold=True, lh=1.4, after=6))
    if b.get("strong"):
        paras.append(P(b["strong"], size=25, color=INK, bold=True, lh=1.38, after=5))
    if b.get("sub"):
        paras.append(P(b["sub"], size=19.5, color=MUTED, lh=1.5))
    for t in b.get("bullets", []) or []:
        paras.append(P(t, size=21, color=TEXT, lh=1.5, after=10))
    if b.get("text"):
        for t in _as_list(b["text"]):
            paras.append(P(t, size=23, color=TEXT, lh=1.6, after=12))
    if paras:
        txt_h = block_height({k: v for k, v in b.items() if k in ("label", "strong", "sub", "bullets", "text")}, w)
        add_text(slide, x, y, w, txt_h + 4, paras, name="글")
        y += txt_h + 8
    if b.get("code") is not None:
        y += add_code_box(slide, x, y, w, str(b["code"]), size=b.get("size", 16), file=b.get("file"), command=b.get("command")) + 10
    if b.get("table"):
        t = b["table"]
        y += add_simple_table(slide, x, y, w, t.get("head"), t["rows"], t.get("widths"), tuple(t.get("right", [])), tuple(t.get("hot", [])), size=t.get("size", 19)) + 10
    return y - start


# ---- 쪽 종류 -------------------------------------------------------------------------------
def s_cover(slide, ctx, s):
    frame(slide, ctx, s, cover=True)
    t = s.get("title", ctx.deck["title"])
    n = est_lines(t, 62, 1000)
    add_text(slide, MX, 226, 1100, n * 62 * 1.2 + 8, [P(t, size=62, color=INK, bold=True, lh=1.2, spc=-.02)], name="제목")
    y = 226 + n * 62 * 1.2 + 26
    if s.get("lead", ctx.deck.get("subtitle")):
        lead = s.get("lead", ctx.deck.get("subtitle"))
        add_text(slide, MX, y, 900, est_lines(lead, 23, 900) * 23 * 1.6 + 6, [P(lead, size=23, color=MUTED, lh=1.6)], name="부제")
    add_text(slide, MX, 614, 900, 28, [P(runs=[("꾸준", {"bold": True, "color": INK}), ((" · " + s["byline"]) if s.get("byline") else "", {})], size=20, color=TEXT)], name="서명")


def s_quote(slide, ctx, s):
    frame(slide, ctx, s)
    n = est_lines(s["text"], 46, 1040)
    add_text(slide, MX, 200, 1060, n * 46 * 1.4 + 8, [P(s["text"], size=46, color=INK, bold=True, lh=1.4, spc=-.02)], name="인용문")
    y = 200 + n * 46 * 1.4 + 22
    if s.get("source"):
        add_text(slide, MX, y, 900, 28, [P(s["source"], size=18, color=MUTED)], name="출처 표기")
        y += 50
    if s.get("lead"):
        add_text(slide, MX, y + 8, 960, est_lines(s["lead"], 24, 960) * 24 * 1.6 + 6, [P(s["lead"], size=24, color=TEXT, lh=1.6)], name="한 줄")


def s_chapter(slide, ctx, s):
    frame(slide, ctx, s)
    n = est_lines(s["title"], 56, 1000)
    add_text(slide, MX, 214, 1100, n * 56 * 1.25 + 8, [P(s["title"], size=56, color=INK, bold=True, lh=1.25, spc=-.02)], name="제목")
    y = 214 + n * 56 * 1.25 + 22
    if s.get("lead"):
        h = est_lines(s["lead"], 24, 860) * 24 * 1.55 + 6
        add_text(slide, MX, y, 860, h, [P(s["lead"], size=24, color=MUTED, lh=1.55)], name="부제")
        y += h + 24
    if s.get("ask"):
        hline(slide, MX, y, 860)
        add_text(slide, MX, y + 16, 860, 34, [P(s["ask"], size=22, color=LAV, bold=True)], name="이번 장의 질문")


def s_bullets(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 26
    if s.get("lead"):
        h = est_lines(s["lead"], 21, CW) * 21 * 1.5
        add_text(slide, MX, y - 8, CW, h + 4, [P(s["lead"], size=21, color=MUTED, lh=1.5)], name="부제")
        y += h + 14
    items = s["bullets"]
    for i, it in enumerate(items):
        if isinstance(it, str):
            it = {"text": it}
        paras, hh = [], 0
        if it.get("label"):
            paras.append(P(it["label"], size=16, color=LAV, bold=True, lh=1.4, after=5)); hh += 16 * 1.4 + 5
        paras.append(P(it["text"], size=25, color=INK, bold=True, lh=1.38)); hh += est_lines(it["text"], 25, CW) * 25 * 1.38
        if it.get("sub"):
            paras.append(P(it["sub"], size=19.5, color=MUTED, lh=1.5, before=5)); hh += est_lines(it["sub"], 19.5, CW) * 19.5 * 1.5 + 5
        if i:
            hline(slide, MX, y)
            y += 17
        add_text(slide, MX, y, CW, hh + 4, paras, name=f"항목 {i + 1}")
        y += hh + 17
    caption(slide, s.get("caption"))
    source(slide, s.get("src"))


def s_two_col(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 28
    cw = 530
    xr = MX + CW - cw
    hl = block_height(s["left"], cw) if s.get("left") else 0
    hr = block_height(s["right"], cw) if s.get("right") else 0
    hline_h = max(hl, hr, 120)
    add_rect(slide, MX + CW / 2, y, 1, min(hline_h, 590 - y), LINE, "가운데 선")
    if s.get("left"):
        render_block(slide, s["left"], MX, y, cw)
    if s.get("right"):
        render_block(slide, s["right"], xr, y, cw)
    caption(slide, s.get("caption"))
    source(slide, s.get("src"))


def s_code(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 26
    lines = len(str(s["code"]).rstrip("\n").split("\n"))
    size = s.get("size") or (18.5 if lines <= 8 else 17 if lines <= 12 else 15)
    h = add_code_box(slide, MX, y, CW, s["code"], size=size, file=s.get("file"))
    y += h + 22
    if s.get("explain"):
        hh = est_lines(s["explain"], 22, CW - 24) * 22 * 1.55
        add_rect(slide, MX, y, 3, hh, LAV, "해설 막대")
        add_text(slide, MX + 20, y - 2, CW - 24, hh + 6, [P(s["explain"], size=22, color=INK, lh=1.55)], name="해설")
    source(slide, s.get("src"))


def s_terminal(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 26
    out = str(s.get("output", "")).rstrip("\n")
    lines = len(out.split("\n")) + 1
    size = s.get("size") or (18 if lines <= 9 else 16 if lines <= 13 else 14.5)
    h = add_code_box(slide, MX, y, CW, out, size=size, file=s.get("file", "터미널"), command=s["command"])
    y += h + 22
    if s.get("explain"):
        hh = est_lines(s["explain"], 22, CW - 24) * 22 * 1.55
        add_rect(slide, MX, y, 3, hh, LAV, "해설 막대")
        add_text(slide, MX + 20, y - 2, CW - 24, hh + 6, [P(s["explain"], size=22, color=INK, lh=1.55)], name="해설")
    source(slide, s.get("src"))


def s_table(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 28
    t = s["table"] if "table" in s else s
    h = add_simple_table(slide, MX, y, CW, t.get("head"), t["rows"], t.get("widths"), tuple(t.get("right", [])), tuple(t.get("hot", [])), size=t.get("size", 21))
    caption(slide, s.get("caption"), y=max(y + h + 18, 610))
    source(slide, s.get("src"))


def s_flow(slide, ctx, s):
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 36
    steps = s["steps"]
    n = len(steps)
    colw = CW / n
    now = s.get("now")
    ts, ss = s.get("title_size", 23), s.get("sub_size", 17)   # 단계가 많으면(예: 9개) 줄여 쓴다
    tallest = 0
    for i, st in enumerate(steps):
        if isinstance(st, str):
            st = {"title": st}
        x = MX + i * colw + (30 if i else 0)
        w = colw - (30 if i else 0) - 14
        paras, hh = [], 0
        paras.append(P(st.get("label", str(i + 1)), size=16, color=LAV, bold=True, lh=1.4, after=4)); hh += 16 * 1.4 + 4
        paras.append(P(st["title"], size=ts, color=HOT if now == i else INK, bold=True, lh=1.35)); hh += est_lines(st["title"], ts, w) * ts * 1.35
        if st.get("sub"):
            paras.append(P(st["sub"], size=ss, color=MUTED, lh=1.5, before=5)); hh += est_lines(st["sub"], ss, w) * ss * 1.5 + 5
        add_text(slide, x, y, w, hh + 4, paras, name=f"단계 {i + 1}")
        tallest = max(tallest, hh)
        if i:
            add_text(slide, MX + i * colw - 2, y + 18, 32, 30, [P("→", size=22, color=DIM)], name="화살표")
    y += tallest + 30
    below = s.get("below")
    if below:
        hline(slide, MX, y)
        y += 24
        k = len(below)
        gap = 44
        bw = (CW - gap * (k - 1)) / k
        for i, b in enumerate(below):
            render_block(slide, b, MX + i * (bw + gap), y, bw)
    caption(slide, s.get("caption"))
    source(slide, s.get("src"))


def s_do_together(slide, ctx, s):
    s.setdefault("tag", f"같이 하기 · 걸음 {s['step']}")
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 30
    where = s.get("where", "claude")
    mono = where == "terminal"
    label = {"claude": "Claude에게 치는 말", "terminal": "터미널에 치는 말"}.get(where, where)
    add_text(slide, MX, y, 700, 24, [P(label, size=16, color=HOT, bold=True)], name="입력 라벨")
    y += 32
    size = 21 if mono else 23
    say = str(s["say"]).rstrip("\n")
    hh = est_lines(say, size, CW - 40, em_mono=mono) * size * 1.62
    add_rect(slide, MX, y, 4, hh + 4, HOT, "입력 막대")
    add_text(slide, MX + 24, y, CW - 40, hh + 8, [P(say, size=size, color=INK, lh=1.62, mono=mono)], name="입력할 말")
    y += hh + 34
    if s.get("expect"):
        add_text(slide, MX, y, 700, 24, [P("나와야 하는 것", size=16, color=LAV, bold=True)], name="결과 라벨")
        y += 32
        e = str(s["expect"])
        eh = est_lines(e, 22, CW) * 22 * 1.6
        add_text(slide, MX, y, CW, eh + 6, [P(e, size=22, color=TEXT, lh=1.6)], name="나와야 하는 것")
    steps = s.get("steps")
    if steps:
        hline(slide, MX, 608)
        runs = []
        for i, t in enumerate(steps):
            col, b = (HOT, True) if i + 1 == s["step"] else (MUTED, False) if i + 1 < s["step"] else (DIM, False)
            runs.append((f"{i + 1} {t}" + ("      " if i < len(steps) - 1 else ""), {"color": col, "bold": b}))
        add_text(slide, MX, 618, CW - 200, 26, [P(size=15, runs=runs)], name="진행 단계")


def s_quiz(slide, ctx, s):
    s.setdefault("tag", "답" if s.get("reveal") else "질문")
    frame(slide, ctx, s)
    n = est_lines(s["title"], 44, 1080)
    add_text(slide, MX, 140, 1100, n * 44 * 1.36 + 6, [P(s["title"], size=44, color=INK, bold=True, lh=1.36, spc=-.02)], name="질문")
    y = 140 + n * 44 * 1.36 + 26
    circ = "①②③④⑤⑥"
    rev = s.get("reveal")
    rw = 1000
    hline(slide, MX, y)
    for i, c in enumerate(s["choices"]):
        picked = rev == i + 1
        col = INK if rev is None else HOT if picked else DIM
        add_text(slide, MX, y + 11, 48, 36, [P(circ[i], size=22, color=HOT if picked else LAV, bold=True, lh=1.4)], name=f"번호 {i + 1}")
        add_text(slide, MX + 50, y + 9, rw - 50, 40, [P(c, size=26, color=col, bold=True, lh=1.4)], name=f"보기 {i + 1}")
        y += 58
        hline(slide, MX, y)
    caption(slide, s.get("hint", "30초 · 손가락으로 번호를 들어 주세요. 이유도 한 가지 떠올려 보시기 바랍니다."), y=626, size=16)


def s_checklist(slide, ctx, s):
    s.setdefault("tag", "체크")
    frame(slide, ctx, s)
    y = title_box(slide, s["title"]) + 26
    hline(slide, MX, y)
    for i, it in enumerate(s["items"]):
        if isinstance(it, str):
            it = {"text": it}
        rh = 58 if not it.get("sub") else 86
        add_text(slide, MX, y + 11, 44, 36, [P("□", size=24, color=LAV, bold=True, lh=1.4)], name=f"체크 {i + 1}")
        paras = [P(it["text"], size=24, color=INK, bold=True, lh=1.4)]
        if it.get("sub"):
            paras.append(P(it["sub"], size=17.5, color=MUTED, lh=1.4))
        add_text(slide, MX + 46, y + 9, 1000, rh - 12, paras, name=f"항목 {i + 1}")
        y += rh
        hline(slide, MX, y)
    caption(slide, s.get("caption"), y=626, size=16)


def s_closing(slide, ctx, s):
    frame(slide, ctx, s)
    n = est_lines(s["title"], 40, 1060)
    add_text(slide, MX, 168, 1100, n * 40 * 1.4 + 6, [P(s["title"], size=40, color=INK, bold=True, lh=1.4, spc=-.02)], name="제목")
    y = 168 + n * 40 * 1.4 + 26
    if s.get("lead"):
        h = est_lines(s["lead"], 23, 980) * 23 * 1.7
        add_text(slide, MX, y, 980, h + 6, [P(s["lead"], size=23, color=TEXT, lh=1.7)], name="맺음말")
        y += h + 26
    if s.get("next"):
        add_text(slide, MX, y, 900, 24, [P(s.get("next_label", "다음 주"), size=16, color=LAV, bold=True)], name="다음 주 라벨")
        add_text(slide, MX, y + 28, 1000, 40, [P(s["next"], size=25, color=INK, bold=True, lh=1.4)], name="다음 주")
    add_text(slide, MX, 614, 900, 28, [P(runs=[("꾸준", {"bold": True, "color": INK}), (" " + s.get("byline", "드림"), {})], size=20, color=TEXT)], name="서명")


RENDERERS = {
    "cover": s_cover, "quote": s_quote, "chapter": s_chapter, "bullets": s_bullets, "two_col": s_two_col,
    "code": s_code, "terminal": s_terminal, "table": s_table, "flow": s_flow, "do_together": s_do_together,
    "quiz": s_quiz, "checklist": s_checklist, "closing": s_closing,
}


def build(content: Path, out: Path) -> Path:
    deck = yaml.safe_load(content.read_text(encoding="utf-8"))
    prs = Presentation()
    prs.slide_width, prs.slide_height = px(W), px(H)
    layout = prs.slide_layouts[6]
    install_background(prs, layout)
    slides = deck["slides"]
    for i, s in enumerate(slides, 1):
        kind = s.get("type")
        if kind not in RENDERERS:
            sys.exit(f"{content.name}: {i}쪽 type '{kind}'을(를) 모른다. 가능: {', '.join(RENDERERS)}")
        sl = prs.slides.add_slide(layout)
        RENDERERS[kind](sl, Ctx(deck, i, len(slides)), s)
    prs.core_properties.title = f"{deck.get('week_label') or str(deck['week']) + '주차'} · {deck['title'].replace(chr(10), ' ')}"
    prs.core_properties.author = "꾸준"
    prs.core_properties.last_modified_by = "꾸준"
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", help="slides/content/<name>.yaml 의 이름 (예: week05, _sample)")
    ap.add_argument("--pdf", action="store_true", help="미리보기 PDF도 만든다(soffice)")
    a = ap.parse_args()
    src = ROOT / "content" / f"{a.name}.yaml"
    if not src.exists():
        sys.exit(f"없는 파일: {src}")
    deck = yaml.safe_load(src.read_text(encoding="utf-8"))
    slug = deck.get("slug")  # 있으면 pptx/·pdf/ 폴더에 weekNN_제목 이름으로, 없으면 out/ 에
    pptx_dir, pdf_dir, stem = (ROOT / "pptx", ROOT / "pdf", f"{a.name}_{slug}") if slug else (ROOT / "out", ROOT / "out", a.name)
    out = build(src, pptx_dir / f"{stem}.pptx")
    print("만듦:", out)
    if a.pdf:
        pdf_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(pdf_dir), str(out)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("만듦:", pdf_dir / f"{stem}.pdf")


if __name__ == "__main__":
    main()

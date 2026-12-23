"""Club Brief exports: PDF and PowerPoint.

Kept out of app.py so the renderers can be exercised without a Streamlit
runtime. Both take the same ``brief`` dict that the Club Brief page builds, so
a figure can never differ between the screen and the handout -- see
build_club_brief_models() in app.py for where the numbers come from.

Deliberate difference between the two formats:

* The **PDF** gets a dark branded header over a light body. It is the format
  that gets printed and annotated in a list meeting, and a full-bleed dark page
  is miserable on paper.
* The **deck** is dark throughout. It gets projected, where the app's own
  palette is the right one.
"""

from __future__ import annotations

import io
import os
from typing import Any, Dict, List, Optional

# ── palette (mirrors the :root tokens in app.py's CARD_CSS) ──────────────
INK_DARK = (0x0E / 255, 0x11 / 255, 0x17 / 255)
CARD_DARK = (0x17 / 255, 0x1B / 255, 0x24 / 255)
ACCENT = (0xE8 / 255, 0xB9 / 255, 0x31 / 255)
WHITE = (0xEC / 255, 0xEE / 255, 0xF1 / 255)
MUTED = (0x8A / 255, 0x93 / 255, 0x9E / 255)

# Light-body ink, picked for print contrast rather than reused from the app.
BODY_INK = (0x1A / 255, 0x1D / 255, 0x23 / 255)
BODY_MUTED = (0x5A / 255, 0x64 / 255, 0x72 / 255)
HAIRLINE = (0.86, 0.87, 0.89)

STAGE_RGB = {
    "Rebuild": (0xC8 / 255, 0x40 / 255, 0x55 / 255),
    "Developing": (0xF0 / 255, 0x8A / 255, 0x24 / 255),
    "Challenging": (0xF2 / 255, 0xC9 / 255, 0x4C / 255),
    "Contending": (0x2F / 255, 0xBF / 255, 0x71 / 255),
    "Cliff": (0x4F / 255, 0x5D / 255, 0x75 / 255),
}


def _rank_rgb(rank: int):
    if rank <= 4:
        return (0x1F / 255, 0x7A / 255, 0x44 / 255)
    if rank <= 7:
        return (0x2F / 255, 0xBF / 255, 0x71 / 255)
    if rank <= 11:
        return (0xF2 / 255, 0xC9 / 255, 0x4C / 255)
    if rank <= 15:
        return (0xF0 / 255, 0x8A / 255, 0x24 / 255)
    return (0xC8 / 255, 0x40 / 255, 0x55 / 255)


def _ink_for(bg) -> tuple:
    """Black or white text, whichever has more contrast on bg."""
    lum = 0.2126 * bg[0] + 0.7152 * bg[1] + 0.0722 * bg[2]
    return (0.06, 0.07, 0.09) if lum > 0.5 else (1, 1, 1)


# ══════════════════════════════════════════════════════════════════════════
# PDF
# ══════════════════════════════════════════════════════════════════════════

def build_club_brief_pdf(brief: Dict[str, Any]) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as _canvas

    W, H = A4
    buf = io.BytesIO()
    c = _canvas.Canvas(buf, pagesize=A4)
    c.setTitle(str(brief.get("team", "")) + " Club Brief " + str(brief.get("season", "")))
    M = 40.0

    # ── dark header band ─────────────────────────────────────────────
    band_h = 86.0
    c.setFillColorRGB(*INK_DARK)
    c.rect(0, H - band_h, W, band_h, stroke=0, fill=1)

    logo = brief.get("logo_path")
    x_text = M
    if logo and os.path.exists(str(logo)):
        try:
            c.drawImage(ImageReader(str(logo)), M, H - band_h + 19, width=48, height=48,
                        mask="auto", preserveAspectRatio=True, anchor="c")
            x_text = M + 62
        except Exception:
            x_text = M

    c.setFillColorRGB(*WHITE)
    c.setFont("Helvetica-Bold", 21)
    c.drawString(x_text, H - band_h + 46, str(brief.get("team", "")))

    stage = str(brief.get("stage", ""))
    sbg = STAGE_RGB.get(stage, (0x4F / 255, 0x5D / 255, 0x75 / 255))
    tw = c.stringWidth(stage.upper(), "Helvetica-Bold", 8.5)
    px = x_text + c.stringWidth(str(brief.get("team", "")), "Helvetica-Bold", 21) + 11
    c.setFillColorRGB(*sbg)
    c.roundRect(px, H - band_h + 45, tw + 16, 15, 7.5, stroke=0, fill=1)
    c.setFillColorRGB(*_ink_for(sbg))
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(px + 8, H - band_h + 49.5, stage.upper())

    c.setFillColorRGB(*MUTED)
    c.setFont("Helvetica", 9.5)
    c.drawString(x_text, H - band_h + 30, "CLUB BRIEF  \u00b7  " + str(brief.get("season", "")))
    c.setFont("Helvetica-Bold", 9)
    c.setFillColorRGB(*ACCENT)
    c.drawRightString(W - M, H - band_h + 46, "FUTUREEDGE SPORT")
    c.setFillColorRGB(*MUTED)
    c.setFont("Helvetica", 8)
    c.drawRightString(W - M, H - band_h + 31, "Where this list stands, and where the holes are")

    y = H - band_h - 26

    # ── verdict ──────────────────────────────────────────────────────
    verdict = str(brief.get("verdict", "") or "")
    if verdict:
        c.setFillColorRGB(*BODY_INK)
        c.setFont("Helvetica", 10.5)
        for line in _wrap(c, verdict, "Helvetica", 10.5, W - 2 * M):
            c.drawString(M, y, line)
            y -= 14
        y -= 8

    # ── KPI row ──────────────────────────────────────────────────────
    kpis = brief.get("kpis") or []
    if kpis:
        n = len(kpis)
        gap = 10.0
        bw = (W - 2 * M - gap * (n - 1)) / n
        bh = 54.0
        for i, (label, value, sub, tint) in enumerate(kpis):
            bx = M + i * (bw + gap)
            c.setStrokeColorRGB(*HAIRLINE)
            c.setFillColorRGB(0.975, 0.977, 0.98)
            c.setLineWidth(0.6)
            c.roundRect(bx, y - bh, bw, bh, 5, stroke=1, fill=1)
            c.setFillColorRGB(*BODY_MUTED)
            c.setFont("Helvetica-Bold", 6.8)
            c.drawString(bx + 9, y - 16, str(label).upper())
            c.setFillColorRGB(*(tint if tint else BODY_INK))
            c.setFont("Helvetica-Bold", 19)
            c.drawString(bx + 9, y - 36, str(value))
            c.setFillColorRGB(*BODY_MUTED)
            c.setFont("Helvetica", 7)
            c.drawString(bx + 9, y - 47, str(sub)[:34])
        y -= bh + 22

    # ── strengths / weakest, side by side ────────────────────────────
    colw = (W - 2 * M - 16) / 2
    y_top = y
    y_left = _pos_table(c, M, y_top, colw, "STRENGTHS",
                        brief.get("strengths") or [],
                        "Best-ranked position groups in the competition")
    y_right = _pos_table(c, M + colw + 16, y_top, colw,
                         str(brief.get("holes_title", "HOLES")).upper(),
                         brief.get("holes") or [],
                         str(brief.get("holes_note", "")))
    y = min(y_left, y_right) - 18

    # ── age profile / contract cliff ─────────────────────────────────
    y_top = y
    y_left = _bar_block(c, M, y_top, colw, "AGE PROFILE",
                        "Share of the list's rating points by age band",
                        [(b, p, p, "%.1f%%" % p) for b, p in (brief.get("age") or [])],
                        ACCENT)
    cl = brief.get("contracts") or []
    mx = max([n for _, n in cl] or [1])
    y_right = _bar_block(c, M + colw + 16, y_top, colw, "CONTRACT CLIFF",
                         "Players out of contract at the end of each season",
                         [(str(yr), n / mx * 100.0, n, str(n)) for yr, n in cl],
                         None)
    y = min(y_left, y_right) - 16

    # ── names ────────────────────────────────────────────────────────
    names = brief.get("expiring_names") or []
    if names and y > 90:
        c.setFillColorRGB(*BODY_MUTED)
        c.setFont("Helvetica-Bold", 7)
        c.drawString(M, y, ("OUT OF CONTRACT END OF " + str(brief.get("expiring_year", ""))).upper())
        y -= 12
        c.setFillColorRGB(*BODY_INK)
        c.setFont("Helvetica", 8.5)
        for line in _wrap(c, ", ".join(names), "Helvetica", 8.5, W - 2 * M):
            if y < 56:
                break
            c.drawString(M, y, line)
            y -= 11

    # ── footer ───────────────────────────────────────────────────────
    c.setStrokeColorRGB(*HAIRLINE)
    c.setLineWidth(0.6)
    c.line(M, 44, W - M, 44)
    c.setFillColorRGB(*BODY_MUTED)
    c.setFont("Helvetica", 7)
    c.drawString(M, 33, "FutureEdge Sport  \u00b7  readiness and depth models as shown in the dashboard")
    c.drawRightString(W - M, 33, str(brief.get("generated", "")))

    c.showPage()
    c.save()
    return buf.getvalue()


def _wrap(c, text: str, font: str, size: float, maxw: float) -> List[str]:
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if c.stringWidth(trial, font, size) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _panel(c, x, y, w, h, title, note):
    c.setStrokeColorRGB(*HAIRLINE)
    c.setFillColorRGB(1, 1, 1)
    c.setLineWidth(0.6)
    c.roundRect(x, y - h, w, h, 5, stroke=1, fill=1)
    c.setFillColorRGB(*BODY_INK)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(x + 10, y - 17, title)
    if note:
        c.setFillColorRGB(*BODY_MUTED)
        c.setFont("Helvetica", 6.8)
        c.drawString(x + 10, y - 28, note[:72])


def _pos_table(c, x, y, w, title, rows, note) -> float:
    h = 36 + len(rows) * 17 + 8
    _panel(c, x, y, w, h, title, note)
    ry = y - 44
    for pos, pts, rank in rows:
        c.setFillColorRGB(*BODY_INK)
        c.setFont("Helvetica", 8.5)
        c.drawString(x + 10, ry, str(pos))
        c.setFillColorRGB(*BODY_MUTED)
        c.setFont("Helvetica", 8)
        c.drawRightString(x + w - 56, ry, "%.1f pts" % float(pts))
        bg = _rank_rgb(int(rank))
        lbl = _ordinal(int(rank))
        tw = c.stringWidth(lbl, "Helvetica-Bold", 7.5)
        c.setFillColorRGB(*bg)
        c.roundRect(x + w - 46, ry - 3.5, max(tw + 12, 30), 13, 6.5, stroke=0, fill=1)
        c.setFillColorRGB(*_ink_for(bg))
        c.setFont("Helvetica-Bold", 7.5)
        c.drawCentredString(x + w - 46 + max(tw + 12, 30) / 2, ry, lbl)
        ry -= 17
    return y - h


def _bar_block(c, x, y, w, title, note, rows, colour) -> float:
    h = 36 + len(rows) * 22 + 6
    _panel(c, x, y, w, h, title, note)
    ry = y - 44
    for label, pct, raw, shown in rows:
        c.setFillColorRGB(*BODY_INK)
        c.setFont("Helvetica", 8)
        c.drawString(x + 10, ry, str(label))
        c.setFillColorRGB(*BODY_MUTED)
        c.drawRightString(x + w - 10, ry, str(shown))
        track = w - 20
        c.setFillColorRGB(0.90, 0.91, 0.93)
        c.roundRect(x + 10, ry - 10, track, 5, 2.5, stroke=0, fill=1)
        fillw = max(0.0, min(float(pct), 100.0)) / 100.0 * track
        if fillw > 0:
            bc = colour if colour else (
                (0xF0 / 255, 0xA2 / 255, 0x4B / 255) if float(raw) >= 12 else ACCENT)
            c.setFillColorRGB(*bc)
            c.roundRect(x + 10, ry - 10, fillw, 5, 2.5, stroke=0, fill=1)
        ry -= 22
    return y - h


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        suf = "th"
    else:
        suf = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return str(n) + suf


# ══════════════════════════════════════════════════════════════════════════
# PowerPoint
# ══════════════════════════════════════════════════════════════════════════

def build_club_brief_pptx(brief: Dict[str, Any]) -> bytes:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt

    def rgb(t):
        return RGBColor(int(t[0] * 255), int(t[1] * 255), int(t[2] * 255))

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    SW, SH = prs.slide_width, prs.slide_height

    def blank():
        s = prs.slides.add_slide(prs.slide_layouts[6])
        bg = s.shapes.add_shape(1, 0, 0, SW, SH)
        bg.fill.solid()
        bg.fill.fore_color.rgb = rgb(INK_DARK)
        bg.line.fill.background()
        bg.shadow.inherit = False
        return s

    def text(s, x, y, w, h, body, size, colour, bold=False, align=PP_ALIGN.LEFT):
        tb = s.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = str(body)
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = rgb(colour)
        r.font.name = "Arial"
        return tb

    def card(s, x, y, w, h, fill=CARD_DARK):
        sh = s.shapes.add_shape(5, x, y, w, h)   # rounded rectangle
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
        sh.line.color.rgb = rgb((0.17, 0.19, 0.23))
        sh.line.width = Pt(0.75)
        sh.shadow.inherit = False
        try:
            sh.adjustments[0] = 0.06
        except Exception:
            pass
        return sh

    def pill(s, x, y, body, bg, size=11):
        w = Inches(0.20) + Inches(0.082) * len(str(body))
        h = Inches(0.30)
        sh = s.shapes.add_shape(5, x, y, w, h)
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(bg)
        sh.line.fill.background()
        sh.shadow.inherit = False
        try:
            sh.adjustments[0] = 0.5
        except Exception:
            pass
        tf = sh.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = str(body)
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = rgb(_ink_for(bg))
        r.font.name = "Arial"
        return sh

    M = Inches(0.62)
    team = str(brief.get("team", ""))
    stage = str(brief.get("stage", ""))
    sbg = STAGE_RGB.get(stage, (0x4F / 255, 0x5D / 255, 0x75 / 255))

    # ── slide 1 : the verdict ────────────────────────────────────────
    s1 = blank()
    text(s1, M, Inches(0.45), Inches(6), Inches(0.3),
         "CLUB BRIEF  \u00b7  " + str(brief.get("season", "")), 11, ACCENT, True)
    text(s1, SW - M - Inches(4), Inches(0.45), Inches(4), Inches(0.3),
         "FUTUREEDGE SPORT", 11, MUTED, True, PP_ALIGN.RIGHT)

    tx = M
    logo = brief.get("logo_path")
    if logo and os.path.exists(str(logo)):
        try:
            s1.shapes.add_picture(str(logo), M, Inches(1.02), height=Inches(1.0))
            tx = M + Inches(1.22)
        except Exception:
            tx = M
    text(s1, tx, Inches(1.08), Inches(7), Inches(0.8), team, 40, WHITE, True)
    pill(s1, tx, Inches(1.86), stage.upper(), sbg, 12)

    verdict = str(brief.get("verdict", "") or "")
    if verdict:
        text(s1, M, Inches(2.52), SW - 2 * M, Inches(0.9), verdict, 15, WHITE)

    kpis = brief.get("kpis") or []
    if kpis:
        n = len(kpis)
        gap = Inches(0.22)
        cw = int((SW - 2 * M - gap * (n - 1)) / n)
        cy, ch = Inches(3.55), Inches(1.5)
        for i, (label, value, sub, tint) in enumerate(kpis):
            cx = M + i * (cw + gap)
            card(s1, cx, cy, cw, ch)
            text(s1, cx + Inches(0.22), cy + Inches(0.20), cw - Inches(0.4), Inches(0.26),
                 str(label).upper(), 10, MUTED, True)
            text(s1, cx + Inches(0.22), cy + Inches(0.52), cw - Inches(0.4), Inches(0.55),
                 str(value), 30, (tint if tint else WHITE), True)
            text(s1, cx + Inches(0.22), cy + Inches(1.10), cw - Inches(0.4), Inches(0.26),
                 str(sub), 9, MUTED)

    text(s1, M, SH - Inches(0.62), SW - 2 * M, Inches(0.3),
         "Readiness and depth models as shown in the dashboard  \u00b7  "
         + str(brief.get("generated", "")), 9, MUTED)

    # ── slide 2 : depth and contracts ────────────────────────────────
    s2 = blank()
    text(s2, M, Inches(0.45), Inches(9), Inches(0.4),
         team + " \u2014 list depth and contracts", 22, WHITE, True)
    text(s2, SW - M - Inches(4), Inches(0.52), Inches(4), Inches(0.3),
         "FUTUREEDGE SPORT", 11, MUTED, True, PP_ALIGN.RIGHT)

    cw = int((SW - 2 * M - Inches(0.28)) / 2)

    def pos_card(x, y, title, note, rows):
        h = Inches(0.86) + Inches(0.38) * len(rows)
        card(s2, x, y, cw, h)
        text(s2, x + Inches(0.24), y + Inches(0.18), cw - Inches(0.5), Inches(0.3),
             title, 14, WHITE, True)
        text(s2, x + Inches(0.24), y + Inches(0.50), cw - Inches(0.5), Inches(0.26),
             note, 9, MUTED)
        ry = y + Inches(0.84)
        for pos, pts, rank in rows:
            text(s2, x + Inches(0.24), ry, Inches(3), Inches(0.3), str(pos), 12, WHITE)
            text(s2, x + cw - Inches(1.95), ry, Inches(1.1), Inches(0.3),
                 "%.1f pts" % float(pts), 11, MUTED, False, PP_ALIGN.RIGHT)
            pill(s2, x + cw - Inches(0.80), ry - Inches(0.04),
                 _ordinal(int(rank)), _rank_rgb(int(rank)), 10)
            ry += Inches(0.38)
        return y + h

    y1 = pos_card(M, Inches(1.16), "Strengths",
                  "Best-ranked position groups in the competition",
                  brief.get("strengths") or [])
    y2 = pos_card(M + cw + Inches(0.28), Inches(1.16),
                  str(brief.get("holes_title", "Holes")),
                  str(brief.get("holes_note", "")),
                  brief.get("holes") or [])

    ynext = max(y1, y2) + Inches(0.30)
    cl = brief.get("contracts") or []
    if cl:
        h = Inches(0.86) + Inches(0.34) * len(cl)
        card(s2, M, ynext, cw, h)
        text(s2, M + Inches(0.24), ynext + Inches(0.18), cw - Inches(0.5), Inches(0.3),
             "Contract cliff", 14, WHITE, True)
        text(s2, M + Inches(0.24), ynext + Inches(0.50), cw - Inches(0.5), Inches(0.26),
             "Players out of contract at the end of each season", 9, MUTED)
        ry = ynext + Inches(0.84)
        for yr, n in cl:
            text(s2, M + Inches(0.24), ry, Inches(2), Inches(0.3), str(yr), 12, WHITE)
            text(s2, M + cw - Inches(2.1), ry, Inches(1.85), Inches(0.3),
                 str(n) + " players", 11,
                 ((0xF0 / 255, 0xA2 / 255, 0x4B / 255) if n >= 12 else MUTED),
                 False, PP_ALIGN.RIGHT)
            ry += Inches(0.34)

    ages = brief.get("age") or []
    if ages:
        x2 = M + cw + Inches(0.28)
        h = Inches(0.86) + Inches(0.34) * len(ages)
        card(s2, x2, ynext, cw, h)
        text(s2, x2 + Inches(0.24), ynext + Inches(0.18), cw - Inches(0.5), Inches(0.3),
             "Age profile", 14, WHITE, True)
        text(s2, x2 + Inches(0.24), ynext + Inches(0.50), cw - Inches(0.5), Inches(0.26),
             "Share of the list's rating points by age band", 9, MUTED)
        ry = ynext + Inches(0.84)
        for band, pct in ages:
            text(s2, x2 + Inches(0.24), ry, Inches(2.6), Inches(0.3), str(band), 12, WHITE)
            text(s2, x2 + cw - Inches(1.6), ry, Inches(1.35), Inches(0.3),
                 "%.1f%%" % float(pct), 11, MUTED, False, PP_ALIGN.RIGHT)
            ry += Inches(0.34)

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()

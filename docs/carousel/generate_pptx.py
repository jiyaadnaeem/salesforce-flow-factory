"""
LinkedIn carousel generator (PPTX edition) for the Salesforce Flow Factory.

Produces an editable .pptx version of the 7-slide carousel with native
PowerPoint shapes and text boxes, so the user can tweak copy in
PowerPoint or Keynote without re-running the Pillow rasterizer.

This file mirrors the content and design tokens of `generate_carousel.py`.
It does NOT change copy. Layout positions are approximate and tuned for
PowerPoint slide units (inches) rather than the 1080x1080 pixel canvas.

Run:
    python3 generate_pptx.py

Output:
    docs/carousel/output/flow_factory_carousel.pptx

Fonts: PowerPoint will pick up "Inter" and "JetBrains Mono" automatically
if they are installed on the system. The user can install Inter with:
    brew install --cask font-inter
A fallback (Helvetica / Menlo) will be used otherwise.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt
from pptx.oxml.ns import qn
from lxml import etree


# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
OUTPUT_DIR = HERE / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "flow_factory_carousel.pptx"


# ----------------------------------------------------------------------------
# Design tokens (mirror generate_carousel.py)
# ----------------------------------------------------------------------------

BG_CREAM = RGBColor(0xEA, 0xE0, 0xCD)
INK_DARK = RGBColor(0x18, 0x18, 0x18)
ACCENT = RGBColor(0xC0, 0x4A, 0x1F)
MUTED = RGBColor(0x6B, 0x5E, 0x51)
BOX_TINT = RGBColor(0xDD, 0xD2, 0xBC)
BLACK_BAR = RGBColor(0x0F, 0x0F, 0x0F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GRAY = RGBColor(0xC8, 0xC8, 0xC8)

# Font names — PowerPoint matches by string name; if absent it falls back.
FONT_DISPLAY = "Inter"            # used for headlines & body, weight via bold
FONT_BODY = "Inter"
FONT_MONO = "JetBrains Mono"

# Slide geometry (10" x 10" square, LinkedIn carousel standard)
SLIDE_W = Inches(10)
SLIDE_H = Inches(10)

# Content margins
PAD_OUTER = Inches(0.74)
CONTENT_W = Inches(10 - 2 * 0.74)  # 8.52"
FOOTER_Y = Inches(9.35)


# ----------------------------------------------------------------------------
# Low-level helpers
# ----------------------------------------------------------------------------

def _no_outline(shape) -> None:
    """Remove the outline from a shape."""
    line = shape.line
    line.fill.background()


def _set_letter_spacing(run, hundredths_of_pt: int) -> None:
    """
    Set the letter-spacing (spc) attribute on a run's rPr element.
    Value is in 1/100 of a point; e.g. 300 = 3pt of tracking.
    """
    rPr = run._r.get_or_add_rPr()
    rPr.set("spc", str(hundredths_of_pt))


def _add_rect(
    slide,
    x,
    y,
    w,
    h,
    fill: RGBColor,
    *,
    rounded: bool = False,
    radius_in: float = 0.08,
):
    """Add a filled rectangle (optionally rounded) with no outline."""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    _no_outline(shape)
    if rounded:
        # Adjust the rounding so radius_in (inches) ~ matches our PIL look.
        # PowerPoint roundedRectangle adj value is fraction of half-min-side.
        half_min = min(w, h) / 2
        ratio = max(0.0, min(1.0, Emu(Inches(radius_in)) / half_min))
        try:
            shape.adjustments[0] = ratio
        except (IndexError, AttributeError):
            pass
    return shape


def _add_oval(slide, x, y, w, h, fill: RGBColor):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    _no_outline(shape)
    return shape


def _add_textbox(
    slide,
    x,
    y,
    w,
    h,
    *,
    word_wrap: bool = True,
    anchor: Optional[MSO_ANCHOR] = None,
):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = word_wrap
    tf.margin_left = Emu(0)
    tf.margin_right = Emu(0)
    tf.margin_top = Emu(0)
    tf.margin_bottom = Emu(0)
    if anchor is not None:
        tf.vertical_anchor = anchor
    return tb, tf


def _set_run_format(
    run,
    *,
    name: str = FONT_BODY,
    size: int = 18,
    bold: bool = False,
    color: RGBColor = INK_DARK,
    letter_spacing: Optional[int] = None,
):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    if letter_spacing is not None:
        _set_letter_spacing(run, letter_spacing)


def _add_para(tf, *, first: bool = False):
    if first and not tf.paragraphs[0].runs:
        return tf.paragraphs[0]
    return tf.add_paragraph()


def _add_arrow_line(slide, x0, y, x1, color: RGBColor, weight_pt: float = 2.25):
    """Add a horizontal line with an arrowhead at the right end."""
    line = slide.shapes.add_connector(1, x0, y, x1, y)  # 1 = straight
    line.line.color.rgb = color
    line.line.width = Pt(weight_pt)
    # Set end arrow via XML
    spPr = line.line._get_or_add_ln()
    tailEnd = etree.SubElement(spPr, qn("a:tailEnd"))
    tailEnd.set("type", "triangle")
    tailEnd.set("w", "med")
    tailEnd.set("len", "med")
    return line


# ----------------------------------------------------------------------------
# Domain helpers — background, eyebrow, headline, body, footer, step card
# ----------------------------------------------------------------------------

def add_background(slide) -> None:
    _add_rect(slide, Inches(0), Inches(0), SLIDE_W, SLIDE_H, BG_CREAM)


def add_eyebrow(slide, text: str, *, y_in: float = 1.05) -> None:
    """Eyebrow label — uppercased, ACCENT, letter-spaced."""
    tb, tf = _add_textbox(slide, PAD_OUTER, Inches(y_in), CONTENT_W, Inches(0.4))
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text.upper()
    _set_run_format(
        run, name=FONT_DISPLAY, size=14, bold=True, color=ACCENT,
        letter_spacing=300,
    )


# Headline tokenization mirrors generate_carousel.py:
#   ("text", "..."), ("accent", "..."), ("bar", "...")

HeadlineSeg = Tuple[str, str]


def add_headline(
    slide,
    segments: Sequence[HeadlineSeg],
    *,
    y_in: float,
    font_size: int = 44,
    width_in: float = 8.52,
):
    """
    Render a headline composed of mixed segments into a single textbox.
    'bar' segments are rendered as bold white runs with a black highlight
    (true rounded rectangle behind is faked via run shading — best-effort
    approximation; the user can tweak in PowerPoint).
    """
    tb, tf = _add_textbox(
        slide, PAD_OUTER, Inches(y_in), Inches(width_in), Inches(3.4)
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.08

    first = True
    for kind, text in segments:
        # Insert a leading space before the segment when it isn't the very
        # first chunk, so the reader sees normal word separation.
        if not first:
            sp = p.add_run()
            sp.text = " "
            _set_run_format(
                sp, name=FONT_DISPLAY, size=font_size, bold=True,
                color=INK_DARK,
            )
        first = False

        run = p.add_run()
        if kind == "bar":
            # Black highlight: bold white text on a black "highlight" run.
            run.text = text
            _set_run_format(
                run, name=FONT_DISPLAY, size=font_size, bold=True,
                color=WHITE,
            )
            # Add character-level highlight (a:highlight) so PowerPoint
            # renders a dark background behind the glyphs.
            rPr = run._r.get_or_add_rPr()
            highlight = etree.SubElement(rPr, qn("a:highlight"))
            srgb = etree.SubElement(highlight, qn("a:srgbClr"))
            srgb.set("val", "0F0F0F")
        elif kind == "accent":
            run.text = text
            _set_run_format(
                run, name=FONT_DISPLAY, size=font_size, bold=True,
                color=ACCENT,
            )
        else:
            run.text = text
            _set_run_format(
                run, name=FONT_DISPLAY, size=font_size, bold=True,
                color=INK_DARK,
            )


def add_body(
    slide,
    text: str,
    *,
    y_in: float,
    size: int = 18,
    color: RGBColor = MUTED,
    width_in: float = 8.52,
    height_in: float = 2.0,
    bold: bool = False,
):
    tb, tf = _add_textbox(
        slide, PAD_OUTER, Inches(y_in), Inches(width_in), Inches(height_in)
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.32
    run = p.add_run()
    run.text = text
    _set_run_format(run, name=FONT_BODY, size=size, bold=bold, color=color)


def add_footer(slide, slide_num: int, total: int = 7) -> None:
    # Left
    tb, tf = _add_textbox(
        slide, PAD_OUTER, FOOTER_Y, Inches(5), Inches(0.35)
    )
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "•  Jiyaad Naeem  ·  /in/jiyaad"
    _set_run_format(run, name=FONT_BODY, size=11, bold=True, color=MUTED)

    # Right
    tb, tf = _add_textbox(
        slide, Inches(6.5), FOOTER_Y, Inches(2.76), Inches(0.35)
    )
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    run = p.add_run()
    run.text = f"{slide_num} / {total}"
    _set_run_format(run, name=FONT_BODY, size=11, bold=True, color=MUTED)


def add_step_card(
    slide,
    *,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    number: int,
    title: str,
    subtitle: Optional[str] = None,
    title_size: int = 16,
    subtitle_size: int = 13,
):
    """
    Numbered step card: rounded box, orange left border, circular number
    badge, title (+ optional subtitle) to the right.
    """
    x = Inches(x_in)
    y = Inches(y_in)
    w = Inches(w_in)
    h = Inches(h_in)

    # 1. Background rounded rect
    _add_rect(slide, x, y, w, h, BOX_TINT, rounded=True, radius_in=0.08)
    # 2. Orange left border (thin rectangle)
    _add_rect(slide, x, y, Inches(0.06), h, ACCENT)

    # 3. Number badge (circle)
    badge_d = Inches(0.55)
    bx = x + Inches(0.22)
    by = y + (h - badge_d) / 2
    _add_oval(slide, bx, by, badge_d, badge_d, BLACK_BAR)
    tb, tf = _add_textbox(
        slide, bx, by, badge_d, badge_d, anchor=MSO_ANCHOR.MIDDLE
    )
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = str(number)
    _set_run_format(run, name=FONT_DISPLAY, size=20, bold=True, color=WHITE)

    # 4. Title (+ subtitle) text block
    text_x = bx + badge_d + Inches(0.20)
    text_w = (x + w) - text_x - Inches(0.2)
    tb, tf = _add_textbox(
        slide, text_x, y, text_w, h, anchor=MSO_ANCHOR.MIDDLE
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.15
    run = p.add_run()
    run.text = title
    _set_run_format(
        run, name=FONT_DISPLAY, size=title_size, bold=True, color=INK_DARK,
    )
    if subtitle:
        p2 = tf.add_paragraph()
        p2.line_spacing = 1.2
        run2 = p2.add_run()
        run2.text = subtitle
        _set_run_format(
            run2, name=FONT_BODY, size=subtitle_size, bold=False, color=MUTED,
        )


def add_mixed_line_row(
    slide,
    *,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    number: int,
    segments: Sequence[Tuple[str, str]],
    base_size: int = 13,
):
    """
    Single-row card (slide 5): rounded box + accent left border + numbered
    circle badge + mixed Inter Regular / JetBrains Mono runs.
    'mono' segments are rendered in ACCENT JetBrains Mono.
    """
    x = Inches(x_in)
    y = Inches(y_in)
    w = Inches(w_in)
    h = Inches(h_in)

    _add_rect(slide, x, y, w, h, BOX_TINT, rounded=True, radius_in=0.08)
    _add_rect(slide, x, y, Inches(0.06), h, ACCENT)

    # Number badge
    badge_d = Inches(0.42)
    bx = x + Inches(0.20)
    by = y + (h - badge_d) / 2
    _add_oval(slide, bx, by, badge_d, badge_d, BLACK_BAR)
    tb, tf = _add_textbox(
        slide, bx, by, badge_d, badge_d, anchor=MSO_ANCHOR.MIDDLE
    )
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = str(number)
    _set_run_format(run, name=FONT_DISPLAY, size=14, bold=True, color=WHITE)

    # Text block (single paragraph with mixed runs)
    text_x = bx + badge_d + Inches(0.18)
    text_w = (x + w) - text_x - Inches(0.2)
    tb, tf = _add_textbox(
        slide, text_x, y, text_w, h, anchor=MSO_ANCHOR.MIDDLE
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.1
    for kind, t in segments:
        run = p.add_run()
        run.text = t
        if kind == "mono":
            _set_run_format(
                run, name=FONT_MONO, size=base_size, bold=False, color=ACCENT,
            )
        else:
            _set_run_format(
                run, name=FONT_BODY, size=base_size, bold=False, color=INK_DARK,
            )


# ----------------------------------------------------------------------------
# Slide builders
# ----------------------------------------------------------------------------

def build_slide_1(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "Salesforce + Claude Code · Lead Routing")

    # Headline: I built a Salesforce Flow Factory that scored [84/110] against my own rubric.
    add_headline(
        slide,
        [
            ("text", "I built a Salesforce Flow Factory that scored"),
            ("bar", "84/110"),
            ("text", "against my own rubric."),
        ],
        y_in=1.65,
        font_size=42,
    )

    add_body(
        slide,
        "Claude Code wrote it. CLAUDE.md scored it. 5 deploy-breaking gotchas almost killed the build.",
        y_in=6.6,
        size=18,
        color=MUTED,
        height_in=1.4,
    )

    # SWIPE label + horizontal arrow
    tb, tf = _add_textbox(
        slide, PAD_OUTER, Inches(8.55), Inches(2.0), Inches(0.4)
    )
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "SWIPE"
    _set_run_format(
        run, name=FONT_DISPLAY, size=14, bold=True, color=ACCENT,
        letter_spacing=400,
    )

    # Arrow line — start after SWIPE label, span ~2.7"
    arrow_y = Inches(8.72)
    _add_arrow_line(
        slide, PAD_OUTER + Inches(1.1), arrow_y, PAD_OUTER + Inches(3.8),
        ACCENT, weight_pt=2.5,
    )

    add_footer(slide, 1)


def build_slide_2(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "The Problem")

    add_headline(
        slide,
        [
            ("text", "Generic AI"),
            ("accent", "hallucinates"),
            ("text", "Salesforce Flow XML."),
        ],
        y_in=1.65,
        font_size=44,
    )

    add_body(
        slide,
        "Ask ChatGPT for a record-triggered Flow and you get plausible XML that fails deploy with cryptic schema errors.",
        y_in=3.55,
        size=16,
        color=MUTED,
        height_in=1.1,
    )

    # Error callout box
    box_x = PAD_OUTER
    box_y = Inches(4.85)
    box_w = CONTENT_W
    box_h = Inches(1.45)
    _add_rect(slide, box_x, box_y, box_w, box_h, BOX_TINT, rounded=True)
    _add_rect(slide, box_x, box_y, Inches(0.06), box_h, ACCENT)

    # "DEPLOY FAILURE" header
    tb, tf = _add_textbox(
        slide,
        box_x + Inches(0.3),
        box_y + Inches(0.2),
        box_w - Inches(0.5),
        Inches(0.4),
    )
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "⚠  DEPLOY FAILURE"
    _set_run_format(
        run, name=FONT_DISPLAY, size=12, bold=True, color=ACCENT,
        letter_spacing=200,
    )

    # Error body text
    tb, tf = _add_textbox(
        slide,
        box_x + Inches(0.3),
        box_y + Inches(0.6),
        box_w - Inches(0.5),
        Inches(0.75),
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.3
    run = p.add_run()
    run.text = (
        "Element {http://soap.sforce.com/2006/04/metadata}queueSortOrder "
        "invalid at this location in type Queue"
    )
    _set_run_format(
        run, name=FONT_BODY, size=14, bold=False, color=INK_DARK,
    )

    # "What happens next:" bold line
    tb, tf = _add_textbox(
        slide, PAD_OUTER, Inches(6.55), CONTENT_W, Inches(0.4)
    )
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "What happens next:"
    _set_run_format(
        run, name=FONT_DISPLAY, size=15, bold=True, color=INK_DARK,
    )

    add_body(
        slide,
        "You debug a schema you can't see, or rebuild manually in Flow Builder. Hours lost.",
        y_in=6.95,
        size=15,
        color=MUTED,
        height_in=0.85,
    )

    # Final emphasized question (underlined)
    tb, tf = _add_textbox(
        slide, PAD_OUTER, Inches(7.75), CONTENT_W, Inches(0.75)
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.2
    run = p.add_run()
    run.text = "What if the AI knew your org's conventions BEFORE generating?"
    _set_run_format(
        run, name=FONT_DISPLAY, size=15, bold=True, color=INK_DARK,
    )
    run.font.underline = True

    add_footer(slide, 2)


def build_slide_3(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "The Solution")

    add_headline(
        slide,
        [
            ("text", "A"),
            ("accent", "CLAUDE.md"),
            ("text", "that teaches the AI your org."),
        ],
        y_in=1.65,
        font_size=42,
    )

    add_body(
        slide,
        "Project-scoped config encoding naming conventions, the 8 most common XML gotchas, and a 110-point quality rubric. Every generated Flow is org-aware.",
        y_in=3.7,
        size=15,
        color=MUTED,
        height_in=1.4,
    )

    # Three numbered step cards
    steps = [
        ("Rep describes in plain English",
         "\"Route Leads by Country and Score\""),
        ("Claude reads CLAUDE.md, generates Flow XML",
         "Org-aware. Rubric-conscious."),
        ("Dry-run validates against the org's WSDL",
         "Before any real deploy"),
    ]
    box_h = 1.0
    box_gap = 0.18
    start_y = 5.3
    for i, (title, sub) in enumerate(steps):
        add_step_card(
            slide,
            x_in=0.74,
            y_in=start_y + i * (box_h + box_gap),
            w_in=8.52,
            h_in=box_h,
            number=i + 1,
            title=title,
            subtitle=sub,
        )

    add_footer(slide, 3)


def build_slide_4(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "How It Works")

    add_headline(
        slide,
        [
            ("text", "The"),
            ("accent", "rubric"),
            ("text", "is the deployment gate."),
        ],
        y_in=1.65,
        font_size=42,
    )

    add_body(
        slide,
        "Each Flow gets scored across 6 categories. Below 88/110, it doesn't deploy.",
        y_in=3.55,
        size=15,
        color=MUTED,
        height_in=0.9,
    )

    # Monospace inset box
    code_lines = [
        "### 110-point rubric",
        "",
        "  Trigger correctness     20 pts",
        "  Bulk safety             20 pts",
        "  Element design          20 pts",
        "  Error handling          15 pts",
        "  Naming + activation     15 pts",
        "  Bypass + governance     20 pts",
        "                       ────────",
        "  Deploy gate             ≥ 88",
    ]
    box_x = PAD_OUTER
    box_y = Inches(4.55)
    box_w = CONTENT_W
    box_h = Inches(4.1)
    _add_rect(slide, box_x, box_y, box_w, box_h, BOX_TINT, rounded=True)

    tb, tf = _add_textbox(
        slide,
        box_x + Inches(0.35),
        box_y + Inches(0.30),
        box_w - Inches(0.6),
        box_h - Inches(0.5),
    )
    for i, line in enumerate(code_lines):
        p = _add_para(tf, first=(i == 0))
        p.line_spacing = 1.45
        run = p.add_run()
        run.text = line
        _set_run_format(
            run, name=FONT_MONO, size=14, bold=False, color=INK_DARK,
        )

    add_footer(slide, 4)


def build_slide_5(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "5 Real Gotchas Hit")

    add_headline(
        slide,
        [
            ("text", "These"),
            ("accent", "broke"),
            ("text", "the deploy. Not theoretical."),
        ],
        y_in=1.65,
        font_size=40,
    )

    add_body(
        slide,
        "Even with CLAUDE.md guiding it, the build iterated through real schema errors. Now they're baked into the rubric for next time.",
        y_in=3.55,
        size=14,
        color=MUTED,
        height_in=1.05,
    )

    # 5 single-line numbered rows
    gotchas: List[List[Tuple[str, str]]] = [
        [("mono", "queueSortOrder"), ("text", " isn't a valid Queue element")],
        [("mono", "supportedObjects"), ("text", "  →  use "),
         ("mono", "queueSobject"), ("text", " / "), ("mono", "sobjectType")],
        [("text", "Queue elements: "), ("mono", "doesSendEmailToMembers"),
         ("text", " before "), ("mono", "name")],
        [("mono", "IsIn"), ("text", " operator fails on text — use "),
         ("mono", "EqualTo"), ("text", " + "), ("mono", "OR")],
        [("mono", "recordLookups"), ("text", " need "), ("mono", "outputReference"),
         ("text", " + "), ("mono", "<variables>")],
    ]

    row_h = 0.72
    row_gap = 0.12
    start_y = 4.78
    for i, segs in enumerate(gotchas):
        add_mixed_line_row(
            slide,
            x_in=0.74,
            y_in=start_y + i * (row_h + row_gap),
            w_in=8.52,
            h_in=row_h,
            number=i + 1,
            segments=segs,
            base_size=13,
        )

    add_footer(slide, 5)


def build_slide_6(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "Architecture")

    add_headline(
        slide,
        [
            ("text", "What's"),
            ("accent", "under"),
            ("text", "the hood."),
        ],
        y_in=1.65,
        font_size=40,
    )

    add_body(
        slide,
        "Everything is standard Salesforce metadata. Deployed to a free Developer Edition.",
        y_in=3.4,
        size=14,
        color=MUTED,
        height_in=0.9,
    )

    rows = [
        ("YOU", "Plain-English request → opens Claude Code", False),
        ("CLAUDE.md", "Project rules · naming · 8 gotchas · 110pt rubric", False),
        ("sf-flow SKILL", "Canonical Flow XML templates + lint", False),
        ("sf project deploy", "Dry-run → deploy → activate", False),
        ("SALESFORCE", "Active Flow routes Leads in real time", True),
        ("VERIFY", "3 test Leads via MCP → expected queues  ✓", False),
    ]

    row_h = 0.50
    arrow_h = 0.22
    label_w = 1.85
    start_y = 4.40

    for i, (tag, desc, highlighted) in enumerate(rows):
        y_in = start_y + i * (row_h + arrow_h)
        y = Inches(y_in)

        # Left tag area (on cream, no fill)
        tb, tf = _add_textbox(
            slide, PAD_OUTER, y, Inches(label_w), Inches(row_h),
            anchor=MSO_ANCHOR.MIDDLE,
        )
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = tag.upper()
        _set_run_format(
            run, name=FONT_DISPLAY, size=11, bold=True, color=ACCENT,
            letter_spacing=200,
        )

        # Right description box
        rx = PAD_OUTER + Inches(label_w)
        rw = SLIDE_W - PAD_OUTER - rx
        fill = BLACK_BAR if highlighted else BOX_TINT
        text_color = WHITE if highlighted else INK_DARK
        _add_rect(slide, rx, y, rw, Inches(row_h), fill, rounded=True, radius_in=0.06)

        tb, tf = _add_textbox(
            slide,
            rx + Inches(0.22),
            y,
            rw - Inches(0.4),
            Inches(row_h),
            anchor=MSO_ANCHOR.MIDDLE,
        )
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = desc
        _set_run_format(
            run, name=FONT_BODY, size=14, bold=False, color=text_color,
        )

        # Arrow between rows
        if i < len(rows) - 1:
            ay = y_in + row_h
            tb, tf = _add_textbox(
                slide,
                Inches(4.7),
                Inches(ay),
                Inches(0.6),
                Inches(arrow_h),
            )
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.add_run()
            run.text = "↓"
            _set_run_format(
                run, name=FONT_BODY, size=14, bold=False, color=MUTED,
            )

    add_footer(slide, 6)


def build_slide_7(prs: Presentation) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(slide)
    add_eyebrow(slide, "Outcome")

    add_headline(
        slide,
        [
            ("accent", "84/110."),
            ("text", "Honest score. V2 backlog written."),
        ],
        y_in=1.65,
        font_size=40,
    )

    add_body(
        slide,
        "Built in 2 Claude Code sessions. Live in salesforce-dev today.",
        y_in=3.45,
        size=15,
        color=MUTED,
        height_in=0.85,
    )

    # 3 metric cards
    cards = [
        ("84 / 110", "Self-scored against the rubric"),
        ("16", "Git commits in clean history"),
        ("3 / 3", "Test Leads routed correctly"),
    ]
    gap = 0.18
    card_w = (8.52 - 2 * gap) / 3
    card_h = 2.05
    card_y = 4.45
    for i, (num, sub) in enumerate(cards):
        cx = 0.74 + i * (card_w + gap)
        x = Inches(cx)
        y = Inches(card_y)
        w = Inches(card_w)
        h = Inches(card_h)

        # Background
        _add_rect(slide, x, y, w, h, BOX_TINT, rounded=True, radius_in=0.08)
        # Top border strip (thin accent rectangle at the top)
        _add_rect(slide, x, y, w, Inches(0.05), ACCENT)

        # Big number
        tb, tf = _add_textbox(
            slide, x, y + Inches(0.30), w, Inches(1.1),
            anchor=MSO_ANCHOR.MIDDLE,
        )
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = num
        _set_run_format(
            run, name=FONT_DISPLAY, size=40, bold=True, color=ACCENT,
        )

        # Caption
        tb, tf = _add_textbox(
            slide,
            x + Inches(0.15),
            y + Inches(1.45),
            w - Inches(0.3),
            Inches(0.55),
        )
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        p.line_spacing = 1.25
        run = p.add_run()
        run.text = sub
        _set_run_format(
            run, name=FONT_BODY, size=11, bold=False, color=MUTED,
        )

    # CTA strip
    cta_x = PAD_OUTER
    cta_y = Inches(6.85)
    cta_w = CONTENT_W
    cta_h = Inches(1.4)
    _add_rect(slide, cta_x, cta_y, cta_w, cta_h, BLACK_BAR, rounded=True, radius_in=0.1)

    # Left circle placeholder
    circ_d = Inches(0.75)
    cir_x = cta_x + Inches(0.30)
    cir_y = cta_y + (cta_h - circ_d) / 2
    _add_oval(slide, cir_x, cir_y, circ_d, circ_d, BG_CREAM)

    # Title + subtext text block
    text_x = cir_x + circ_d + Inches(0.25)
    text_w = (cta_x + cta_w) - text_x - Inches(1.6)
    tb, tf = _add_textbox(
        slide, text_x, cta_y, text_w, cta_h, anchor=MSO_ANCHOR.MIDDLE,
    )
    p = tf.paragraphs[0]
    p.line_spacing = 1.1
    run = p.add_run()
    run.text = "Want to build your own?"
    _set_run_format(
        run, name=FONT_DISPLAY, size=16, bold=True, color=WHITE,
    )
    p2 = tf.add_paragraph()
    p2.line_spacing = 1.25
    run2 = p2.add_run()
    run2.text = (
        "All you need: a free Dev Org, a CLAUDE.md, Claude Code, and an "
        "afternoon. No special SKUs."
    )
    _set_run_format(
        run2, name=FONT_BODY, size=10, bold=False, color=LIGHT_GRAY,
    )

    # Right FOLLOW
    tb, tf = _add_textbox(
        slide,
        cta_x + cta_w - Inches(1.6),
        cta_y,
        Inches(1.45),
        cta_h,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    run = p.add_run()
    run.text = "FOLLOW  →"
    _set_run_format(
        run, name=FONT_DISPLAY, size=14, bold=True, color=ACCENT,
        letter_spacing=150,
    )

    add_footer(slide, 7)


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    builders = [
        build_slide_1, build_slide_2, build_slide_3, build_slide_4,
        build_slide_5, build_slide_6, build_slide_7,
    ]
    for i, b in enumerate(builders, start=1):
        print(f"Rendering slide {i}...")
        b(prs)

    prs.save(OUTPUT_PATH)
    size = OUTPUT_PATH.stat().st_size
    print(f"Wrote PPTX: {OUTPUT_PATH}  ({size} bytes)")


if __name__ == "__main__":
    main()

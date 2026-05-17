"""
LinkedIn carousel generator for the Salesforce Flow Factory project.

Single-file Pillow script that produces 7 PNG slides + a combined PDF,
matching the cream / burnt-orange / black / heavy display sans visual
identity established by the user's first portfolio carousel.

Run:
    python3 generate_carousel.py

Output:
    docs/carousel/output/slide_1.png .. slide_7.png
    docs/carousel/output/flow_factory_carousel.pdf
"""

from __future__ import annotations

import io
import os
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
FONTS_DIR = HERE / "assets" / "fonts"
OUTPUT_DIR = HERE / "output"
FONTS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------------------------------
# Design tokens
# ----------------------------------------------------------------------------

BG_CREAM = (234, 224, 205)
INK_DARK = (24, 24, 24)
ACCENT = (192, 74, 31)
MUTED = (107, 94, 81)
BOX_TINT = (221, 210, 188)
BLACK_BAR = (15, 15, 15)
WHITE = (255, 255, 255)
LIGHT_GRAY = (200, 200, 200)

SLIDE_SIZE = (1080, 1080)
PAD_OUTER = 80
FOOTER_Y = 1010

# Content width
CONTENT_W = SLIDE_SIZE[0] - 2 * PAD_OUTER  # 920

# ----------------------------------------------------------------------------
# Font loading
# ----------------------------------------------------------------------------

INTER_ZIP_URL = "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip"
JETBRAINS_URL = (
    "https://github.com/JetBrains/JetBrainsMono/raw/master/fonts/ttf/"
    "JetBrainsMono-Regular.ttf"
)

REQUIRED_FONTS = [
    "Inter-Black.ttf",
    "Inter-Medium.ttf",
    "Inter-Regular.ttf",
    "JetBrainsMono-Regular.ttf",
]


def _is_valid_ttf(path: Path) -> bool:
    """Check first 4 bytes match a TTF/OTF signature."""
    if not path.exists() or path.stat().st_size < 1024:
        return False
    with open(path, "rb") as f:
        head = f.read(4)
    return head in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")


def _download(url: str, dest: Path) -> bool:
    """Download a URL to dest. Return True on success."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "carousel-gen/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        dest.write_bytes(data)
        return True
    except Exception as e:  # pragma: no cover
        print(f"  ! download failed for {url}: {e}", file=sys.stderr)
        return False


def ensure_fonts_downloaded() -> dict:
    """
    Ensure all required fonts exist in FONTS_DIR. Download if missing.
    Returns a dict mapping font name -> Path (or system fallback Path).
    """
    print("Ensuring fonts are present...")

    # Inter fonts (extract from release zip)
    inter_targets = ["Inter-Black.ttf", "Inter-Medium.ttf", "Inter-Regular.ttf"]
    missing_inter = [n for n in inter_targets if not _is_valid_ttf(FONTS_DIR / n)]
    if missing_inter:
        print(f"  downloading Inter zip ({len(missing_inter)} missing)...")
        tmp_zip = FONTS_DIR / "_inter.zip"
        if _download(INTER_ZIP_URL, tmp_zip):
            try:
                with zipfile.ZipFile(tmp_zip) as zf:
                    for name in inter_targets:
                        member = f"extras/ttf/{name}"
                        try:
                            with zf.open(member) as src:
                                (FONTS_DIR / name).write_bytes(src.read())
                        except KeyError:
                            print(f"  ! {member} not in zip", file=sys.stderr)
            finally:
                tmp_zip.unlink(missing_ok=True)

    # JetBrains Mono (single file)
    jb_path = FONTS_DIR / "JetBrainsMono-Regular.ttf"
    if not _is_valid_ttf(jb_path):
        print("  downloading JetBrainsMono-Regular.ttf...")
        _download(JETBRAINS_URL, jb_path)

    # Verify + report
    resolved: dict = {}
    fallback_system = "/System/Library/Fonts/Helvetica.ttc"
    for name in REQUIRED_FONTS:
        p = FONTS_DIR / name
        if _is_valid_ttf(p):
            resolved[name] = p
            print(f"  ok   {name}")
        else:
            print(f"  WARN {name} unavailable, falling back to system font")
            resolved[name] = Path(fallback_system)
    return resolved


FONT_PATHS = ensure_fonts_downloaded()


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATHS[name]), size)


# Font shortcuts
def F_BLACK(sz: int) -> ImageFont.FreeTypeFont: return font("Inter-Black.ttf", sz)
def F_MED(sz: int) -> ImageFont.FreeTypeFont:   return font("Inter-Medium.ttf", sz)
def F_REG(sz: int) -> ImageFont.FreeTypeFont:   return font("Inter-Regular.ttf", sz)
def F_MONO(sz: int) -> ImageFont.FreeTypeFont:  return font("JetBrainsMono-Regular.ttf", sz)


# ----------------------------------------------------------------------------
# Text measurement helpers
# ----------------------------------------------------------------------------

def text_size(draw: ImageDraw.ImageDraw, text: str, fnt) -> Tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=fnt)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def text_width(draw: ImageDraw.ImageDraw, text: str, fnt) -> int:
    return draw.textbbox((0, 0), text, font=fnt)[2]


def letter_spaced_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[int, int],
    text: str,
    fnt,
    fill,
    tracking: float = 0.15,
) -> int:
    """
    Draw text with manual letter spacing (PIL has no native tracking).
    `tracking` is fraction of font size added between glyphs.
    Returns total width drawn.
    """
    x, y = xy
    extra = int(fnt.size * tracking)
    start_x = x
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        w = draw.textbbox((0, 0), ch, font=fnt)[2]
        x += w + extra
    return x - start_x


def wrap_text(
    draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int
) -> List[str]:
    """Greedy word-wrap to max_width pixels."""
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    for w in words:
        trial = " ".join(cur + [w])
        if text_width(draw, trial, fnt) <= max_width:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


# ----------------------------------------------------------------------------
# Primitives
# ----------------------------------------------------------------------------

def draw_footer(draw: ImageDraw.ImageDraw, page_num: int, total: int = 7) -> None:
    """Render footer: left credit + right page indicator."""
    fnt = F_MED(18)
    left = "•  Jiyaad Naeem  ·  /in/jiyaad"
    right = f"{page_num} / {total}"
    draw.text((PAD_OUTER, FOOTER_Y), left, font=fnt, fill=MUTED)
    rw = text_width(draw, right, fnt)
    draw.text((SLIDE_SIZE[0] - PAD_OUTER - rw, FOOTER_Y), right, font=fnt, fill=MUTED)


def draw_eyebrow(
    draw: ImageDraw.ImageDraw, xy: Tuple[int, int], text: str
) -> int:
    """Render an eyebrow label. Returns y-bottom."""
    fnt = F_MED(22)
    end_x = letter_spaced_text(draw, xy, text.upper(), fnt, ACCENT, tracking=0.15)
    return xy[1] + fnt.size + 4  # approximate bottom


# Tokenized headline parts
# Each segment is (kind, text) where kind in {"text","accent","bar"}
# "text"  -> ink dark text on cream
# "accent"-> ACCENT colored text
# "bar"   -> white text on BLACK_BAR rounded rect

HeadlineSeg = Tuple[str, str]


def draw_headline(
    draw: ImageDraw.ImageDraw,
    segments: Sequence[HeadlineSeg],
    x: int,
    y: int,
    max_width: int,
    font_size: int = 72,
) -> int:
    """
    Render a headline composed of mixed-style segments with word-level wrap.
    Returns the y position immediately below the last line.

    A segment can be plain ink ("text"), accent-colored ("accent"), or
    contained in a black highlight bar ("bar"). Wrapping happens at word
    boundaries; the bar is drawn snug around the bar segment's text.
    """
    fnt = F_BLACK(font_size)
    line_height = int(font_size * 1.05)
    space_w = text_width(draw, " ", fnt)

    # Bar padding is also factored into per-word width so wrap accounts for it.
    BAR_PAD_X = 14
    BAR_PAD_Y = 6

    # Tokenize each segment into (kind, word) tokens, preserving word grouping.
    tokens: List[Tuple[str, str]] = []
    for kind, txt in segments:
        words = txt.split()
        for w in words:
            tokens.append((kind, w))

    # Greedy-fit tokens into lines.
    # Each line entry: (kind, word, glyph_width, layout_width)
    # For "bar" words, layout_width includes 2*BAR_PAD_X so wrap reserves the room.
    lines: List[List[Tuple[str, str, int, int]]] = []
    cur: List[Tuple[str, str, int, int]] = []
    cur_w = 0
    for kind, w in tokens:
        gw = text_width(draw, w, fnt)
        lw = gw + (2 * BAR_PAD_X if kind == "bar" else 0)
        sep = space_w if cur else 0
        if cur_w + sep + lw > max_width and cur:
            lines.append(cur)
            cur = [(kind, w, gw, lw)]
            cur_w = lw
        else:
            cur.append((kind, w, gw, lw))
            cur_w += sep + lw
    if cur:
        lines.append(cur)

    # Render each line.
    cy = y
    for line in lines:
        cx = x
        for i, (kind, w, gw, lw) in enumerate(line):
            if i > 0:
                cx += space_w
            if kind == "bar":
                # Shift draw position inward so bar's outer edge sits at cx.
                draw_x = cx + BAR_PAD_X
                bbox = draw.textbbox((0, 0), w, font=fnt)
                glyph_top = bbox[1]
                glyph_bot = bbox[3]
                # Use font cap height (approx 0.72 * font_size) for visual symmetry
                # so descenders don't push the bar low.
                cap_height = int(font_size * 0.72)
                center_y = cy + glyph_top + (glyph_bot - glyph_top) // 2
                bar_top = cy + glyph_top - BAR_PAD_Y
                bar_bot = bar_top + cap_height + 2 * BAR_PAD_Y
                bar_left = cx
                bar_right = cx + lw
                draw.rounded_rectangle(
                    [bar_left, bar_top, bar_right, bar_bot],
                    radius=10,
                    fill=BLACK_BAR,
                )
                # Vertically center text within the bar.
                text_y = bar_top + ((bar_bot - bar_top) - (glyph_bot - glyph_top)) // 2 - glyph_top
                draw.text((draw_x, text_y), w, font=fnt, fill=WHITE)
                cx += lw
            elif kind == "accent":
                draw.text((cx, cy), w, font=fnt, fill=ACCENT)
                cx += gw
            else:
                draw.text((cx, cy), w, font=fnt, fill=INK_DARK)
                cx += gw
        cy += line_height
    return cy


def draw_body(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_width: int,
    font_size: int = 26,
    color=MUTED,
    line_height_factor: float = 1.4,
) -> int:
    fnt = F_REG(font_size)
    lines = wrap_text(draw, text, fnt, max_width)
    lh = int(font_size * line_height_factor)
    cy = y
    for ln in lines:
        draw.text((x, cy), ln, font=fnt, fill=color)
        cy += lh
    return cy


def draw_inset_box(
    draw: ImageDraw.ImageDraw,
    bounds: Tuple[int, int, int, int],
    fill=BOX_TINT,
    radius: int = 12,
    left_border: Optional[Tuple[int, int]] = None,  # (width_px, color)
    top_border: Optional[Tuple[int, int]] = None,
) -> None:
    """Rounded rect; optional solid left/top border strip."""
    x0, y0, x1, y1 = bounds
    draw.rounded_rectangle(bounds, radius=radius, fill=fill)
    if left_border:
        w, color = left_border
        draw.rectangle([x0, y0, x0 + w, y1], fill=color)
    if top_border:
        h, color = top_border
        draw.rectangle([x0, y0, x1, y0 + h], fill=color)


def draw_number_step(
    draw: ImageDraw.ImageDraw,
    bounds: Tuple[int, int, int, int],
    number: int,
    title: str,
    subtitle: str,
    title_size: int = 24,
    subtitle_size: int = 20,
) -> None:
    """Numbered step box: tinted bg, accent left border, circular number badge."""
    x0, y0, x1, y1 = bounds
    draw_inset_box(draw, bounds, fill=BOX_TINT, radius=12, left_border=(6, ACCENT))

    # Circular number badge
    badge_d = 64
    bx0 = x0 + 28
    by0 = y0 + (y1 - y0 - badge_d) // 2
    draw.ellipse([bx0, by0, bx0 + badge_d, by0 + badge_d], fill=BLACK_BAR)
    num_fnt = F_BLACK(30)
    nstr = str(number)
    nw, nh = text_size(draw, nstr, num_fnt)
    # Use bbox top offset to center optically
    bbox = draw.textbbox((0, 0), nstr, font=num_fnt)
    nw = bbox[2] - bbox[0]
    nh = bbox[3] - bbox[1]
    nx = bx0 + (badge_d - nw) // 2 - bbox[0]
    ny = by0 + (badge_d - nh) // 2 - bbox[1]
    draw.text((nx, ny), nstr, font=num_fnt, fill=WHITE)

    # Title + subtitle to the right of the badge
    tx = bx0 + badge_d + 24
    title_fnt = F_BLACK(title_size)
    sub_fnt = F_REG(subtitle_size)
    # vertical center the two lines
    t_h = text_size(draw, title, title_fnt)[1]
    s_h = text_size(draw, subtitle, sub_fnt)[1] if subtitle else 0
    gap = 6 if subtitle else 0
    total_h = t_h + gap + s_h
    cy = y0 + (y1 - y0 - total_h) // 2
    # adjust for bbox top offset on title
    t_bbox = draw.textbbox((0, 0), title, font=title_fnt)
    draw.text((tx, cy - t_bbox[1]), title, font=title_fnt, fill=INK_DARK)
    if subtitle:
        s_bbox = draw.textbbox((0, 0), subtitle, font=sub_fnt)
        draw.text((tx, cy + t_h + gap - s_bbox[1]), subtitle, font=sub_fnt, fill=MUTED)


def draw_mixed_line(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    segments: Sequence[Tuple[str, str]],
    base_size: int = 22,
    color=INK_DARK,
) -> int:
    """
    Render a single line of mixed Inter Regular + JetBrains Mono segments.
    segments: list of (kind, text) where kind in {"text","mono"}.
    Returns the right edge x.
    """
    cx = x
    reg = F_REG(base_size)
    mono = F_MONO(int(base_size * 0.92))  # mono looks larger optically
    for kind, t in segments:
        fnt = mono if kind == "mono" else reg
        draw.text((cx, y), t, font=fnt, fill=color)
        cx += text_width(draw, t, fnt)
    return cx


def new_slide() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", SLIDE_SIZE, BG_CREAM)
    return img, ImageDraw.Draw(img)


# ----------------------------------------------------------------------------
# Slide 1 — HOOK
# ----------------------------------------------------------------------------

def build_slide_1() -> Image.Image:
    img, draw = new_slide()

    # Eyebrow
    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "Salesforce + Claude Code · Lead Routing")
    y += 90

    # Headline with bar highlight for "84/110"
    segments: List[HeadlineSeg] = [
        ("text", "I built a Salesforce Flow Factory that scored"),
        ("bar", "84/110"),
        ("text", "against my own rubric."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=68)
    y += 40

    # Subtitle / body
    y = draw_body(
        draw,
        "Claude Code wrote it. CLAUDE.md scored it. 5 deploy-breaking gotchas almost killed the build.",
        PAD_OUTER, y, CONTENT_W, font_size=28, color=MUTED,
    )

    # SWIPE + arrow at the bottom
    swipe_y = 870
    eb_fnt = F_MED(22)
    letter_spaced_text(draw, (PAD_OUTER, swipe_y), "SWIPE", eb_fnt, ACCENT, tracking=0.20)
    # Thin orange horizontal arrow next to it
    arrow_y = swipe_y + 14
    arrow_x_start = PAD_OUTER + 110
    arrow_x_end = arrow_x_start + 260
    draw.line([(arrow_x_start, arrow_y), (arrow_x_end, arrow_y)], fill=ACCENT, width=3)
    # Arrowhead
    head = 14
    draw.polygon(
        [
            (arrow_x_end, arrow_y),
            (arrow_x_end - head, arrow_y - head // 2),
            (arrow_x_end - head, arrow_y + head // 2),
        ],
        fill=ACCENT,
    )

    draw_footer(draw, 1)
    return img


# ----------------------------------------------------------------------------
# Slide 2 — THE PROBLEM
# ----------------------------------------------------------------------------

def build_slide_2() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "The Problem")
    y += 90

    segments: List[HeadlineSeg] = [
        ("text", "Generic AI"),
        ("accent", "hallucinates"),
        ("text", "Salesforce Flow XML."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=64)
    y += 30

    y = draw_body(
        draw,
        "Ask ChatGPT for a record-triggered Flow and you get plausible XML that fails deploy with cryptic schema errors.",
        PAD_OUTER, y, CONTENT_W, font_size=24, color=MUTED,
    )
    y += 24

    # Error callout box
    box_x0, box_x1 = PAD_OUTER, SLIDE_SIZE[0] - PAD_OUTER
    box_y0 = y
    box_pad = 28

    # Header
    inner_x = box_x0 + box_pad + 8
    header_fnt = F_MED(18)
    body_fnt = F_REG(20)
    err_text = (
        "Element {http://soap.sforce.com/2006/04/metadata}queueSortOrder "
        "invalid at this location in type Queue"
    )
    err_lines = wrap_text(draw, err_text, body_fnt, CONTENT_W - 2 * box_pad - 8)
    box_inner_h = header_fnt.size + 16 + len(err_lines) * int(body_fnt.size * 1.35)
    box_y1 = box_y0 + box_inner_h + 2 * box_pad

    draw_inset_box(draw, (box_x0, box_y0, box_x1, box_y1),
                   fill=BOX_TINT, radius=12, left_border=(6, ACCENT))

    hy = box_y0 + box_pad
    letter_spaced_text(
        draw, (inner_x, hy), "⚠  DEPLOY FAILURE", header_fnt, ACCENT, tracking=0.12
    )
    by = hy + header_fnt.size + 14
    for ln in err_lines:
        draw.text((inner_x, by), ln, font=body_fnt, fill=INK_DARK)
        by += int(body_fnt.size * 1.35)

    y = box_y1 + 32

    # "What happens next:" emphasis line + body
    wh_fnt = F_BLACK(22)
    draw.text((PAD_OUTER, y), "What happens next:", font=wh_fnt, fill=INK_DARK)
    y += int(wh_fnt.size * 1.4)
    y = draw_body(
        draw,
        "You debug a schema you can't see, or rebuild manually in Flow Builder. Hours lost.",
        PAD_OUTER, y, CONTENT_W, font_size=22, color=MUTED,
    )
    y += 16

    # Final underlined ink-dark line
    final_text = "What if the AI knew your org's conventions BEFORE generating?"
    final_fnt = F_BLACK(22)
    lines = wrap_text(draw, final_text, final_fnt, CONTENT_W)
    for ln in lines:
        draw.text((PAD_OUTER, y), ln, font=final_fnt, fill=INK_DARK)
        w = text_width(draw, ln, final_fnt)
        # underline
        draw.line(
            [(PAD_OUTER, y + final_fnt.size + 6), (PAD_OUTER + w, y + final_fnt.size + 6)],
            fill=INK_DARK, width=2,
        )
        y += int(final_fnt.size * 1.5)

    draw_footer(draw, 2)
    return img


# ----------------------------------------------------------------------------
# Slide 3 — THE SOLUTION
# ----------------------------------------------------------------------------

def build_slide_3() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "The Solution")
    y += 90

    segments: List[HeadlineSeg] = [
        ("text", "A"),
        ("accent", "CLAUDE.md"),
        ("text", "that teaches the AI your org."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=62)
    y += 26

    y = draw_body(
        draw,
        "Project-scoped config encoding naming conventions, the 8 most common XML gotchas, and a 110-point quality rubric. Every generated Flow is org-aware.",
        PAD_OUTER, y, CONTENT_W, font_size=22, color=MUTED,
    )
    y += 30

    # Three numbered step boxes
    steps = [
        ("Rep describes in plain English",
         "\"Route Leads by Country and Score\""),
        ("Claude reads CLAUDE.md, generates Flow XML",
         "Org-aware. Rubric-conscious."),
        ("Dry-run validates against the org's WSDL",
         "Before any real deploy"),
    ]
    box_h = 108
    box_gap = 18
    for i, (title, sub) in enumerate(steps):
        bx0 = PAD_OUTER
        bx1 = SLIDE_SIZE[0] - PAD_OUTER
        by0 = y + i * (box_h + box_gap)
        by1 = by0 + box_h
        draw_number_step(draw, (bx0, by0, bx1, by1), i + 1, title, sub,
                         title_size=22, subtitle_size=20)

    draw_footer(draw, 3)
    return img


# ----------------------------------------------------------------------------
# Slide 4 — HOW IT WORKS
# ----------------------------------------------------------------------------

def build_slide_4() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "How It Works")
    y += 90

    segments: List[HeadlineSeg] = [
        ("text", "The"),
        ("accent", "rubric"),
        ("text", "is the deployment gate."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=62)
    y += 26

    y = draw_body(
        draw,
        "Each Flow gets scored across 6 categories. Below 88/110, it doesn't deploy.",
        PAD_OUTER, y, CONTENT_W, font_size=22, color=MUTED,
    )
    y += 26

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
    mono_fnt = F_MONO(22)
    line_h = int(mono_fnt.size * 1.45)
    box_pad = 32
    box_x0, box_x1 = PAD_OUTER, SLIDE_SIZE[0] - PAD_OUTER
    box_y0 = y
    box_y1 = box_y0 + 2 * box_pad + line_h * len(code_lines)
    draw_inset_box(draw, (box_x0, box_y0, box_x1, box_y1), fill=BOX_TINT, radius=12)

    cy = box_y0 + box_pad
    cx = box_x0 + box_pad
    for ln in code_lines:
        draw.text((cx, cy), ln, font=mono_fnt, fill=INK_DARK)
        cy += line_h

    draw_footer(draw, 4)
    return img


# ----------------------------------------------------------------------------
# Slide 5 — REAL GOTCHAS
# ----------------------------------------------------------------------------

def build_slide_5() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "5 Real Gotchas Hit")
    y += 90

    segments: List[HeadlineSeg] = [
        ("text", "These"),
        ("accent", "broke"),
        ("text", "the deploy. Not theoretical."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=58)
    y += 22

    y = draw_body(
        draw,
        "Even with CLAUDE.md guiding it, the build iterated through real schema errors. Now they're baked into the rubric for next time.",
        PAD_OUTER, y, CONTENT_W, font_size=20, color=MUTED,
    )
    y += 22

    # 5 single-line numbered rows with mixed Inter + JetBrains Mono
    gotchas: List[List[Tuple[str, str]]] = [
        [("mono", "queueSortOrder"), ("text", " isn't a valid Queue element")],
        [("mono", "supportedObjects"), ("text", " → use "),
         ("mono", "queueSobject"), ("text", " / "), ("mono", "sobjectType")],
        [("text", "Queue elements: "), ("mono", "doesSendEmailToMembers"),
         ("text", " before "), ("mono", "name")],
        [("mono", "IsIn"), ("text", " operator fails on text — use "),
         ("mono", "EqualTo"), ("text", " + "), ("mono", "OR")],
        [("mono", "recordLookups"), ("text", " need "), ("mono", "outputReference"),
         ("text", " + "), ("mono", "<variables>")],
    ]

    row_h = 84
    row_gap = 12
    badge_d = 52
    base_text_size = 18
    for i, segs in enumerate(gotchas):
        bx0 = PAD_OUTER
        bx1 = SLIDE_SIZE[0] - PAD_OUTER
        by0 = y + i * (row_h + row_gap)
        by1 = by0 + row_h
        draw_inset_box(draw, (bx0, by0, bx1, by1),
                       fill=BOX_TINT, radius=12, left_border=(6, ACCENT))

        # Number badge
        cy_mid = (by0 + by1) // 2
        bx_c0 = bx0 + 22
        draw.ellipse(
            [bx_c0, cy_mid - badge_d // 2, bx_c0 + badge_d, cy_mid + badge_d // 2],
            fill=BLACK_BAR,
        )
        n_fnt = F_BLACK(24)
        n_str = str(i + 1)
        nb = draw.textbbox((0, 0), n_str, font=n_fnt)
        nw = nb[2] - nb[0]; nh = nb[3] - nb[1]
        nx = bx_c0 + (badge_d - nw) // 2 - nb[0]
        ny = cy_mid - badge_d // 2 + (badge_d - nh) // 2 - nb[1]
        draw.text((nx, ny), n_str, font=n_fnt, fill=WHITE)

        # Mixed text — vertically centered
        text_x = bx_c0 + badge_d + 22
        reg = F_REG(base_text_size)
        mono = F_MONO(int(base_text_size * 0.95))
        # height — use ink-dark line, baseline middle
        # Compute total width by simulating
        cur_x = text_x
        # Vertical center: pick reg's bbox height
        h = draw.textbbox((0, 0), "Mg", font=reg)[3] - draw.textbbox((0, 0), "Mg", font=reg)[1]
        text_y = cy_mid - h // 2 - draw.textbbox((0, 0), "Mg", font=reg)[1]
        for kind, t in segs:
            fnt = mono if kind == "mono" else reg
            color = ACCENT if kind == "mono" else INK_DARK
            draw.text((cur_x, text_y), t, font=fnt, fill=color)
            cur_x += text_width(draw, t, fnt)

    draw_footer(draw, 5)
    return img


# ----------------------------------------------------------------------------
# Slide 6 — ARCHITECTURE
# ----------------------------------------------------------------------------

def build_slide_6() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "Architecture")
    y += 90

    segments: List[HeadlineSeg] = [
        ("text", "What's"),
        ("accent", "under"),
        ("text", "the hood."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=58)
    y += 22

    y = draw_body(
        draw,
        "Everything is standard Salesforce metadata. Deployed to a free Developer Edition.",
        PAD_OUTER, y, CONTENT_W, font_size=20, color=MUTED,
    )
    y += 22

    rows = [
        ("YOU", "Plain-English request → opens Claude Code", False),
        ("CLAUDE.md", "Project rules · naming · 8 gotchas · 110pt rubric", False),
        ("sf-flow SKILL", "Canonical Flow XML templates + lint", False),
        ("sf project deploy", "Dry-run → deploy → activate", False),
        ("SALESFORCE", "Active Flow routes Leads in real time", True),
        ("VERIFY", "3 test Leads via MCP → expected queues  ✓", False),
    ]

    row_h = 58
    arrow_h = 22
    label_w = 200
    tag_fnt = F_MED(15)
    desc_fnt = F_REG(20)
    arrow_fnt = F_REG(22)

    for i, (tag, desc, highlighted) in enumerate(rows):
        by0 = y + i * (row_h + arrow_h)
        by1 = by0 + row_h
        # Left tag area (on cream)
        # Letter-spaced uppercase
        # Center vertically
        # Measure single-line height of tag
        tb = draw.textbbox((0, 0), "X", font=tag_fnt)
        tag_h = tb[3] - tb[1]
        tag_y = by0 + (row_h - tag_h) // 2 - tb[1]
        letter_spaced_text(
            draw, (PAD_OUTER, tag_y), tag.upper(), tag_fnt, ACCENT, tracking=0.12
        )

        # Right description box
        rx0 = PAD_OUTER + label_w
        rx1 = SLIDE_SIZE[0] - PAD_OUTER
        if highlighted:
            draw.rounded_rectangle([rx0, by0, rx1, by1], radius=10, fill=BLACK_BAR)
            text_color = WHITE
        else:
            draw.rounded_rectangle([rx0, by0, rx1, by1], radius=10, fill=BOX_TINT)
            text_color = INK_DARK

        # Vertically center description
        db = draw.textbbox((0, 0), "Mg", font=desc_fnt)
        d_h = db[3] - db[1]
        d_y = by0 + (row_h - d_h) // 2 - db[1]
        draw.text((rx0 + 22, d_y), desc, font=desc_fnt, fill=text_color)

        # Arrow between rows
        if i < len(rows) - 1:
            ax = SLIDE_SIZE[0] // 2
            ay = by1 + 1
            # Use an arrow character
            ab = draw.textbbox((0, 0), "↓", font=arrow_fnt)
            aw = ab[2] - ab[0]
            draw.text((ax - aw // 2 - ab[0], ay), "↓", font=arrow_fnt, fill=MUTED)

    draw_footer(draw, 6)
    return img


# ----------------------------------------------------------------------------
# Slide 7 — OUTCOME
# ----------------------------------------------------------------------------

def build_slide_7() -> Image.Image:
    img, draw = new_slide()

    y = PAD_OUTER + 30
    draw_eyebrow(draw, (PAD_OUTER, y), "Outcome")
    y += 90

    segments: List[HeadlineSeg] = [
        ("accent", "84/110."),
        ("text", "Honest score. V2 backlog written."),
    ]
    y = draw_headline(draw, segments, PAD_OUTER, y, CONTENT_W, font_size=58)
    y += 22

    y = draw_body(
        draw,
        "Built in 2 Claude Code sessions. Live in salesforce-dev today.",
        PAD_OUTER, y, CONTENT_W, font_size=22, color=MUTED,
    )
    y += 28

    # 3-card metric grid
    cards = [
        ("84 / 110", "Self-scored against the rubric"),
        ("16", "Git commits in clean history"),
        ("3 / 3", "Test Leads routed correctly"),
    ]
    gap = 16
    card_w = (CONTENT_W - 2 * gap) // 3
    card_h = 240
    card_y0 = y
    for i, (num, sub) in enumerate(cards):
        cx0 = PAD_OUTER + i * (card_w + gap)
        cx1 = cx0 + card_w
        cy0 = card_y0
        cy1 = card_y0 + card_h
        draw_inset_box(
            draw, (cx0, cy0, cx1, cy1), fill=BOX_TINT, radius=12,
            top_border=(4, ACCENT),
        )

        # Big number — auto-fit by trying decreasing size if too wide
        for fs in (74, 66, 58, 52, 46, 40):
            num_fnt = F_BLACK(fs)
            nw = text_width(draw, num, num_fnt)
            if nw <= card_w - 32:
                break
        nb = draw.textbbox((0, 0), num, font=num_fnt)
        nw = nb[2] - nb[0]; nh = nb[3] - nb[1]
        nx = cx0 + (card_w - nw) // 2 - nb[0]
        ny = cy0 + 60 - nb[1]
        draw.text((nx, ny), num, font=num_fnt, fill=ACCENT)

        # Subtitle below — wrapped
        sub_fnt = F_REG(16)
        sub_lines = wrap_text(draw, sub, sub_fnt, card_w - 24)
        sy = cy0 + 150
        for ln in sub_lines:
            lw = text_width(draw, ln, sub_fnt)
            draw.text((cx0 + (card_w - lw) // 2, sy), ln, font=sub_fnt, fill=MUTED)
            sy += int(sub_fnt.size * 1.35)

    y = card_y0 + card_h + 28

    # CTA strip (full-width black bar)
    cta_x0 = PAD_OUTER
    cta_x1 = SLIDE_SIZE[0] - PAD_OUTER
    cta_y0 = y
    cta_h = 130
    cta_y1 = cta_y0 + cta_h
    draw.rounded_rectangle([cta_x0, cta_y0, cta_x1, cta_y1], radius=12, fill=BLACK_BAR)

    # Left circle placeholder
    circ_d = 60
    cir_x = cta_x0 + 28
    cir_y = cta_y0 + (cta_h - circ_d) // 2
    draw.ellipse([cir_x, cir_y, cir_x + circ_d, cir_y + circ_d], fill=BG_CREAM)

    # Center text block
    title_fnt = F_BLACK(24)
    sub_fnt = F_REG(15)
    title_txt = "Want to build your own?"
    sub_txt = "All you need: a free Dev Org, a CLAUDE.md, Claude Code, and an afternoon. No special SKUs."

    text_x = cir_x + circ_d + 22
    text_right_limit = cta_x1 - 160  # leave room for FOLLOW

    # Title — single line; truncate logic not required given length
    tb = draw.textbbox((0, 0), title_txt, font=title_fnt)
    title_h = tb[3] - tb[1]
    # wrap sub
    sub_lines = wrap_text(draw, sub_txt, sub_fnt, text_right_limit - text_x)
    sub_lh = int(sub_fnt.size * 1.35)
    block_h = title_h + 8 + sub_lh * len(sub_lines)
    block_y = cta_y0 + (cta_h - block_h) // 2 - tb[1]
    draw.text((text_x, block_y), title_txt, font=title_fnt, fill=WHITE)
    sy = block_y + title_h + 8
    # adjust for sub bbox top
    s_top = draw.textbbox((0, 0), sub_lines[0], font=sub_fnt)[1] if sub_lines else 0
    for ln in sub_lines:
        draw.text((text_x, sy - s_top), ln, font=sub_fnt, fill=LIGHT_GRAY)
        sy += sub_lh

    # Right FOLLOW →
    follow_fnt = F_BLACK(20)
    follow_txt = "FOLLOW  →"
    fw = text_width(draw, follow_txt, follow_fnt)
    fb = draw.textbbox((0, 0), follow_txt, font=follow_fnt)
    fh = fb[3] - fb[1]
    fx = cta_x1 - 28 - fw
    fy = cta_y0 + (cta_h - fh) // 2 - fb[1]
    draw.text((fx, fy), follow_txt, font=follow_fnt, fill=ACCENT)

    draw_footer(draw, 7)
    return img


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> None:
    builders = [
        build_slide_1, build_slide_2, build_slide_3, build_slide_4,
        build_slide_5, build_slide_6, build_slide_7,
    ]
    slides: List[Image.Image] = []
    for i, b in enumerate(builders, start=1):
        print(f"Rendering slide {i}...")
        img = b()
        path = OUTPUT_DIR / f"slide_{i}.png"
        img.save(path, format="PNG")
        slides.append(img)
        print(f"  wrote {path}")

    pdf_path = OUTPUT_DIR / "flow_factory_carousel.pdf"
    slides[0].save(
        pdf_path, save_all=True, append_images=slides[1:], resolution=150,
    )
    size = pdf_path.stat().st_size
    print(f"Wrote PDF: {pdf_path}  ({size} bytes)")


if __name__ == "__main__":
    main()

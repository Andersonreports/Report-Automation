"""Shared full-page "Report Sheet" letterhead (Harrington Road) for all reports except billing.

The source artwork is "Harington Road_Reportsheet - FINAL (1).pdf" (A4). It was rendered once
to assets/letterhead/report_sheet_letter.jpg at US-Letter proportions: scaled to the full page
width, with blank rows removed from the empty middle of the page, so the header, background
swoosh and footer are not distorted. The template's "REPORT SHEET" watermark is left out.

The image is drawn behind the page content, filling the whole page. It replaces the old
separate header and footer images. Each template still sizes its margins from its old
header/footer assets, so layout and spacing are unchanged.
"""
import os

from reportlab.lib.utils import ImageReader

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "assets", "letterhead", "report_sheet_letter.jpg")
_reader = None


def path() -> str:
    return _PATH


def reader() -> ImageReader:
    global _reader
    if _reader is None:
        _reader = ImageReader(_PATH)
    return _reader


def draw(canvas, page_w: float = 612.0, page_h: float = 792.0) -> None:
    """Draw the full-page letterhead. Call it first on a page, before any content."""
    canvas.saveState()
    canvas.drawImage(reader(), 0, 0, width=page_w, height=page_h,
                     preserveAspectRatio=False)
    canvas.restoreState()


def draw_behind(canvas, page_w: float = 612.0, page_h: float = 792.0) -> None:
    """Draw the letterhead underneath what is already on the current page.

    For canvases that add page decoration after the content (for example the HLA
    two-pass "Page X of N" canvas). The new drawing operators are moved to the start
    of the page's content stream, so the letterhead sits behind the content.
    """
    start = len(canvas._code)
    draw(canvas, page_w, page_h)
    ops = canvas._code[start:]
    del canvas._code[start:]
    canvas._code[0:0] = ops


# ── Word (.docx) helpers ────────────────────────────────────────────────────────

def transparent_png(width_px: int, height_px: int) -> bytes:
    """A fully transparent PNG of the given size.

    The Word exports used inline header/footer pictures that take up space in the
    page flow. These are swapped for invisible pictures of the same size, so the
    layout does not move, and the letterhead is drawn behind them.
    """
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new("RGBA", (int(width_px), int(height_px)), (255, 255, 255, 0)).save(buf, "PNG")
    return buf.getvalue()


def transparent_like(image_bytes_or_path) -> bytes:
    """A transparent PNG with the same pixel size as the given image."""
    from io import BytesIO
    from PIL import Image
    src = (BytesIO(image_bytes_or_path) if isinstance(image_bytes_or_path, (bytes, bytearray))
           else image_bytes_or_path)
    with Image.open(src) as im:
        return transparent_png(*im.size)


def add_docx_background(section) -> None:
    """Add the full-page letterhead to a python-docx section, behind the text.

    The picture goes into the section header as a floating "behind text" image,
    anchored at the page's top-left corner and sized to the full page, so Word
    repeats it on every page without changing the text flow.
    """
    import copy
    from io import BytesIO
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    from docx.shared import Pt
    from docx.enum.text import WD_LINE_SPACING

    header = section.header
    para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
    if not para.runs:
        # Header was empty: keep its paragraph ~1pt tall so it can't push the body down.
        pf = para.paragraph_format
        pf.space_before = pf.space_after = Pt(0)
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(1)
    run = para.add_run()
    with open(_PATH, "rb") as f:
        run.add_picture(BytesIO(f.read()), width=section.page_width, height=section.page_height)

    inline = run._r.xpath('.//wp:inline')[0]
    cx, cy = inline.extent.cx, inline.extent.cy
    anchor = parse_xml(
        f'<wp:anchor {nsdecls("wp", "a", "pic", "r")} distT="0" distB="0" distL="0" distR="0" '
        f'simplePos="0" relativeHeight="0" behindDoc="1" locked="1" layoutInCell="1" allowOverlap="1">'
        f'<wp:simplePos x="0" y="0"/>'
        f'<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
        f'<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
        f'<wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:effectExtent l="0" t="0" r="0" b="0"/>'
        f'<wp:wrapNone/>'
        f'</wp:anchor>'
    )
    anchor.append(copy.deepcopy(inline.docPr))
    anchor.append(parse_xml(f'<wp:cNvGraphicFramePr {nsdecls("wp")}/>'))
    anchor.append(copy.deepcopy(inline.graphic))
    inline.getparent().replace(inline, anchor)


def white_to_alpha(image_bytes: bytes, lo: int = 232, hi: int = 246) -> bytes:
    """PNG copy of an image with its white background made transparent.

    Signature and seal scans have solid white backgrounds, which show up as white
    boxes over the letterhead's background swoosh. A pixel's darkness is its
    lowest RGB channel: paper (>= hi) becomes fully transparent, and only the
    near-white band between lo and hi fades, for smooth stroke edges. Signature
    ink is light (typically 140-230), so lo is kept high to leave the ink at full
    strength.
    """
    from io import BytesIO
    import numpy as np
    from PIL import Image
    key = hash(image_bytes)
    hit = _W2A_CACHE.get(key)
    if hit is not None:
        return hit
    with Image.open(BytesIO(image_bytes)) as im:
        a = np.array(im.convert("RGBA"))
    m = a[:, :, :3].min(axis=2).astype(np.float32)
    ramp = np.clip((hi - m) / float(hi - lo), 0.0, 1.0)
    a[:, :, 3] = (a[:, :, 3].astype(np.float32) * ramp).astype(np.uint8)
    buf = BytesIO()
    Image.fromarray(a, "RGBA").save(buf, "PNG")
    _W2A_CACHE[key] = buf.getvalue()
    return _W2A_CACHE[key]


_W2A_CACHE: dict = {}


def outer_white_to_alpha(image_bytes: bytes) -> bytes:
    """PNG copy of an image with only its OUTER white background made transparent.

    For charts and diagrams that contain white boxes or details of their own:
    flood-fills from the image border, so only white connected to the edge is
    removed and enclosed white areas stay white.
    """
    from io import BytesIO
    import numpy as np
    from PIL import Image, ImageDraw
    key = ("outer", hash(image_bytes))
    hit = _W2A_CACHE.get(key)
    if hit is not None:
        return hit
    with Image.open(BytesIO(image_bytes)) as im:
        src = im.convert("RGBA")
    rgb = src.convert("RGB")
    w, h = rgb.size
    marker = (255, 0, 255)
    px = rgb.load()
    border = ([(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] +
              [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)])
    for xy in border:
        p = px[xy]
        if p != marker and min(p) >= 235:
            ImageDraw.floodfill(rgb, xy, marker, thresh=40)
    a = np.array(src)
    a[np.all(np.array(rgb) == marker, axis=2), 3] = 0
    buf = BytesIO()
    Image.fromarray(a, "RGBA").save(buf, "PNG")
    _W2A_CACHE[key] = buf.getvalue()
    return _W2A_CACHE[key]

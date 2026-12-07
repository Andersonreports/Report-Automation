"""
KIR Genotyping – new single-page card layout ("KIR Genotyping (New Template)",
report_type ``kir_genotyping_v2``).

Laid out like the reference design (assets/image_2026-11-04_14-01-24.png):
title → Patient & Sample Details → Result Summary strip → KIR Gene Profile
(present / absent gene chips) → Interpretation + Clinical Implications →
Methodology + gene counts → note. No signature block.

It reads the same case fields as the classic KIR report (``kir_genes``,
``kir_genotype_override``, ``kir_interpretation``) plus a few optional ones:

    kir_cen_override / kir_tel_override   "Auto" (default) or e.g. "Cen-AB"
    kir_clinical                          clinical implications, one bullet per line
    kir_methodology                       defaults to "PCR-SSP (Low Resolution)"
    patient.referred_by                   "Referring Clinician"

Like the Couple Analysis page, all sizes are in *reference pixels* (the
design's content block is 1008 px wide → CONTENT_W) and the whole story is
re-built at the largest scale that still fits one page.
"""

import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.platypus.flowables import Flowable

import hla_template as T

REPORT_TYPE = "kir_genotyping_v2"

KIR2_INHIBITORY = ["2DL1", "2DL2", "2DL3", "2DL4", "2DL5", "3DL1", "3DL2", "3DL3"]
KIR2_ACTIVATING = ["2DS1", "2DS2", "2DS3", "2DS4", "2DS5", "3DS1"]
KIR2_PSEUDO     = ["2DP1", "3DP1"]
KIR2_ALL        = KIR2_INHIBITORY + KIR2_ACTIVATING + KIR2_PSEUDO

# Haplotype marker genes (centromeric / telomeric halves of the KIR locus).
KIR2_CEN_A, KIR2_CEN_B = ["2DL3"], ["2DL2", "2DS2"]
KIR2_TEL_A, KIR2_TEL_B = ["3DL1", "2DS4"], ["3DS1", "2DS1"]

KIR2_DEFAULT_METHOD = "PCR-SSP (Low Resolution)"
KIR2_NOTE = ("Note: This report should be interpreted in the context of clinical findings "
             "by a qualified healthcare professional.")

KIR2_INTERP = {
    "AA": "<b>AA</b> genotype represents a <b>KIR</b> profile made up of two group A "
          "haplotypes, dominated by inhibitory receptors with KIR2DS4 as the only "
          "activating receptor.",
    "AB": "<b>AB</b> genotype represents a balanced <b>KIR</b> profile, characterized by a "
          "mix of genes from both A and B haplotypes, providing both regulatory and "
          "activating signals to NK cells.",
    "BB": "<b>BB</b> genotype represents a <b>KIR</b> profile made up of group B "
          "haplotypes, rich in activating receptors that provide strong activating "
          "signals to NK cells.",
}
KIR2_CLINICAL_FIRST = ("KIR receptors on maternal NK cells interact with paternal HLA-C "
                       "ligands and influence implantation and placentation.")
KIR2_CLINICAL_MID = {
    "AA": "This profile lacks most activating receptors; an AA genotype, particularly with a "
          "paternal HLA-C2 ligand, has been associated with a higher risk of implantation "
          "failure and pregnancy complications.",
    "AB": "This profile indicates a balanced receptor composition, which is generally "
          "considered favorable for reproductive outcomes.",
    "BB": "This profile carries multiple activating receptors, which is generally considered "
          "favorable for placentation and reproductive outcomes.",
}
KIR2_CLINICAL_LAST = ("Clinical correlation with HLA-C typing and obstetric history is "
                      "recommended for comprehensive risk assessment.")

_REF_W = 1008.0

C_NAVY      = colors.HexColor("#14305C")
C_TEXT      = colors.HexColor("#1F2733")
C_ACCENT    = colors.HexColor("#1C4F9C")
C_ICON      = colors.HexColor("#1F4E8C")
C_SUB       = colors.HexColor("#4A5D7A")
C_FILL      = colors.HexColor("#E3EEFA")
C_FILL_2    = colors.HexColor("#F4F8FD")
C_LINE      = colors.HexColor("#D3E2F1")
C_BOX       = colors.HexColor("#B9D2EC")
C_DIVIDER   = colors.HexColor("#3E5378")
C_BLOCK_L   = colors.HexColor("#0C2757")
C_BLOCK_R   = colors.HexColor("#1D4C8E")
C_BLOCK_ECHO = colors.HexColor("#A9CBEE")
C_PILL      = colors.HexColor("#CFE3F6")
C_PILL_TEXT = colors.HexColor("#1C62B0")
C_GREEN     = colors.HexColor("#2E9B48")
C_CHIP_ON   = colors.HexColor("#E4F5DD")
C_CHIP_ON_B = colors.HexColor("#86C777")
C_CHIP_OFF  = colors.HexColor("#EEF1F4")
C_CHIP_OFF_B = colors.HexColor("#C8CED6")
C_CHIP_OFF_T = colors.HexColor("#8C96A3")
C_CAT       = colors.HexColor("#D7E8F8")
C_CAT_TEXT  = colors.HexColor("#1F4E8C")
C_ORANGE    = colors.HexColor("#EE7D2B")


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

def _present(v) -> bool:
    return str(v or "").strip().lower() in ("+", "present", "pos", "positive", "p", "yes", "detected")


def kir2_genes(case: dict) -> dict:
    """{'2DL1': True, ...} from case['kir_genes'] (keys with or without 'KIR')."""
    raw = case.get("kir_genes") or {}
    norm = {re.sub(r"^KIR", "", str(k).strip(), flags=re.I).upper(): v for k, v in raw.items()}
    return {g: _present(norm.get(g)) for g in KIR2_ALL}


def _haplotype(genes: dict, a_markers, b_markers, prefix: str) -> str:
    a = any(genes.get(g) for g in a_markers)
    b = any(genes.get(g) for g in b_markers)
    if a and b:
        return f"{prefix}-AB"
    if a:
        return f"{prefix}-AA"
    if b:
        return f"{prefix}-BB"
    return ""


def _override(case: dict, key: str) -> str:
    v = str(case.get(key) or "").strip()
    return "" if v.lower() in ("", "auto") else v


def kir2_summary(case: dict) -> dict:
    genes = kir2_genes(case)
    # Same genotype rule as the classic KIR report, so both templates agree.
    auto_gt = "AB" if any(genes.get(g) for g in T.KIR_B_GENES) else "AA"
    genotype = _override(case, "kir_genotype_override") or auto_gt
    return {
        "genes":      genes,
        "genotype":   genotype,
        "cen":        _override(case, "kir_cen_override") or _haplotype(genes, KIR2_CEN_A, KIR2_CEN_B, "Cen"),
        "tel":        _override(case, "kir_tel_override") or _haplotype(genes, KIR2_TEL_A, KIR2_TEL_B, "Tel"),
        "b_present":  genotype.upper() != "AA",
        "total":      sum(genes[g] for g in KIR2_ALL),
        "inhibitory": sum(genes[g] for g in KIR2_INHIBITORY),
        "activating": sum(genes[g] for g in KIR2_ACTIVATING),
    }


def _interpretation(case: dict, genotype: str) -> str:
    custom = str(case.get("kir_interpretation") or "").strip()
    if custom:
        # Text carried over from the classic template ends with its disclaimer;
        # this layout has its own Clinical Implications card instead.
        if custom.endswith(T.KIR_INTERP_DISCLAIMER):
            custom = custom[:-len(T.KIR_INTERP_DISCLAIMER)].strip()
        # The classic template's untouched auto line counts as "not edited".
        if custom == T._kir_interp_first_line(genotype):
            custom = ""
        if custom:
            return "<br/><br/>".join(p.strip() for p in custom.split("\n\n") if p.strip())
    return KIR2_INTERP.get(genotype.upper(),
                           f"KIR <b>{genotype}</b> genotype was detected in the sample analysed.")


def _clinical(case: dict, genotype: str) -> list:
    custom = str(case.get("kir_clinical") or "").strip()
    if custom:
        return [re.sub(r"^[•\-\*]\s*", "", ln).strip() for ln in custom.splitlines() if ln.strip()]
    mid = KIR2_CLINICAL_MID.get(genotype.upper())
    return [KIR2_CLINICAL_FIRST] + ([mid] if mid else []) + [KIR2_CLINICAL_LAST]


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def _icon(c, kind, x, y, s, color=None):
    """Line-art icon of size s with its lower-left corner at (x, y)."""
    if kind == "dna":
        T._ca_draw_icon(c, "dna", x, y, s, color or C_ICON)
        return
    col = color or C_ICON
    c.saveState()
    c.translate(x, y)
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(max(0.7, s * 0.07))
    c.setLineCap(1)
    c.setLineJoin(1)
    if kind == "clipboard":
        c.roundRect(s * 0.16, s * 0.04, s * 0.68, s * 0.84, s * 0.08, stroke=1, fill=0)
        c.roundRect(s * 0.34, s * 0.80, s * 0.32, s * 0.16, s * 0.04, stroke=1, fill=0)
        for yy in (0.60, 0.42, 0.24):
            c.rect(s * 0.28, s * yy, s * 0.08, s * 0.08, stroke=1, fill=0)
            c.line(s * 0.45, s * (yy + 0.04), s * 0.72, s * (yy + 0.04))
    elif kind == "target":
        c.circle(s * 0.46, s * 0.46, s * 0.42, stroke=1, fill=0)
        c.circle(s * 0.46, s * 0.46, s * 0.26, stroke=1, fill=0)
        c.circle(s * 0.46, s * 0.46, s * 0.09, stroke=0, fill=1)
        c.line(s * 0.46, s * 0.46, s * 0.90, s * 0.90)
        c.line(s * 0.90, s * 0.90, s * 0.90, s * 0.74)
        c.line(s * 0.90, s * 0.90, s * 0.74, s * 0.90)
    elif kind == "flask":
        p = c.beginPath()
        p.moveTo(s * 0.38, s * 0.92)
        p.lineTo(s * 0.38, s * 0.60)
        p.lineTo(s * 0.12, s * 0.14)
        p.curveTo(s * 0.08, s * 0.06, s * 0.12, s * 0.04, s * 0.20, s * 0.04)
        p.lineTo(s * 0.80, s * 0.04)
        p.curveTo(s * 0.88, s * 0.04, s * 0.92, s * 0.06, s * 0.88, s * 0.14)
        p.lineTo(s * 0.62, s * 0.60)
        p.lineTo(s * 0.62, s * 0.92)
        c.drawPath(p, stroke=1, fill=0)
        c.line(s * 0.30, s * 0.94, s * 0.70, s * 0.94)
        c.line(s * 0.22, s * 0.32, s * 0.78, s * 0.32)
    elif kind in ("check", "minus"):
        c.circle(s / 2, s / 2, s * 0.45, stroke=1, fill=0)
        if kind == "check":
            p = c.beginPath()
            p.moveTo(s * 0.28, s * 0.50)
            p.lineTo(s * 0.44, s * 0.33)
            p.lineTo(s * 0.73, s * 0.66)
            c.drawPath(p, stroke=1, fill=0)
        else:
            c.line(s * 0.30, s * 0.50, s * 0.70, s * 0.50)
    c.restoreState()


def _fit_font(text, font, size, avail):
    tw = pdfmetrics.stringWidth(text, font, size)
    return size * avail / tw if tw > avail else size


class _Block(Flowable):
    """Block drawn by fn(canvas, width, height); min_h lets a row equalise heights."""

    def __init__(self, width, height, fn):
        super().__init__()
        self.width, self.nat_h, self.fn = width, height, fn
        self.min_h = 0

    def wrap(self, aw, ah):
        self.height = max(self.nat_h, self.min_h)
        return self.width, self.height

    def draw(self):
        self.fn(self.canv, self.width, self.height)


class _Card(Flowable):
    """Rounded card with a tinted header strip (icon + title) over a flowable body."""

    def __init__(self, width, title, icon, body, F, v, hx):
        super().__init__()
        self.width, self.title, self.icon, self.body = width, title, icon, body
        self.F, self.v, self.hx = F, v, hx
        self.head_h = 50 * v
        self.pad_x, self.pad_top, self.pad_bot = 26 * hx, 12 * v, 12 * v
        self.min_h = 0

    def _body_h(self):
        bw = self.width - 2 * self.pad_x
        return sum(f.wrap(bw, 10000)[1] for f in self.body)

    def wrap(self, aw, ah):
        nat = self.head_h + self.pad_top + self._body_h() + self.pad_bot
        self.height = max(nat, self.min_h)
        return self.width, self.height

    def draw(self):
        c, w, h, v, hx = self.canv, self.width, self.height, self.v, self.hx
        r = 12 * hx
        T._ca_round_fill(c, 0, 0, w, h, r, C_FILL_2, colors.HexColor("#FAFCFE"))
        c.saveState()
        p = c.beginPath()
        p.roundRect(0, 0, w, h, r)
        c.clipPath(p, stroke=0, fill=0)
        c.linearGradient(0, h - self.head_h, w, h - self.head_h, (C_FILL, C_FILL_2), extend=True)
        c.restoreState()
        c.saveState()
        c.setFillColor(C_FILL_2)
        c.rect(0, 0, w, h - self.head_h, stroke=0, fill=1)
        c.restoreState()
        isz = 38 * v
        _icon(c, self.icon, 24 * hx, h - self.head_h / 2 - isz / 2, isz)
        tsz = 29 * v
        c.setFont(self.F["serif_bold"], tsz)
        c.setFillColor(C_NAVY)
        c.drawString(24 * hx + isz + 20 * hx, h - self.head_h / 2 - tsz * 0.36, self.title)
        bw = w - 2 * self.pad_x
        y = h - self.head_h - self.pad_top
        for f in self.body:
            fh = f.wrap(bw, 10000)[1]
            y -= fh
            f.drawOn(c, self.pad_x, y)


class _Pair(Flowable):
    """Two cards side by side, stretched to the taller one's height."""

    def __init__(self, left, right, gap):
        super().__init__()
        self.left, self.right, self.gap = left, right, gap

    def wrap(self, aw, ah):
        self.left.min_h = self.right.min_h = 0
        h = max(self.left.wrap(aw, ah)[1], self.right.wrap(aw, ah)[1])
        self.left.min_h = self.right.min_h = h
        self.left.wrap(aw, ah)
        self.right.wrap(aw, ah)
        self.width = self.left.width + self.gap + self.right.width
        self.height = h
        return self.width, h

    def draw(self):
        self.left.drawOn(self.canv, 0, 0)
        self.right.drawOn(self.canv, self.left.width + self.gap, 0)


# ---------------------------------------------------------------------------
# Story
# ---------------------------------------------------------------------------

def _story(case: dict, S: dict, k: float) -> list:
    F = T._ca_fonts()
    F_IT = T._f("SegoeUI-Italic", "Helvetica-Oblique")
    patient = case.get("patient", {}) or {}
    summ = kir2_summary(case)
    genes, genotype = summ["genes"], summ["genotype"]

    W  = T.CONTENT_W - 12
    hx = W / _REF_W
    v  = hx * k

    def ps(name, font, px, color=C_TEXT, align=TA_LEFT, lead=1.25):
        return ParagraphStyle(name, fontName=font, fontSize=px * v, leading=px * v * lead,
                              textColor=color, alignment=align)

    def disp(val, is_name=False, upper=False, title=True):
        s = T._clean_display(val or "")
        if not s or s == T.MISSING:
            return T.MISSING
        if upper:
            return s.upper()
        return T._title_case(s, is_name=is_name) if title else s

    elems = []

    # ---- Title -------------------------------------------------------------
    elems.append(Paragraph("KIR Genotyping Report", ps("_k2_t", F["title"], 40, C_NAVY, TA_CENTER, 1.15)))
    elems.append(Spacer(1, 2 * v))
    elems.append(Paragraph("Maternal NK Cell Receptor Profiling", ps("_k2_st", F["sans"], 24, C_SUB, TA_CENTER, 1.2)))
    elems.append(Spacer(1, 12 * v))

    # ---- Patient & Sample Details -------------------------------------------
    tab_h, tab_w = 46 * v, 382 * hx

    def draw_tab(c, w, h):
        r, slant = 10 * hx, 44 * hx
        p = c.beginPath()
        p.moveTo(0, 0)
        p.lineTo(0, h - r)
        p.curveTo(0, h, 0, h, r, h)
        p.lineTo(tab_w - slant - r, h)
        p.curveTo(tab_w - slant + r * 0.4, h, tab_w - slant + r * 0.6, h - r * 0.5, tab_w - slant + r, h - r)
        p.lineTo(tab_w, 0)
        p.close()
        c.saveState()
        c.clipPath(p, stroke=0, fill=0)
        c.linearGradient(0, 0, tab_w, 0, (colors.HexColor("#C9DEF4"), colors.HexColor("#DCEAF8")), extend=True)
        c.restoreState()
        c.setFont(F["serif_bold"], 28 * v)
        c.setFillColor(C_NAVY)
        c.drawString(20 * hx, h / 2 - 28 * v * 0.36, "Patient & Sample Details")

    elems.append(_Block(W, tab_h, draw_tab))

    lbl_s = ps("_k2_lbl", F["sans_bold"], 19.5, C_NAVY)
    val_s = ps("_k2_val", F["sans"], 19.5, C_TEXT, TA_LEFT, 1.18)
    sample_id = patient.get("sample_number") or patient.get("pin") or ""
    rows = [
        ("Patient Name",        disp(patient.get("name"), is_name=True),
         "Sample ID",           disp(sample_id, upper=True)),
        ("Referring Clinician", disp(patient.get("referred_by"), is_name=True),
         "Hospital / Clinic",   disp(patient.get("hospital_clinic"), is_name=True)),
        ("Specimen",            disp(patient.get("specimen") or "Blood"),
         "Collection Date",     disp(patient.get("collection_date"), title=False)),
        ("Received Date",       disp(patient.get("receipt_date"), title=False),
         "Report Date",         disp(patient.get("report_date"), title=False)),
    ]
    data = [[Paragraph(a, lbl_s), Paragraph(b, val_s), "", Paragraph(c_, lbl_s), Paragraph(d, val_s)]
            for a, b, c_, d in rows]
    cw = [212 * hx, 276 * hx, 22 * hx, 196 * hx]
    cw.append(W - sum(cw))
    pt = Table(data, colWidths=cw)
    style = [
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6 * v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6 * v),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4 * hx),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 4 * hx),
        ("LEFTPADDING",   (0, 0), (0, -1), 22 * hx),
        ("LEFTPADDING",   (3, 0), (3, -1), 12 * hx),
        ("BACKGROUND",    (0, 0), (-1, -1), C_FILL_2),
        ("ROUNDEDCORNERS", [0, 12 * hx, 12 * hx, 12 * hx]),
        ("BOX",           (0, 0), (-1, -1), 0.6, C_BOX),
        ("LINEAFTER",     (1, 0), (1, -1), 0.6, C_BOX),
        ("TOPPADDING",    (0, 0), (-1, 0), 9 * v),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 9 * v),
    ]
    for r in range(len(rows) - 1):
        style.append(("LINEBELOW", (0, r), (1, r), 0.6, C_LINE))
        style.append(("LINEBELOW", (3, r), (4, r), 0.6, C_LINE))
    pt.setStyle(TableStyle(style))
    elems.append(pt)
    elems.append(Spacer(1, 20 * v))

    # ---- Result Summary -------------------------------------------------------
    def draw_result(c, w, h):
        card_x = 236 * hx
        T._ca_round_fill(c, card_x, 0, w - card_x, h, 12 * hx, C_FILL_2, colors.white,
                         stroke=C_BOX, stroke_w=0.6)
        bh = h * 0.86
        by = (h - bh) / 2
        bw, tip, r = 228 * hx, 30 * hx, 10 * hx

        def chevron(x0):
            p = c.beginPath()
            p.moveTo(x0, by + r)
            p.lineTo(x0, by + bh - r)
            p.curveTo(x0, by + bh, x0, by + bh, x0 + r, by + bh)
            p.lineTo(x0 + bw, by + bh)
            p.lineTo(x0 + bw + tip, by + bh / 2)
            p.lineTo(x0 + bw, by)
            p.lineTo(x0 + r, by)
            p.curveTo(x0, by, x0, by, x0, by + r)
            p.close()
            return p

        c.saveState()
        c.setFillColor(C_BLOCK_ECHO)
        c.drawPath(chevron(12 * hx), stroke=0, fill=1)
        c.restoreState()
        c.saveState()
        c.clipPath(chevron(0), stroke=0, fill=0)
        c.linearGradient(0, 0, bw + tip, 0, (C_BLOCK_L, C_BLOCK_R), extend=True)
        c.restoreState()
        tsz = _fit_font("Result Summary", F["serif_bold"], 28 * v, bw - 30 * hx)
        c.setFont(F["serif_bold"], tsz)
        c.setFillColor(colors.white)
        c.drawString(20 * hx, h / 2 - tsz * 0.36, "Result Summary")

        c.setStrokeColor(C_DIVIDER)
        c.setLineWidth(0.8)
        for dx in (448, 650, 835):
            c.line(dx * hx, h * 0.20, dx * hx, h * 0.80)

        lab_sz = 18.5 * v
        lab_lead = lab_sz * 1.15
        val_cy = h * 0.29

        def labels(cx, lines):
            top = h - 14 * v - (lab_lead / 2 if len(lines) == 1 else 0)
            c.setFont(F["sans_bold"], lab_sz)
            c.setFillColor(C_NAVY)
            for i, ln in enumerate(lines):
                c.drawCentredString(cx * hx, top - lab_sz * 0.85 - i * lab_lead, ln)

        # KIR Genotype
        labels(352, ["KIR Genotype"])
        gsz = _fit_font(genotype, F["sans_bold"], 46 * v, 170 * hx)
        c.setFont(F["sans_bold"], gsz)
        c.setFillColor(C_ACCENT)
        c.drawCentredString(352 * hx, val_cy - gsz * 0.36, genotype)

        # Haplotype pills
        for cx, lines, val in ((549, ["Centromeric", "Haplotype"], summ["cen"]),
                               (742, ["Telomeric", "Haplotype"], summ["tel"])):
            labels(cx, lines)
            pw, ph = 126 * hx, 38 * v
            px, py = cx * hx - pw / 2, val_cy - ph / 2
            c.saveState()
            c.setFillColor(C_PILL)
            c.roundRect(px, py, pw, ph, ph / 2, stroke=0, fill=1)
            c.restoreState()
            txt = val or T.MISSING
            vsz = _fit_font(txt, F["sans_bold"], 23 * v, pw - 14 * hx)
            c.setFont(F["sans_bold"], vsz)
            c.setFillColor(C_PILL_TEXT)
            c.drawCentredString(cx * hx, val_cy - vsz * 0.36, txt)

        # B Gene Present
        labels(921, ["B Gene", "Present"])
        yes = summ["b_present"]
        word, col = ("Yes", C_GREEN) if yes else ("No", C_SUB)
        isz = 40 * v
        wsz = 27 * v
        ww = pdfmetrics.stringWidth(word, F["sans_bold"], wsz)
        total = isz + 12 * hx + ww
        x0 = 921 * hx - total / 2
        _icon(c, "check" if yes else "minus", x0, val_cy - isz / 2, isz, col)
        c.setFont(F["sans_bold"], wsz)
        c.setFillColor(col)
        c.drawString(x0 + isz + 12 * hx, val_cy - wsz * 0.36, word)

    elems.append(_Block(W, 120 * v, draw_result))
    elems.append(Spacer(1, 20 * v))

    # ---- KIR Gene Profile -----------------------------------------------------
    groups = [(["Inhibitory", "Receptors"], KIR2_INHIBITORY),
              (["Activating", "Receptors"], KIR2_ACTIVATING),
              (["Pseudogenes"], KIR2_PSEUDO)]
    per_row = 5
    head_h, chip_h, chip_gap_y = 54 * v, 34 * v, 8 * v
    box_pad, grp_gap, top_pad, bot_pad = 7 * v, 12 * v, 11 * v, 12 * v

    def grp_h(n):
        rws = (n + per_row - 1) // per_row
        return rws * chip_h + (rws - 1) * chip_gap_y + 2 * box_pad

    prof_h = (head_h + top_pad + sum(grp_h(len(g)) for _, g in groups)
              + grp_gap * (len(groups) - 1) + bot_pad)

    def draw_profile(c, w, h):
        r = 12 * hx
        T._ca_round_fill(c, 0, 0, w, h, r, C_FILL_2, colors.HexColor("#FAFCFE"))
        c.saveState()
        p = c.beginPath()
        p.roundRect(0, 0, w, h, r)
        c.clipPath(p, stroke=0, fill=0)
        c.linearGradient(0, 0, w, 0, (C_FILL, C_FILL_2), extend=True)
        c.restoreState()
        c.saveState()
        c.setFillColor(C_FILL_2)
        c.rect(0, 0, w, h - head_h, stroke=0, fill=1)
        c.setStrokeColor(C_LINE)
        c.setLineWidth(0.6)
        c.line(0, h - head_h, w, h - head_h)
        c.setStrokeColor(C_BOX)
        c.roundRect(0, 0, w, h, r, stroke=1, fill=0)
        c.restoreState()

        isz = 42 * v
        _icon(c, "dna", 22 * hx, h - head_h / 2 - isz / 2, isz)
        tsz = 29 * v
        c.setFont(F["serif_bold"], tsz)
        c.setFillColor(C_NAVY)
        c.drawString(80 * hx, h - head_h / 2 - tsz * 0.36, "KIR Gene Profile")

        # legend (right-aligned)
        lsz = 15.5 * v
        sw_w, sw_h = 38 * hx, 24 * v
        ly = h - head_h / 2
        x = w - 20 * hx
        for text, fill, border in (("Absent (Not Detected)", C_CHIP_OFF, C_CHIP_OFF_B),
                                   ("Present (Detected)", C_CHIP_ON, C_CHIP_ON_B)):
            tw = pdfmetrics.stringWidth(text, F["sans"], lsz)
            x -= tw
            c.setFont(F["sans"], lsz)
            c.setFillColor(C_TEXT)
            c.drawString(x, ly - lsz * 0.36, text)
            x -= 10 * hx + sw_w
            c.saveState()
            c.setFillColor(fill)
            c.setStrokeColor(border)
            c.setLineWidth(0.8)
            c.roundRect(x, ly - sw_h / 2, sw_w, sw_h, 5 * hx, stroke=1, fill=1)
            c.restoreState()
            x -= 34 * hx

        chip_x0, chip_pitch, chip_w = 212 * hx, 155 * hx, 140 * hx
        csz = 18.5 * v
        y_top = h - head_h - top_pad
        for gi, (label, glist) in enumerate(groups):
            gh = grp_h(len(glist))
            gy = y_top - gh
            # category box
            c.saveState()
            c.setFillColor(C_CAT)
            c.roundRect(22 * hx, gy, 176 * hx, gh, 8 * hx, stroke=0, fill=1)
            c.restoreState()
            lab_sz = 20 * v
            lead = lab_sz * 1.25
            ty = gy + gh / 2 + lead * (len(label) - 1) / 2
            c.setFont(F["sans_bold"], lab_sz)
            c.setFillColor(C_CAT_TEXT)
            for i, ln in enumerate(label):
                c.drawCentredString(110 * hx, ty - lab_sz * 0.36 - i * lead, ln)
            # chips
            for i, g in enumerate(glist):
                row, col = divmod(i, per_row)
                cx = chip_x0 + col * chip_pitch
                cy = y_top - box_pad - (row + 1) * chip_h - row * chip_gap_y
                on = genes.get(g)
                c.saveState()
                c.setFillColor(C_CHIP_ON if on else C_CHIP_OFF)
                c.setStrokeColor(C_CHIP_ON_B if on else C_CHIP_OFF_B)
                c.setLineWidth(0.9)
                c.roundRect(cx, cy, chip_w, chip_h, 6 * hx, stroke=1, fill=1)
                c.restoreState()
                c.setFont(F["sans_bold"], csz)
                c.setFillColor(C_TEXT if on else C_CHIP_OFF_T)
                c.drawCentredString(cx + chip_w / 2, cy + chip_h / 2 - csz * 0.36, "KIR" + g)
            # separator to the next group
            if gi < len(groups) - 1:
                sy = gy - grp_gap / 2
                c.saveState()
                c.setStrokeColor(C_LINE)
                c.setLineWidth(0.6)
                c.line(chip_x0, sy, w - 22 * hx, sy)
                c.restoreState()
            y_top = gy - grp_gap

    elems.append(_Block(W, prof_h, draw_profile))
    elems.append(Spacer(1, 20 * v))

    # ---- Interpretation + Clinical Implications -------------------------------
    body_s = ps("_k2_body", F["sans"], 19.5, C_TEXT, TA_LEFT, 1.4)
    bul_s = ParagraphStyle("_k2_bul", parent=body_s, leftIndent=26 * hx, bulletIndent=2 * hx,
                           spaceAfter=5 * v)
    left_w = 395 * hx
    gap = 22 * hx
    right_w = W - left_w - gap

    interp = _Card(left_w, "Interpretation", "clipboard",
                   [Paragraph(_interpretation(case, genotype), body_s)], F, v, hx)
    bullets = [Paragraph(t, bul_s, bulletText="•") for t in _clinical(case, genotype)]
    clinical = _Card(right_w, "Clinical Implications", "target", bullets, F, v, hx)
    elems.append(_Pair(interp, clinical, gap))
    elems.append(Spacer(1, 18 * v))

    # ---- Methodology + gene counts ---------------------------------------------
    method = str(case.get("kir_methodology") or "").strip() or KIR2_DEFAULT_METHOD
    specimen = disp(patient.get("specimen") or "Blood")
    meth_card = _Card(left_w, "Methodology", "flask", [
        Paragraph(method, ps("_k2_m", F["sans_bold"], 21, C_TEXT, TA_LEFT, 1.3)),
        Spacer(1, 3 * v),
        Paragraph(f"Sample Type: {specimen}", ps("_k2_ms", F["sans"], 19, C_TEXT, TA_LEFT, 1.3)),
    ], F, v, hx)

    stats = [("Total Genes", summ["total"]), ("Inhibitory", summ["inhibitory"]),
             ("Activating", summ["activating"])]

    def draw_stats(c, w, h):
        T._ca_round_fill(c, 0, 0, w, h, 12 * hx, colors.white, stroke=C_BOX, stroke_w=0.9)
        col_w = w / 3
        c.setStrokeColor(C_DIVIDER)
        c.setLineWidth(0.9)
        for i in (1, 2):
            c.line(col_w * i, h * 0.20, col_w * i, h * 0.80)
        lab_sz, big_sz = 21 * v, 52 * v
        block = lab_sz * 1.3 + big_sz
        top = h / 2 + block / 2
        for i, (lab, n) in enumerate(stats):
            cx = col_w * (i + 0.5)
            c.setFont(F["sans_bold"], lab_sz)
            c.setFillColor(C_NAVY)
            c.drawCentredString(cx, top - lab_sz * 0.85, lab)
            c.setFont(F["sans_bold"], big_sz)
            c.setFillColor(C_ACCENT)
            c.drawCentredString(cx, top - lab_sz * 1.3 - big_sz * 0.80, str(n))

    elems.append(_Pair(meth_card, _Block(right_w, 112 * v, draw_stats), gap))

    # ---- Remarks / comments (only when entered) --------------------------------
    rem_s = ps("_k2_rem", F["sans"], 18, C_TEXT, TA_LEFT, 1.3)
    for label, key in (("Remarks", "remarks"), ("Comments", "comments")):
        txt = T._clean_display(patient.get(key, "") or "")
        if txt and txt != T.MISSING:
            elems.append(Spacer(1, 14 * v))
            elems.append(Paragraph(f"<font name='{F['sans_bold']}'>{label}:</font> {txt}", rem_s))

    # ---- Note -------------------------------------------------------------------
    elems.append(Spacer(1, 18 * v))
    elems.append(HRFlowable(width=W, thickness=1.1, color=C_ORANGE, spaceBefore=0, spaceAfter=0))
    elems.append(Spacer(1, 7 * v))
    elems.append(Paragraph(KIR2_NOTE, ps("_k2_note", F_IT, 15.5, C_TEXT, TA_CENTER, 1.3)))

    # No signature block: like the reference design, the page ends at the note.
    return elems


def build_kir_v2(case: dict, S: dict) -> list:
    """Story for kir_genotyping_v2 at the largest scale (<= reference proportions)
    whose content still fits the letterhead frame, so it stays on one page."""
    frame_h = case.get("_ca_frame_h") or (T.PAGE_H - 90 * mm)

    def total_h(elems):
        # Paragraph spaceBefore/After (e.g. the approval heading) are added by
        # the frame, not reported by wrap(), so count them too.
        return sum(e.wrap(T.CONTENT_W - 12, T.PAGE_H)[1] + e.getSpaceBefore() + e.getSpaceAfter()
                   for e in elems)

    k = 1.0
    elems = _story(case, S, k)
    while total_h(elems) > frame_h and k > 0.5:
        k -= 0.01
        elems = _story(case, S, k)
    return elems

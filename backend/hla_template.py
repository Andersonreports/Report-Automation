# -*- coding: utf-8 -*-

import io
import os
import re
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image, HRFlowable, PageBreak, PageBreakIfNotEmpty, KeepTogether, Indenter
)
from reportlab.platypus.flowables import Flowable as _Flowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily

import hla_assets
import letterhead


class _BorderedTable(Table):
    """A Table that strokes its own outer border on every page fragment.

    ReportLab's ``BOX``/``OUTLINE`` style only closes the bottom edge on the
    *final* fragment of a split table, so a long table that spills onto the next
    page leaves the page-ending fragment open at the bottom. Drawing the border
    rectangle ourselves in ``draw`` (which runs once per fragment) guarantees a
    fully closed border on each page without adding any inner row lines.
    """

    _border_width = 0.5
    _border_color = colors.HexColor("#A0A0A0")

    def draw(self):
        Table.draw(self)
        c = self.canv
        c.saveState()
        c.setStrokeColor(self._border_color)
        c.setLineWidth(self._border_width)
        c.rect(0, 0, self._width, self._height, stroke=1, fill=0)
        c.restoreState()

PAGE_W, PAGE_H = letter        
MARGIN_L = 15 * mm           
MARGIN_R = 15 * mm
MARGIN_T = 2  * mm
MARGIN_B = 3  * mm
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R   
QR_ZONE   = 28.5 * mm
C_NGS_TITLE     = colors.HexColor("#002060")   
C_INFO_BG       = colors.HexColor("#E2E2E2")  
C_HLA_HDR       = colors.HexColor("#FABF8F")   
C_HLA_ROW       = colors.HexColor("#F2F2F2")   
C_APPROVAL      = colors.HexColor("#2C6BAA")   
C_RPL_TITLE     = colors.HexColor("#001F5F")   
C_RPL_BORDER    = colors.black   
C_TITLE         = C_NGS_TITLE
C_SECTION_BAR   = C_NGS_TITLE

WHITE = colors.white
BLACK = colors.black
ORANGE = colors.HexColor("#E8772E")

C_CDC_SECTION  = colors.HexColor("#C0392B")   
C_CDC_NEG      = colors.HexColor("#27AE60")   
C_CDC_POS      = colors.HexColor("#E74C3C")  
C_CDC_DOUBTFUL = colors.HexColor("#E67E22")   
C_CDC_REL_BG   = colors.HexColor("#FABF8F")   
C_CDC_DTT_HDR  = colors.HexColor("#2C3E50")   

C_SAB_HEADING  = colors.HexColor("#C55A11")   
C_SAB_TBL_HDR  = colors.HexColor("#9DC3E6")   

COVERAGE_LINES = [
    ": Class I (HLA-A, -B & -C) - Whole gene",
    ": Class II (HLA-DRB1) - Whole gene except Intron 1",
    ": Class II (HLA-DQB1) - Upto Exon 5",
    ": Class II (HLA-DPB1) - Exon 2 to Exon 4",
]

EXTRA_COVERAGE_LINES_11LOCI = [
    ": Class II (HLA-DRB3/4/5) - Whole gene except Intron 1",
    ": Class II (HLA-DQA1) - Whole gene",
    ": Class II (HLA-DPA1) - Upto Exon 4",
]

# loci11_photo_v2's reference PDF drops the "(HLA-...)" wrapper on these three
# lines that the original loci11/loci11_photo layout carries.
EXTRA_COVERAGE_LINES_11LOCI_V2 = [
    ": Class II DRB3/4/5 - Whole gene except Intron 1",
    ": Class II DQA1 - Whole gene",
    ": Class II DPA1 - Upto Exon 4",
]
METHODOLOGY_MINISEQ = "Typing by NGS illumina MiniSeq using MIA FORA NGS Kits from IMMUCOR"
METHODOLOGY_SURFSEQ  = "Typing by NGS Surfseq using GENDx Kit"

RPL_BACKGROUND = (
    "The HLA region maps to chromosome 6p21.31 and spans approximately 7.6 Mb. "
    "The classical HLA genes are divided into Class I (HLA-A, B, C) and Class II "
    "(HLA-DR, DQ, DP) gene families. The gene products (HLA molecules) are expressed "
    "on cell surfaces and play a key role in immune recognition. Sharing of HLA "
    "antigens between couples has been associated with recurrent pregnancy loss (RPL) "
    "and recurrent implantation failure (RIF). Increased HLA compatibility between "
    "partners may impair the development of protective immune responses required for "
    "successful pregnancy. The clinical relevance of individual HLA allele sharing "
    "should be interpreted in the context of the patient's complete clinical history."
)
RPL_DISCLAIMERS = [
    "This test is intended for use in conjunction with clinical evaluation and other "
    "diagnostic procedures. Results should be interpreted by a qualified clinician.",
    "HLA allele frequencies and their association with reproductive outcomes vary "
    "across populations. Reference data used are based on published literature.",
    "The HLA-C supertype (C1/C2) classification is based on published Killer-cell "
    "Immunoglobulin-like Receptor (KIR) ligand groupings.",
    "This report covers Class I (HLA-A, B, C) whole gene and Class II partial gene at "
    "high-resolution allele level.",
    "DPB1 alleles are reported separately; their inclusion in compatibility scoring "
    "is at the discretion of the treating clinician.",
    "Results are reported based on the IMGT/HLA database release version stated above. "
    "Novel alleles may not be detected.",
    "This report is generated for clinical use only and should not be used for "
    "forensic or immigration purposes.",
    "Anderson Diagnostics and Labs shall not be held liable for clinical decisions "
    "made solely on the basis of this report without clinical correlation.",
]

SINGLE_RPL_BACKGROUND = (
    "The HLA region comprises several genetic loci located on chromosome 6 and it "
    "contains the most polymorphic genes known in humans. Genes in most HLA loci are "
    "involved in interactions in the immune system through various mechanisms. So called "
    "classical HLA class I genes (HLA-A, -B and C) play important roles in "
    "transplantation immunology. In addition, class I HLA molecules seem to play a role "
    "in immune interactions of importance to pregnancy. Fetal HLA-C can interact with "
    "maternal natural killer (NK) cell receptors that may influence the risk of pregnancy "
    "loss. HLA antigen (HLA)âDRB1 and -DQB1 polymorphisms are associated with most "
    "autoimmune disorders and studies of HLA-DRB1 polymorphism in RPL patients are thus "
    "relevant. In previous studies, the HLA-DRB1*03 allele was found with increased "
    "prevalence in RPL patients."
)
SINGLE_RPL_DISCLAIMERS = [
    "This immunology report is conducted based on the recommendation of the Doctor and "
    "has to be viewed along with clinical data for interpretation.",
    "Baseline normal range values for each ligand, cytokine, cell evaluated is from "
    "patients with similar age-profile and successful live birth.",
    "Recommendation to clinician for suitability is purely at the discretion of the "
    "clinician NOT to be construed as a recommendation for treatment.",
    "Test results released pertain to the specimen submitted and all test results are "
    "dependent on the quality of sample received by the laboratory.",
    "Test results should be interpreted in the context of clinical findings, family "
    "history, and other laboratory data. Misinterpretation of results may occur if the "
    "information provided is inaccurate or incomplete. Test results may show "
    "interlaboratory variations.",
    "Laboratory investigations are only a tool to facilitate arriving at a diagnosis "
    "and should be clinically correlated by the referring physician.",
    "This is not a diagnostic report and therefore should be used for Investigational "
    "Use Only (IUO) or for Clinical research Use Only (RUO) and should be interpreted "
    "or used exclusively by or under the guidance of a Professional Practitioners- "
    "including but not limited to, certified physicians, clinicians, dietitians, "
    "nutritionists, sports therapists and such other persons in similar profession "
    "having appropriate validation to undertake such practice.",
]

SINGLE_LOCUS_METHODOLOGY = (
    "HLA Typing by Luminex technology applies reverse SSO DNA typing method. Target DNA is PCR-amplified using a "
    "group-specific primer and the PCR product is biotinylated, which allows it to be detected using R-"
    "Phycoerythrin conjugated Streptavidin (SAPE).",
    "The PCR product is denatured and allowed to rehybridize complementary DNA probes conjugated to "
    "fluorescently coded microspheres. A flow analyzer identifies the fluorescent intensity of PE "
    "(phycoerythrin) on each microsphere. The assignment of the HLA typing is based on the reaction pattern "
    "compared to patterns associated with published HLA gene sequences.",
    "The number of nucleotide mismatches with each allele is determined, as well as the number of "
    "mismatches with the determined phasing data. Mismatches at exons are treated separately. A list of "
    "alleles is selected with a limited number of mismatches.",
)
SINGLE_LOCUS_DISCLAIMER = (
    "The occurrence of HLA typing results and the number of different allele combinations by a SSO "
    "method for an individual may change according to the version of the IMGT/HLA database."
)
SINGLE_LOCUS_REFERENCES = [
    "1. Terasaki, PI, Bernoco, F, Park MS, Ozturk G, Iwaki Y. Microdroplet testing for HLA-A, -B, -C, "
    "and -D antigens. American Journal of Clinical Pathology 69:103-120, 1978.",
    "2. Slater RD, Parham P. Mutually exclusive public epitomes of HLA-A, B, C Molecules. Human "
    "Immunology 26: 85-89, 1989.",
    "3. The Luminex® 100 User's Manual, Luminex Corporation, PN 89-00002-00-005 Rev. B.",
    "4. Luminex® FLEXMAP 3D® Hardware User Manual, Luminex Corporation PN 89-00002-00-187.",
    "5. Ng J, Hurley CK, Baxter-Lowe LA, et al. Large-scale oligonucleotide typing for HLA-DRB1/3/4 and "
    "HLA-DQB1 is highly accurate, specific, and reliable. Tissue Antigens. 1993; 42: 473-479.",
    "6. Bodmer JG, Marsh SGE, Albert E, Bodmer WF, Bontrop RE, Dupont B, Erlich HA, Hansen JA, Mach B, "
    "Mayr WR, Parham P, Petersdorf EW, Sasasuki T, Schreuder GMT, Strominger JL, Svejgaard A, Terasaki "
    "PI. Nomenclature for factors of the HLA system, 1998. Tissue Antigens, 53, 407-446, 1999. Human "
    "Immunology, 60, 361-395, 1999. European Journal of Immunogenetics, 26, 81-116, 1999.",
    "7. Colinas RJ, Bellisario R et al. Multiplexed genotyping of beta-globin variants from PCR-amplified "
    "newborn blood spot DNA by hybridization with allele-specific oligo deoxynucleotides coupled to an "
    "array of fluorescent microspheres. Clinical Chemistry 46: 996-998, 2000.",
]

HLA_C_METHODOLOGY = (
    "HLA Typing by Luminex technology applies SSO DNA typing method. Target DNA is PCR-amplified using a "
    "group-specific primer and the PCR product is biotinylated, which allows it to be detected using R-"
    "Phycoerythrin conjugated Streptavidin (SAPE).",
    "The PCR product is denatured and allowed to rehybridize complementary DNA probes conjugated to "
    "fluorescently coded microspheres. A flow analyzer identifies the fluorescent intensity of PE "
    "(phycoerythrin) on each microsphere. The assignment of the HLA typing is based on the reaction pattern "
    "compared to patterns associated with published HLA gene sequences.",
    "The number of nucleotide mismatches with each allele is determined, as well as the number of "
    "mismatches with the determined phasing data. Mismatches at exons are treated separately. A list of "
    "alleles is selected with a limited number of mismatches.",
)
HLA_C_DISCLAIMER = SINGLE_LOCUS_DISCLAIMER
HLA_C_REFERENCES = SINGLE_LOCUS_REFERENCES

_FONTS_DIR = os.path.join(os.path.dirname(__file__), "assets", "hla", "fonts")
_REGISTERED: set[str] = set()

# Display placeholder for missing/insufficient values (em-dash, original behaviour)
MISSING = "\u2014"

def _register_fonts():
    """Register custom TTF fonts once (idempotent)."""
    global _REGISTERED
    if _REGISTERED:
        return
    font_configs = [
        ("SegoeUI",               "SEGOEUI.TTF"),
        ("SegoeUI-Bold",          "SEGOEUIB.TTF"),
        ("SegoeUI-Italic",        "SEGOEUII.TTF"),
        ("SegoeUI-BoldItalic",    "SEGOEUIZ.TTF"),
        ("GillSansMT",            "GIL_____.TTF"),
        ("GillSansMT-Bold",       "GILB____.TTF"),
        ("Calibri",               "CALIBRI.TTF"),
        ("Calibri-Bold",          "CALIBRIB.TTF"),
        ("Calibri-Italic",        "CALIBRII.TTF"),
        ("Calibri-BoldItalic",    "CALIBRIZ.TTF"),
    ]
    for name, fname in font_configs:
        path = os.path.join(_FONTS_DIR, fname)
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                _REGISTERED.add(name)
            except Exception:
                pass
    if {"SegoeUI", "SegoeUI-Bold"} <= _REGISTERED:
        try:
            registerFontFamily("SegoeUI", normal="SegoeUI", bold="SegoeUI-Bold",
                               italic="SegoeUI-Italic", boldItalic="SegoeUI-BoldItalic")
        except Exception:
            pass
    if {"GillSansMT", "GillSansMT-Bold"} <= _REGISTERED:
        try:
            registerFontFamily("GillSansMT", normal="GillSansMT", bold="GillSansMT-Bold",
                               italic="GillSansMT-Italic")
        except Exception:
            pass
    if {"Calibri", "Calibri-Bold"} <= _REGISTERED:
        try:
            registerFontFamily("Calibri", normal="Calibri", bold="Calibri-Bold",
                               italic="Calibri-Italic", boldItalic="Calibri-BoldItalic")
        except Exception:
            pass


def _f(preferred: str, fallback: str = "Helvetica") -> str:
    """Return preferred font name if registered, else fallback."""
    try:
        pdfmetrics.getFont(preferred)
        return preferred
    except Exception:
        return fallback


def _styles() -> dict:
    """Return a dict of ParagraphStyle objects, chosen to match reference PDFs."""
    _register_fonts()

    F_GILL_BOLD  = _f("GillSansMT-Bold",  "Helvetica-Bold")
    F_SEGOE      = _f("SegoeUI",           "Helvetica")
    F_SEGOE_BOLD = _f("SegoeUI-Bold",      "Helvetica-Bold")
    F_CALI       = _f("Calibri",           "Helvetica")
    F_CALI_BOLD  = _f("Calibri-Bold",      "Helvetica-Bold")

    return {
        "title_ngs": ParagraphStyle(
            "title_ngs", fontName=F_GILL_BOLD, fontSize=18,
            textColor=C_TITLE, alignment=TA_CENTER,
            spaceBefore=0, spaceAfter=4, leading=22
        ),
        "title_rpl": ParagraphStyle(
            "title_rpl", fontName=F_SEGOE_BOLD, fontSize=14,
            textColor=C_RPL_TITLE, alignment=TA_CENTER,
            spaceBefore=0, spaceAfter=4, leading=18
        ),
        "section_bar": ParagraphStyle(
            "section_bar", fontName=F_SEGOE_BOLD, fontSize=9.5,
            textColor=WHITE, leading=12
        ),
        "lbl": ParagraphStyle(
            "lbl", fontName=F_SEGOE_BOLD, fontSize=10,
            textColor=BLACK, leading=12
        ),
        "lbl_center": ParagraphStyle(
            "lbl_center", fontName=F_SEGOE_BOLD, fontSize=10,
            textColor=BLACK, alignment=TA_CENTER, leading=12
        ),
        "val": ParagraphStyle(
            "val", fontName=F_SEGOE_BOLD, fontSize=10,
            textColor=BLACK, leading=12
        ),
        "hla_hdr": ParagraphStyle(
            "hla_hdr", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, alignment=TA_CENTER, leading=13
        ),
        "hla_val": ParagraphStyle(
            "hla_val", fontName=F_CALI, fontSize=10,
            textColor=BLACK, alignment=TA_CENTER, leading=12
        ),
        "hla_lbl": ParagraphStyle(
            "hla_lbl", fontName=F_CALI_BOLD, fontSize=10,
            textColor=BLACK, alignment=TA_CENTER, leading=12
        ),
        "body": ParagraphStyle(
            "body", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=13, spaceAfter=2
        ),
        "body_bold": ParagraphStyle(
            "body_bold", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, leading=13, spaceAfter=2
        ),
        "body_small": ParagraphStyle(
            "body_small", fontName=F_CALI, fontSize=10,
            textColor=BLACK, leading=12
        ),
        "coverage": ParagraphStyle(
            "coverage", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=13, leftIndent=10, spaceAfter=1
        ),
        "rpl_lbl": ParagraphStyle(
            "rpl_lbl", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, leading=13
        ),
        "rpl_lbl_center": ParagraphStyle(
            "rpl_lbl_center", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, alignment=TA_CENTER, leading=13
        ),
        "rpl_val": ParagraphStyle(
            "rpl_val", fontName=F_CALI, fontSize=11,
            textColor=BLACK, alignment=TA_CENTER, leading=13
        ),
        "rpl_hla_lbl": ParagraphStyle(
            "rpl_hla_lbl", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, leading=13
        ),
        "rpl_hla_val": ParagraphStyle(
            "rpl_hla_val", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, alignment=TA_CENTER, leading=13
        ),
        "rpl_hdr_name": ParagraphStyle(
            "rpl_hdr_name", fontName=F_CALI_BOLD, fontSize=11,
            textColor=WHITE, alignment=TA_CENTER, leading=13
        ),
        "match": ParagraphStyle(
            "match", fontName=F_CALI_BOLD, fontSize=11,
            textColor=BLACK, alignment=TA_LEFT, leading=13, spaceAfter=3
        ),
        "comment": ParagraphStyle(
            "comment", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=13, spaceAfter=3
        ),
        "ref_hdr": ParagraphStyle(
            "ref_hdr", fontName=F_CALI_BOLD, fontSize=14,
            textColor=C_NGS_TITLE, leading=18, spaceBefore=4, spaceAfter=2
        ),
        "ref_hdr_black": ParagraphStyle(
            "ref_hdr_black", fontName=F_CALI_BOLD, fontSize=14,
            textColor=BLACK, leading=18, spaceBefore=4, spaceAfter=2
        ),
        "section_hdr": ParagraphStyle(
            "section_hdr", fontName=F_SEGOE_BOLD, fontSize=12,
            textColor=C_NGS_TITLE, leading=15, spaceBefore=6, spaceAfter=2
        ),
        "section_hdr_black": ParagraphStyle(
            "section_hdr_black", fontName=F_SEGOE_BOLD, fontSize=12,
            textColor=BLACK, leading=15, spaceBefore=6, spaceAfter=2
        ),
        "justify": ParagraphStyle(
            "justify", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=15, alignment=TA_JUSTIFY, spaceAfter=4
        ),
        "disc_item": ParagraphStyle(
            "disc_item", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=15, alignment=TA_JUSTIFY, leftIndent=12, spaceAfter=3
        ),
        "disc_item_flush": ParagraphStyle(
            "disc_item_flush", fontName=F_CALI, fontSize=11,
            textColor=BLACK, leading=15, alignment=TA_JUSTIFY, leftIndent=0, spaceAfter=3
        ),
        "sign_approval": ParagraphStyle(
            "sign_approval", fontName=F_SEGOE_BOLD, fontSize=12.2,
            textColor=C_APPROVAL, leading=15, spaceBefore=2, spaceAfter=2
        ),
        "sign_name": ParagraphStyle(
            "sign_name", fontName=F_CALI_BOLD, fontSize=10,
            textColor=BLACK, alignment=TA_CENTER, leading=12
        ),
        "sign_role": ParagraphStyle(
            "sign_role", fontName=F_CALI_BOLD, fontSize=10,
            textColor=BLACK, alignment=TA_CENTER, leading=12
        ),
    }


def _img_b64(b64: str, width: float, height: Optional[float] = None) -> Image:
    data = hla_assets.get_image_bytes(b64)
    return Image(io.BytesIO(data), width=width, height=height)


def _strip_prefix(allele: str) -> str:
    """'A*02:11:01' â '02:11:01'; returns 'â' if falsy."""
    if not allele:
        return "\u2014"
    m = re.match(r"[A-Za-z0-9]+\*(.+)", allele)
    return m.group(1) if m else allele


def _merged_drb345(hla: dict) -> list:
    """Return [a1, a2] merging DRB3/DRB4/DRB5 into the shared "DRB3/4/5" column.

    Each haplotype's DRB1 allele group determines which of DRB3/DRB4/DRB5 rides
    with it, so a heterozygous person can carry one gene on one haplotype and a
    *different* one on the other (e.g. DRB3 at position 1, DRB5 at position 2).
    The two allele positions are therefore picked independently rather than
    returning whichever single gene's pair is found first -- that earlier
    approach silently dropped the second haplotype's value whenever the two
    genes differed. The allele value keeps its locus prefix (e.g.
    "DRB5*01:01:01") since the shared column header alone can't say which of
    the three it is.
    """
    result = [None, None]
    for i in range(2):
        for k in ("DRB3", "DRB4", "DRB5"):
            v = hla.get(k)
            if v and len(v) > i and v[i] and str(v[i]).strip() not in ("", "-"):
                result[i] = v[i]
                break
    return result


def _split_drb345(hla: dict) -> dict:
    """Route DRB3/4/5 alleles to correct sub-key for separate column display.

    The manual form stores all three under the 'DRB3' slot with an explicit
    prefix (e.g. 'DRB5*01:01:01'). Bulk imports store under the correct key
    already. Parse the allele prefix so the value always lands in the right
    column ('DRB3', 'DRB4', or 'DRB5') regardless of where it was stored.
    """
    out: dict = {}
    for k in ("DRB3", "DRB4", "DRB5"):
        v = hla.get(k)
        if not v or not any(x for x in v if x and str(x).strip()):
            continue
        a1 = next((x for x in v if x and str(x).strip()), "")
        m = re.match(r"(DRB[345])\*", str(a1).strip(), re.IGNORECASE)
        dest = m.group(1).upper() if m else k
        out[dest] = v
    return out


def _clean_display(val) -> str:
    """Render layer: replace empty / N/A / any value containing 'Insufficient Data' with em-dash.
    'Insufficient Data' is a substring match (mirrors /insufficient data/i.test(val)).
    N/A is a whole-string match only."""
    s = str(val).strip() if val else ""
    if not s:
        return "\u2014"
    if re.sub(r"\s+", "", s).lower() == "insufficientdata":
        return "\u2014"
    if re.search(r"insufficient\s*data", s, re.I):
        return "\u2014"
    return s


def _normalize_hla_alleles(text: str) -> str:
    """Normalize HLA allele nomenclature in remarks/comments.
    Handles: hladpb1 â HLA-DPB1, Hla-dpb1 â HLA-DPB1, hla-dpb1 â HLA-DPB1, etc.
    Covers: A, B, C, DRA, DRB1-9, DQA1, DQB1, DPA1, DPB1"""
    if not text:
        return text
    
    hla_genes = r"(?:DRA|DRB\d|DQA1|DQB1|DPA1|DPB1|A|B|C)(?:\*[0-9:]+)?"
    
    def capitalize_hla(match):
        full_match = match.group(0)
        m = re.search(r"hla\s*-?\s*(" + hla_genes + r")", full_match, re.IGNORECASE)
        if m:
            gene_and_allele = m.group(1).upper()
            return f"HLA-{gene_and_allele}"
        return full_match
    
    result = re.sub(
        r"\bhla\s*-?\s*(" + hla_genes + r")",
        lambda m: f"HLA-{m.group(1).upper()}",
        text,
        flags=re.IGNORECASE
    )
    
    return result


def _auto_relation_from_gender(rel: str, gender_age: str) -> str:
    r = (rel or "").strip()
    if r and r.upper() not in ("NA", "N/A", "SPOUSE") and r != MISSING:
        return r
    g = (gender_age or "").split("/")[0].strip().lower()
    if g.startswith("f"):
        return "Wife"
    if g.startswith("m"):
        return "Husband"
    return r


def _format_relationship(rel: str, other_name: str) -> str:
    """Return 'Rel of Other Name'. Skips when rel is empty/NA or already contains 'of'."""
    r = (rel or "").strip()
    if not r or r.upper() in ("NA", "N/A") or r == "\u2014":
        return r
    if " of " in r.lower():
        return _title_case(r)
    name = (other_name or "").strip()
    if not name:
        return _title_case(r)
    return f"{_title_case(r)} of {_title_case(name, is_name=True)}"


_GENDER_MAP = {"m": "Male", "f": "Female", "male": "Male", "female": "Female",
               "t": "Transgender", "transgender": "Transgender", "o": "Other", "other": "Other"}


def _expand_gender(text: str) -> str:
    if not text:
        return text
    return re.sub(r"\b([A-Za-z]+)\b",
                  lambda m: _GENDER_MAP.get(m.group(1).lower(), m.group(1)),
                  text)


def _normalize_age(gender_age: str) -> str:
    """Reformat the age portion of a combined 'Gender / Age' string.
    Rule: if years present â keep years only, drop months and days.
          if months only   â keep months only, drop days.
    Examples: '14 Years 24 D / Male'       â '14 Years / Male'
              '2 Years 3 Months / Female'  â '2 Years / Female'
              '3 Months 5 Days / Male'     â '3 Months / Male'
              '33Y/Female'                 â '33 Years/Female'
    """
    if not gender_age:
        return gender_age
    _DAY = r'(?:\s*\d+\s*[Dd](?:ays?)?)?'
    _PAT = (r'(\d+)\s*[Yy](?:ears?)?(?:\s*(\d+)\s*[Mm](?:onths?)?)?' + _DAY +
            r'|(\d+)\s*[Mm](?:onths?)?' + _DAY +
            r'|(?<![/\w])(\d+)(?![/\w])')
    def _yr(n):  return f"{n} {'Year' if n == 1 else 'Years'}"
    def _mo(n):  return f"{n} {'Month' if n == 1 else 'Months'}"
    def _repl(m):
        y, mo_with_y, mo_only, plain = m.group(1), m.group(2), m.group(3), m.group(4)
        if y:
            base  = int(y)
            extra = int(mo_with_y) if mo_with_y else 0
            years = base + extra // 12
            if years > 0:
                return _yr(years)
            return _mo(extra) if extra else _yr(0)
        if mo_only:
            months = int(mo_only)
            return _yr(months // 12) if months >= 12 else _mo(months)
        return _yr(int(plain))
    return _expand_gender(re.sub(_PAT, _repl, gender_age))


def _fit_one_line(text: str, avail_pts: float, base_style: ParagraphStyle,
                  min_size: float = 6.5, max_lines: int = 2) -> Paragraph:
    """Render *text* at full font, wrapping onto up to *max_lines* lines and
    truncating with an ellipsis if it still doesn't fit.

    Used for free-text demography values such as a lengthy Hospital/Clinic name.
    The row height must stay bounded/predictable regardless of how long the
    value is: several report layouts follow this demography table with a
    KeepTogether(title + results table) block, and an unbounded number of
    wrapped lines here can eat into the remaining space on the page enough
    that the whole KeepTogether block gets pushed onto a fresh page, leaving
    most of the current page blank.

    (*min_size* is retained for call-site compatibility; text is no longer
    shrunk to a smaller font, only wrapped/truncated.)
    """
    s = (text or "").strip()
    if not s:
        return Paragraph("", base_style)

    font_name, font_size = base_style.fontName, base_style.fontSize

    def _w(t):
        return pdfmetrics.stringWidth(t, font_name, font_size)

    words = s.split()
    lines = []
    i = 0
    while i < len(words) and len(lines) < max_lines:
        line = words[i]
        i += 1
        while i < len(words) and _w(line + " " + words[i]) <= avail_pts:
            line += " " + words[i]
            i += 1
        lines.append(line)

    if i < len(words):
        last = (lines[-1] + " " + " ".join(words[i:])).strip()
        while last and _w(last + "…") > avail_pts:
            last = last[:-1].rstrip()
        lines[-1] = (last + "…") if last else "…"

    return Paragraph("<br/>".join(lines), base_style)


def _count_wrap_lines(text: str, avail_pts: float, font_name: str, font_size: float) -> int:
    """Count the lines *text* needs when greedily word-wrapped to avail_pts
    (same algorithm as _fit_one_line, without the truncation)."""
    s = (text or "").strip()
    if not s:
        return 0

    def _w(t):
        return pdfmetrics.stringWidth(t, font_name, font_size)

    words = s.split()
    lines = 0
    i = 0
    while i < len(words):
        line = words[i]
        i += 1
        while i < len(words) and _w(line + " " + words[i]) <= avail_pts:
            line += " " + words[i]
            i += 1
        lines += 1
    return lines


def _min_width_for_lines(text: str, max_lines: int, font_name: str, font_size: float,
                          hi: float = 400.0) -> float:
    """Smallest width at which greedily wrapping *text* fits within *max_lines* lines."""
    if not (text or "").strip():
        return 0.0
    if _count_wrap_lines(text, hi, font_name, font_size) > max_lines:
        return hi
    lo = 1.0
    while hi - lo > 1.0:
        mid = (lo + hi) / 2
        if _count_wrap_lines(text, mid, font_name, font_size) <= max_lines:
            hi = mid
        else:
            lo = mid
    return hi


def _demography_col_widths(patient: dict, donor: dict, nabl: bool = False, extra_w: float = 0.0) -> list:
    """Compute the 7 column widths for the patient/donor demography table.

    Layout: [lbl_L, colon_L, val_L, GAP, lbl_R, colon_R, val_R].  The patient
    value column (val_L â Hospital/Clinic, names) and the donor value column
    (val_R) share a fixed horizontal budget.  Donor values are usually short
    (dates, 'NA', 'Male / 41 Years'), leaving the donor column half-empty, so
    val_R is sized to just fit its widest entry and *all* the leftover space is
    handed to val_L â letting a long Hospital/Clinic name render at full font
    instead of being shrunk.  When a donor value (e.g. a long donor name) is
    itself wide, the split shifts back the other way automatically.
    """
    cw = CONTENT_W
    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    f0, f1, f3, f4, f5 = 0.176, 0.016, 0.012, 0.196, 0.016
    gap_w = _NABL_GAP_LOGO_W if nabl else (f3 * cw)
    fixed = (f0 + f1 + f4 + f5) * cw + gap_w
    pool = cw - fixed + extra_w            # shared by val_L (col2) + val_R (col6)

    def _w(s):
        return pdfmetrics.stringWidth(s or "", F_BOLD, 10)

    _donor_name_display = _title_case(_clean_display(donor.get("name", "")), is_name=True)
    donor_name_w = _w(_donor_name_display)
    donor_vals = [
        donor_name_w,
        _w(_normalize_age(donor.get("gender_age", ""))),
        _w(_clean_display(donor.get("pin", "")) or "NA"),
        _w(_clean_display(donor.get("sample_number", "")) or "NA"),
        _w(_clean_display(donor.get("receipt_date", ""))),
        _w(_clean_display(donor.get("report_date", ""))),
    ]
    need6 = max(donor_vals) + 8
    col6 = max(58.0, min(need6, 280.0))
    col2 = pool - col6
    MIN2 = 120.0
    if col2 < MIN2:
        col2, col6 = MIN2, pool - MIN2
    return [f0 * cw, f1 * cw, col2, gap_w, f4 * cw, f5 * cw, col6]


def _demography_col_widths_wide_name(patient: dict, donor: dict, nabl: bool = False,
                                      max_lines: int = 2, max_extra_w: float = 20 * mm,
                                      min_extra_w: float = 0.0, step: float = 1 * mm) -> tuple:
    """Fallback for `_demography_col_widths`, used only when the patient name
    would otherwise wrap onto 3+ lines in the demography table's value column.

    `_demography_col_widths` sizes the donor value column (val_R) to fit the
    donor's widest entry -- including the donor name -- on a *single* line,
    handing everything else to the patient value column (val_L). When the
    donor name is itself long, that single-line requirement can eat most of
    the shared width budget, leaving val_L too narrow for a long patient name
    even though the donor name would happily wrap onto 2 lines instead.

    Here the donor name is allowed to wrap up to *max_lines* lines too (never
    wider than its own single-line width, so this never *shrinks* val_R
    relative to the default), freeing width for val_L. If that alone still
    isn't enough, the table is widened by up to *max_extra_w* (split across
    both page margins by the caller via Indenter).

    Returns (col_widths, extra_w).
    """
    cw = CONTENT_W
    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    f0, f1, f3, f4, f5 = 0.176, 0.016, 0.012, 0.196, 0.016
    gap_w = _NABL_GAP_LOGO_W if nabl else (f3 * cw)
    fixed = (f0 + f1 + f4 + f5) * cw + gap_w
    MIN2 = 120.0
    PAD = 8.0        # matches the +8 padding allowance used in _demography_col_widths
    VAL_PAD = 6.0     # LEFTPADDING(4) + RIGHTPADDING(2) applied to the value columns

    def _w(s):
        return pdfmetrics.stringWidth(s or "", F_BOLD, 10)

    donor_name = _title_case(_clean_display(donor.get("name", "")), is_name=True)
    other_vals = [
        _w(_normalize_age(donor.get("gender_age", ""))),
        _w(_clean_display(donor.get("pin", "")) or "NA"),
        _w(_clean_display(donor.get("sample_number", "")) or "NA"),
        _w(_clean_display(donor.get("receipt_date", ""))),
        _w(_clean_display(donor.get("report_date", ""))),
    ]
    other_max = max(other_vals) + PAD if other_vals else 0.0
    donor_1line_w = _w(donor_name) + PAD
    donor_2line_w = _min_width_for_lines(donor_name, max_lines, F_BOLD, 10) + PAD
    need6 = max(other_max, min(donor_1line_w, donor_2line_w))
    col6 = max(58.0, min(need6, 280.0))

    patient_name = _title_case(_clean_display(patient.get("name", "")), is_name=True)

    extra_w = min_extra_w
    while True:
        pool = cw - fixed + extra_w
        col2 = max(MIN2, pool - col6)
        lines = _count_wrap_lines(patient_name, col2 - VAL_PAD, F_BOLD, 10)
        if lines <= max_lines or extra_w >= max_extra_w:
            break
        extra_w += step
    pool = cw - fixed + extra_w
    col2 = max(MIN2, pool - col6)
    return [f0 * cw, f1 * cw, col2, gap_w, f4 * cw, f5 * cw, col6], extra_w


def _append_match_pct(match_str: str) -> str:
    """Append (X%) to 'N of M' match strings when no % is already present."""
    if not match_str or "%" in match_str:
        return match_str
    m = re.search(r'(\d+)\s+of\s+(\d+)', match_str, re.I)
    if m:
        x, y = int(m.group(1)), int(m.group(2))
        pct = round(x / y * 100) if y else 0
        return f"{match_str} ({pct}%)"
    return match_str


def _underline_match_score(match_str: str) -> str:
    """Underline the score numerator in an 'N of M' match string for PDF markup."""
    if not match_str:
        return match_str
    return re.sub(r'(\d+\s+of\s+\d+)', r'<u>\1</u>', match_str, count=1)


def _capitalize_initials(name: str) -> str:
    """Capitalize standalone single-letter initials within a name string.

    Handles patterns like:
      'Mrs Abirami s'   â 'Mrs Abirami S'
      'Mr Koushik a.m'  â 'Mr Koushik A.M'
    Single lowercase letters that are surrounded by word boundaries
    (spaces, dots, start/end) are uppercased.
    """
    return re.sub(r'\b([a-z])\b', lambda m: m.group(0).upper(), name)


_DEGREE_MAP = {
    "mbbs": "MBBS", "md": "MD", "ms": "MS", "dm": "DM",
    "dnb": "DNB", "phd": "PhD", "dgo": "DGO", "frcs": "FRCS", "mrcp": "MRCP",
}
_ABBREV_SET = {"edta", "dna", "rna", "pcr", "bmt", "hla", "rpl", "rif", "nips", "poc", "ngs", "wbc", "rbc", "idd",
               "esic", "aiims", "kims", "ivf", "iui", "icsi", "imsi", "na",
               # Referring-centre acronyms. LIS values arrive ALL-CAPS, so casing
               # alone cannot mark them as acronyms - add new ones here.
               "seait"}
_PREFIX_MAP_TC = {"mr": "Mr", "mrs": "Mrs", "ms": "Ms", "master": "Master", "dr": "Dr"}
# Common no-vowel words that are ordinary English/legal terms, not abbreviations
# (e.g. "Pvt Ltd" in a clinic name) -- exempt from the no-vowel uppercase rule.
_NO_VOWEL_NOT_ABBREV = {"pvt", "ltd"}
# Connector words rendered lowercase even though they'd otherwise match the
# no-vowel uppercase rule (e.g. "9M Fertility by Ankura Hospital").
_LOWERCASE_CONNECTORS = {"by"}


# Names (lower-cased) of patients/donors in a research-sample report; these are
# rendered in ALL CAPS instead of title case. Set per report in generate_pdf().
_RESEARCH_NAMES: set = set()


def _title_case(text: str, is_name: bool = False) -> str:
    """Render-layer smart title case for names, degrees, and specimen types.

    When `is_name` is True (patient/donor names, hospital/clinic names), an
    ALL-CAPS word is NOT preserved as-is â it falls through to the other rules,
    so a hospital/clinic typed in full caps renders in title case. Patient/donor
    names are the exception: generate_pdf() registers names typed fully in caps
    (and all names of research samples) in _RESEARCH_NAMES, and those render in
    ALL CAPS (e.g. "ILCRPRE" -> "ILCRPRE", "Mr. ilcrpre" -> "Mr. ILCRPRE"),
    while genuine acronyms (no vowels, e.g. "KMCH") still render upper-case via
    rule 6b and known abbreviations (e.g. "HLA") still render upper-case via
    rule 6a / the degree map.

    Rules (applied per token, where tokens split on whitespace and commas):
    - Already ALL-CAPS words of length > 1 are preserved as-is (e.g. HLA, NGS),
      unless `is_name` is True.
    - Known degrees (mbbs, md, ms, dm, dnb, phd, dgo, frcs, mrcp) â fixed uppercase/mixed form.
    - Known abbreviations (edta, bmt, hla, rpl, rif, etc.) â always uppercase.
    - Short forms enclosed in parentheses â always uppercase (e.g. (hbii) â (HBII)).
    - Period-concatenated tokens like Dr.S.k.gupta â split at dots, process each segment:
        Â· first segment checked as prefix (Dr â Dr)
        Â· middle single-letter segments â uppercase initial
        Â· last multi-letter segment â title-cased name
    - Known prefixes at word boundaries (Mr/Mrs/Ms/Master/Dr) â canonical casing.
    - All other words â first letter upper, rest lower.
    """
    if not text or text == "\u2014":
        return text

    if _RESEARCH_NAMES:
        _m = re.match(r"^((?:mr|mrs|ms|miss|master|dr)\.?\s+)?(.*)$", text.strip(), re.I)
        if _m and _m.group(2).strip().lower() in _RESEARCH_NAMES:
            _pre = _title_case(_m.group(1).strip()) + " " if _m.group(1) else ""
            return _pre + _m.group(2).strip().upper()

    def _process_token(token: str) -> str:
        if not token:
            return token

        paren_m = re.search(r'\(([^)]+)\)$', token)
        if paren_m:
            base  = token[:paren_m.start()]
            paren = '(' + paren_m.group(1).upper() + ')'
        else:
            base  = token
            paren = ''

        if not base:
            return paren

        result = _process_base(base)
        return result + paren

    def _process_base(token: str) -> str:
        """Apply capitalization rules to a bare token (no parenthesised suffix).

        Rules (in priority order):
        1. Already all-uppercase (length > 1) â preserve (e.g. HLA, EDTA typed in caps).
        2. Known degrees â fixed mixed-case form (e.g. PhD, MBBS).
        3. Period-concatenated initials/tokens â split and process each segment.
        4. Single-letter alpha â uppercase (standalone initial like "r" in "Ramya r").
        5. Known name prefix (Dr, Mr, Mrs, Ms, Master) â canonical casing.
        6. Short word (â¤4 chars, alpha-only, no vowels) â uppercase abbreviation.
        7. Short word (â¤4 chars, alpha-only) â uppercase (catches BMT, CKD, HD, IDD, etc.).
        8. Default â title-case.
        """
        # Peel off bracketing/quoting punctuation first, so an opening bracket
        # does not swallow the rule that should apply to the word itself
        # ("(SOUTH" -> "(South", not "(south").
        _lead  = re.match(r'^[(\[\{"\']+', token)
        _trail = re.search(r'[)\]\}"\']+$', token)
        lead   = _lead.group(0) if _lead else ""
        trail  = _trail.group(0) if _trail else ""
        if lead or trail:
            core = token[len(lead):len(token) - len(trail)] if trail else token[len(lead):]
            if core:
                return lead + _process_base(core) + trail

        has_digit = any(c.isdigit() for c in token)
        if (len(token) > 1 and token == token.upper() and (not is_name or has_digit)
                and any(c.isalpha() for c in token) and token.isalnum()):
            if token.lower() in _DEGREE_MAP:
                return _DEGREE_MAP[token.lower()] + "."
            return token
        lower = token.lower()
        if lower in _LOWERCASE_CONNECTORS:
            return lower
        _pfx = lower.rstrip(".")
        if _pfx in _PREFIX_MAP_TC and lower in (_pfx, _pfx + "."):
            return _PREFIX_MAP_TC[_pfx] + ("." if token.endswith(".") else "")
        if lower in _DEGREE_MAP:
            return _DEGREE_MAP[lower] + "."
        if "." in token:
            _no_dots = token.replace(".", "").lower()
            if _no_dots in _DEGREE_MAP:
                return _DEGREE_MAP[_no_dots] + "."
            has_trailing_dot = token.endswith(".")
            parts = [p for p in token.split(".") if p]
            if not parts:
                return token
            result_parts = []
            for i, part in enumerate(parts):
                p_lower = part.lower()
                if i == 0 and p_lower in _PREFIX_MAP_TC:
                    result_parts.append(_PREFIX_MAP_TC[p_lower])
                elif len(part) == 1:
                    result_parts.append(part.upper())
                elif p_lower in _DEGREE_MAP:
                    result_parts.append(_DEGREE_MAP[p_lower])
                elif p_lower in _ABBREV_SET:
                    result_parts.append(part.upper())
                elif part.isalpha() and not any(c in "aeiou" for c in p_lower):
                    result_parts.append(part.upper())
                else:
                    result_parts.append(part[0].upper() + part[1:].lower())
            if result_parts[0] in _PREFIX_MAP_TC.values():
                rest = ".".join(result_parts[1:])
                return result_parts[0] + "." + rest if rest else result_parts[0]
            joined = ".".join(result_parts)
            return joined + "." if has_trailing_dot else joined
        if len(token) == 1 and token.isalpha():
            return token.upper()
        if lower in _ABBREV_SET:
            return token.upper()
        if (token.isalpha() and not any(c in "aeiou" for c in lower)
                and lower not in _NO_VOWEL_NOT_ABBREV):
            return token.upper()
        return token[0].upper() + token[1:].lower()

    parts = re.split(r"(\s+|,)", text)
    result = "".join(_process_token(p) if not re.match(r"^(\s+|,)$", p) else p for p in parts)
    result = re.sub(r'(?<!\w)(Mr|Mrs|Ms|Miss|Master|Dr|Prof)\.?\s+(?=[A-Za-z])', r'\1. ', result)
    result = re.sub(r'(?<!\w)(Mr|Mrs|Ms|Miss|Master|Dr|Prof)\.?\s+(?=\d)', r'\1. ', result)
    return result


def _norm_referred_by(val) -> str:
    """Normalize a referring-doctor name for display.

    Values pulled from the LIS API arrive ALL-CAPS and often carry stray inner
    or trailing spaces (e.g. "KARISHMA  DAFLE "). Collapse the whitespace and
    title-case as a person name, so an all-caps name renders "Karishma Dafle"
    while genuine acronyms (KMCH) and prefixes (DR. -> Dr.) keep their form.
    """
    s = re.sub(r"\s+", " ", str(val or "")).strip()
    if not s:
        return ""
    out = _title_case(s, is_name=True)
    # "DR.SURESH KUMAR" title-cases to "Dr.Suresh Kumar"; space the prefix off
    # the name, but leave run-together initials ("Dr. S.K.Gupta") alone.
    return re.sub(r"^(Dr|Mr|Mrs|Ms|Prof)\.(?=[A-Za-z]{2})", r"\1. ", out)


_nabl_seal_bytes_cache: bytes | None = None

def _get_nabl_seal_bytes() -> bytes:
    """Return NABL seal bytes with white background replaced by the table cell grey (C_INFO_BG).
    Result is cached so pixel processing only runs once per process.
    """
    global _nabl_seal_bytes_cache
    if _nabl_seal_bytes_cache is not None:
        return _nabl_seal_bytes_cache
    import numpy as np
    from PIL import Image as PILImage
    raw = hla_assets.get_image_bytes(hla_assets.NABL_SEAL_DEMOG_B64)
    img = PILImage.open(io.BytesIO(raw)).convert("RGB")
    data = np.array(img, dtype=np.uint8)
    bg_rgb = [int(round(c * 255)) for c in (C_INFO_BG.red, C_INFO_BG.green, C_INFO_BG.blue)]
    mask = (data[:, :, 0] > 240) & (data[:, :, 1] > 240) & (data[:, :, 2] > 240)
    data[mask] = bg_rgb
    buf = io.BytesIO()
    PILImage.fromarray(data, "RGB").save(buf, format="JPEG", quality=95)
    _nabl_seal_bytes_cache = buf.getvalue()
    return _nabl_seal_bytes_cache


_NABL_GAP_LOGO_W = 21 * mm + 3 * mm

# NABL seal position in the letterhead header (NABL crossmatch / SAB reports).
_LH_SEAL_W, _LH_SEAL_H = 32.0, 38.0
_LH_SEAL_X, _LH_SEAL_TOP = 230.0, 20.0
_lh_seal_bytes_cache = None


def _get_letterhead_seal_bytes() -> bytes:
    """NABL seal with its light-grey background cleaned to white, for the letterhead header."""
    global _lh_seal_bytes_cache
    if _lh_seal_bytes_cache is None:
        import numpy as np
        from PIL import Image as PILImage
        img = PILImage.open(io.BytesIO(
            hla_assets.get_image_bytes(hla_assets.NABL_SEAL_DEMOG_B64))).convert("RGB")
        data = np.array(img, dtype=np.uint8)
        data[data.min(axis=2) > 200] = 255
        buf = io.BytesIO()
        PILImage.fromarray(data, "RGB").save(buf, format="JPEG", quality=95)
        _lh_seal_bytes_cache = buf.getvalue()
    return _lh_seal_bytes_cache


def _qr_reserve(report_type: str) -> float:
    """Height of the blank strip kept above the footer for the external QR overlay.

    HLA (NGS with Photo), Transplant Donor, and 11-Loci reports can carry long
    remarks between the patient and donor locus tables â the 11-Loci/Transplant
    Donor table is also wider (DRB3/4/5, DQA1, DPA1 columns), so its header
    wraps to two lines and uses more vertical space than the base 6-locus
    table. To keep both tables (and their remarks) on one page they are
    allowed to reclaim half of this strip; the page number and the
    content-frame bottom both move down with the reduced reservation so
    nothing overlaps.
    """
    return (QR_ZONE / 2 if report_type in ("ngs_photo", "transplant_donor", "loci11",
                                            "loci11_photo", "loci11_photo_v2",
                                            "single_luminex", "single_hla_photo",
                                            "couple_analysis", "kir_genotyping_v2")
            else QR_ZONE)


class _HFCanvas:
    """Draws header image (or text) and footer image on every page."""

    def __init__(self, case: dict, title: str, banner_h: float, footer_h: float, total_pages: int = 1,
                 repeat_info: bool = False, repeat_top_offset: float = 0):
        self.case              = case
        self.title             = title
        self.banner_h          = banner_h
        self.footer_h          = footer_h
        self.total_pages       = total_pages
        self.repeat_info       = repeat_info
        self.repeat_top_offset = repeat_top_offset

    def __call__(self, canvas, doc):
        canvas.saveState()
        nabl      = self.case.get("nabl", True)
        with_logo = self.case.get("with_logo", True)

        if with_logo:
            _rtype = self.case.get("report_type", "")
            _nabl_in_header = nabl and _rtype in (
                "cdc_crossmatch", "dsa_crossmatch", "flow_crossmatch",
                "sab_class1", "sab_class2")
            # Full-page Report Sheet letterhead (header, background, footer). This
            # canvas runs after the page content, so it is placed behind it.
            # banner_h / footer_h still come from the old header/footer images, so
            # the content margins are unchanged.
            letterhead.draw_behind(canvas, PAGE_W, PAGE_H)
            if _nabl_in_header:
                # NABL seal in the header gap between the logo and the address.
                canvas.drawImage(
                    ImageReader(io.BytesIO(_get_letterhead_seal_bytes())),
                    _LH_SEAL_X, PAGE_H - _LH_SEAL_TOP - _LH_SEAL_H,
                    width=_LH_SEAL_W, height=_LH_SEAL_H,
                    preserveAspectRatio=True, mask="auto"
                )
        _page_num_y = MARGIN_B + self.footer_h + _qr_reserve(
            self.case.get("report_type", "")) - 3 * mm
        canvas.setFont(_f("Calibri", "Helvetica"), 9)
        canvas.setFillColor(BLACK)
        canvas.drawRightString(
            PAGE_W - MARGIN_R,
            _page_num_y,
            f"Page {doc.page} of {self.total_pages}"
        )

        if self.repeat_info:
            info_t = _sab_info_table(self.case)
            _w, _h = info_t.wrapOn(canvas, CONTENT_W, PAGE_H)
            info_t.drawOn(canvas, MARGIN_L,
                          PAGE_H - self.repeat_top_offset - _h)

        canvas.restoreState()


def _ngs_section_bar(text: str, S: dict) -> Table:
    """Dark-blue full-width bar with white text â 'Patient: Name'."""
    p = Paragraph(text, S["section_bar"])
    t = Table([[p]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_SECTION_BAR),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
    ]))
    return t



def _ngs_info_table(person: dict, S: dict, is_donor: bool = False, patient_name: str = "",
                    compact: bool = False, nabl: bool = False,
                    show_relationship: bool = False) -> Table:
    pf = "Donor" if is_donor else "Patient"
    cw = CONTENT_W

    show_nabl = nabl and not is_donor
    _LOGO_W = 21 * mm
    _LOGO_COL_W = _LOGO_W + 3 * mm

    if show_nabl:
        rem = cw - _LOGO_COL_W
        col_w = [rem * 0.182, rem * 0.025, rem * 0.330, _LOGO_COL_W,
                 rem * 0.237, rem * 0.025, rem * 0.201]
    else:
        col_w = [cw * 0.220, cw * 0.025, cw * 0.329, cw * 0.220, cw * 0.025, cw * 0.181]

    def L(text): return Paragraph(f"<b>{text}</b>", S["lbl"])
    def C():     return Paragraph("<b>:</b>", S["lbl"])
    def V(text): return Paragraph(_title_case(_clean_display(text)), S["val"])
    def VN(text): return Paragraph(_title_case(_clean_display(text), is_name=True), S["val"])
    def R(text): return Paragraph(_clean_display(text), S["val"])
    def E():     return Paragraph("", S["lbl"])

    def V_name(text):
        display = _title_case(_clean_display(text), is_name=True)
        return Paragraph(display, S["val"])

    left_rows = [
        [L(f"{pf} name"), C(), V_name(person.get("name", ""))],
        [L("Gender / Age"), C(), V(_normalize_age(person.get("gender_age", "")))],
        [L("Hospital MR No"), C(), R(person.get("hospital_mr_no", "") or "NA")],
    ]

    if not is_donor:
        left_rows.append([L("Diagnosis"), C(), V(person.get("diagnosis") or "NA")])

    left_rows.extend([
        [L("Referred By"), C(), V(_norm_referred_by(person.get("referred_by", "")))],
        [L("Hospital/Clinic"), C(), VN(person.get("hospital_clinic", ""))],
    ])
    hosp_idx     = len(left_rows) - 1
    referred_idx = len(left_rows) - 2

    if is_donor:
        rel_auto = _auto_relation_from_gender(person.get("relationship", ""), person.get("gender_age", ""))
        rel_display = _format_relationship(rel_auto, patient_name)
        left_rows.insert(2, [L("Relationship"), C(), R(rel_display)])
    elif show_relationship:
        rel_val = _auto_relation_from_gender(person.get("relationship", ""), person.get("gender_age", "")) or "NA"
        left_rows.insert(1, [L("Relationship stated/\nClaimed"), C(), V(rel_val)])
        hosp_idx     += 1
        referred_idx += 1

    right_rows = [
        [L("PIN"), C(), R(person.get("pin", ""))],
        [L("Sample Number"), C(), R(person.get("sample_number", ""))],
        [L("Specimen"), C(), V(person.get("specimen") or "Blood - EDTA")],
        [L("Collection Date"), C(), V(person.get("collection_date", ""))],
        [L("Sample receipt date"), C(), V(person.get("receipt_date", ""))],
        [L("Report date"), C(), V(person.get("report_date", ""))],
    ]

    max_r = max(len(left_rows), len(right_rows))
    while len(left_rows)  < max_r: left_rows.append([E(), E(), E()])
    while len(right_rows) < max_r: right_rows.append([E(), E(), E()])

    _vpad = 2 if compact else 4

    if show_nabl:
        raw_nabl = _get_nabl_seal_bytes()
        _LOGO_H = _LOGO_W * (1265 / 1080)
        logo_img = Image(io.BytesIO(raw_nabl), width=_LOGO_W, height=_LOGO_H)
        logo_cell = [logo_img]

        referred_by_val = _clean_display(person.get("referred_by", ""))
        has_referred = referred_by_val not in (MISSING, "", "-")
        logo_row_start = 0 if has_referred else 1
        logo_row_end   = max(logo_row_start, referred_idx - 1)

        rows = []
        for i, (lr, rr) in enumerate(zip(left_rows, right_rows)):
            mid = logo_cell if i == logo_row_start else [E()]
            rows.append(lr + [mid] + rr)

        # When the seal is taller than the rows it spans naturally add up to
        # (e.g. only 3 short rows when Referred By is blank), reportlab pads
        # the LAST spanned row alone to make up the shortfall -- which looked
        # like a stray gap wedged in right above the next label instead of
        # even spacing. Spreading that same shortfall evenly across every
        # spanned row's own padding heads that off before reportlab has to.
        _span_rows = logo_row_end - logo_row_start + 1
        _label_leading = S["lbl"].leading
        _natural_span_h = _span_rows * (_label_leading + 2 * _vpad)
        _shortfall = max(0.0, _LOGO_H - _natural_span_h)
        _span_vpad = _vpad + (_shortfall / _span_rows) / 2 if _shortfall else _vpad

        t = Table(rows, colWidths=col_w)
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING",    (0, 0), (-1, -1), _vpad),
            ("BOTTOMPADDING", (0, 0), (-1, -1), _vpad),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
            ("LEFTPADDING",   (1, 0), (1, -1), 0),
            ("RIGHTPADDING",  (1, 0), (1, -1), 2),
            ("TOPPADDING",    (0, logo_row_start), (2, logo_row_end), _span_vpad),
            ("BOTTOMPADDING", (0, logo_row_start), (2, logo_row_end), _span_vpad),
            ("TOPPADDING",    (4, logo_row_start), (6, logo_row_end), _span_vpad),
            ("BOTTOMPADDING", (4, logo_row_start), (6, logo_row_end), _span_vpad),
            ("SPAN",          (3, logo_row_start), (3, logo_row_end)),
            ("ALIGN",         (3, logo_row_start), (3, logo_row_start), "CENTER"),
            ("VALIGN",        (3, logo_row_start), (3, logo_row_start), "MIDDLE"),
            ("SPAN",          (2, referred_idx), (3, referred_idx)),
            ("SPAN",          (2, hosp_idx), (3, hosp_idx)),
            ("LEFTPADDING",   (3, 0), (3, -1), 0),
            ("RIGHTPADDING",  (3, 0), (3, -1), 0),
            ("TOPPADDING",    (3, 0), (3, -1), 0),
            ("BOTTOMPADDING", (3, 0), (3, -1), 0),
            ("LEFTPADDING",   (5, 0), (5, -1), 0),
            ("RIGHTPADDING",  (5, 0), (5, -1), 2),
            ("LEFTPADDING",   (4, 0), (4, -1), 4),
        ]))
    else:
        rows = [lr + rr for lr, rr in zip(left_rows, right_rows)]
        t = Table(rows, colWidths=col_w)
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING",    (0, 0), (-1, -1), _vpad),
            ("BOTTOMPADDING", (0, 0), (-1, -1), _vpad),
            ("LEFTPADDING",   (0, 0), (-1, -1), 4),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
            ("LEFTPADDING",   (1, 0), (1, -1), 0),
            ("LEFTPADDING",   (4, 0), (4, -1), 0),
            ("RIGHTPADDING",  (1, 0), (1, -1), 2),
            ("RIGHTPADDING",  (4, 0), (4, -1), 2),
            ("LEFTPADDING",   (3, 0), (3, -1), 14),
        ]))
    return t



def _hla_table(person: dict, S: dict, compact: bool = False, separate_drb: bool = False,
               show_extra_loci: bool = False) -> Table:
    LOCI       = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    EXTRA_LOCI = (["DRB3", "DRB4", "DRB5", "DQA1", "DPA1"]
                  if separate_drb else ["DRB345", "DQA1", "DPA1"])
    hla = person.get("hla", {})
    _drb_split = _split_drb345(hla) if separate_drb else {}

    def _val(l):
        if l == "DRB345":
            return _merged_drb345(hla)
        if l in ("DRB3", "DRB4", "DRB5"):
            return _drb_split.get(l, hla.get(l, [None, None]))
        return hla.get(l, [None, None])

    loci = [l for l in LOCI if any(hla.get(l, [None, None]))]
    # Only the dedicated 11-loci report types (loci11/loci11_photo) ever show
    # DRB3/4/5, DQA1 or DPA1 -- the 6-loci templates (single_hla,
    # transplant_donor, ngs_photo, single_rpl, ...) must stay fixed to LOCI
    # even when the person record happens to carry that extra data (e.g. a
    # bulk import that captures all 11 loci regardless of the chosen template).
    if show_extra_loci:
        loci += [l for l in EXTRA_LOCI if any(_val(l))]
    if not loci:
        loci = LOCI

    def _hdr(l): return "HLA DRB3/4/5*" if l == "DRB345" else f"HLA-{l}*"

    F_HDR = S["hla_hdr"].fontName
    F_VAL = S["hla_val"].fontName
    _CELL_PAD = 8

    def _disp(l, v):
        if l == "DRB345":
            return _clean_display(str(v)) if v and str(v).strip() else MISSING
        s = _clean_display(str(v)) if v and str(v).strip() else ""
        return _strip_prefix(s) if s else MISSING

    _min_widths = []
    for l in loci:
        al = _val(l)
        v1 = al[0] if al and al[0] else MISSING
        v2 = al[1] if al and len(al) > 1 and al[1] else MISSING
        _min_widths.append(max(
            pdfmetrics.stringWidth(_hdr(l), F_HDR, 11),
            pdfmetrics.stringWidth(_disp(l, v1), F_VAL, 10),
            pdfmetrics.stringWidth(_disp(l, v2), F_VAL, 10),
        ) + _CELL_PAD)

    lbl_w = CONTENT_W * 0.10
    n = len(loci)
    _natural_w = (CONTENT_W - lbl_w) / n

    col_w = [lbl_w] + [max(_natural_w, w) for w in _min_widths]

    _hdr_texts  = ["LOCUS"] + [_hdr(l) for l in loci]
    _max_hdr_w  = max(pdfmetrics.stringWidth(t, F_HDR, 11) for t in _hdr_texts)
    avail_w     = min(col_w[1:]) - 6
    hdr_size    = 11.0 if _max_hdr_w <= avail_w else max(7.5, 11.0 * avail_w / _max_hdr_w)
    hdr_style   = S["hla_hdr"] if hdr_size >= 11.0 else ParagraphStyle(
        "hla_hdr_fit", parent=S["hla_hdr"], fontSize=hdr_size, leading=hdr_size + 2)

    def HH(t): return Paragraph(t, hdr_style)
    def HV(t): return Paragraph(_clean_display(t), S["hla_val"])
    def HL(t): return Paragraph(t, S["hla_lbl"])

    header = [HH("LOCUS")] + [HH(_hdr(l)) for l in loci]
    r1     = [HV("1")]
    r2     = [HV("2")]
    for l in loci:
        al = _val(l)
        if l == "DRB345":
            r1.append(HV(al[0] if al and al[0] else MISSING))
            r2.append(HV(al[1] if al and len(al) > 1 and al[1] else MISSING))
        else:
            r1.append(HV(_strip_prefix(al[0]) if al and al[0] else MISSING))
            r2.append(HV(_strip_prefix(al[1]) if al and len(al) > 1 and al[1] else MISSING))

    t = Table([header, r1, r2], colWidths=col_w)
    _vpad = 2 if compact else 4
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), C_HLA_HDR),
        ("TEXTCOLOR",     (0, 0), (-1, 0), BLACK),
        ("BACKGROUND",    (0, 1), (-1, 1), C_HLA_ROW),
        ("BACKGROUND",    (0, 2), (-1, 2), C_HLA_ROW),
        ("GRID",          (0, 0), (-1, -1), 0.5, WHITE),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), _vpad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), _vpad),
    ]))
    return t


def _ngs_photo_box(person: dict, is_donor: bool, photo_wh: tuple = None) -> Table:
    """
    Small "PATIENT DETAILS" / "DONOR DETAILS" box (photo + Sample Type +
    Date of Collection) inserted between the info table and the HLA table
    for the loci11_photo report type.
    """
    F_BOLD = _f("Calibri-Bold", "Helvetica-Bold")
    F_REG  = _f("Calibri", "Helvetica")
    label  = "DONOR DETAILS" if is_donor else "PATIENT DETAILS"
    # Merged with the header into one row (no divider) to match the one-page
    # reference layout -- the vertical room this needs is instead reclaimed
    # by running the IMGT/Coverage/Methodology text smaller for this report
    # type (see _methodology_block), so the photo itself can stay a normal,
    # legible size rather than being shrunk to fit.
    _ph_w, _ph_h = photo_wh if photo_wh else (20 * mm, 24 * mm)

    photo_bytes = person.get("photo_bytes")
    if photo_bytes:
        try:
            photo_cell = Image(io.BytesIO(photo_bytes), width=_ph_w, height=_ph_h)
        except Exception:
            photo_cell = Spacer(1, _ph_h)
    else:
        photo_cell = Spacer(1, _ph_h)

    sample_type  = _clean_display(person.get("sample_type") or person.get("specimen") or "EDTA Blood")
    collect_date = _clean_display(person.get("collection_date", ""))

    _hdr_s = ParagraphStyle("pb_hdr", fontName=F_BOLD, fontSize=10, textColor=BLACK, alignment=TA_CENTER)
    _lbl_s = ParagraphStyle("pb_lbl", fontName=F_BOLD, fontSize=9.5, textColor=BLACK, alignment=TA_LEFT)
    _val_s = ParagraphStyle("pb_val", fontName=F_REG,  fontSize=9.5, textColor=BLACK, alignment=TA_LEFT)

    col_w = [34 * mm, 40 * mm]
    rows = [
        [[Paragraph(f"<b>{label}</b>", _hdr_s), Spacer(1, 2), photo_cell], ""],
        [Paragraph("Sample Type:", _lbl_s), Paragraph(sample_type, _val_s)],
        [Paragraph("Date of Collection:", _lbl_s), Paragraph(collect_date, _val_s)],
    ]
    t = Table(rows, colWidths=col_w)
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("SPAN",          (0, 0), (1, 0)),
        ("ALIGN",         (0, 0), (1, 0), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    t.hAlign = "CENTER"
    return t


def _ngs_person_block(person: dict, is_donor: bool, match_str: str, S: dict,
                      patient_name: str = "", force_compact: bool = False,
                      spacing_scale: float = 1.0, extra_inner_gap: float = 0.0,
                      extra_post_hla_gap: float = 0.0, extra_inter_block_gap: float = 0.0,
                      no_compact: bool = False, nabl: bool = False,
                      show_relationship: bool = False, separate_drb: bool = False,
                      with_photo: bool = False, photo_wh: tuple = None,
                      show_extra_loci: bool = False) -> list:
    _raw_remarks = person.get("remarks", "")
    _remarks_display = _clean_display(_raw_remarks) if _raw_remarks else ""
    _remarks_display = _normalize_hla_alleles(_remarks_display) if _remarks_display else ""
    if _remarks_display == MISSING:
        _remarks_display = ""
    if len(_remarks_display) > 600:
        _remarks_display = _remarks_display[:580] + "..."

    _match_display = _clean_display(match_str) if match_str else ""
    if is_donor and _match_display:
        _match_display = re.sub(r'\s*\(\d+%\)', '', _match_display).strip()

    def _is_real(v):
        if not v or v == MISSING: return False
        if str(v).strip().upper() in ["NA", "N/A", "NONE", "NULL", "-"]: return False
        return True

    has_remarks = _is_real(_remarks_display)
    has_match   = _is_real(_match_display)

    long_content = (has_remarks and len(_remarks_display) > 220) or (has_remarks and has_match)

    if no_compact:
        compact_info = False
        if has_remarks or has_match:
            inner_gap       = 1 * mm
            post_hla_spacer = 1 * mm
            inter_block_gap = 3 * mm
        else:
            inner_gap        = 2 * mm
            post_hla_spacer  = 4 * mm
            inter_block_gap  = 3 * mm
    elif long_content or (force_compact and (has_remarks or has_match)):
        inner_gap        = 0.5 * mm
        post_hla_spacer  = 0.5 * mm
        inter_block_gap  = 0.5 * mm
        compact_info     = True
    elif force_compact or has_remarks or has_match:
        inner_gap        = 1 * mm
        post_hla_spacer  = 1 * mm
        inter_block_gap  = 1 * mm
        compact_info     = True
    else:
        inner_gap        = 2 * mm
        post_hla_spacer  = 4 * mm
        inter_block_gap  = 3 * mm
        compact_info     = False

    if spacing_scale != 1.0:
        inner_gap       *= spacing_scale
        post_hla_spacer *= spacing_scale
        inter_block_gap *= spacing_scale
    inner_gap       += extra_inner_gap * mm
    post_hla_spacer += extra_post_hla_gap * mm
    inter_block_gap += extra_inter_block_gap * mm

    if with_photo:
        # The photo box adds a whole extra block of content between the
        # demography table and the locus table, which is what the reference
        # one-page layout budgets for by using tighter demography-table row
        # padding and gaps -- without this the added box pushes the
        # methodology/signature block onto a second page even with no donors.
        compact_info     = True
        inner_gap        = min(inner_gap, 0.75 * mm)
        post_hla_spacer  = min(post_hla_spacer, 0.75 * mm)

    elems = [
        KeepTogether([_ngs_info_table(person, S, is_donor=is_donor, patient_name=patient_name,
                                      compact=compact_info, nabl=nabl,
                                      show_relationship=show_relationship)]),
        Spacer(1, inner_gap),
    ]
    if with_photo:
        elems.append(KeepTogether([_ngs_photo_box(person, is_donor, photo_wh=photo_wh)]))
        elems.append(Spacer(1, inner_gap))

    tail = []
    if has_remarks:
        # Matches the fixed 11pt body size Coverage/Methodology/Typing Status
        # render at everywhere _ngs_person_block is used -- shrinking this to
        # 10pt in the non-transplant (no_compact=False) callers left Remarks
        # visibly smaller than the text right below it for no space-saving
        # reason, since those single-patient layouts already have slack.
        _remarks_size = 11
        tail.append(Paragraph(f"<b>Remarks:</b> {_remarks_display}",
                              ParagraphStyle("remarks_j", parent=S["body_small"],
                                             fontSize=_remarks_size, leading=_remarks_size + 2,
                                             wordWrap='CJK',
                                             alignment=TA_LEFT, spaceAfter=2)))
    if has_match:
        if has_remarks:
            tail.append(Spacer(1, 0.5 * mm))
        tail.append(Paragraph(
            f"<b>Match: {_match_display}</b>",
            ParagraphStyle("ms", fontName=_f("Calibri-Bold","Helvetica-Bold"),
                           fontSize=11, textColor=BLACK, alignment=TA_LEFT,
                           leading=13, spaceBefore=0, spaceAfter=1)
        ))
        tail.append(HRFlowable(width="100%", thickness=0.5, color=BLACK, spaceBefore=1, spaceAfter=1))

    hla_and_tail = [_hla_table(person, S, compact=compact_info, separate_drb=separate_drb,
                               show_extra_loci=show_extra_loci), Spacer(1, post_hla_spacer)] + tail
    elems.append(KeepTogether(hla_and_tail))


    elems.append(Spacer(1, inter_block_gap))
    return elems



def _rpl_couple_table(patient: dict, donor: dict, S: dict, comment_text: str = "") -> Table:
    p_name = patient.get("name", MISSING)
    d_name = donor.get("name",   MISSING)
    cw = CONTENT_W

    _label_w = cw * 0.246
    _data_w  = (cw - _label_w) / 4
    col_w = [_label_w, _data_w, _data_w, _data_w, _data_w]

    def RL(t): return Paragraph(f"<b>{t}</b>", S["rpl_lbl"])
    def RV(t, is_name=False): return Paragraph(_title_case(_clean_display(t), is_name=is_name), S["rpl_val"])
    def RR(t): return Paragraph(_clean_display(t), S["rpl_val"])
    _RAW_LABELS = {"PIN", "Sample Number"}
    _NAME_LABELS = {"Name", "Hospital/Clinic"}
    def RVC(label, val):
        if label in _RAW_LABELS:
            return RR(val)
        return RV(val, is_name=label in _NAME_LABELS)
    def HL(t): return Paragraph(f"<b>{t}</b>", S["rpl_hla_lbl"])
    def HV(t): return Paragraph(_clean_display(t), S["rpl_hla_val"])
    def HDR(t): return Paragraph(f"<b>{t}</b>", S["rpl_hdr_name"])

    data = []
    spans = []


    p_labels = [
        "Name", "Relationship stated/\nClaimed", "Age/Gender",
        "Hospital MR No",
        "Diagnosis", "Referred By", "Hospital/Clinic",
        "PIN", "Sample Number", "Specimen",
        "Collection Date", "Sample receipt date", "Report date",
    ]
    p_vals = [
        patient.get("name", ""), _auto_relation_from_gender(patient.get("relationship", ""), patient.get("gender_age", "")) or "NA",
        _normalize_age(patient.get("gender_age", "")),
        patient.get("hospital_mr_no", "") or "NA",
        patient.get("diagnosis") or "NA",
        _norm_referred_by(patient.get("referred_by", "")), patient.get("hospital_clinic", ""),
        patient.get("pin", ""), patient.get("sample_number", ""),
        patient.get("specimen") or "Blood - EDTA",
        patient.get("collection_date", ""), patient.get("receipt_date", ""),
        patient.get("report_date", ""),
    ]

    d_labels = [
        "Name", "Relationship stated/\nClaimed", "Age/Gender",
        "Hospital MR No",
        "Diagnosis", "Referred By", "Hospital/Clinic",
        "PIN", "Sample Number", "Specimen",
        "Collection Date", "Sample receipt date", "Report date",
    ]
    d_vals = [
        donor.get("name", ""), _auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", "")) or "NA",
        _normalize_age(donor.get("gender_age", "")),
        donor.get("hospital_mr_no", "") or "NA",
        donor.get("diagnosis") or "NA",
        _norm_referred_by(donor.get("referred_by", "")), donor.get("hospital_clinic", ""),
        donor.get("pin", ""), donor.get("sample_number", ""),
        donor.get("specimen") or "Blood - EDTA",
        donor.get("collection_date", ""), donor.get("receipt_date", ""),
        donor.get("report_date", ""),
    ]
    demo_start = 0
    for i in range(len(p_labels)):
        r = demo_start + i
        p_lbl = p_labels[i]
        p_val = p_vals[i]
        d_val = d_vals[i]

        data.append([RL(p_lbl), RVC(p_lbl, p_val), Paragraph("", S["rpl_lbl"]),
                     RVC(p_lbl, d_val), Paragraph("", S["rpl_lbl"])])
        spans += [("SPAN", (1, r), (2, r)), ("SPAN", (3, r), (4, r))]

    hla_start = len(data)

    LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    p_hla = patient.get("hla", {})
    d_hla = donor.get("hla",   {})
    for i, locus in enumerate(LOCI):
        pa = p_hla.get(locus, [None, None])
        da = d_hla.get(locus, [None, None])
        pa1 = _strip_prefix(pa[0]) if pa and pa[0] else MISSING
        pa2 = _strip_prefix(pa[1]) if pa and len(pa) > 1 and pa[1] else MISSING
        da1 = _strip_prefix(da[0]) if da and da[0] else MISSING
        da2 = _strip_prefix(da[1]) if da and len(da) > 1 and da[1] else MISSING
        data.append([HL(f"HLA-{locus}*"), HV(pa1), HV(pa2), HV(da1), HV(da2)])

    if comment_text:
        data.append([Paragraph(comment_text, S["comment"]), "", "", "", ""])
        spans.append(("SPAN", (0, len(data) - 1), (4, len(data) - 1)))

    n_rows = len(data)
    hosp_row_rpl = next(
        (i for i, lbl in enumerate(p_labels) if "Hospital" in lbl), None)
    style_cmds = [
        ("BACKGROUND",    (0, 0), (-1, -1),             WHITE),
        ("TEXTCOLOR",     (0, 0), (-1, 0),              BLACK),
        ("ALIGN",         (0, 0), (-1, 0),              "CENTER"),
        ("GRID",          (0, 0), (-1, -1),             0.5, C_RPL_BORDER),
        ("VALIGN",        (0, 0), (-1, -1),             "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1),             4),
        ("BOTTOMPADDING", (0, 0), (-1, -1),             4),
        ("LEFTPADDING",   (0, 0), (-1, -1),             4),
        ("RIGHTPADDING",  (0, 0), (-1, -1),             4),
        ("ALIGN",         (1, hla_start), (-1, n_rows - 1), "CENTER"),
        ("ALIGN",         (1, 1), (-1, hla_start - 1), "CENTER"),
    ] + spans
    if hosp_row_rpl is not None:
        style_cmds.append(("VALIGN", (0, hosp_row_rpl), (-1, hosp_row_rpl), "TOP"))

    t = Table(data, colWidths=col_w)
    t.setStyle(TableStyle(style_cmds))
    return t


def _rpl_reference_section(rpl_ref: dict, patient: dict, donor: dict, S: dict,
                            include_comment: bool = True) -> list:
    elems = []
    p_name    = patient.get("name", "")
    d_name    = donor.get("name",   "")
    match_str = rpl_ref.get("match_str", "")
    match_pct = rpl_ref.get("match_pct", "")

    if include_comment and (match_str or match_pct):
        bold_match = f"<b>{match_str} ({match_pct})</b>" if match_str else f"<b>{match_pct}</b>"
        comment = (
            f"<b>COMMENT:</b> HLA-A, B, C, DRB1, DQB1 &amp; DPB1 locus typing patterns of the "
            f"above individuals indicate {bold_match} matches at High resolution."
        )
        elems.append(Paragraph(comment, S["comment"]))
        elems.append(Spacer(1, 2 * mm))

    ref_group = [Paragraph("<b>Reference:</b>", S["ref_hdr"])]

    class2_pct = rpl_ref.get("class2_pct", "")
    if match_pct and class2_pct:
        hla_matching_text = f"Overall - {match_pct}<br/>Class-II - {class2_pct}"
    elif match_pct:
        hla_matching_text = f"Overall - {match_pct}"
    else:
        hla_matching_text = MISSING

    ref_data = [
        [
            Paragraph("<b>Names/Code</b>",                                    S["lbl_center"]),
            Paragraph("<b>HLA matching between couples</b>",                  S["lbl_center"]),
            Paragraph("<b>HLA sharing for Recurrent miscarriage/RIF</b>",     S["lbl_center"]),
        ],
        [
            Paragraph(_clean_display(f"{_title_case(_capitalize_initials(p_name), is_name=True)} / {_title_case(_capitalize_initials(d_name), is_name=True)}"), S["rpl_val"]),
            Paragraph(_clean_display(hla_matching_text),      S["rpl_val"]),
            Paragraph(_clean_display(rpl_ref.get("hla_sharing_rif", ">50%")), S["rpl_val"]),
        ],
    ]
    ref_t = Table(ref_data,
                  colWidths=[CONTENT_W * 0.34, CONTENT_W * 0.30, CONTENT_W * 0.36])
    ref_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
        ("TEXTCOLOR",     (0, 0), (-1, -1), BLACK),
        ("GRID",          (0, 0), (-1, -1), 0.5, C_RPL_BORDER),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    ref_group.append(ref_t)

    hla_c_p = rpl_ref.get("hla_c_patient", "")
    hla_c_d = rpl_ref.get("hla_c_donor",   "")
    if hla_c_p or hla_c_d:
        c_data = [
            [Paragraph("<b>Maternal HLA-C Type</b>", S["rpl_lbl_center"]),
             Paragraph("<b>Paternal HLA-C Type</b>",  S["rpl_lbl_center"])],
            [Paragraph(_clean_display(hla_c_p), S["rpl_val"]),
             Paragraph(_clean_display(hla_c_d), S["rpl_val"])],
        ]
        c_t = Table(c_data, colWidths=[CONTENT_W * 0.50, CONTENT_W * 0.50])
        c_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
            ("TEXTCOLOR",     (0, 0), (-1, -1), BLACK),
            ("GRID",          (0, 0), (-1, -1), 0.5, C_RPL_BORDER),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elems.append(KeepTogether(ref_group))
        elems.append(Spacer(1, 8 * mm))
        elems.append(KeepTogether([c_t]))
        return elems

    elems.append(KeepTogether(ref_group))
    return elems


def _methodology_block(case: dict, S: dict, merge: bool = False) -> list:
    """
    IMGT â Remarks: â Coverage (: prefix lines) â Methodology â Typing Status
    Matches the exact format seen in all manual report PDFs.
    NO horizontal rules between sections - only one line before signatures.

    By default returns [KeepTogether(coverage_block), KeepTogether(method_block)]
    as two independent units. Pass merge=True to instead get the *raw*,
    unwrapped flowables (coverage_block + method_block) â callers that need to
    combine this with other content into a single KeepTogether (e.g. so
    Coverage is never orphaned from Methodology/Signatures) must wrap the
    *raw* flowables directly, never nest a KeepTogether inside another one:
    nested KeepTogethers' wrap() always reports a huge sentinel height, which
    makes the outer KeepTogether's fit-check wrongly conclude the content is
    far too big and push it to a fresh page even when it would have fit.
    """
    nabl   = case.get("nabl", True)
    # Immucor (MiniSeq/MIA FORA) and GenDx (Surfseq) ship against different
    # IMGT/HLA database releases, so the fallback (used when the source file
    # doesn't carry its own release value) must follow the same kit split as
    # the methodology text below.
    imgt   = case.get("imgt_release", "") or ("3.62" if nabl else "3.64")
    method = case.get("methodology", "") or (METHODOLOGY_MINISEQ if nabl else METHODOLOGY_SURFSEQ)
    status = case.get("typing_status", "") or "Complete"

    coverage_lines = COVERAGE_LINES
    if case.get("report_type") in ("loci11", "loci11_photo"):
        coverage_lines = COVERAGE_LINES + EXTRA_COVERAGE_LINES_11LOCI
    elif case.get("report_type") == "loci11_photo_v2":
        coverage_lines = COVERAGE_LINES + EXTRA_COVERAGE_LINES_11LOCI_V2

    # loci11_photo shares its page with a patient/donor photo box, so this
    # whole IMGT/Coverage/Methodology/Typing-Status section runs a size
    # smaller here -- reclaiming the space this way (instead of shrinking the
    # photo further) is what keeps the one-page layout without making the
    # photo box look cramped.
    if case.get("report_type") == "loci11_photo":
        _body_s = ParagraphStyle("body_11p", parent=S["body"], fontSize=9.5, leading=11)
        _cov_s  = ParagraphStyle("coverage_11p", parent=S["coverage"], fontSize=9.5, leading=11)
    else:
        _body_s = S["body"]
        _cov_s  = S["coverage"]

    cov_label = Paragraph("<b>Coverage</b>", _body_s)
    cov_lines = Paragraph("<br/>".join(coverage_lines), _cov_s)
    cov_table = Table([[cov_label, cov_lines]], colWidths=[60, CONTENT_W - 60])
    cov_table.hAlign = "LEFT"
    cov_table.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    coverage_block = [Paragraph(f"<b>IMGT/HLA Release</b> {imgt}", _body_s), cov_table]
    if case.get("report_type") == "loci11":
        methodology_para = Paragraph(f"<b>Methodology:</b><br/>{method}", _body_s)
    else:
        # loci11_photo's one-page reference layout runs the label and text on
        # a single line (like the non-11-loci reports) -- the forced break
        # above was budget loci11 didn't have to share with a photo box, and
        # keeping it here was one more thing pushing the methodology/
        # signature block onto a second page.
        methodology_para = Paragraph(f"<b>Methodology:</b>  {method}", _body_s)
    _mgap = 0.5 * mm if case.get("report_type") == "loci11_photo" else 1 * mm
    method_block = [
        Spacer(1, _mgap),
        methodology_para,
        Spacer(1, _mgap),
        HRFlowable(width="100%", thickness=0.5, color=BLACK),
        Spacer(1, _mgap),
        Paragraph(f"<b>Typing Status:</b>  {status}", _body_s),
    ]

    if merge:
        return coverage_block + method_block
    return [KeepTogether(coverage_block), KeepTogether(method_block)]


def _signature_block(signatories: list, S: dict) -> list:
    """
    HR line â 'This report has been reviewed and approved by:'  (SegoeUI-Bold 11.8pt #2C6BAA)
    â signature images + name + role side-by-side directly below (matching reference PDF layout).
    If signatory has seal_b64, the rubber stamp appears below the signature image.
    """
    if not signatories:
        return []

    n        = len(signatories)
    col_each = CONTENT_W / n

    cols = []
    for sig in signatories:
        sign_data = letterhead.white_to_alpha(hla_assets.get_image_bytes(sig["sign_b64"]))
        sign_img  = Image(io.BytesIO(sign_data), width=35 * mm, height=16 * mm)
        cell_rows = [
            [sign_img],
            [Paragraph(sig.get("name",  ""), S["sign_name"])],
            [Paragraph(sig.get("title", ""), S["sign_role"])],
        ]
        seal_b64 = sig.get("seal_b64")
        if seal_b64:
            seal_data = letterhead.white_to_alpha(hla_assets.get_image_bytes(seal_b64))
            _seal_io  = io.BytesIO(seal_data)
            _seal_tmp = Image(_seal_io)
            _sw, _sh  = _seal_tmp.imageWidth, _seal_tmp.imageHeight
            _max      = 50 * mm
            if _sw >= _sh:
                seal_img = Image(io.BytesIO(seal_data), width=_max, height=_max * _sh / _sw)
            else:
                seal_img = Image(io.BytesIO(seal_data), width=_max * _sw / _sh, height=_max)
            cell_rows.append([seal_img])

        inner = Table(cell_rows, colWidths=[col_each])
        inner.setStyle(TableStyle([
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
        ]))
        cols.append(inner)

    outer = Table([cols], colWidths=[col_each] * n)
    outer.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    return [
        Spacer(1, 1 * mm),
        Paragraph("<b>This report has been reviewed and approved by:</b>",
                  S["sign_approval"]),
        outer,
    ]



def _gsheet_link_block(case: dict, S: dict) -> list:
    """Return flowables for the Google Sheet allele-details link (RPL reports only).
    Suppressed if include_gsheet_link is False or no URL is set."""
    if not case.get("include_gsheet_link", True):
        return []
    url = (case.get("patient") or {}).get("gsheet_url", "").strip()
    if not url:
        return []
    F_CALI = _f("Calibri", "Helvetica")
    link_style = ParagraphStyle(
        "gsheet_link", fontName=F_CALI, fontSize=11,
        textColor=colors.HexColor("#1e293b"), leading=14,
        spaceAfter=2, spaceBefore=2,
    )
    para = Paragraph(
        f'<font color="#1e293b">For more allele details </font><link href="{url}" color="#1F497D"><u>click here</u></link>',
        link_style,
    )
    return [Spacer(1, 2 * mm), para, Spacer(1, 2 * mm)]


def _build_ngs_single(case: dict, S: dict) -> list:
    """
    single_hla â title + patient block + methodology + signatures.

    Strategy:
    - Patient block: wrapped in KeepTogether to prevent splitting
    - Signatures: NOT wrapped in KeepTogether â single_hla must always be 1 page,
      and KeepTogether was pushing signatures to page 2 even when space was available.
      The signature outer table is a single row so it won't split mid-row.
    """
    patient     = case["patient"]
    _with_photo = case.get("report_type") == "single_hla_photo"
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        case.get("report_type", "single_hla"), case.get("nabl", True))

    elems = []

    # single_hla_photo is always exactly 1 page with no donor blocks competing
    # for room, which leaves visible slack below the signatures at the
    # default (loci11_photo-sized) photo -- so this report type alone gets a
    # slightly larger photo to use that space, unlike loci11_photo where the
    # smaller size is load-bearing for the 1-2 donor page budget.
    _photo_wh = (24 * mm, 28.8 * mm) if _with_photo else None

    elems.extend(_ngs_person_block(patient, is_donor=False, match_str="", S=S,
                                   nabl=case.get("nabl", True), separate_drb=True,
                                   with_photo=_with_photo, photo_wh=_photo_wh))

    elems.extend(_methodology_block(case, S))
    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.extend(sig_items)

    return elems


def _build_ngs_transplant(case: dict, S: dict) -> list:
    """
    transplant_donor â title + patient + each donor + methodology + signatures.

    Strategy:
    - Patient block: wrapped in KeepTogether to prevent splitting
    - Each donor block: wrapped in KeepTogether to prevent splitting
    - Methodology flows naturally; signatures kept together as one unit.
    """
    patient     = case["patient"]
    donors      = case.get("donors", [])
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "transplant_donor", case.get("nabl", True))

    def _person_has_content(p):
        return bool((p.get("remarks") or "").strip()) or bool((p.get("match") or "").strip())
    any_remarks = _person_has_content(patient) or any(_person_has_content(d) for d in donors)
    _is_loci11 = case.get("report_type") in ("loci11", "loci11_photo")
    _with_photo = case.get("report_type") == "loci11_photo"
    _post_extra, _inter_extra = 0.0, 0.0
    if _is_loci11:
        # loci11_photo's photo box already fills the vertical space the 1.5x
        # gap scaling was spreading out for plain loci11 -- keeping it on top
        # of the photo box is what pushed the methodology/signature block to
        # a second page even with no donors.
        _scale, _extra = (1.0 if _with_photo else 1.5), 0.0
    elif any_remarks or not donors or len(donors) >= 2:
        _scale, _extra = 1.0, 0.0
        if donors:
            _post_extra, _inter_extra = 1.5, 1.5
    else:
        _scale, _extra = 2.0, 4.0

    _sep_drb = case.get("report_type") not in ("loci11", "loci11_photo")

    elems = []
    elems.extend(_ngs_person_block(patient, is_donor=False, match_str="", S=S,
                                   spacing_scale=_scale, extra_inner_gap=_extra,
                                   extra_post_hla_gap=_post_extra, extra_inter_block_gap=_inter_extra,
                                   no_compact=True, with_photo=_with_photo,
                                   nabl=case.get("nabl", True), separate_drb=_sep_drb,
                                   show_extra_loci=_is_loci11))

    _p_name = patient.get("name", "")
    for d in donors:
        elems.extend(_ngs_person_block(d, is_donor=True, match_str=d.get("match", ""), S=S,
                                       extra_post_hla_gap=_post_extra, extra_inter_block_gap=_inter_extra,
                                       patient_name=_p_name, with_photo=_with_photo,
                                       spacing_scale=_scale, extra_inner_gap=_extra, no_compact=True,
                                       nabl=case.get("nabl", True), separate_drb=_sep_drb,
                                       show_extra_loci=_is_loci11))

    while elems and isinstance(elems[-1], Spacer):
        elems.pop()

    sig_items = _signature_block(signatories, S)

    # Where the IMGT/Coverage/Methodology + signature block goes.
    #
    # With 0-1 donors the person blocks are deliberately spaced out to fill the
    # first page (spacing_scale=2.0 above), and the block gets a page of its
    # own -- the layout approved against the reference report, so it keeps its
    # forced break. loci11 never gets that deliberate full-page spread (its
    # scale is fixed at 1.5 regardless of donor count), so forcing the same
    # break here was wasting the leftover space below the last person block
    # and pushing IMGT/signatures to a page of their own even when they would
    # have fit -- the bug this condition now avoids for loci11.
    #
    # With 2+ donors that same forced break wasted a page: one patient + two
    # donors gave page 1 = patient + donor 1, page 2 = donor 2 with half the
    # page empty, page 3 = IMGT + signatures alone. So here the block is a
    # single KeepTogether instead, which lands on the current page when it fits
    # in the space left below the last donor and only starts a new page when it
    # genuinely does not fit.
    #
    # The methodology flowables must be taken RAW (merge=True) and the
    # signature items unwrapped: a KeepTogether nested inside another one
    # reports a huge sentinel height from wrap(), which makes the outer
    # fit-check conclude the content is far too big and push it to a fresh page
    # even when it would have fit -- i.e. it would silently behave like the
    # forced break it replaces.
    if len(donors) >= 2 or _is_loci11:
        # Coverage and Methodology each stay internally atomic (via
        # _methodology_block's default two-KeepTogether return), but unlike
        # the giant single-block version this replaced, they are NOT fused
        # with the signature block into one all-or-nothing KeepTogether.
        # Bundling everything meant that if the combined chunk didn't fit
        # the space left below the last donor, the whole thing -- including
        # signatures -- got dumped onto a fresh page, wasting whatever room
        # was left and, with 2+ donors, sometimes forcing a 3rd page even
        # though each piece individually would have fit where it landed.
        _pre_gap = 0.75 if _with_photo else 3
        elems.append(Spacer(1, _pre_gap * mm))
        elems.extend(_methodology_block(case, S))
        if sig_items:
            elems.append(KeepTogether(sig_items))
    else:
        elems.append(PageBreakIfNotEmpty())
        elems.extend(_methodology_block(case, S, merge=True))
        if sig_items:
            elems.append(KeepTogether(sig_items))

    return elems


def _build_ngs_photo(case: dict, S: dict) -> list:
    """
    ngs_photo â "HLA (NGS with Photo)".

    Same data model as transplant_donor, but page 1 uses a combined side-by-side
    patient|donor demography table, a patient/donor photo + relation block, and a
    single combined typing-result table (one section per person). Page 2 carries
    an auto-generated Interpretation paragraph followed by the same methodology
    and signature blocks as the transplant report.
    """
    patient     = case.get("patient", {})
    donors      = case.get("donors", [])
    donor       = donors[0] if donors else {}
    nabl        = case.get("nabl", True)
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "transplant_donor", nabl)

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _P(text, font=F_BOLD, size=10, color=BLACK, align=TA_LEFT, leading=None):
        return Paragraph(text, ParagraphStyle("_np", fontName=font, fontSize=size,
            textColor=color, alignment=align, leading=leading or size + 2))

    def _clean(val):
        s = str(val).strip() if val else ""
        return s if s and s.lower() not in ("nan", "none", "") else "NA"

    def _norm(val):
        return _title_case(_clean_display(val)) or "NA"

    def _norm_name(val):
        return _title_case(_clean_display(val), is_name=True) or "NA"

    def _raw(val):
        return _clean_display(val) or "NA"

    elems = []

    info_lbl_style = ParagraphStyle("_np_lbl", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)
    info_val_style = ParagraphStyle("_np_val", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)

    def IL(t): return Paragraph(f"<b>{t}</b>", info_lbl_style)
    def IV(t): return Paragraph(_norm(t), info_val_style)
    def IR(t): return Paragraph(_raw(t),  info_val_style)
    def IC():  return Paragraph("<b>:</b>", info_lbl_style)
    def E():   return Paragraph("", info_lbl_style)

    info_col_w = _demography_col_widths(patient, donor, nabl=nabl)
    _demo_extra_w = 0.0
    _patient_name_disp = _norm_name(patient.get("name", ""))
    if _count_wrap_lines(_patient_name_disp, info_col_w[2] - 6, F_BOLD, 10) >= 3:
        # A patient name this long would wrap onto 3+ lines and grow the row tall
        # enough to push the typing-result table onto a fresh, mostly-empty page.
        # Widen the demography table (both sides, via Indenter below) so the name
        # fits within 2 lines instead.
        info_col_w, _demo_extra_w = _demography_col_widths_wide_name(patient, donor, nabl=nabl)

    def IV_name(text, col_w_pts):
        return Paragraph(_norm_name(text), info_val_style)

    if nabl:
        _logo_w = 21 * mm
        _logo_h = _logo_w * (1265 / 1080)
        gap_cell = Image(io.BytesIO(_get_nabl_seal_bytes()), width=_logo_w, height=_logo_h)
    else:
        gap_cell = E()

    info_rows = [
        [IL("Patient name"),    IC(), IV_name(patient.get("name", ""), info_col_w[2]), gap_cell, IL("Donor name"),           IC(), IV_name(donor.get("name", ""), info_col_w[6])],
        [IL("Gender / Age"),    IC(), IR(_normalize_age(patient.get("gender_age", ""))), E(), IL("Gender / Age"),       IC(), IR(_normalize_age(donor.get("gender_age", "")))],
        [IL("PIN"),             IC(), IR(patient.get("pin", "")),            E(), IL("PIN"),                 IC(), IR(donor.get("pin", "NA"))],
        [IL("Sample Number"),   IC(), IR(patient.get("sample_number", "")),  E(), IL("Sample Number"),       IC(), IR(donor.get("sample_number", "NA"))],
        [IL("Specimen"),        IC(), IV(patient.get("specimen") or "Blood - EDTA"), E(), IL("Sample receipt date"), IC(), IR(donor.get("receipt_date", ""))],
        [IL("Hospital/Clinic"), IC(), _fit_one_line(_norm_name(patient.get("hospital_clinic", "")), info_col_w[2], info_val_style), E(), IL("Report date"), IC(), IR(donor.get("report_date", ""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    _gap_span_style = [
        ("SPAN",   (3, 0), (3, len(info_rows) - 1)),
        ("ALIGN",  (3, 0), (3, 0), "CENTER"),
        ("VALIGN", (3, 0), (3, 0), "MIDDLE"),
    ] if nabl else []
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (1, 0), (1, -1), 0),
        ("RIGHTPADDING",  (1, 0), (1, -1), 2),
        ("LEFTPADDING",   (3, 0), (3, -1), 0),
        ("RIGHTPADDING",  (3, 0), (3, -1), 0),
        ("LEFTPADDING",   (5, 0), (5, -1), 0),
        ("RIGHTPADDING",  (5, 0), (5, -1), 2),
    ] + _gap_span_style))
    if _demo_extra_w:
        elems.append(Indenter(left=-_demo_extra_w / 2, right=-_demo_extra_w / 2))
    elems.append(info_t)
    if _demo_extra_w:
        elems.append(Indenter(left=_demo_extra_w / 2, right=_demo_extra_w / 2))
    elems.append(Spacer(1, 1 * mm))

    _ph_w  = 28 * mm
    _ph_h  = 30 * mm
    _pc_w  = 54 * mm
    _lbl_w = 38 * mm
    # Likewise widen the photo header's name columns (within the page's existing
    # margins -- this table is narrower than CONTENT_W already, so there's slack
    # to grow into without an Indenter) so a long patient/donor name fits within
    # 2 lines here too instead of ballooning the row height.
    _pc_max_w = (CONTENT_W - _lbl_w) / 2
    for _nm in (_patient_name_disp, _norm_name(donor.get("name", ""))):
        _need_pc_w = _min_width_for_lines(_nm, 2, F_BOLD, 11) + 12  # LEFT+RIGHTPADDING (6+6)
        _pc_w = min(max(_pc_w, _need_pc_w), _pc_max_w)
    col_w_photo = [_lbl_w, _pc_w, _pc_w]

    def _photo_cell(photo_bytes):
        if photo_bytes:
            try:
                return Image(io.BytesIO(photo_bytes), width=_ph_w, height=_ph_h)
            except Exception:
                pass
        return Spacer(1, _ph_h)

    pat_photo   = _photo_cell(patient.get("photo_bytes"))
    don_photo   = _photo_cell(donor.get("photo_bytes"))
    rel_display = _norm(_auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", ""))) if donor else "NA"
    p_collect   = _clean(patient.get("collection_date", ""))
    d_collect   = _clean(donor.get("collection_date", ""))
    _GREY = C_INFO_BG

    photo_rows = [
        [E(),
         _P(_norm_name(patient.get("name", "")), F_BOLD, 11, BLACK, TA_CENTER),
         _P(_norm_name(donor.get("name", "")),   F_BOLD, 11, BLACK, TA_CENTER)],
        [E(), pat_photo, don_photo],
        [_P("Relation:",          F_BOLD, 10, BLACK, TA_LEFT),
         _P("Patient",            F_REG, 10, BLACK, TA_CENTER),
         _P(rel_display,          F_REG, 10, BLACK, TA_CENTER)],
        [_P("Date of Collection:", F_BOLD, 10, BLACK, TA_LEFT),
         _P(p_collect,            F_REG, 10, BLACK, TA_CENTER),
         _P(d_collect,            F_REG, 10, BLACK, TA_CENTER)],
    ]
    photo_t = Table(photo_rows, colWidths=col_w_photo)
    photo_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), _GREY),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (0, -1),  "LEFT"),
        ("ALIGN",         (1, 0), (2, -1),  "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    photo_t.hAlign = "CENTER"
    elems.append(photo_t)
    elems.append(Spacer(1, 3 * mm))

    elems.append(_P("Typing Result", F_BOLD, 13, C_TITLE, TA_LEFT))
    elems.append(Spacer(1, 1 * mm))

    LOCI       = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    EXTRA_LOCI = ["DRB3", "DRB4", "DRB5", "DQA1", "DPA1"]

    all_hla = [patient.get("hla", {})] + [d.get("hla", {}) for d in donors]
    all_drb = [_split_drb345(h) for h in all_hla]

    def _has(h, drb, l):
        if l in ("DRB3", "DRB4", "DRB5"):
            return any(drb.get(l, h.get(l, [None, None])))
        return any(h.get(l, [None, None]))
    loci = [l for l in LOCI if any(_has(h, drb, l) for h, drb in zip(all_hla, all_drb))]
    loci += [l for l in EXTRA_LOCI if any(_has(h, drb, l) for h, drb in zip(all_hla, all_drb))]
    if not loci:
        loci = LOCI

    n = len(loci)
    col_w = [CONTENT_W * 0.13] + [CONTENT_W * 0.87 / n] * n

    def HH(t): return Paragraph(t, S["hla_hdr"])
    def HV(t): return Paragraph(_clean_display(t), S["hla_val"])
    def _hdr(l): return f"HLA-{l}*"

    def _person_table(name_label, person, include_header):
        h   = person.get("hla", {})
        drb = _split_drb345(h)
        rows, extra = [], []
        r = 0
        if include_header:
            rows.append([HH("LOCUS")] + [HH(_hdr(l)) for l in loci])
            extra += [("BACKGROUND", (0, 0), (-1, 0), C_HLA_HDR),
                      ("TEXTCOLOR",  (0, 0), (-1, 0), BLACK)]
            r += 1
        sec_r = r
        rows.append([_P(name_label, F_BOLD, 10, BLACK, TA_CENTER)] + [""] * len(loci))
        extra += [("SPAN",       (0, sec_r), (-1, sec_r)),
                  ("BACKGROUND", (0, sec_r), (-1, sec_r), C_HLA_ROW)]
        r += 1
        a_r = r
        cls_label = Paragraph("HLA-CLASS<br/>I , II", S["hla_lbl"])
        row1, row2 = [cls_label], [HV("")]
        for l in loci:
            al = drb.get(l, h.get(l, [None, None])) if l in ("DRB3", "DRB4", "DRB5") else h.get(l, [None, None])
            row1.append(HV(_strip_prefix(al[0]) if al and al[0] else MISSING))
            row2.append(HV(_strip_prefix(al[1]) if al and len(al) > 1 and al[1] else MISSING))
        rows.append(row1); rows.append(row2)
        extra += [("SPAN",       (0, a_r), (0, a_r + 1)),
                  ("BACKGROUND", (0, a_r), (-1, a_r + 1), C_HLA_ROW),
                  ("VALIGN",     (0, a_r), (0, a_r + 1), "MIDDLE")]
        t = Table(rows, colWidths=col_w)
        t.setStyle(TableStyle([
            ("GRID",          (0, 0), (-1, -1), 0.5, WHITE),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ] + extra))
        return t

    def _remarks_para(person):
        raw = person.get("remarks", "")
        disp = _normalize_hla_alleles(_clean_display(raw)) if raw else ""
        if not disp or disp == MISSING:
            return None
        para = Paragraph(f"<b>Remarks:</b> {disp}",
                         ParagraphStyle("_np_rmk", parent=S["body_small"],
                                        fontSize=10, leading=12, wordWrap="CJK",
                                        alignment=TA_LEFT, spaceBefore=0, spaceAfter=0))
        rmk_t = Table([[para]], colWidths=[CONTENT_W])
        rmk_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), C_HLA_ROW),
            ("BOX",           (0, 0), (-1, -1), 0.5, WHITE),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return rmk_t

    combined = [_person_table(f"{_norm_name(patient.get('name', ''))} (Patient)", patient, True)]
    _rp = _remarks_para(patient)
    if _rp:
        combined.append(_rp)
    for d in donors:
        combined.append(_person_table(f"{_norm_name(d.get('name', ''))} (Donor)", d, False))
        _rd = _remarks_para(d)
        if _rd:
            combined.append(_rd)
    elems.append(KeepTogether(combined))

    elems.append(Spacer(1, 3 * mm))
    interp_block = [_P("Interpretation", F_BOLD, 13, C_TITLE, TA_LEFT),
                    Spacer(1, 1 * mm)]
    interp_override = (case.get("ngs_photo_interpretation") or "").strip()
    if interp_override:
        interp_block.append(Paragraph(interp_override, S["body"]))
    else:
        p_name = _norm_name(patient.get("name", ""))
        for d in donors:
            d_name = _norm_name(d.get("name", ""))
            match  = re.sub(r"\s*\(\d+%\)", "", _clean_display(d.get("match", "")).strip()).strip()
            if match and match != MISSING:
                sentence = (f"The Patient ({p_name}) had showed about {match} match "
                            f"with the Donor ({d_name}).")
            else:
                sentence = (f"The Patient ({p_name}) had showed about {MISSING} match "
                            f"with the Donor ({d_name}).")
            interp_block.append(Paragraph(sentence, S["body"]))
    elems.append(KeepTogether(interp_block + _methodology_block(case, S, merge=True)))

    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems


def _build_loci11_photo_v2(case: dict, S: dict) -> list:
    """
    loci11_photo_v2 -- "11 Loci with Photo (New Template)".

    Same 11-locus (9-locus, merged DRB3/4/5) high-resolution typing data as
    loci11/loci11_photo, but arranged like the reference PDF supplied for
    this variant: a single combined patient|donor demography table, a single
    combined PATIENT DETAILS / DONOR DETAILS photo box, and one Typing
    Result table (patient rows, then donor rows) -- instead of the two
    separate, stacked per-person blocks loci11_photo uses.
    """
    patient     = case.get("patient", {})
    donors      = case.get("donors", [])
    donor       = donors[0] if donors else {}
    nabl        = case.get("nabl", True)
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "loci11_photo_v2", nabl)

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _P(text, font=F_BOLD, size=10, color=BLACK, align=TA_LEFT, leading=None):
        return Paragraph(text, ParagraphStyle("_lp", fontName=font, fontSize=size,
            textColor=color, alignment=align, leading=leading or size + 2))

    def _clean(val):
        s = str(val).strip() if val else ""
        return s if s and s.lower() not in ("nan", "none", "") else "NA"

    def _norm(val):
        return _title_case(_clean_display(val)) or "NA"

    def _norm_name(val):
        return _title_case(_clean_display(val), is_name=True) or "NA"

    def _raw(val):
        return _clean_display(val) or "NA"

    elems = []

    info_lbl_style = ParagraphStyle("_lp_lbl", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)
    info_val_style = ParagraphStyle("_lp_val", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)

    def IL(t): return Paragraph(f"<b>{t}</b>", info_lbl_style)
    def IV(t): return Paragraph(_norm(t), info_val_style)
    def IR(t): return Paragraph(_raw(t),  info_val_style)
    def IC():  return Paragraph("<b>:</b>", info_lbl_style)
    def E():   return Paragraph("", info_lbl_style)

    info_col_w = _demography_col_widths(patient, donor, nabl=nabl)
    _demo_extra_w = 0.0
    _patient_name_disp = _norm_name(patient.get("name", ""))
    if _count_wrap_lines(_patient_name_disp, info_col_w[2] - 6, F_BOLD, 10) >= 3:
        info_col_w, _demo_extra_w = _demography_col_widths_wide_name(patient, donor, nabl=nabl)

    def IV_name(text):
        return Paragraph(_norm_name(text), info_val_style)

    if nabl:
        _logo_w = 21 * mm
        _logo_h = _logo_w * (1265 / 1080)
        gap_cell = Image(io.BytesIO(_get_nabl_seal_bytes()), width=_logo_w, height=_logo_h)
    else:
        gap_cell = E()

    info_rows = [
        [IL("Patient name"),    IC(), IV_name(patient.get("name", "")), gap_cell, IL("Donor name"),           IC(), IV_name(donor.get("name", ""))],
        [IL("Gender / Age"),    IC(), IR(_normalize_age(patient.get("gender_age", ""))), E(), IL("Gender / Age"),       IC(), IR(_normalize_age(donor.get("gender_age", "")))],
        [IL("PIN"),             IC(), IR(patient.get("pin", "")),            E(), IL("PIN"),                 IC(), IR(donor.get("pin", "NA"))],
        [IL("Sample Number"),   IC(), IR(patient.get("sample_number", "")),  E(), IL("Sample Number"),       IC(), IR(donor.get("sample_number", "NA"))],
        [IL("Referred By"),     IC(), IR(_norm_referred_by(patient.get("referred_by", ""))), E(), IL("Sample receipt date"), IC(), IR(donor.get("receipt_date", ""))],
        [IL("Hospital/Clinic"), IC(), _fit_one_line(_norm_name(patient.get("hospital_clinic", "")), info_col_w[2], info_val_style), E(), IL("Report date"), IC(), IR(donor.get("report_date", ""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    _gap_span_style = [
        ("SPAN",   (3, 0), (3, len(info_rows) - 1)),
        ("ALIGN",  (3, 0), (3, 0), "CENTER"),
        ("VALIGN", (3, 0), (3, 0), "MIDDLE"),
    ] if nabl else []
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (1, 0), (1, -1), 0),
        ("RIGHTPADDING",  (1, 0), (1, -1), 2),
        ("LEFTPADDING",   (3, 0), (3, -1), 0),
        ("RIGHTPADDING",  (3, 0), (3, -1), 0),
        ("LEFTPADDING",   (5, 0), (5, -1), 0),
        ("RIGHTPADDING",  (5, 0), (5, -1), 2),
    ] + _gap_span_style))
    if _demo_extra_w:
        elems.append(Indenter(left=-_demo_extra_w / 2, right=-_demo_extra_w / 2))
    elems.append(info_t)
    if _demo_extra_w:
        elems.append(Indenter(left=_demo_extra_w / 2, right=_demo_extra_w / 2))
    elems.append(Spacer(1, 2 * mm))

    _ph_w  = 28 * mm
    _ph_h  = 30 * mm
    _pc_w  = 54 * mm
    _lbl_w = 38 * mm
    col_w_photo = [_lbl_w, _pc_w, _pc_w]

    def _photo_cell(photo_bytes):
        if photo_bytes:
            try:
                return Image(io.BytesIO(photo_bytes), width=_ph_w, height=_ph_h)
            except Exception:
                pass
        return Spacer(1, _ph_h)

    pat_photo   = _photo_cell(patient.get("photo_bytes"))
    don_photo   = _photo_cell(donor.get("photo_bytes"))
    rel_display = _norm(_auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", ""))) if donor else "NA"
    p_sample    = _clean(patient.get("sample_type") or patient.get("specimen") or "EDTA Blood")
    d_sample    = _clean(donor.get("sample_type") or donor.get("specimen") or "EDTA Blood")
    p_collect   = _clean(patient.get("collection_date", ""))
    d_collect   = _clean(donor.get("collection_date", ""))
    _GREY = C_INFO_BG

    photo_rows = [
        [E(),
         _P("PATIENT DETAILS", F_BOLD, 10, BLACK, TA_CENTER),
         _P("DONOR DETAILS",   F_BOLD, 10, BLACK, TA_CENTER)],
        [E(), pat_photo, don_photo],
        [_P("Relation:",           F_BOLD, 10, BLACK, TA_LEFT),
         _P("Patient",             F_REG, 10, BLACK, TA_CENTER),
         _P(rel_display,           F_REG, 10, BLACK, TA_CENTER)],
        [_P("Sample Type:",        F_BOLD, 10, BLACK, TA_LEFT),
         _P(p_sample,              F_REG, 10, BLACK, TA_CENTER),
         _P(d_sample,              F_REG, 10, BLACK, TA_CENTER)],
        [_P("Date of Collection:", F_BOLD, 10, BLACK, TA_LEFT),
         _P(p_collect,             F_REG, 10, BLACK, TA_CENTER),
         _P(d_collect,             F_REG, 10, BLACK, TA_CENTER)],
    ]
    photo_t = Table(photo_rows, colWidths=col_w_photo)
    photo_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), _GREY),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (0, -1),  "LEFT"),
        ("ALIGN",         (1, 0), (2, -1),  "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    photo_t.hAlign = "CENTER"
    elems.append(photo_t)
    elems.append(Spacer(1, 2 * mm))

    elems.append(_P("Typing Result", F_BOLD, 13, C_TITLE, TA_LEFT))
    elems.append(Spacer(1, 1 * mm))

    LOCI       = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    EXTRA_LOCI = ["DRB345", "DQA1", "DPA1"]

    def _allele(h, l):
        if l == "DRB345":
            return _merged_drb345(h)
        return h.get(l, [None, None])

    all_hla = [patient.get("hla", {}), donor.get("hla", {})]
    loci = [l for l in LOCI if any(any(h.get(l, [None, None])) for h in all_hla)]
    loci += [l for l in EXTRA_LOCI if any(any(_allele(h, l)) for h in all_hla)]
    if not loci:
        loci = LOCI

    def _hdr(l): return "HLA DRB3/4/5*" if l == "DRB345" else f"HLA-{l}*"

    def _disp(l, v):
        # The merged DRB3/4/5 column keeps its DRB3*/DRB4*/DRB5* prefix --
        # it's the only way to tell which of the three genes an allele in
        # that shared column actually belongs to.
        if l == "DRB345":
            return _clean_display(str(v)) if v and str(v).strip() else MISSING
        s = _clean_display(str(v)) if v and str(v).strip() else ""
        return _strip_prefix(s) if s else MISSING

    F_HDR, F_VAL = S["hla_hdr"].fontName, S["hla_val"].fontName
    _CELL_PAD = 10

    def _col_min_w(l):
        vals = []
        for h in all_hla:
            al = _allele(h, l)
            v1 = al[0] if al and al[0] else None
            v2 = al[1] if al and len(al) > 1 and al[1] else None
            vals.append(_disp(l, v1))
            vals.append(_disp(l, v2))
        return max([pdfmetrics.stringWidth(_hdr(l), F_HDR, 11)] +
                   [pdfmetrics.stringWidth(v, F_VAL, 10) for v in vals]) + _CELL_PAD

    n = len(loci)
    lbl_w = max(CONTENT_W * 0.08, pdfmetrics.stringWidth("LOCUS", F_HDR, 11) + _CELL_PAD)
    natural_w = (CONTENT_W - lbl_w) / n
    col_data_w = [max(natural_w, _col_min_w(l)) for l in loci]
    _scale = 1.0
    _total = lbl_w + sum(col_data_w)
    if _total > CONTENT_W:
        _scale = (CONTENT_W - lbl_w) / sum(col_data_w)
        col_data_w = [w * _scale for w in col_data_w]
    col_w = [lbl_w] + col_data_w

    _hdr_size = 11.0 if _scale >= 1.0 else max(7.5, 11.0 * _scale)
    _val_size = 10.0 if _scale >= 1.0 else max(7.0, 10.0 * _scale)
    hdr_style = S["hla_hdr"] if _scale >= 1.0 else ParagraphStyle(
        "hdr_fit_11p", parent=S["hla_hdr"], fontSize=_hdr_size, leading=_hdr_size + 2)
    val_style = S["hla_val"] if _scale >= 1.0 else ParagraphStyle(
        "val_fit_11p", parent=S["hla_val"], fontSize=_val_size, leading=_val_size + 2)

    def HH(t): return Paragraph(t, hdr_style)
    def HV(t): return Paragraph(_clean_display(t), val_style)

    def _person_table(name_label, person, include_header):
        h = person.get("hla", {})
        rows, extra = [], []
        r = 0
        if include_header:
            rows.append([HH("LOCUS")] + [HH(_hdr(l)) for l in loci])
            extra += [("BACKGROUND", (0, 0), (-1, 0), C_HLA_HDR),
                      ("TEXTCOLOR",  (0, 0), (-1, 0), BLACK)]
            r += 1
        sec_r = r
        rows.append([_P(name_label, F_BOLD, 10, BLACK, TA_CENTER)] + [""] * len(loci))
        extra += [("SPAN",       (0, sec_r), (-1, sec_r)),
                  ("BACKGROUND", (0, sec_r), (-1, sec_r), C_HLA_ROW)]
        row1_r, row2_r = sec_r + 1, sec_r + 2
        extra += [("BACKGROUND", (0, row1_r), (-1, row1_r), C_HLA_ROW),
                  ("BACKGROUND", (0, row2_r), (-1, row2_r), C_HLA_ROW)]
        row1, row2 = [HV("1")], [HV("2")]
        for l in loci:
            al = _allele(h, l)
            v1 = al[0] if al and al[0] else None
            v2 = al[1] if al and len(al) > 1 and al[1] else None
            row1.append(HV(_disp(l, v1)))
            row2.append(HV(_disp(l, v2)))
        rows.append(row1); rows.append(row2)
        t = Table(rows, colWidths=col_w)
        t.setStyle(TableStyle([
            ("GRID",          (0, 0), (-1, -1), 0.5, WHITE),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING",   (0, 0), (-1, -1), 3),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 3),
        ] + extra))
        return t

    def _remarks_para(person):
        raw = person.get("remarks", "")
        disp = _normalize_hla_alleles(_clean_display(raw)) if raw else ""
        if not disp or disp == MISSING:
            return None
        para = Paragraph(f"<b>Remarks:</b> {disp}",
                         ParagraphStyle("_lp_rmk", parent=S["body_small"],
                                        fontSize=10, leading=12, wordWrap="CJK",
                                        alignment=TA_LEFT, spaceBefore=0, spaceAfter=0))
        rmk_t = Table([[para]], colWidths=[CONTENT_W])
        rmk_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), C_HLA_ROW),
            ("BOX",           (0, 0), (-1, -1), 0.5, WHITE),
            ("LEFTPADDING",   (0, 0), (-1, -1), 6),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        return rmk_t

    combined = [_person_table(f"{_norm_name(patient.get('name', ''))} (Patient)", patient, True)]
    _rp = _remarks_para(patient)
    if _rp:
        combined.append(_rp)
    if donors:
        combined.append(_person_table(f"{_norm_name(donor.get('name', ''))} (Donor)", donor, False))
        _rd = _remarks_para(donor)
        if _rd:
            combined.append(_rd)
    elems.append(KeepTogether(combined))

    elems.append(Spacer(1, 3 * mm))
    interp_block = [_P("Interpretation", F_BOLD, 13, C_TITLE, TA_LEFT),
                    HRFlowable(width="100%", thickness=0.75, color=C_TITLE, spaceBefore=1, spaceAfter=3),
                    Spacer(1, 0.5 * mm)]
    interp_override = (case.get("ngs_photo_interpretation") or "").strip()
    if interp_override:
        interp_block.append(Paragraph(interp_override, S["body"]))
    elif donors:
        p_name = _norm_name(patient.get("name", ""))
        d_name = _norm_name(donor.get("name", ""))
        match  = re.sub(r"\s*\(\d+%\)", "", _clean_display(donor.get("match", "")).strip()).strip()
        if match and match != MISSING:
            sentence = (f"The Patient ({p_name}) had showed about {match} match "
                        f"with the Donor ({d_name}).")
        else:
            sentence = (f"The Patient ({p_name}) had showed about {MISSING} match "
                        f"with the Donor ({d_name}).")
        interp_block.append(Paragraph(sentence, S["body"]))
    elems.append(KeepTogether(interp_block + _methodology_block(case, S, merge=True)))

    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems


def _build_rpl_couple(case: dict, S: dict) -> list:
    """
    rpl_couple â multi-page layout with natural page breaks:
      Page 1: title + unified couple+HLA table + comment + reference tables
              (flows to Page 2 if needed)
      Page 2+: methodology + BACKGROUND + DISCLAIMERS + signatures
              (all kept together, flows naturally across pages)

    Single-person RPL (no donor): falls back to NGS-single layout + RPL background.

    Strategy:
    - Page 1 content (couple table + reference) wrapped in KeepTogether where possible
    - Methodology block + Background + Disclaimers + Signatures kept together
    - Natural page breaks between major sections instead of forced PageBreaks
    """
    patient     = case["patient"]
    donors      = case.get("donors", [])
    donor       = donors[0] if donors else None
    rpl_ref     = case.get("rpl_reference", {})
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "rpl_couple", case.get("nabl", True))

    elems = []

    if donor:
        match_str = rpl_ref.get("match_str", "")
        match_pct = rpl_ref.get("match_pct", "")
        _comment_text = ""
        if match_str or match_pct:
            bold_match = f"<b>{match_str} ({match_pct})</b>" if match_str else f"<b>{match_pct}</b>"
            _comment_text = (
                f"<b>COMMENT:</b> HLA-A, B, C, DRB1, DQB1 &amp; DPB1 locus typing patterns of the "
                f"above individuals indicate {bold_match} matches at High resolution."
            )

        def _remarks_text(person: dict) -> str:
            raw = person.get("remarks", "")
            if not raw or not str(raw).strip():
                return ""
            disp = _normalize_hla_alleles(_clean_display(raw))
            if not disp or disp == MISSING:
                return ""
            if len(disp) > 600:
                disp = disp[:580] + "..."
            return disp

        remark_texts = [t for t in [_remarks_text(patient), _remarks_text(donor)] if t]
        if remark_texts:
            suffix = f"<b>Remarks:</b> " + "<br/>".join(remark_texts)
            _comment_text = (_comment_text + f"<br/>{suffix}") if _comment_text else suffix

        elems.append(KeepTogether([_rpl_couple_table(patient, donor, S, comment_text=_comment_text),
                                   Spacer(1, 3 * mm)]))

        elems += _rpl_reference_section(rpl_ref, patient, donor, S, include_comment=False)
    else:
        # _ngs_person_block already renders the patient's Remarks internally
        # (right after the HLA table); emitting them again here duplicated
        # the text as a second, unboxed paragraph.
        #
        # patient_block's pieces are already individually wrapped in their own
        # KeepTogether (info table, HLA table + tail). Wrapping the whole list
        # in a second, outer KeepTogether nests them - nested KeepTogethers'
        # wrap() reports a huge sentinel height, which makes the outer one
        # wrongly conclude the content can't fit anywhere and push all of it
        # (info table, HLA table, remarks) onto a fresh page even when it
        # would have fit on the current one.
        patient_block = _ngs_person_block(patient, is_donor=False, match_str="", S=S,
                                          nabl=case.get("nabl", True), separate_drb=True)
        elems.extend(patient_block)

    elems.append(Spacer(1, 5 * mm))

    methodology_items = _methodology_block(case, S)
    elems.extend(methodology_items)

    elems.append(Paragraph("<b>BACKGROUND</b>",  S["section_hdr"]))
    elems.append(Paragraph(RPL_BACKGROUND,        S["justify"]))
    elems.append(Spacer(1, 2 * mm))
    disclaimers_items = [Paragraph("<b>DISCLAIMERS</b>", S["section_hdr"])]
    for i, disc in enumerate(RPL_DISCLAIMERS, 1):
        disclaimers_items.append(Paragraph(f"{i}.  {disc}", S["disc_item"]))
    elems.append(KeepTogether(disclaimers_items[:2]))
    elems.extend(disclaimers_items[2:])

    elems.extend(_gsheet_link_block(case, S))
    elems.append(Spacer(1, 4 * mm))
    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems


# ---------------------------------------------------------------------------
# Couple Analysis (HLA Typing – Couple Analysis) – light-blue card layout
#
# Every size below is taken from the reference design
# (assets/image_2026-11-04_13-32-17.png) in *reference pixels*: the design's
# content block is 1008 px wide, which maps onto CONTENT_W. Vertical sizes and
# font sizes are multiplied by a single scale factor chosen so the whole page
# fits the letterhead's content frame, keeping the reference proportions.
# Fonts follow the house style of the other HLA reports: Gill Sans MT Bold for
# the title, Segoe UI (bold / semibold / regular) for everything else.
# ---------------------------------------------------------------------------

C_CA_NAVY     = colors.HexColor("#14305C")   # headings, labels
C_CA_TEXT     = colors.HexColor("#1F2733")   # values
C_CA_ACCENT   = colors.HexColor("#1C62B0")   # big figures, HLA-C alleles
C_CA_ICON     = colors.HexColor("#1F5A9E")
C_CA_BAR_L    = colors.HexColor("#D3E5F6")   # section bar gradient (left -> right)
C_CA_BAR_R    = colors.HexColor("#C4DCF2")
C_CA_FILL     = colors.HexColor("#E6F0FA")   # header row / label column / strips
C_CA_FILL_2   = colors.HexColor("#EEF5FC")
C_CA_LINE     = colors.HexColor("#C5DAEE")   # grid lines
C_CA_BOX      = colors.HexColor("#A9C9E8")   # card outlines
C_CA_DIVIDER  = colors.HexColor("#3E5378")   # short dark dividers inside cards

COUPLE_SHARING_CUTOFF = ">50%"
_CA_REF_W = 1008.0          # reference content width (px)


def _ca_fonts() -> dict:
    """Register the Couple Analysis fonts (idempotent) and return their names.
    'serif' / 'serif_bold' are the heading/caption roles (now Segoe UI)."""
    for name, fname in (("SegoeUI-Semibold", "SEGUISB.TTF"),):
        if name in _REGISTERED:
            continue
        path = os.path.join(_FONTS_DIR, fname)
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                _REGISTERED.add(name)
            except Exception:
                pass
    return {
        "title":      _f("GillSansMT-Bold",   "Helvetica-Bold"),
        "serif":      _f("SegoeUI",           "Helvetica"),
        "serif_bold": _f("SegoeUI-Bold",      "Helvetica-Bold"),
        "sans":       _f("SegoeUI",           "Helvetica"),
        "sans_semi":  _f("SegoeUI-Semibold",  _f("SegoeUI-Bold", "Helvetica-Bold")),
        "sans_bold":  _f("SegoeUI-Bold",      "Helvetica-Bold"),
    }


_CA_FETUS_ICON = os.path.join(os.path.dirname(__file__), "assets", "hla", "couple_fetus_icon.png")
# Illustrations for the three Couple HLA Summary stats (cut from the lab's
# "Genetics and HLA Matching" infographic, transparent background).
_CA_STAT_IMAGES = {
    k: os.path.join(os.path.dirname(__file__), "assets", "hla", f"couple_stat_{k}.png")
    for k in ("alleles", "couple", "immune")
}


def _ca_draw_icon(c, kind: str, x: float, y: float, s: float, color=None):
    """Line-art icon of size s with its lower-left corner at (x, y)."""
    import math
    c.saveState()
    c.translate(x, y)
    col = color or C_CA_ICON
    c.setStrokeColor(col)
    c.setFillColor(col)
    c.setLineWidth(max(0.7, s * 0.065))
    c.setLineCap(1)
    c.setLineJoin(1)
    if kind == "female":
        r = s * 0.25
        cx, cy = s / 2, s * 0.68
        c.circle(cx, cy, r, stroke=1, fill=0)
        c.line(cx, cy - r, cx, s * 0.02)
        c.line(cx - s * 0.16, s * 0.20, cx + s * 0.16, s * 0.20)
    elif kind == "male":
        r = s * 0.25
        cx, cy = s * 0.38, s * 0.38
        c.circle(cx, cy, r, stroke=1, fill=0)
        d = r * 0.7071
        tip = s * 0.94
        c.line(cx + d, cy + d, tip, tip)
        c.line(tip, tip, tip - s * 0.30, tip)
        c.line(tip, tip, tip, tip - s * 0.30)
    elif kind in ("calendar", "calendar_check"):
        c.roundRect(s * 0.08, s * 0.06, s * 0.84, s * 0.76, s * 0.10, stroke=1, fill=0)
        c.line(s * 0.08, s * 0.60, s * 0.92, s * 0.60)
        c.line(s * 0.30, s * 0.72, s * 0.30, s * 0.94)
        c.line(s * 0.70, s * 0.72, s * 0.70, s * 0.94)
        if kind == "calendar_check":
            p = c.beginPath()
            p.moveTo(s * 0.33, s * 0.34)
            p.lineTo(s * 0.46, s * 0.22)
            p.lineTo(s * 0.68, s * 0.46)
            c.drawPath(p, stroke=1, fill=0)
        else:
            for yy in (0.44, 0.27):
                c.line(s * 0.24, s * yy, s * 0.76, s * yy)
    elif kind == "document":
        p = c.beginPath()
        p.moveTo(s * 0.18, s * 0.04)
        p.lineTo(s * 0.82, s * 0.04)
        p.lineTo(s * 0.82, s * 0.70)
        p.lineTo(s * 0.58, s * 0.96)
        p.lineTo(s * 0.18, s * 0.96)
        p.close()
        c.drawPath(p, stroke=1, fill=0)
        p = c.beginPath()
        p.moveTo(s * 0.58, s * 0.96)
        p.lineTo(s * 0.58, s * 0.70)
        p.lineTo(s * 0.82, s * 0.70)
        c.drawPath(p, stroke=1, fill=0)
        for yy in (0.56, 0.42, 0.28, 0.14):
            c.line(s * 0.32, s * yy, s * 0.68, s * yy)
    elif kind == "dna":
        steps = 28
        for phase in (0, math.pi):
            p = c.beginPath()
            for i in range(steps + 1):
                yy = s * 0.03 + s * 0.94 * i / steps
                xx = s / 2 + s * 0.26 * math.cos(phase + i / steps * 2 * math.pi)
                (p.moveTo if i == 0 else p.lineTo)(xx, yy)
            c.drawPath(p, stroke=1, fill=0)
        c.setLineWidth(max(0.6, s * 0.035))
        for i in range(2, steps - 1, 3):
            yy = s * 0.03 + s * 0.94 * i / steps
            dx = s * 0.26 * math.cos(i / steps * 2 * math.pi)
            if abs(dx) > s * 0.06:
                c.line(s / 2 - dx, yy, s / 2 + dx, yy)
    elif kind == "couple":
        for cx in (s * 0.26, s * 0.74):
            c.circle(cx, s * 0.80, s * 0.12, stroke=1, fill=0)
            p = c.beginPath()
            p.moveTo(cx - s * 0.20, s * 0.38)
            p.curveTo(cx - s * 0.20, s * 0.66, cx + s * 0.20, s * 0.66, cx + s * 0.20, s * 0.38)
            c.drawPath(p, stroke=1, fill=0)
        yy = s * 0.16
        c.line(s * 0.32, yy, s * 0.68, yy)
        for x0, dx in ((s * 0.32, 1), (s * 0.68, -1)):
            c.line(x0, yy, x0 + dx * s * 0.07, yy + s * 0.06)
            c.line(x0, yy, x0 + dx * s * 0.07, yy - s * 0.06)
    elif kind == "pregnancy" and os.path.exists(_CA_FETUS_ICON):
        # Exact icon cut from the reference design (transparent PNG).
        c.drawImage(_CA_FETUS_ICON, 0, 0, width=s, height=s, mask="auto",
                    preserveAspectRatio=True)
    elif kind == "pregnancy":
        # Solid curled fetus inside an outline circle: bean-shaped body, head
        # overlapping at the top-left (white rim separates them), white crease
        # for the tucked leg. Solid shapes stay legible at small sizes.
        c.circle(s / 2, s / 2, s * 0.47, stroke=1, fill=0)
        c.saveState()                                                  # body
        c.translate(s * 0.555, s * 0.415)
        c.rotate(-35)
        c.ellipse(-s * 0.235, -s * 0.165, s * 0.235, s * 0.165, stroke=0, fill=1)
        c.restoreState()
        c.setStrokeColor(colors.white)                                 # head
        c.setLineWidth(max(0.5, s * 0.03))
        c.circle(s * 0.40, s * 0.625, s * 0.155, stroke=1, fill=1)
        c.setLineWidth(max(0.5, s * 0.035))                            # leg crease
        p = c.beginPath()
        p.moveTo(s * 0.45, s * 0.30)
        p.curveTo(s * 0.56, s * 0.28, s * 0.66, s * 0.34, s * 0.66, s * 0.46)
        c.drawPath(p, stroke=1, fill=0)
    c.restoreState()


def _ca_round_fill(c, x, y, w, h, r, left, right=None, stroke=None, stroke_w=0.6):
    """Rounded rectangle filled with a left->right gradient, optional outline."""
    c.saveState()
    p = c.beginPath()
    p.roundRect(x, y, w, h, r)
    c.clipPath(p, stroke=0, fill=0)
    if right is None or right == left:
        c.setFillColor(left)
        c.rect(x, y, w, h, stroke=0, fill=1)
    else:
        c.linearGradient(x, y, x + w, y, (left, right), extend=True)
    c.restoreState()
    if stroke is not None:
        c.saveState()
        c.setStrokeColor(stroke)
        c.setLineWidth(stroke_w)
        c.roundRect(x, y, w, h, r, stroke=1, fill=0)
        c.restoreState()


class _CaIcon(_Flowable):
    def __init__(self, kind: str, size: float, color=None):
        super().__init__()
        self.kind, self.size, self.color = kind, size, color

    def wrap(self, aw, ah):
        return self.size, self.size

    def draw(self):
        _ca_draw_icon(self.canv, self.kind, 0, 0, self.size, self.color)


class _CaBar(_Flowable):
    """Rounded light-blue section heading bar."""

    def __init__(self, text, width, height, font, size, pad):
        super().__init__()
        self.text, self.width, self.height = text, width, height
        self.font, self.size, self.pad = font, size, pad

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        c = self.canv
        _ca_round_fill(c, 0, 0, self.width, self.height, self.height * 0.24,
                       C_CA_BAR_L, C_CA_BAR_R, stroke=colors.HexColor("#BCD5EE"), stroke_w=0.5)
        c.setFillColor(C_CA_NAVY)
        c.setFont(self.font, self.size)
        c.drawString(self.pad, (self.height - self.size * 0.70) / 2, self.text)


class _CaCanvasBlock(_Flowable):
    """Fixed-size block drawn by a callback: fn(canvas, width, height)."""

    def __init__(self, width, height, fn):
        super().__init__()
        self.width, self.height, self.fn = width, height, fn

    def wrap(self, aw, ah):
        return self.width, self.height

    def draw(self):
        self.fn(self.canv, self.width, self.height)


def _ca_is_male(person: dict) -> bool:
    g = _normalize_age(person.get("gender_age", "") or "").lower()
    rel = (person.get("relationship", "") or "").strip().lower()
    if rel in ("husband", "spouse (husband)"):
        return True
    if rel == "wife":
        return False
    parts = [p.strip() for p in g.split("/")]
    return any(p.startswith("m") for p in parts)


def _ca_hla_c_display(val: str) -> str:
    """'C1,C2' / 'C1, C2' -> 'C1 C2'."""
    v = _clean_display(val or "")
    if not v or v == MISSING:
        return MISSING
    toks = sorted(t for t in re.split(r"[\s,/]+", v) if t)
    return " ".join(toks) if toks else MISSING


def _xml_escape_attr(s: str) -> str:
    from xml.sax.saxutils import escape
    return escape(s, {'"': "&quot;"})


def _ca_full_allele(person: dict, locus: str, idx: int) -> str:
    """Reported allele at full (up to 4-field) resolution, prefix stripped.

    "hla" holds the reported call truncated to 3 fields (shared by all RPL
    reports); "hla_full" holds the software's full calls for the same
    position. Use the first full call that extends the reported one
    (24:02:05 -> 24:02:05:01). If none does -- no full data, or the allele was
    edited by hand -- print the reported value unchanged."""
    pair = (person.get("hla") or {}).get(locus) or []
    rep = _strip_prefix(pair[idx]) if idx < len(pair) and pair[idx] else ""
    if not rep or rep in ("-", MISSING):
        return rep or MISSING
    full_pair = (person.get("hla_full") or {}).get(locus) or []
    cands = full_pair[idx] if idx < len(full_pair) else []
    if isinstance(cands, str):
        cands = [cands]
    # A homozygous locus can store its full call(s) on the first position only.
    if not cands and idx == 1 and full_pair:
        cands = full_pair[0] if not isinstance(full_pair[0], str) else [full_pair[0]]
    rep_f = rep.split(":")
    for cand in cands or []:
        cf = _strip_prefix(str(cand or "")).split(":")
        if len(cf) > len(rep_f) and cf[:len(rep_f)] == rep_f:
            return ":".join(cf)
    return rep


def _ca_age_gender(gender_age: str) -> str:
    """Reference order is '36 Years / Female' (age first)."""
    norm = _normalize_age(gender_age or "")
    parts = [p.strip() for p in norm.split("/") if p.strip()]
    if len(parts) == 2 and parts[0].lower() in ("male", "female"):
        parts = [parts[1], parts[0]]
    return " / ".join(parts) if parts else ""


def _ca_draw_lines(c, lines, x, y_top, font, size, leading, color, align="left"):
    """Draw text lines downward from y_top (baseline of first line = y_top - size*0.8)."""
    c.setFont(font, size)
    c.setFillColor(color)
    y = y_top - size * 0.80
    for ln in lines:
        if align == "center":
            c.drawCentredString(x, y, ln)
        else:
            c.drawString(x, y, ln)
        y -= leading


def _ca_story(case: dict, k: float) -> list:
    """Build the page at scale k (1.0 = reference proportions at full width)."""
    F = _ca_fonts()
    patient = case.get("patient", {}) or {}
    donors  = case.get("donors", []) or []
    donor   = donors[0] if donors else {}
    rpl_ref = case.get("rpl_reference", {}) or {}

    swap = _ca_is_male(patient) and not (donor and _ca_is_male(donor))
    female, male = (donor, patient) if swap else (patient, donor)
    hla_c_female = rpl_ref.get("hla_c_donor" if swap else "hla_c_patient", "")
    hla_c_male   = rpl_ref.get("hla_c_patient" if swap else "hla_c_donor", "")

    W  = CONTENT_W - 12              # frame's usable width (6 pt padding each side)
    hx = W / _CA_REF_W                 # horizontal pt per reference px
    v  = hx * k                        # vertical / font pt per reference px

    def ps(name, font, px, color=C_CA_TEXT, align=TA_CENTER, lead=1.22):
        return ParagraphStyle(name, fontName=font, fontSize=px * v, leading=px * v * lead,
                              textColor=color, alignment=align)

    lbl_s    = ps("_ca_lbl", F["sans_semi"], 21, C_CA_NAVY, TA_LEFT)
    val_s    = ps("_ca_val", F["sans"], 21)
    gender_s = ps("_ca_gen", F["serif_bold"], 23.5, C_CA_NAVY, TA_LEFT)
    th_s     = ps("_ca_th", F["serif_bold"], 20.5, C_CA_NAVY)
    who_s    = ps("_ca_who", F["sans_semi"], 19.5, C_CA_NAVY, TA_LEFT, 1.15)
    allele_s = ps("_ca_al", F["sans"], 19, C_CA_TEXT, TA_CENTER, 1.32)
    rem_s    = ps("_ca_rem", F["sans"], 18, C_CA_TEXT, TA_LEFT, 1.3)

    def _shared(key, default=""):
        if key in patient and patient.get(key) is not None:
            return str(patient.get(key) or "").strip() or default
        return str(donor.get(key) or "").strip() or default

    def V(t, is_name=False):
        return Paragraph(_title_case(_clean_display(t), is_name=is_name), val_s)

    def R(t):
        return Paragraph(_clean_display(t), val_s)

    def ID(t):
        # IDs / codes print in capitals so a lowercase entry doesn't look
        # smaller than the (capitalised) neighbouring rows.
        return Paragraph(_clean_display(str(t or "").strip().upper()), val_s)

    elems = []

    # ---- Title -------------------------------------------------------------
    title_s = ps("_ca_title", F["title"], 37, C_CA_NAVY, TA_CENTER, 1.2)
    elems.append(Paragraph("HLA Typing – Couple Analysis", title_s))
    elems.append(Spacer(1, 16 * v))

    def bar(text):
        return _CaBar(text, W, 50 * v, F["serif_bold"], 29 * v, 16 * hx)

    # ---- Patient Information ----------------------------------------------
    # No section bar here: the table's own header row carries the title
    # ("Patient Details" over the label column), so it doesn't float alone.

    lbl_w = 267 * hx
    col_w = (W - lbl_w) / 2

    def gender_head(kind, text):
        icon = 30 * v
        tw = pdfmetrics.stringWidth(text, F["serif_bold"], 23.5 * v)
        t = Table([[_CaIcon(kind, icon), Paragraph(text, gender_s)]],
                  colWidths=[icon + 12 * hx, tw + 4])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 0),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        t.hAlign = "CENTER"
        return t

    per = [[Paragraph("Patient Details", gender_s),
            gender_head("female", "Female (Wife)"), gender_head("male", "Male (Husband)")]]
    for lbl, fn in (
        ("Name",          lambda p: V(p.get("name", ""), is_name=True)),
        ("Hospital ID",   lambda p: ID(p.get("hospital_mr_no", "") or "NA")),
        ("PIN",           lambda p: ID(p.get("pin", ""))),
        ("Sample Number", lambda p: ID(p.get("sample_number", ""))),
        ("Age / Gender",  lambda p: R(_ca_age_gender(p.get("gender_age", "")))),
        # Each partner's sample is drawn and received separately.
        ("Collection Date",     lambda p: R(_clean_display(p.get("collection_date", "")) or MISSING)),
        ("Sample Receipt Date", lambda p: R(_clean_display(p.get("receipt_date", "")) or MISSING)),
    ):
        per.append([Paragraph(lbl, lbl_s), fn(female), fn(male)])

    row_h = 36 * v
    pad_l = 24 * hx
    per_t = Table(per, colWidths=[lbl_w, col_w, col_w],
                  rowHeights=[55 * v] + [None] * (len(per) - 1))
    per_t.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 1), (-1, -1), 6.5 * v),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6.5 * v),
        ("TOPPADDING",    (0, 0), (-1, 0), 0),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
        ("LEFTPADDING",   (0, 0), (0, -1), pad_l),
        # Header row (including the top-left corner over the label column)
        # is filled and outlined, so the table is a closed rectangle with no
        # empty notch under the section bar.
        ("BACKGROUND",    (0, 0), (-1, 0), C_CA_FILL),
        ("BACKGROUND",    (0, 1), (0, -1), C_CA_FILL),
        ("BOX",           (0, 0), (-1, -1), 0.6, C_CA_LINE),
        ("LINEABOVE",     (0, 1), (-1, -1), 0.6, C_CA_LINE),
        ("LINEBEFORE",    (1, 0), (-1, -1), 0.6, C_CA_LINE),
    ]))
    elems.append(per_t)
    elems.append(Spacer(1, 10 * v))

    specimen = _shared("specimen", "Blood - EDTA").replace(" - ", " – ")
    shared = [
        [Paragraph("Indication", lbl_s),        V(_shared("diagnosis", "RPL"))],
        [Paragraph("Hospital / Clinic", lbl_s), V(_shared("hospital_clinic"), is_name=True)],
        [Paragraph("Specimen", lbl_s),          V(specimen)],
        [Paragraph("Report Date", lbl_s),       V(_clean_display(_shared("report_date")) or MISSING)],
    ]
    sh_t = Table(shared, colWidths=[lbl_w, W - lbl_w])
    sh_t.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6.5 * v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5 * v),
        ("LEFTPADDING",   (0, 0), (0, -1), pad_l),
        ("BACKGROUND",    (0, 0), (0, -1), C_CA_FILL),
        ("LINEBELOW",     (0, 0), (-1, -1), 0.6, C_CA_LINE),
        ("LINEABOVE",     (0, 0), (-1, 0), 0.6, C_CA_LINE),
        ("LINEBEFORE",    (1, 0), (1, -1), 0.6, C_CA_LINE),
        ("LINEBEFORE",    (0, 0), (0, -1), 0.6, C_CA_LINE),
        ("LINEAFTER",     (-1, 0), (-1, -1), 0.6, C_CA_LINE),
    ]))
    elems.append(sh_t)
    elems.append(Spacer(1, 35 * v))

    # ---- HLA Typing Profile --------------------------------------------------
    LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    prof = [[Paragraph("Individual", th_s)] + [Paragraph(f"HLA-{l}", th_s) for l in LOCI]]

    def alleles(person, locus):
        pair = (person.get("hla") or {}).get(locus) or [None, None]
        a1 = _ca_full_allele(person, locus, 0) if pair and pair[0] else MISSING
        a2 = _ca_full_allele(person, locus, 1) if len(pair) > 1 and pair[1] else MISSING
        txt = f"{_clean_display(a1)}<br/>{_clean_display(a2)}"
        if locus == "C":
            txt = (f"<font name='{F['sans_semi']}' color='#1C62B0'>{txt}</font>")
        return Paragraph(txt, allele_s)

    def who(kind, l1, l2):
        icon = 30 * v
        t = Table([[_CaIcon(kind, icon), Paragraph(f"{l1}<br/>({l2})", who_s)]],
                  colWidths=[icon + 14 * hx, 175 * hx - icon - 14 * hx - 16 * hx])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                               ("TOPPADDING", (0, 0), (-1, -1), 0),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        return t

    prof.append([who("female", "Female", "Maternal")] + [alleles(female, l) for l in LOCI])
    prof.append([who("male", "Male", "Paternal")] + [alleles(male, l) for l in LOCI])

    widths_px = [175, 136, 135, 134, 142, 143, 143]
    cw = [p * hx for p in widths_px]
    cw[-1] = W - sum(cw[:-1])
    prof_t = Table(prof, colWidths=cw, rowHeights=[47 * v, 69 * v, 69 * v])
    prof_t.setStyle(TableStyle([
        ("BACKGROUND",     (0, 0), (-1, 0), C_CA_FILL),
        ("ROUNDEDCORNERS", [8 * hx] * 4),
        ("BOX",            (0, 0), (-1, -1), 0.6, C_CA_BOX),
        ("INNERGRID",      (0, 0), (-1, -1), 0.6, C_CA_LINE),
        ("VALIGN",         (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",     (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING",  (0, 0), (-1, -1), 0),
        ("LEFTPADDING",    (0, 0), (-1, -1), 3),
        ("RIGHTPADDING",   (0, 0), (-1, -1), 3),
        ("LEFTPADDING",    (0, 1), (0, -1), 16 * hx),
    ]))
    elems.append(bar("HLA Typing Profile"))
    elems.append(Spacer(1, 17 * v))
    elems.append(prof_t)
    # "For more allele details click here" -> the auto-built full-resolution
    # allele-detail workbook (same feature as the RPL reports). Hidden when the
    # Sheet Link option is off or there is no URL.
    link_url = (case.get("patient") or {}).get("gsheet_url", "").strip()
    if case.get("include_gsheet_link", True) and link_url:
        link_s = ps("_ca_link", F["sans"], 19, C_CA_TEXT, TA_RIGHT, 1.25)
        elems.append(Spacer(1, 8 * v))
        elems.append(Paragraph(
            f'For more allele details <link href="{_xml_escape_attr(link_url)}" color="#1F497D">'
            f'<u>click here</u></link>', link_s))
        elems.append(Spacer(1, 22 * v))
    else:
        elems.append(Spacer(1, 35 * v))

    # ---- Couple HLA Summary --------------------------------------------------
    match_str = (rpl_ref.get("match_str") or "").strip() or MISSING
    match_pct = (rpl_ref.get("match_pct") or "").strip() or MISSING
    cutoff    = (rpl_ref.get("couple_sharing_cutoff") or "").strip() or COUPLE_SHARING_CUTOFF

    # (illustration, fallback vector icon, caption, value, icon x, text x, column right edge) in ref px
    stats = [
        ("alleles", "dna",       ["No. of", "Matched Alleles"], match_str, 10, 142, 303),
        ("couple",  "couple",    ["HLA Matching", "Between Couple"], match_pct, 321, 453, 645),
        ("immune",  "pregnancy", ["HLA Sharing for", "Recurrent Miscarriage /", "RIF (Cut-off)"], cutoff, 663, 795, 1000),
    ]

    def draw_summary(c, w, h):
        _ca_round_fill(c, 0, 0, w, h, 12 * hx, colors.white, stroke=C_CA_BOX, stroke_w=0.9)
        c.setStrokeColor(C_CA_BOX)
        c.setLineWidth(0.9)
        for dx in (311, 653):
            c.line(dx * hx, h * 0.18, dx * hx, h * 0.82)
        isz = 126 * v
        cap_sz = 19.5 * v
        for img_key, kind, cap, val, ix, tx, right in stats:
            img = _CA_STAT_IMAGES.get(img_key)
            if img and os.path.exists(img):
                c.drawImage(img, ix * hx, (h - isz) / 2, isz, isz, mask="auto")
            else:
                vsz = 90 * v
                _ca_draw_icon(c, kind, ix * hx + (isz - vsz) / 2, (h - vsz) / 2, vsz)
            val = _clean_display(val) or MISSING
            # Value shrinks to fit the column ("12 of 12" is the widest case).
            avail = (right - tx) * hx
            big_sz = 50 * v
            tw = pdfmetrics.stringWidth(val, F["serif_bold"], big_sz)
            if tw > avail:
                big_sz *= avail / tw
            lead = cap_sz * 1.33
            block = lead * len(cap) + 50 * v * 1.05
            top = h / 2 + block / 2
            _ca_draw_lines(c, cap, tx * hx, top, F["serif"], cap_sz, lead, C_CA_NAVY)
            c.setFont(F["serif_bold"], big_sz)
            c.setFillColor(C_CA_ACCENT)
            c.drawString(tx * hx - 2 * hx, top - lead * len(cap) - 50 * v * 0.88, val)

    elems.append(bar("Couple HLA Summary"))
    elems.append(Spacer(1, 25 * v))
    elems.append(_CaCanvasBlock(W, 161 * v, draw_summary))
    elems.append(Spacer(1, 39 * v))

    # ---- HLA-C typing --------------------------------------------------------
    # (The "Paternal HLA-C Based Risk" card was removed at the lab's request;
    # the auto/manual risk is still computed into rpl_reference but not printed.)
    gen_f = _ca_hla_c_display(hla_c_female)
    gen_m = _ca_hla_c_display(hla_c_male)

    def draw_cards(c, w, h):
        _ca_round_fill(c, 0, 0, w, h, 12 * hx, C_CA_FILL, C_CA_FILL_2,
                       stroke=colors.HexColor("#CFE0F2"), stroke_w=0.5)
        # One full-width card: label | Maternal | Paternal, thirds of the width.
        c.setStrokeColor(C_CA_DIVIDER)
        c.setLineWidth(0.8)
        for dx in (336, 672):
            c.line(dx * hx, h * 0.22, dx * hx, h * 0.78)
        lab_sz = 25 * v
        c.setFillColor(C_CA_NAVY)
        c.setFont(F["serif_bold"], lab_sz)
        c.drawString(31 * hx, h / 2 - lab_sz * 0.36, "HLA-C Typing")
        cap_sz = 17.5 * v
        gen_sz = 34 * v
        for cx, who_lbl, gen in ((504, "Maternal", gen_f), (840, "Paternal", gen_m)):
            top = h / 2 + (cap_sz * 1.3 * 2 + gen_sz) / 2
            c.setFillColor(C_CA_NAVY)
            c.setFont(F["serif_bold"], cap_sz)
            c.drawCentredString(cx * hx, top - cap_sz * 0.85, who_lbl)
            c.setFont(F["serif"], cap_sz)
            c.drawCentredString(cx * hx, top - cap_sz * 0.85 - cap_sz * 1.3, "HLA-C Genotype")
            c.setFont(F["serif_bold"], gen_sz)
            c.setFillColor(C_CA_ACCENT)
            c.drawCentredString(cx * hx, top - cap_sz * 2.6 - gen_sz * 0.86, gen)

    elems.append(_CaCanvasBlock(W, 111 * v, draw_cards))

    # ---- Remarks (only when entered) ----------------------------------------
    remark_texts = []
    for person in (female, male):
        raw = _clean_display(person.get("remarks", "") or "")
        if raw and raw != MISSING:
            remark_texts.append(_normalize_hla_alleles(raw))
    if remark_texts:
        elems.append(Spacer(1, 18 * v))
        elems.append(Paragraph(f"<font name='{F['sans_semi']}'>Remarks:</font> " +
                               "<br/>".join(remark_texts), rem_s))
    return elems


def _build_couple_analysis(case: dict, S: dict) -> list:
    """
    couple_analysis — single-page "HLA Typing – Couple Analysis" report laid
    out like the reference design: title → Patient Details (incl. per-partner dates) →
    HLA Typing Profile → Couple HLA Summary → HLA-C
    typing card. No methodology, background, disclaimers, link or signatures.

    The largest scale (<= reference proportions) whose content still fits the
    letterhead frame is used, so it always stays on one page.
    """
    frame_h = case.get("_ca_frame_h") or (PAGE_H - 90 * mm)

    def total_h(elems):
        return sum(e.wrap(CONTENT_W - 12, PAGE_H)[1] for e in elems)

    k = 1.0
    elems = _ca_story(case, k)
    while total_h(elems) > frame_h and k > 0.5:
        k -= 0.01
        elems = _ca_story(case, k)
    return elems


def _rpl_single_patient_table(patient: dict, S: dict, comment_text: str = "") -> Table:
    """
    Unified 3-column patient + HLA table for the single RPL report.
    Mirrors the RPL couple table format (white background, black 0.5 pt grid)
    but contains only the patient â no donor columns.

    Column layout:
      col 0  label          24.6 % of CONTENT_W
      col 1  allele-1/val   37.7 %
      col 2  allele-2       37.7 %
    Demographic rows SPAN cols 1â2 so the value fills the whole right area.
    HLA rows use all three columns (label | allele1 | allele2).
    """
    cw = CONTENT_W
    _label_w = cw * 0.38
    _data_w  = (cw * (1 - 0.246)) / 4
    col_w = [_label_w, _data_w, _data_w]

    def RL(t): return Paragraph(f"<b>{t}</b>", S["rpl_lbl"])
    def RV(t, is_name=False): return Paragraph(_title_case(_clean_display(t), is_name=is_name), S["rpl_val"])
    def RR(t): return Paragraph(_clean_display(t), S["rpl_val"])
    _RAW_LABELS = {"PIN", "Sample Number"}
    _NAME_LABELS = {"Name", "Hospital/Clinic"}
    def RVC(label, val):
        if label in _RAW_LABELS:
            return RR(val)
        return RV(val, is_name=label in _NAME_LABELS)
    def HL(t): return Paragraph(f"<b>{t}</b>", S["rpl_hla_lbl"])
    def HV(t): return Paragraph(_clean_display(t), S["rpl_hla_val"])
    def E():   return Paragraph("", S["rpl_lbl"])

    data   = []
    spans  = []

    demo_labels = [
        "Name", "Relationship stated/ Claimed", "Age/Gender",
        "Hospital MR No",
        "Diagnosis", "Referred By", "Hospital/Clinic",
        "PIN", "Sample Number", "Specimen",
        "Collection Date", "Sample receipt date", "Report date",
    ]
    demo_vals = [
        patient.get("name", ""),
        patient.get("relationship", "") or "NA",
        _normalize_age(patient.get("gender_age", "")),
        patient.get("hospital_mr_no", "") or "NA",
        patient.get("diagnosis") or "NA",
        _norm_referred_by(patient.get("referred_by", "")),
        patient.get("hospital_clinic", ""),
        patient.get("pin", ""),
        patient.get("sample_number", ""),
        patient.get("specimen") or "Blood - EDTA",
        patient.get("collection_date", ""),
        patient.get("receipt_date", ""),
        patient.get("report_date", ""),
    ]

    for i, (lbl, val) in enumerate(zip(demo_labels, demo_vals)):
        data.append([RL(lbl), RVC(lbl, val), E()])
        spans.append(("SPAN", (1, i), (2, i)))

    hla_start = len(data)

    LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]
    p_hla = patient.get("hla", {})
    for locus in LOCI:
        pa = p_hla.get(locus, [None, None])
        a1 = _strip_prefix(pa[0]) if pa and pa[0] else MISSING
        a2 = _strip_prefix(pa[1]) if pa and len(pa) > 1 and pa[1] else MISSING
        data.append([HL(f"HLA-{locus}*"), HV(a1), HV(a2)])

    if comment_text:
        data.append([Paragraph(comment_text, S["comment"]), "", ""])
        spans.append(("SPAN", (0, len(data) - 1), (2, len(data) - 1)))

    t = Table(data, colWidths=col_w)
    style_cmds = [
        ("BACKGROUND",    (0, 0), (-1, -1),              WHITE),
        ("TEXTCOLOR",     (0, 0), (-1, -1),  BLACK),
        ("GRID",          (0, 0), (-1, -1),  0.3, C_RPL_BORDER),
        ("ALIGN",         (0, 0), (-1, -1),  "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1),  "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1),  4),
        ("BOTTOMPADDING", (0, 0), (-1, -1),  4),
        ("ALIGN",         (0, 0), (0, -1),   "LEFT"),
        ("LEFTPADDING",   (0, 0), (0, -1),   6),
        ("ALIGN",         (1, hla_start), (2, -1), "CENTER"),
    ]
    for sp in spans:
        style_cmds.append(sp)

    t.setStyle(TableStyle(style_cmds))
    return t


def _build_single_rpl(case: dict, S: dict) -> list:
    """
    single_rpl â Single RPL patient layout matching the reference PDF:
      Page 1: unified patient-info + HLA table (RPL style, no donor)
              + Reference section (Maternal HLA-C Type only)
      Page 1+: methodology + BACKGROUND + DISCLAIMERS + signatures
    """
    patient     = case["patient"]
    rpl_ref     = case.get("rpl_reference", {})
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "single_rpl", case.get("nabl", True))

    elems = []

    # Remarks render as the table's own bottom row (boxed with the rest of
    # the patient/HLA data), not a separate floating paragraph below it.
    _rpl_rmk = _clean_display(patient.get("remarks", "") or "")
    _rpl_rmk = _normalize_hla_alleles(_rpl_rmk) if _rpl_rmk else ""
    if _rpl_rmk == MISSING:
        _rpl_rmk = ""
    if len(_rpl_rmk) > 600:
        _rpl_rmk = _rpl_rmk[:580] + "..."
    _rpl_rmk_comment = f"<b>Remarks</b>: {_rpl_rmk}" if _rpl_rmk else ""

    elems.append(_rpl_single_patient_table(patient, S, comment_text=_rpl_rmk_comment))
    elems.append(Spacer(1, 3 * mm))

    hla_c_p = rpl_ref.get("hla_c_patient", "")
    if not hla_c_p:
        pc = patient.get("hla", {}).get("C", [None, None])
        from hla_data_parser import c_supertype as _c_supertype
        ct1 = _c_supertype(pc[0]) if pc and pc[0] else None
        ct2 = _c_supertype(pc[1]) if pc and len(pc) > 1 and pc[1] else None
        hla_c_p = ", ".join(filter(None, [ct1, ct2]))

    _ga = (patient.get("gender_age", "") or "").lower()
    _is_male = "male" in _ga and "female" not in _ga
    _hla_c_lbl = "Paternal HLA-C Type" if _is_male else "Maternal HLA-C Type"

    if hla_c_p:
        c_data = [
            [Paragraph(f"<b>{_hla_c_lbl}</b>", S["rpl_lbl_center"])],
            [Paragraph(_clean_display(hla_c_p), S["rpl_val"])],
        ]
        c_t = Table(c_data, colWidths=[CONTENT_W * 0.40])
        c_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
            ("TEXTCOLOR",     (0, 0), (-1, -1), BLACK),
            ("GRID",          (0, 0), (-1, -1), 0.5, C_RPL_BORDER),
            ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elems.append(KeepTogether([
            Paragraph("<b>Reference:</b>", S["ref_hdr_black"]),
            c_t,
            Spacer(1, 3 * mm),
        ]))

    methodology_items = _methodology_block(case, S)
    elems.extend(methodology_items)

    elems.append(Paragraph("<b>BACKGROUND</b>",      S["section_hdr_black"]))
    elems.append(Paragraph(SINGLE_RPL_BACKGROUND,    S["justify"]))
    elems.append(Spacer(1, 2 * mm))
    disclaimers_items = [Paragraph("<b>DISCLAIMERS</b>", S["section_hdr_black"])]
    for i, disc in enumerate(SINGLE_RPL_DISCLAIMERS, 1):
        disclaimers_items.append(Paragraph(f"{i}.  {disc}", S["disc_item_flush"]))
    elems.append(KeepTogether(disclaimers_items[:2]))
    elems.extend(disclaimers_items[2:])

    elems.extend(_gsheet_link_block(case, S))
    elems.append(Spacer(1, 4 * mm))
    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _sl_info_table(patient: dict, S: dict) -> Table:
    """
    5-row, 6-column patient info table for Single Locus reports.
    Separates Gender and Age into distinct rows (unlike the combined NGS table).
    Column order: label | colon | value || label | colon | value
    """
    cw = CONTENT_W
    _ga = _normalize_age(patient.get("gender_age", ""))
    if "/" in _ga:
        _parts = [p.strip() for p in _ga.split("/", 1)]
        _gender, _age = _parts[0], _parts[1]
    else:
        _gender, _age = _ga, ""

    col_w = [cw * 0.190, cw * 0.025, cw * 0.285,
             cw * 0.260, cw * 0.025, cw * 0.215]

    def L(t): return Paragraph(f"<b>{t}</b>", S["lbl"])
    def C():  return Paragraph("<b>:</b>",     S["lbl"])
    def V(t): return Paragraph(_title_case(_clean_display(t)), S["val"])
    def R(t): return Paragraph(_clean_display(t), S["val"])

    rows = [
        [L("Patient name"),   C(), V(patient.get("name", "")),
         L("PIN"),                    C(), R(patient.get("pin", ""))],
        [L("Gender"),         C(), V(_gender),
         L("Sample Number"),          C(), R(patient.get("sample_number", ""))],
        [L("Age"),            C(), V(_age),
         L("Sample collection date"), C(), V(patient.get("collection_date", ""))],
        [L("Specimen"),       C(), R(patient.get("specimen") or "Blood - EDTA"),
         L("Sample receipt date"),    C(), V(patient.get("receipt_date", ""))],
        [L("Hospital/Clinic"), C(), V(patient.get("hospital_clinic", "")),
         L("Report date"),            C(), V(patient.get("report_date", ""))],
    ]

    t = Table(rows, colWidths=col_w)
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (1, 0), (1, -1),  0),
        ("RIGHTPADDING",  (1, 0), (1, -1),  2),
        ("LEFTPADDING",   (4, 0), (4, -1),  0),
        ("RIGHTPADDING",  (4, 0), (4, -1),  2),
    ]))
    return t


def _build_single_locus(case: dict, S: dict) -> list:
    """
    Single-locus HLA typing report (Luminex reverse SSO method).
    Single-page layout:  Title â patient info â Method â Result table â Signatures.
    Result table has an orange header row (LOCUS | HLA-{locus}*), numbered allele
    rows, and an optional note row that spans both columns.
    """
    patient     = case.get("patient", {})
    nabl        = case.get("nabl", True)
    locus       = (case.get("locus", "") or "C").strip()
    allele1     = (case.get("sl_allele1", "") or "").strip()
    allele2     = (case.get("sl_allele2", "") or "").strip()
    sl_note     = (case.get("sl_note",    "") or "").strip()
    _rmk_display = _clean_display(patient.get("remarks", "")) or ""
    if _rmk_display == MISSING:
        _rmk_display = ""
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "single_locus", nabl)

    F_BOLD = _f("Calibri-Bold", "Helvetica-Bold")
    F_REG  = _f("Calibri",      "Helvetica")

    C_SL_SEC  = colors.HexColor("#2C6BAA")

    _title_s = ParagraphStyle("_sl_title", fontName=F_BOLD, fontSize=20,
                               textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=26)
    _hdr_s   = ParagraphStyle("_sl_hdr",   fontName=F_BOLD, fontSize=13,
                               textColor=C_SL_SEC, leading=16, spaceBefore=0, spaceAfter=0)
    _body_s  = ParagraphStyle("_sl_body",  fontName=F_REG,  fontSize=10,
                               textColor=BLACK, leading=13, alignment=TA_JUSTIFY, spaceAfter=1)
    _cell_s  = ParagraphStyle("_sl_cell",  fontName=F_BOLD, fontSize=11,
                               textColor=BLACK, leading=14, alignment=TA_CENTER)
    _val_s   = ParagraphStyle("_sl_val",   fontName=F_REG,  fontSize=11,
                               textColor=BLACK, leading=14, alignment=TA_CENTER)

    def _sec(text):
        return [
            Paragraph(f"<b>{text}</b>", _hdr_s),
            HRFlowable(width="100%", thickness=0.1, color=colors.grey),
            Spacer(1, 1 * mm),
        ]

    elems = []

    elems.append(Paragraph(f"<b>HLA-{locus}*</b>", _title_s))
    elems.append(Spacer(1, 1 * mm))

    elems.append(_sl_info_table(patient, S))
    elems.append(Spacer(1, 1 * mm))

    elems.extend(_sec("Method"))
    for para_text in SINGLE_LOCUS_METHODOLOGY:
        elems.append(Paragraph(para_text, _body_s))
    elems.append(Spacer(1, 1 * mm))

    _result_heading = _sec("Result")

    _col_w = [CONTENT_W * 0.12, CONTENT_W * 0.25]

    result_rows = [
        [Paragraph("<b>LOCUS</b>",          _cell_s),
         Paragraph(f"<b>HLA-{locus}*</b>", _cell_s)],
        [Paragraph("1", _val_s), Paragraph(_clean_display(allele1) or MISSING, _val_s)],
        [Paragraph("2", _val_s), Paragraph(_clean_display(allele2) or MISSING, _val_s)],
    ]
    style_cmds = [
        ("BACKGROUND",    (0, 0), (-1, 0),   C_HLA_HDR),
        ("BACKGROUND",    (0, 1), (-1, -1),  C_INFO_BG),
        ("TEXTCOLOR",     (0, 0), (-1, -1),  BLACK),
        ("INNERGRID",     (0, 0), (-1, -1),  0.25, WHITE),
        ("ALIGN",         (0, 0), (-1, -1),  "CENTER"),
        ("VALIGN",        (0, 0), (-1, -1),  "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1),  4),
        ("BOTTOMPADDING", (0, 0), (-1, -1),  4),
    ]
    if sl_note:
        note_row_idx = len(result_rows)
        result_rows.append(
            [Paragraph(f"({_clean_display(sl_note)})", _val_s),
             Paragraph("", _val_s)]
        )
        style_cmds.append(("SPAN", (0, note_row_idx), (1, note_row_idx)))

    result_t = Table(result_rows, colWidths=_col_w)
    result_t.hAlign = "CENTER"
    result_t.setStyle(TableStyle(style_cmds))

    remarks_items = []
    if _rmk_display:
        remarks_items = [
            Spacer(1, 2 * mm),
            Paragraph(f"<b>Remarks:</b> {_rmk_display}", _body_s),
        ]

    sig_items = _signature_block(signatories, S)
    elems.append(KeepTogether(
        _result_heading + [result_t] + remarks_items + [Spacer(1, 1 * mm)] + (sig_items or [])
    ))

    return elems



def _build_hla_c(case: dict, S: dict) -> list:
    """
    HLA-C report â fixed-locus layout matching the reference PDF:
    Title â patient info â Test Details â Typing Result â Remarks â
    [page break] â Disclaimer â Reference â Signatures.
    """
    patient     = case.get("patient", {})
    nabl        = case.get("nabl", True)
    allele1     = (case.get("hlac_allele1", "") or "").strip()
    allele2     = (case.get("hlac_allele2", "") or "").strip()
    remark      = (case.get("hlac_remark",  "") or "").strip()
    signatories = case.get("signatories") or hla_assets.get_default_signatories(
        "hla_c", nabl)

    is_poc = "poc" in (patient.get("specimen", "") or "").lower()

    _gender_part = _normalize_age(patient.get("gender_age", "")).split("/", 1)[0].strip().lower()
    _parent_label = "Paternal" if _gender_part.startswith("m") else "Maternal"

    F_BOLD = _f("Calibri-Bold", "Helvetica-Bold")
    F_REG  = _f("Calibri",      "Helvetica")

    C_HC_SEC = colors.HexColor("#2C6BAA")

    _title_s = ParagraphStyle("_hc_title", fontName=F_BOLD, fontSize=20,
                               textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=26)
    _hdr_s   = ParagraphStyle("_hc_hdr",   fontName=F_BOLD, fontSize=13,
                               textColor=C_HC_SEC, leading=16, spaceBefore=2, spaceAfter=0)
    _body_s  = ParagraphStyle("_hc_body",  fontName=F_REG,  fontSize=11,
                               textColor=BLACK, leading=14, alignment=TA_JUSTIFY, spaceAfter=2)
    _lbl_l_s = ParagraphStyle("_hc_lbl_l", fontName=F_BOLD, fontSize=11,
                               textColor=BLACK, leading=14, alignment=TA_LEFT)
    _val_c_s = ParagraphStyle("_hc_val_c", fontName=F_REG,  fontSize=11,
                               textColor=BLACK, leading=14, alignment=TA_CENTER)
    _ref_s   = ParagraphStyle("_hc_ref",   fontName=F_REG,  fontSize=9.5,
                               textColor=BLACK, leading=12.5, alignment=TA_JUSTIFY, spaceAfter=2)

    def _sec(text):
        return [
            Paragraph(f"<b>{text}</b>", _hdr_s),
            HRFlowable(width="100%", thickness=0.1, color=colors.grey),
            Spacer(1, 1 * mm),
        ]

    elems = []

    elems.append(Paragraph("<b>HLA-C*</b>", _title_s))
    elems.append(Spacer(1, 2 * mm))

    elems.append(_sl_info_table(patient, S))
    elems.append(Spacer(1, 2 * mm))

    elems.extend(_sec("Test Details"))
    for para_text in HLA_C_METHODOLOGY:
        elems.append(Paragraph(para_text, _body_s))
    elems.append(Spacer(1, 2 * mm))

    if is_poc:
        elems.extend(_sec("Result"))
        elems.append(Spacer(1, 3 * mm))

        _poc_name = _clean_display(_title_case(patient.get("name", "")))
        _poc_name_val = f"POC of {_poc_name}" if _poc_name else MISSING
        _col_w = [CONTENT_W * 0.20, CONTENT_W * 0.30]

        result_rows = [
            [Paragraph("<b>Name</b>", _val_c_s),
             Paragraph(_poc_name_val, _val_c_s)],
            [Paragraph("<b>POC HLA-C<br/>Type</b>", _val_c_s),
             Paragraph(_clean_display(remark) or MISSING, _val_c_s)],
        ]
        result_t = Table(result_rows, colWidths=_col_w)
        result_t.hAlign = "CENTER"
        result_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elems.append(result_t)
    else:
        elems.extend(_sec("Typing Result"))
        elems.append(Spacer(1, 3 * mm))

        _col_w = [CONTENT_W * 0.18, CONTENT_W * 0.18, CONTENT_W * 0.18]

        result_rows = [
            [Paragraph("Name", _lbl_l_s),
             Paragraph(_clean_display(_title_case(patient.get("name", ""))) or MISSING, _val_c_s),
             ""],
            [Paragraph("<b>HLA-C*</b>", _lbl_l_s),
             Paragraph(_clean_display(allele1) or MISSING, _val_c_s),
             Paragraph(_clean_display(allele2) or MISSING, _val_c_s)],
        ]
        result_t = Table(result_rows, colWidths=_col_w)
        result_t.hAlign = "CENTER"
        result_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("SPAN",          (1, 0), (2, 0)),
        ]))
        elems.append(result_t)
        elems.append(Spacer(1, 2 * mm))

        elems.extend(_sec("Remarks"))
        elems.append(Spacer(1, 3 * mm))

        _rem_w = [CONTENT_W * 0.40]
        rem_t = Table([
            [Paragraph(f"<b>{_parent_label} HLA-C Type</b>", _val_c_s)],
            [Paragraph(remark or MISSING, _val_c_s)],
        ], colWidths=_rem_w)
        rem_t.hAlign = "CENTER"
        rem_t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), WHITE),
            ("GRID",          (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elems.append(rem_t)

    elems.append(Spacer(1, 4 * mm))
    elems.append(KeepTogether(
        _sec("Disclaimer") + [Paragraph(HLA_C_DISCLAIMER, _body_s)]
    ))
    elems.append(Spacer(1, 2 * mm))

    elems.extend(_sec("Reference"))
    for ref_text in HLA_C_REFERENCES:
        elems.append(Paragraph(ref_text, _ref_s))
    elems.append(Spacer(1, 4 * mm))

    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _make_numbered_canvas_class(hf_instance):
    """
    Return a canvasmaker class that performs a single-pass two-phase render:
      Phase 1 (showPage calls): record each page's canvas state.
      Phase 2 (save):          replay each page, drawing header/footer with the
                               now-known total page count before writing to PDF.

    This eliminates the need for an upfront page-count estimate and ensures
    "Page X of N" always shows the real N (Fix 4).
    """
    from reportlab.pdfgen import canvas as _pdfcanvas

    class _NumberedCanvas(_pdfcanvas.Canvas):
        def __init__(self, filename, **kwargs):
            _pdfcanvas.Canvas.__init__(self, filename, **kwargs)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total_pages = len(self._saved_page_states)
            hf_instance.total_pages = total_pages
            for state in self._saved_page_states:
                self.__dict__.update(state)
                page_num = self._pageNumber
                class _FakeDoc:
                    pass
                _FakeDoc.page = page_num
                hf_instance(self, _FakeDoc())
                _pdfcanvas.Canvas.showPage(self)
            _pdfcanvas.Canvas.save(self)

    return _NumberedCanvas



CDC_COMMENTS = [
    "Positive crossmatch is contraindicated in solid organ transplantation.",
    "The test should be performed within one week before transplantation.",
    "The test is AHG augmented, which increases the sensitivity of the test.",
    "Test performed with incubation of 37°C.",
    "The test is done with DTT and without DTT treatment of the recipient's serum. "
    "This step differentiates the presence of IgM antibody from IgG antibody.",
]


DSA_COMMENTS = [
    "DSA crossmatch is a lysate based crossmatch done by LuminexXmap technology.",
    "The assay detects only Anti HLA antibodies against HLA Class I and HLA Class II.",
    "The presence of DSA may lead to acute, hyperacute or chronic antibody mediated rejection of solid organs or bone marrow transplants.",
    "Results must be correlated clinically and with other antibody detection tests.",
    "PRA screening is another useful adjunct to detect reactivity against Anti DQB1 and Anti HLA C.",
    "Patients develop anti HLA antibodies by sensitization through prior transplant, blood transfusion(s), infections, and pregnancy.",
]
DSA_RECOMMENDATIONS = [
    "It is strongly recommended to correlate the result in the context of clinical findings, and other laboratory data to arrive at accurate diagnosis, prognosis or for therapeutic decision.",
    "The test results relate specifically to the sample received in the lab and are presumed to have been generated and transported per specific instructions given by the physicians/laboratory",
]

SAB_METHODOLOGY = (
    "The test is based on the Luminex technology. The Single Antigen Class I "
    "/Class II beads are designed to detect IgG antibodies to HLA Class I "
    "/Class II glycoproteins. The SAB Class I /Class II are composed of "
    "different Luminex Beads to which purified recombinant Class I /Class II "
    "HLA glycoproteins are conjugated. The presence or absence of antibodies "
    "in the sera depends on the antigen/antibody binding on these beads that "
    "is detected by the Luminex optic system."
)
SAB_INTERPRETATION = (
    "The level of antibody is measured as a Mean Fluorescent Intensity (MFI), "
    "and if MFI is >= 1000 is considered as significant."
)
SAB_COMMENTS_LIST = [
    "MFI for individual alleles are attached in the appendix section.",
    "This test detects anti-HLA IgG antibodies sensitization status & differentiates "
    "between Donor specific antibodies and non-donor specific antibodies.",
    "The test is important to detect anti HLA antibodies in potential recipients "
    "pre and post transplantation",
]
SAB_LIMITATIONS = [
    "The reported results are for information and are subject to confirmation and "
    "interpretation by the referring doctor.",
    "The tests results relate specifically to the sample received in the lab and are "
    "presumed to have been generated and transported per specific instructions given "
    "by the physicians/laboratory.",
    "The test results are not to be considered as diagnosis of any diseases. These "
    "findings are meant to aid the clinician in taking a vital healthcare decision "
    "and serve as a guide for providing the appropriate treatment.",
]

KIR_GENES = [
    "2DL1", "2DL2", "2DL3", "2DL4", "2DL5",
    "2DS1", "2DS2", "2DS3", "2DS4", "2DS5",
    "3DL1", "3DL2", "3DL3", "3DS1", "2DP1", "3DP1",
]
KIR_B_GENES = {"2DL2", "2DL5", "2DS1", "2DS2", "2DS3", "2DS5", "3DS1"}

KIR_METHOD = (
    "KIR genotyping is a genetic test that allows the <b>maternal killer immune-globulin-like "
    "receptor (KIR)</b> gene repertoire of a patient to be determined. Through a PCR-SSP analysis "
    "of 16 KIR genes (2DL1, 2DL2, 2DL3, 2DL4, 2DL5, 2DS1, 2DS2, 2DS3, 2DS4, 2DS5, 3DL1, 3DL2, "
    "3DL3, 3DS1, 2DP1 and 3DP1) it is possible to establish KIR genotype for a particular patient "
    "and hence the risks of an altered maternal immune response to the embryo."
)
KIR_TEST_DETAILS = (
    "KIR Typing by Luminex technology applies SSO DNA typing method. Target DNA is PCR-amplified "
    "using a group-specific primer and the PCR product is biotinylated, which allows it to be "
    "detected using R-Phycoerythrin conjugated Streptavidin (SAPE).\n"
    "The PCR product is denatured and allowed to rehybridize complementary DNA probes conjugated "
    "to fluorescently coded microspheres. A flow analyzer identifies the fluorescent intensity of "
    "PE (phycoerythrin) on each microsphere."
)
KIR_FOOTNOTE = (
    "*If any gene 2DL2, 2DL5, 2DS1, 2DS2, 2DS3, 2DS5, and 3DS1 is present, genotype is taken "
    "as having B."
)
C_KIR_HEADING = colors.HexColor("#1F3864")


def _kir_calc_genotype(genes: dict) -> str:
    """Return 'AA' or 'AB' based on presence of B-specific KIR genes."""
    return "AB" if any(genes.get(g, "-") == "+" for g in KIR_B_GENES) else "AA"


KIR_INTERP_DISCLAIMER = (
    "KIR AB or BB genotypes have not been associated with implantation failure or pregnancy "
    "complications due to an altered maternal immune response."
)


def _kir_interp_first_line(genotype: str) -> str:
    return f"KIR {genotype} was detected in the sample analysed."


def _kir_auto_interp(genotype: str) -> str:
    return f"{_kir_interp_first_line(genotype)}\n\n{KIR_INTERP_DISCLAIMER}"

SAB_NOTE = (
    "List of allele specificities included in the panel tested are given in the table attached."
)

FLOW_COMMENTS = [
    "The flow cytometry crossmatching is used for detection of even very low "
    "concentrations of preformed antibodies present in the patient serum to "
    "the donor lymphocytes.",
    "Flow Cytometry cross matching is more reliable than the CDC cross matching "
    "as it is not complement dependent like CDC testing and it specifically "
    "detects T and B cells binding with IgG alloantibodies, reducing the "
    "background binding with NK cells and Monocytes. The test detects both "
    "complement and non-complement binding anti HLA class I and II IgG antibodies.",
    "In patients undergoing dialysis the sample needs to be collected after three "
    "days of last dialysis. Crossmatching samples need to be collected after three "
    "weeks of any blood transfusion, in case of a recent blood transfusion history.",
    "The results are expressed as positive/negative based on the Median channel "
    "shift of the test serum with respect to the Negative control.",
    "A positive flow cross match suggests increased risk of allograft rejection "
    "but is not a Contraindication for transplantation.",
    "A negative crossmatch does not imply that the donor and the patient are related.",
]
FLOW_DISCLAIMER = [
    "The tests are carried out in the lab with the presumption that the specimen "
    "belongs to the patient named or identified in the bill/test request form.",
    "The results relate specificity to the sample received in the lab and a "
    "presumed to have been generated and transported per specific instructions "
    "given by the physicians/laboratory.",
]

LUMINEX_TEST_DETAILS = [
    "HLA Typing by Luminex technology applies reverse SSO DNA typing method. Target DNA is "
    "PCR-amplified using a group-specific primer and the PCR product is biotinylated, "
    "which allows it to be detected using R-Phycoerythrin conjugated Streptavidin (SAPE).",
    "The PCR product is denatured and allowed to rehybridize complementary DNA probes "
    "conjugated to fluorescently coded microspheres. A flow analyzer identifies the "
    "fluorescent intensity of PE (phycoerythrin) on each microsphere. The assignment of "
    "the HLA typing is based on the reaction pattern compared to patterns associated with "
    "published HLA gene sequences.",
    "The number of nucleotide mismatches with each allele is determined, as well as the "
    "number of mismatches with the determined phasing data. Mismatches at exons are "
    "treated separately. A list of alleles is selected with a limited number of mismatches.",
]
LUMINEX_DISCLAIMER = (
    "The occurrence of HLA typing results and the number of different allele combinations "
    "by a SSO method for an individual may change according to the version of the IMGT/HLA "
    "database."
)
LUMINEX_REFERENCES = [
    "Terasaki, PI, Bernoco, F, Park MS, Ozturk G, Iwaki Y. Microdroplet testing for "
    "HLA-A, -B, -C, and -D antigens. American Journal of Clinical Pathology "
    "69:103-120, 1978.",
    "Slater RD, Parham P. Mutually exclusive public epitomes of HLA-A, B, C Molecules. "
    "Human Immunology 26: 85-89, 1989.",
    "The Luminex® 100 User's Manual, Luminex Corporation, PN 89-00002-00-005 Rev. B.",
    "Luminex® FLEXMAP 3D® Hardware User Manual, Luminex Corporation "
    "PN 89-00002-00-187.",
    "Ng J, Hurley CK, Baxter-Lowe LA, et al. Large-scale oligonucleotide typing for "
    "HLA-DRB1/3/4 and HLA-DQB1 is highly accurate, specific, and reliable. Tissue "
    "Antigens. 1993; 42: 473-479.",
    "Bodmer JG, Marsh SGE, Albert E, Bodmer WF, Bontrop RE, Dupont B, Erlich HA, "
    "Hansen JA, Mach B, Mayr WR, Parham P, Petersdorf EW, Sasasuki T, Schreuder GMT, "
    "Strominger JL, Svejgaard A, Terasaki PI. Nomenclature for factors of the HLA system, "
    "1998. Tissue Antigens, 53, 407-446, 1999. Human Immunology, 60, 361-395, 1999. "
    "European Journal of Immunogenetics, 26, 81-116, 1999.",
    "Colinas RJ, Bellisario R et al. Multiplexed genotyping of beta-globin variants from "
    "PCR-amplified newborn blood spot DNA by hybridization with allele-specific oligo "
    "deoxynucleotides coupled to an array of fluorescent microspheres. Clinical Chemistry "
    "46: 996-998, 2000.",
]


PRA_METHODOLOGY = "Luminex Xmap Technology"
PRA_INTERP_ROWS = [
    ("<4%",       "Negative"),
    ("4%-10%",    "Weak Positive"),
    ("11%-50%",   "Moderate Positive"),
    ("50% above", "Strong Positive"),
]
PRA_COMMENTS = [
    "The percentage positivity of this test reveals the sensitization of HLA antigen "
    "prevalent in the general population.",
    "PRA in excess of 15% indicates that a patient may have developed an anti-HLA "
    "antibody and is therefore considered sensitized [1].",
    "The test is of immense importance for monitoring immunosuppression and grading "
    "the antigens where sensitization has occurred.",
    "The results may be deceptive if the recipient has undergone multiple transplants, "
    "transfusions, and pregnancies/abortions.",
    "It has been observed that Anti Thymocyte Globulin treatment can lead to false "
    "positive result [2].",
]
PRA_RECOMMENDATIONS = [
    "It is strongly recommended to correlate the result in the context of clinical "
    "findings, and other laboratory data to arrive at accurate diagnosis, prognosis or "
    "for therapeutic decision.",
    "The test results relate specifically to the sample received in the lab and are "
    "presumed to have been generated and transported per specific instructions given by "
    "the physicians/laboratory",
]
PRA_REFERENCES = [
    "Michael D.Gautreaux; Chapter 17 - Histocompatibility Testing in the Transplant "
    "Setting; Kidney Transplantation, Bioengineering and Regeneration (2017):223-234",
    "Gloor JM, Moore SB, Schneider BA, Degoey SR, Stegall MD. The effect of "
    "antithymocyte globulin onanti-human leukocyte antigen antibody detection assays. "
    "Transplantation. 2007;84(2)",
]


def pra_result_for(pct) -> str:
    """Classify a PRA percentage into its qualitative band (per PRA_INTERP_ROWS)."""
    try:
        v = float(str(pct).replace("%", "").strip())
    except (ValueError, TypeError):
        return ""
    if v < 4:   return "Negative"
    if v <= 10: return "Weak Positive"
    if v <= 50: return "Moderate Positive"
    return "Strong Positive"



def _cdc_result_color(val: str):
    """Return the display color for a CDC/DSA result string."""
    v = val.strip().lower()
    if "negative" in v: return C_CDC_NEG
    return C_CDC_POS


_DSA_RESULT_MAP = {
    "negative":        "Negative",
    "positive":        "Positive",
    "weak positive":   "Weak Positive",
    "weakly positive": "Weak Positive",
    "weak":            "Weak Positive",
    "moderate positive": "Moderate Positive",
    "strong positive":   "Strong Positive",
    "doubtful":        "Doubtful",
    "borderline":      "Doubtful",
}


def _norm_dsa_result(val: str) -> str:
    raw = _clean_display(val).strip()
    return _DSA_RESULT_MAP.get(raw.lower(), raw) or "Negative"


def _build_cdc_report(case: dict, S: dict) -> list:
    """Return story flowables for CDC Cross match report (2 pages)."""

    patient = case.get("patient", {})
    donors  = case.get("donors", [])
    donor   = donors[0] if donors else {}
    cdc     = case.get("cdc_results", {})

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _P(text, font=F_BOLD, size=10, color=BLACK, align=TA_LEFT, leading=None):
        return Paragraph(text, ParagraphStyle("_cdc", fontName=font, fontSize=size,
            textColor=color, alignment=align, leading=leading or size + 2))

    def _clean(val):
        s = str(val).strip() if val else ""
        return s if s and s.lower() not in ("nan", "none", "") else "NA"

    def _norm(val):
        """Title-case for names/text; 'NA' fallback for empty."""
        return _title_case(_clean_display(val)) or "NA"

    def _norm_name(val):
        return _title_case(_clean_display(val), is_name=True) or "NA"

    def _raw(val):
        """No case change Ã¢â¬" for PIN, sample numbers, dates."""
        return _clean_display(val) or "NA"

    def _color_hex(c):
        """Return 6-char hex string for a reportlab color."""
        try:
            return "%02x%02x%02x" % (
                int(round(c.red * 255)),
                int(round(c.green * 255)),
                int(round(c.blue * 255)),
            )
        except Exception:
            return "000000"

    elems = []

    info_lbl_style = ParagraphStyle("_cdc_lbl", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)
    info_val_style = ParagraphStyle("_cdc_val", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)

    def IL(t): return Paragraph(f"<b>{t}</b>", info_lbl_style)
    def IV(t): return Paragraph(_norm(t),  info_val_style)
    def IR(t): return Paragraph(_raw(t),   info_val_style)
    def IC():  return Paragraph("<b>:</b>", info_lbl_style)

    cw = CONTENT_W
    info_col_w = _demography_col_widths(patient, donor)
    _demo_extra_w = 0.0
    _patient_name_disp = _norm_name(patient.get("name", ""))
    if _count_wrap_lines(_patient_name_disp, info_col_w[2] - 6, F_BOLD, 10) >= 3:
        # A patient name this long would wrap onto 3+ lines and grow the row tall
        # enough to push later content onto a fresh page. Widen the demography
        # table (both sides, via Indenter below) so the name fits within 2 lines.
        info_col_w, _demo_extra_w = _demography_col_widths_wide_name(patient, donor)

    def E(): return Paragraph("", info_lbl_style)

    def IV_name(text, col_w_pts):
        return Paragraph(_norm_name(text), info_val_style)

    info_rows = [
        [IL("Patient name"),    IC(), IV_name(patient.get("name",""), info_col_w[2]), E(), IL("Donor name"),          IC(), IV_name(donor.get("name",""), info_col_w[6])],
        [IL("Gender/ Age"),     IC(), IR(_normalize_age(patient.get("gender_age",""))),      E(), IL("Gender/ Age"),         IC(), IR(_normalize_age(donor.get("gender_age","")))],
        [IL("PIN"),             IC(), IR(patient.get("pin","")),             E(), IL("PIN"),                 IC(), IR(donor.get("pin","NA"))],
        [IL("Sample Number"),   IC(), IR(patient.get("sample_number","")),   E(), IL("Sample Number"),       IC(), IR(donor.get("sample_number","NA"))],
        [IL("Diagnosis"),       IC(), IV(patient.get("diagnosis","")),       E(), IL("Sample receipt date"), IC(), IR(donor.get("receipt_date",""))],
        [IL("Hospital/Clinic"), IC(), _fit_one_line(_norm_name(patient.get("hospital_clinic","")), info_col_w[2], info_val_style), E(), IL("Report date"), IC(), IR(donor.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (1, 0), (1, -1), 0),
        ("RIGHTPADDING",  (1, 0), (1, -1), 2),
        ("LEFTPADDING",   (3, 0), (3, -1), 0),
        ("RIGHTPADDING",  (3, 0), (3, -1), 0),
        ("LEFTPADDING",   (5, 0), (5, -1), 0),
        ("RIGHTPADDING",  (5, 0), (5, -1), 2),
    ]))
    if _demo_extra_w:
        elems.append(Indenter(left=-_demo_extra_w / 2, right=-_demo_extra_w / 2))
    elems.append(info_t)
    if _demo_extra_w:
        elems.append(Indenter(left=_demo_extra_w / 2, right=_demo_extra_w / 2))
    elems.append(Spacer(1, 1 * mm))

    _ph_w   = 28 * mm
    _ph_h   = 30 * mm
    _pc_w   = 54 * mm
    _lbl_w  = 38 * mm
    col_w_photo = [_lbl_w, _pc_w, _pc_w]

    def _photo_cell(photo_bytes):
        if photo_bytes:
            try:
                return Image(io.BytesIO(photo_bytes), width=_ph_w, height=_ph_h)
            except Exception:
                pass
        return Spacer(1, _ph_h)

    pat_photo = _photo_cell(patient.get("photo_bytes"))
    don_photo = _photo_cell(donor.get("photo_bytes"))

    p_sample_type = _clean(patient.get("sample_type", "Serum"))
    d_sample_type = _clean(donor.get("sample_type", "Sodium Heparin Whole Blood"))
    p_collect     = _clean(patient.get("collection_date", ""))
    d_collect     = _clean(donor.get("collection_date", ""))

    _GREY = C_INFO_BG

    photo_rows = [
        [Paragraph("", info_lbl_style),
         _P("PATIENT DETAILS", F_BOLD, 11, BLACK, TA_CENTER),
         _P("DONOR DETAILS",   F_BOLD, 11, BLACK, TA_CENTER)],
        [_P("Photo", F_BOLD, 10, BLACK, TA_LEFT), pat_photo, don_photo],
        [_P("Sample type",        F_REG, 10, BLACK, TA_LEFT),
         _P(p_sample_type,        F_REG, 10, BLACK, TA_CENTER),
         _P(d_sample_type,        F_REG, 10, BLACK, TA_CENTER)],
        [_P("Date of Collection", F_REG, 10, BLACK, TA_LEFT),
         _P(p_collect,            F_REG, 10, BLACK, TA_CENTER),
         _P(d_collect,            F_REG, 10, BLACK, TA_CENTER)],
    ]
    photo_t = Table(photo_rows, colWidths=col_w_photo)
    photo_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), _GREY),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (0, -1),  "LEFT"),
        ("ALIGN",         (1, 0), (2, -1),  "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("MINROWHEIGHT",  (0, 1), (-1, 1),  _ph_h + 4 * mm),
    ]))
    photo_t.hAlign = 'CENTER'
    elems.append(photo_t)
    elems.append(Spacer(1, 1 * mm))

    rel_text = _norm(_auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", "")))
    rel_para = Paragraph(
        f"<b>Relationship Of The Donor With Recipient:</b> {rel_text}",
        ParagraphStyle("_rel", fontName=F_BOLD, fontSize=10, textColor=BLACK,
                        alignment=TA_CENTER, leading=14)
    )
    rel_t = Table([[rel_para]], colWidths=[CONTENT_W])
    rel_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_CDC_REL_BG),
        ("BOX",           (0, 0), (-1, -1), 0.5, colors.HexColor("#F0AD4E")),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
    ]))
    elems.append(rel_t)
    elems.append(Spacer(1, 2 * mm))

    _C_RES_HDR = C_NGS_TITLE
    t_result = cdc.get("t_cell", "Negative")
    b_result = cdc.get("b_cell", "Negative")
    t_color_hex = _color_hex(_cdc_result_color(t_result))
    b_color_hex = _color_hex(_cdc_result_color(b_result))

    def _dtt_label(key, default="<10% Dead"):
        v = cdc.get(key, "").strip()
        v = re.sub(r"\s*cells\s*$", "", v, flags=re.IGNORECASE).strip()
        return v or default

    t_dtt_label = _dtt_label("t_with_dtt")
    b_dtt_label = _dtt_label("b_with_dtt")

    _res_style = ParagraphStyle("_rline", fontName=F_BOLD, fontSize=10, leading=14)

    _dtt_total  = CONTENT_W * 0.70
    _dtt_col_w  = [_dtt_total * 0.26, _dtt_total * 0.37, _dtt_total * 0.37]
    _dtt_hdr_bg = colors.HexColor("#FABF8F")

    dtt_hdr_s = ParagraphStyle("_dtt_h", fontName=F_BOLD, fontSize=10,
                                textColor=BLACK, alignment=TA_CENTER, leading=13)
    dtt_val_s = ParagraphStyle("_dtt_v", fontName=F_REG,  fontSize=10,
                                textColor=BLACK, alignment=TA_CENTER, leading=13)
    dtt_lbl_s = ParagraphStyle("_dtt_l", fontName=F_BOLD, fontSize=10,
                                textColor=BLACK, alignment=TA_CENTER, leading=13)

    _cdc_rmk = patient.get("remarks", "").strip()
    _cdc_donor_rmk = (donor.get("remarks", "") or "").strip()
    _row_pad  = 4 if (_cdc_rmk or _cdc_donor_rmk) else 3

    dtt_t = Table([
        [Paragraph("<b>Cells</b>",                dtt_hdr_s),
         Paragraph("<b>With DTT Treatment</b>",    dtt_hdr_s),
         Paragraph("<b>Without DTT Treatment</b>", dtt_hdr_s)],
        [Paragraph("T Cells", dtt_lbl_s),
         Paragraph(cdc.get("t_with_dtt",    "<10% Dead cells"), dtt_val_s),
         Paragraph(cdc.get("t_without_dtt", "<10% Dead cells"), dtt_val_s)],
        [Paragraph("B Cells", dtt_lbl_s),
         Paragraph(cdc.get("b_with_dtt",    "<10% Dead cells"), dtt_val_s),
         Paragraph(cdc.get("b_without_dtt", "<10% Dead cells"), dtt_val_s)],
    ], colWidths=_dtt_col_w)
    dtt_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0),  _dtt_hdr_bg),
        ("BACKGROUND",    (0, 1), (-1, -1), colors.HexColor("#E8E8E8")),
        ("INNERGRID",     (0, 0), (-1, -1), 0.5, colors.white),
        ("BOX",           (0, 0), (-1, -1), 0.5, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), _row_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), _row_pad),
    ]))
    dtt_t.hAlign = 'CENTER'

    _cdc_rmk_items = ([
        Paragraph(
            f"<b>Remarks : </b>{_clean_display(_cdc_rmk)}",
            ParagraphStyle("_cdc_rmk2", fontName=F_BOLD, fontSize=10,
                           leading=14, spaceBefore=4, spaceAfter=4)
        )
    ] if _cdc_rmk else [])
    if _cdc_donor_rmk:
        _cdc_rmk_items.append(Paragraph(
            f"<b>Donor Remarks : </b>{_clean_display(_cdc_donor_rmk)}",
            ParagraphStyle("_cdc_drmk", fontName=F_BOLD, fontSize=10,
                           leading=14, spaceBefore=4, spaceAfter=4)
        ))

    elems.append(KeepTogether([
        Paragraph("<b>Result</b>", ParagraphStyle("_cdc_sec",
            fontName=F_BOLD, fontSize=14, textColor=_C_RES_HDR, leading=18,
            spaceAfter=(2 if not _cdc_rmk else 2))),
        HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=3),
        Paragraph(
            f"<b>T cell crossmatch : </b><font color='#{t_color_hex}'><b>{t_result}</b></font>"
            f" <font color='#000000'>({t_dtt_label})</font>", _res_style),
        Paragraph(
            f"<b>B cell crossmatch : </b><font color='#{b_color_hex}'><b>{b_result}</b></font>"
            f" <font color='#000000'>({b_dtt_label})</font>", _res_style),
    ] + _cdc_rmk_items + [
        Spacer(1, 1 * mm),
        dtt_t,
    ]))

    elems.append(PageBreak())

    _sec_style = ParagraphStyle("_cdc_sec_hdr", fontName=F_BOLD, fontSize=14,
                                 textColor=C_NGS_TITLE, leading=18, spaceAfter=2)

    elems.append(Paragraph("<b>Interpretation</b>", _sec_style))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey,
                             spaceAfter=8))

    _i_hdr = ParagraphStyle("_ih", fontName=F_BOLD, fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=13)
    _i_val = ParagraphStyle("_iv", fontName=F_REG,  fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=14)
    _i_cw  = [CONTENT_W * 0.30, CONTENT_W * 0.28]

    interp_data = [
        [Paragraph("<b>Percentage of dead cells</b>", _i_hdr),
         Paragraph("<b>Results</b>",                  _i_hdr)],
        [Paragraph("0- 10 %",   _i_val), Paragraph("Negative",       _i_val)],
        [Paragraph("10%-20%",   _i_val), Paragraph("Doubtful",        _i_val)],
        [Paragraph("20%-50%",   _i_val), Paragraph("Weak Positive",   _i_val)],
        [Paragraph("50-80%",    _i_val), Paragraph("Positive",        _i_val)],
        [Paragraph(">80%",      _i_val), Paragraph("Strong Positive", _i_val)],
    ]
    interp_t = Table(interp_data, colWidths=_i_cw, hAlign="CENTER")
    interp_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0),  colors.HexColor("#FABF8F")),
        ("BACKGROUND",    (0, 1), (-1, -1), colors.HexColor("#E8E8E8")),
        ("BOX",           (0, 0), (-1, -1), 0.8, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 0.8, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elems.append(interp_t)
    elems.append(Spacer(1, 4 * mm))

    elems.append(Paragraph("<b>Comments</b>", _sec_style))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey,
                             spaceAfter=6))

    _bull_left = ParagraphStyle("_bull", fontName=F_REG, fontSize=10,
                                 leading=15, leftIndent=18, firstLineIndent=-10,
                                 spaceBefore=3, alignment=TA_LEFT)
    _bull_just = ParagraphStyle("_bull_j", fontName=F_REG, fontSize=10,
                                 leading=15, leftIndent=18, firstLineIndent=-10,
                                 spaceBefore=3, alignment=TA_JUSTIFY)
    for i, comment in enumerate(CDC_COMMENTS):
        style = _bull_just if i == len(CDC_COMMENTS) - 1 else _bull_left
        elems.append(Paragraph(f"&#x2022; {comment}", style))
    _cdc_user_comment = str(patient.get("comments", "") or "").strip()
    if _cdc_user_comment and _cdc_user_comment.lower() not in ("nan","none","na","-","--"):
        elems.append(Paragraph(f"&#x2022; {_cdc_user_comment}", _bull_just))
    elems.append(Spacer(1, 4 * mm))

    elems.extend(_signature_block(case.get("signatories", []), S))

    return elems



def _build_dsa_report(case: dict, S: dict) -> list:
    """Return story flowables for DSA Cross match report (2 pages)."""

    patient = case.get("patient", {})
    donors  = case.get("donors", [])
    donor   = donors[0] if donors else {}
    dsa     = case.get("dsa_results", {})

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _P(text, font=F_BOLD, size=10, color=BLACK, align=TA_LEFT, leading=None):
        return Paragraph(text, ParagraphStyle("_dsa", fontName=font, fontSize=size,
            textColor=color, alignment=align, leading=leading or size + 2))

    def _clean(val):
        s = str(val).strip() if val else ""
        return s if s and s.lower() not in ("nan", "none", "") else "NA"

    def _norm(val):
        """Title-case for names/text; 'NA' fallback for empty."""
        return _title_case(_clean_display(val)) or "NA"

    def _norm_name(val):
        return _title_case(_clean_display(val), is_name=True) or "NA"

    def _raw(val):
        """No case change Ã¢â¬" for PIN, sample numbers, dates."""
        return _clean_display(val) or "NA"

    def _color_hex(c):
        """Return 6-char hex string for a reportlab color."""
        try:
            return "%02x%02x%02x" % (
                int(round(c.red * 255)),
                int(round(c.green * 255)),
                int(round(c.blue * 255)),
            )
        except Exception:
            return "000000"

    def _photo_cell(photo_bytes):
        if photo_bytes:
            try:
                return Image(io.BytesIO(photo_bytes), width=_ph_w, height=_ph_h)
            except Exception:
                pass
        return Spacer(1, _ph_h)

    elems = []

    info_lbl_style = ParagraphStyle("_dsa_lbl", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)
    info_val_style = ParagraphStyle("_dsa_val", fontName=F_BOLD, fontSize=10,
                                    textColor=BLACK, leading=12)

    def IL(t): return Paragraph(f"<b>{t}</b>", info_lbl_style)
    def IV(t): return Paragraph(_norm(t),  info_val_style)
    def IR(t): return Paragraph(_raw(t),   info_val_style)
    def IC():  return Paragraph("<b>:</b>", info_lbl_style)

    cw = CONTENT_W
    info_col_w = _demography_col_widths(patient, donor)
    _demo_extra_w = 0.0
    _patient_name_disp = _norm_name(patient.get("name", ""))
    if _count_wrap_lines(_patient_name_disp, info_col_w[2] - 6, F_BOLD, 10) >= 3:
        # A patient name this long would wrap onto 3+ lines and grow the row tall
        # enough to push later content onto a fresh page. Widen the demography
        # table (both sides, via Indenter below) so the name fits within 2 lines.
        info_col_w, _demo_extra_w = _demography_col_widths_wide_name(patient, donor)

    def E(): return Paragraph("", info_lbl_style)

    def IV_name(text, col_w_pts):
        return Paragraph(_norm_name(text), info_val_style)

    info_rows = [
        [IL("Patient name"),    IC(), IV_name(patient.get("name",""), info_col_w[2]), E(), IL("Donor name"),          IC(), IV_name(donor.get("name",""), info_col_w[6])],
        [IL("Gender/ Age"),     IC(), IR(_normalize_age(patient.get("gender_age",""))),      E(), IL("Gender/ Age"),         IC(), IR(_normalize_age(donor.get("gender_age","")))],
        [IL("PIN"),             IC(), IR(patient.get("pin","")),             E(), IL("PIN"),                 IC(), IR(donor.get("pin","NA"))],
        [IL("Sample Number"),   IC(), IR(patient.get("sample_number","")),   E(), IL("Sample Number"),       IC(), IR(donor.get("sample_number","NA"))],
        [IL("Diagnosis"),       IC(), IV(patient.get("diagnosis","")),       E(), IL("Sample receipt date"), IC(), IR(donor.get("receipt_date",""))],
        [IL("Hospital/Clinic"), IC(), _fit_one_line(_norm_name(patient.get("hospital_clinic","")), info_col_w[2], info_val_style), E(), IL("Report date"), IC(), IR(donor.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_INFO_BG),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("LEFTPADDING",   (1, 0), (1, -1), 0),
        ("RIGHTPADDING",  (1, 0), (1, -1), 2),
        ("LEFTPADDING",   (3, 0), (3, -1), 0),
        ("RIGHTPADDING",  (3, 0), (3, -1), 0),
        ("LEFTPADDING",   (5, 0), (5, -1), 0),
        ("RIGHTPADDING",  (5, 0), (5, -1), 2),
    ]))
    if _demo_extra_w:
        elems.append(Indenter(left=-_demo_extra_w / 2, right=-_demo_extra_w / 2))
    elems.append(info_t)
    if _demo_extra_w:
        elems.append(Indenter(left=_demo_extra_w / 2, right=_demo_extra_w / 2))
    elems.append(Spacer(1, 2.5 * mm))

    _ph_w   = 28 * mm
    _ph_h   = 30 * mm
    _pc_w   = 54 * mm
    _lbl_w  = 38 * mm
    col_w_photo = [_lbl_w, _pc_w, _pc_w]

    pat_photo = _photo_cell(patient.get("photo_bytes"))
    don_photo = _photo_cell(donor.get("photo_bytes"))

    p_sample_type = _clean(patient.get("sample_type", "Serum"))
    d_sample_type = _clean(donor.get("sample_type", "ACD Tube"))
    p_collect     = _clean(patient.get("collection_date", ""))
    d_collect     = _clean(donor.get("collection_date", ""))

    _GREY = C_INFO_BG

    photo_rows = [
        [Paragraph("", info_lbl_style),
         _P("PATIENT DETAILS", F_BOLD, 11, BLACK, TA_CENTER),
         _P("DONOR DETAILS",   F_BOLD, 11, BLACK, TA_CENTER)],
        [_P("Photo", F_BOLD, 10, BLACK, TA_LEFT), pat_photo, don_photo],
        [_P("Sample type",        F_REG, 10, BLACK, TA_LEFT),
         _P(p_sample_type,        F_REG, 10, BLACK, TA_CENTER),
         _P(d_sample_type,        F_REG, 10, BLACK, TA_CENTER)],
        [_P("Date of Collection", F_REG, 10, BLACK, TA_LEFT),
         _P(p_collect,            F_REG, 10, BLACK, TA_CENTER),
         _P(d_collect,            F_REG, 10, BLACK, TA_CENTER)],
    ]
    photo_t = Table(photo_rows, colWidths=col_w_photo)
    photo_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), _GREY),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (0, -1),  "LEFT"),
        ("ALIGN",         (1, 0), (2, -1),  "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("MINROWHEIGHT",  (0, 1), (-1, 1),  _ph_h + 4 * mm),
    ]))
    photo_t.hAlign = 'CENTER'
    elems.append(photo_t)
    elems.append(Spacer(1, 2 * mm))

    rel_text = _norm(_auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", "")))
    rel_para = Paragraph(
        f"<b>Relationship Of The Donor With Recipient:</b> {rel_text}",
        ParagraphStyle("_dsa_rel", fontName=F_BOLD, fontSize=10, textColor=BLACK,
                        alignment=TA_CENTER, leading=14)
    )
    rel_t = Table([[rel_para]], colWidths=[CONTENT_W])
    rel_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), C_CDC_REL_BG),
        ("BOX",           (0, 0), (-1, -1), 0.5, colors.HexColor("#F0AD4E")),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
    ]))
    elems.append(rel_t)
    elems.append(Spacer(1, 2.5 * mm))

    _rmk = patient.get("remarks", "").strip()

    _det_heading = (
        "Detection of HLA Class I and Class II "
        "(Donor specific IgG Antibodies)"
    )
    _det_para = Paragraph(
        f"<u><b>{_det_heading}</b></u>",
        ParagraphStyle("_dsa_det", fontName=F_BOLD, fontSize=11,
                       textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=15,
                       spaceAfter=4 if _rmk else 5)
    )

    _dsa_col_w = [
        CONTENT_W * 0.30,
        CONTENT_W * 0.20,
        CONTENT_W * 0.25,
        CONTENT_W * 0.25,
    ]
    _dsa_hdr_s  = ParagraphStyle("_dsa_th", fontName=F_BOLD, fontSize=10,
                                  textColor=BLACK, alignment=TA_CENTER, leading=13)
    _dsa_hdr_lL = ParagraphStyle("_dsa_th_l", fontName=F_BOLD, fontSize=10,
                                  textColor=BLACK, alignment=TA_LEFT, leading=13)
    _dsa_lbl_s  = ParagraphStyle("_dsa_td_l", fontName=F_REG, fontSize=10,
                                  textColor=BLACK, alignment=TA_LEFT, leading=13)
    _dsa_cen_s  = ParagraphStyle("_dsa_td_c", fontName=F_REG, fontSize=10,
                                  textColor=BLACK, alignment=TA_CENTER, leading=13)

    c1_result  = _norm_dsa_result(dsa.get("class1_result", "Negative"))
    c1_mfi     = dsa.get("class1_mfi", "")
    c1_cutoff  = dsa.get("class1_cutoff", ">1000")
    c2_result  = _norm_dsa_result(dsa.get("class2_result", "Negative"))
    c2_mfi     = dsa.get("class2_mfi", "")
    c2_cutoff  = dsa.get("class2_cutoff", ">1000")

    c1_hex = _color_hex(_cdc_result_color(c1_result))
    c2_hex = _color_hex(_cdc_result_color(c2_result))

    dsa_data = [
        [Paragraph("<b>Test</b>",                                 _dsa_hdr_lL),
         Paragraph("<b>Result</b>",                               _dsa_hdr_s),
         Paragraph("<b>Mean Fluorescent\nIntensity</b>",          _dsa_hdr_s),
         Paragraph("<b>Mean Fluorescent\nIntensity Positive\ncutoff</b>", _dsa_hdr_s)],
        [Paragraph("Anti HLA Class I\nantibodies",               _dsa_lbl_s),
         Paragraph(f"<font color='#{c1_hex}'><b>{c1_result}</b></font>", _dsa_cen_s),
         Paragraph(c1_mfi,    _dsa_cen_s),
         Paragraph(c1_cutoff, _dsa_cen_s)],
        [Paragraph("Anti HLA Class II\nantibodies",              _dsa_lbl_s),
         Paragraph(f"<font color='#{c2_hex}'><b>{c2_result}</b></font>", _dsa_cen_s),
         Paragraph(c2_mfi,    _dsa_cen_s),
         Paragraph(c2_cutoff, _dsa_cen_s)],
        [Paragraph("*To be correlated clinically",
                   ParagraphStyle("_dsa_ft", fontName=F_REG, fontSize=10,
                                  textColor=BLACK, alignment=TA_LEFT, leading=13)),
         "", "", ""],
    ]
    _rmk = patient.get("remarks", "").strip()
    _donor_rmk = (donor.get("remarks", "") or "").strip()
    _row_pad = 4 if (_rmk or _donor_rmk) else 5

    dsa_t = Table(dsa_data, colWidths=_dsa_col_w)
    dsa_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.white),
        ("BOX",           (0, 0), (-1, -1), 0.8, colors.grey),
        ("INNERGRID",     (0, 0), (-1, -1), 0.5, colors.grey),
        ("SPAN",          (0, 3), (-1, 3)),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (0, -1),  "LEFT"),
        ("ALIGN",         (1, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), _row_pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), _row_pad),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    _rmk_para = ([Paragraph(
        f"<b>Remarks : </b>{_clean_display(_rmk)}",
        ParagraphStyle("_dsa_rmk", fontName=F_BOLD, fontSize=10,
                       leading=14, spaceBefore=6)
    )] if _rmk else [])
    if _donor_rmk:
        _rmk_para.append(Paragraph(
            f"<b>Donor Remarks : </b>{_clean_display(_donor_rmk)}",
            ParagraphStyle("_dsa_drmk", fontName=F_BOLD, fontSize=10,
                           leading=14, spaceBefore=6)
        ))

    elems.append(KeepTogether([_det_para, dsa_t] + _rmk_para))

    elems.append(PageBreak())

    _sec_style = ParagraphStyle("_dsa_sec_hdr", fontName=F_BOLD, fontSize=14,
                                 textColor=C_NGS_TITLE, leading=18, spaceAfter=2)

    elems.append(Paragraph("<b>Comments:</b>", _sec_style))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey,
                             spaceAfter=6))

    _bull_just = ParagraphStyle("_dsa_bull_j", fontName=F_REG, fontSize=10,
                                 leading=15, leftIndent=18, firstLineIndent=-10,
                                 spaceBefore=3, alignment=TA_JUSTIFY)
    for comment in DSA_COMMENTS:
        elems.append(Paragraph(f"&#x2022; {comment}", _bull_just))
    _dsa_user_comment = str(patient.get("comments", "") or "").strip()
    if _dsa_user_comment and _dsa_user_comment.lower() not in ("nan","none","na","-","--"):
        elems.append(Paragraph(f"&#x2022; {_dsa_user_comment}", _bull_just))
    elems.append(Spacer(1, 4 * mm))

    elems.append(Paragraph("<b>Recommendations</b>", _sec_style))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey,
                             spaceAfter=6))
    for rec in DSA_RECOMMENDATIONS:
        elems.append(Paragraph(f"&#x2022; {rec}", _bull_just))
    elems.append(Spacer(1, 4 * mm))

    elems.extend(_signature_block(case.get("signatories", []), S))

    return elems



# ── DSA Fertility (Paternal Antibody – HLA Cross Matching, DSA Luminex) ────────

DSA_FERT_VALIDITY_COMMENT = (
    "The Screening result of donor specific HLA antibodies-IgG is valid up to 72 hours only. "
    "In case the transplant is postponed beyond this period, it is recommended to get the test "
    "repeated with fresh samples prior to the transplant."
)
DSA_FERT_GUIDELINE_REF = (
    "Guidelines for the detection and characterisation of clinically relevant antibodies in "
    "allotransplantation. British Society for Histocompatibility &amp; Immunogenetics, British "
    "Transplantation Society, 2016 Dec:12-15."
)
DSA_FERT_RISK_TEXT = {
    "IV": ("*INTERPRETATION- Risk Level-*IV – MFI &gt;5000 – Indicates Transplant veto apart "
           "from exceptional cases. Further testing such as CDC tests, or complement fixation in "
           "Luminex assays (C1q, C3d or C4d) should be considered in these cases to further refine "
           "risk profiles."),
    "I":  "*INTERPRETATION- Risk Level-*I – MFI &lt; 1000 – Indicates No detectable HLA antibody.",
}
DSA_FERT_NEXT_STEP = (
    "Review with the patient's HLA report and LIT history; the laboratory notes that CDC or "
    "complement-fixing Luminex assays (C1q, C3d, C4d) can further refine the risk profile."
)
DSA_FERT_EVIDENCE = (
    "HLA antibodies in women with recurrent miscarriage have been associated with a reduced chance "
    "of live birth. DSA results are valid for 72 hours; transfusion, pregnancy or vaccination can "
    "change levels."
)
DSA_FERT_RELEASE_CHECK = (
    "MFI is released after review of the LIT history: whether LIT was recommended in the HLA report "
    "and whether it was done. Risk scoring: MFI &lt;1000 negative; 1000–2000 positive; "
    "&gt;2000 strong positive."
)
DSA_FERT_REFERENCES = [
    "Nielsen HS, et al. HLA antibodies in recurrent miscarriage patients are associated with a "
    "reduced chance of live birth. J Reprod Immunol 2010;87:67-73.",
]
DSA_FERT_DISCLAIMER = [
    "This report is issued on the recommendation of the referring clinician and must be interpreted "
    "with the patient’s clinical history and other laboratory findings.",
    "Results relate only to the specimen received and depend on its quality and collection; a single "
    "result is not always indicative of disease.",
    "Clinical insights are decision support for the treating clinician and do not constitute a "
    "prescription or treatment plan.",
    "Laboratory-developed tests (LDT) are not intended for specific diagnostic claims. "
    "Inter-laboratory variation may occur.",
    "Test results are not valid for medico-legal purposes.",
    "Kindly discuss with the signatories if results do not correlate clinically.",
]

_ROMAN_RISK = {"1": "I", "2": "II", "3": "III", "4": "IV",
               "i": "I", "ii": "II", "iii": "III", "iv": "IV"}


def _norm_risk_level(val) -> str:
    """'4', 'IV', '*IV', 'Level 4', 'Risk Level-*IV' -> 'IV'.  Unknown text is kept as typed."""
    s = str(val or "").strip()
    if not s or s.lower() in ("nan", "none", "na", "-", "--"):
        return ""
    m = re.search(r"\b(iv|iii|ii|i|[1-4])\b", re.sub(r"[*\-]", " ", s), re.IGNORECASE)
    return _ROMAN_RISK.get(m.group(1).lower(), s) if m else s


def _dsa_fert_is_positive(result: str) -> bool:
    r = (result or "").strip().lower()
    return bool(r) and "neg" not in r and "not" not in r


def _build_dsa_fertility_report(case: dict, S: dict) -> list:
    """Paternal Antibody – HLA Cross Matching (DSA Luminex) for fertility / RPL cases.

    Body layout follows the reference paternal-antibody report; header, footer and
    signatures are the standard Anderson ones (drawn by _HFCanvas / _signature_block).
    """
    from xml.sax.saxutils import escape as _esc

    patient = case.get("patient", {})
    donors  = case.get("donors", [])
    donor   = donors[0] if donors else {}
    dsa     = case.get("dsa_results", {}) or {}

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")
    NAVY   = C_NGS_TITLE
    GREY   = colors.HexColor("#6B6B6B")
    RULE   = colors.HexColor("#BFBFBF")
    cw     = CONTENT_W - 12   # frame padding 6pt each side: keeps tables flush with text

    def _txt(v):
        s = str(v).strip() if v is not None else ""
        return "" if s.lower() in ("", "nan", "none") else s

    def _show(v, name=False):
        s = _txt(v)
        if not s:
            return "NA"
        return _esc(_title_case(s, is_name=True) if name else s)

    def st(name, font=F_REG, size=9.5, color=BLACK, align=TA_LEFT, leading=None, **kw):
        return ParagraphStyle(name, fontName=font, fontSize=size, textColor=color,
                              alignment=align, leading=leading or size * 1.45, **kw)

    # House style of the HLA reports: Segoe UI Bold for labels / headings,
    # Calibri for tables and running text.
    F_CALI   = _f("Calibri",      "Helvetica")
    F_CALI_B = _f("Calibri-Bold", "Helvetica-Bold")
    TXT      = colors.HexColor("#333333")

    s_lbl     = st("_df_lbl", F_BOLD, 10, BLACK, leading=12)
    s_val     = st("_df_val", F_BOLD, 10, BLACK, leading=12)
    s_body    = st("_df_body", F_CALI, 11, BLACK, TA_JUSTIFY, leading=14.5)
    s_small   = st("_df_small", F_CALI, 11, BLACK, leading=14)
    s_sec     = st("_df_sec", F_BOLD, 12, NAVY, leading=15)
    s_sub     = st("_df_sub", F_BOLD, 11, NAVY, leading=14, spaceBefore=0, spaceAfter=4)
    s_caps    = st("_df_caps", F_BOLD, 10, BLACK, leading=12, spaceBefore=0, spaceAfter=3)
    s_th      = st("_df_th", F_CALI_B, 11, BLACK, leading=13)
    s_th_c    = st("_df_thc", F_CALI_B, 11, BLACK, TA_CENTER, leading=13)
    s_td      = st("_df_td", F_CALI, 11, BLACK, leading=13)
    s_td_c    = st("_df_tdc", F_CALI, 11, BLACK, TA_CENTER, leading=13)
    s_td_b    = st("_df_tdb", F_CALI_B, 11, BLACK, TA_CENTER, leading=13)
    s_tag     = st("_df_tag", F_CALI_B, 9, GREY, leading=11, spaceBefore=3)
    s_imp_lbl = st("_df_implbl", F_BOLD, 10, NAVY, leading=12)
    s_imp     = st("_df_imp", F_CALI_B, 11.5, NAVY, leading=14)

    def spaced(t):
        return t

    def caps(t):
        return Paragraph(t, s_caps)

    def _ga(v):
        """Reference format: '35 Y(s) / Female'.  Months-only or unparsable
        ages fall back to the house normaliser."""
        t = _txt(v)
        m_a = re.search(r"(\d+)\s*(?:y|yrs?|years?)(?:\s*\(s\))?|^\s*(\d+)\s*(?=/|$)|/\s*(\d+)\s*$",
                        t, re.IGNORECASE)
        m_g = re.search(r"\b(male|female|m|f)\b", t, re.IGNORECASE)
        if m_a:
            n = next(g for g in m_a.groups() if g)
            gen = ({"m": "Male", "f": "Female"}.get(m_g.group(1).lower(), m_g.group(1).title())
                   if m_g else "")
            return f"{n} Y(s)" + (f" / {gen}" if gen else "")
        return _normalize_age(re.sub(r"\(s\)", "", t, flags=re.IGNORECASE))

    elems = []

    # ── 1. Demographics: reference-report grid (3 rows x 4 cells) ────────────
    # Small letter-spaced caps label above each value, thin rules between cells.
    p_age = _esc(_ga(patient.get("gender_age")) or "NA")
    d_age_g = _esc(_ga(donor.get("gender_age")) or "NA")
    s_glbl  = st("_df_glbl", F_BOLD, 7.5, colors.HexColor("#6B6B6B"), leading=9)
    s_gval  = st("_df_gval", F_BOLD, 10, BLACK, leading=12)
    s_gname = st("_df_gname", F_BOLD, 11, BLACK, leading=13)

    def lbl_caps(t):
        return t.upper()

    def _cap1(t):
        t = _txt(t)
        t = t[:1].upper() + t[1:] if t else ""
        # keep sample-tube acronyms in capitals ("acd blood" -> "ACD blood")
        return re.sub(r"\b(acd|edta|cpda)\b", lambda m: m.group(1).upper(), t, flags=re.IGNORECASE)

    # Form holds the short names ("Serum", "ACD whole blood"); the report adds
    # the owner: "Patient serum" / "Donor ACD whole blood".
    def _with_prefix(prefix, t):
        if re.match(rf"^{prefix}'?s?\b", t, re.IGNORECASE):
            return t
        # lower-case the first letter of a plain phrase ("Serum" -> "serum"), but
        # keep acronyms ("ACD ...") and Title Case text ("Peripheral Blood ...")
        words = t.split()
        acronym = len(t) > 1 and t[1].isupper()
        title_case = any(w[:1].isupper() for w in words[1:])
        first = t if (acronym or title_case) else t[:1].lower() + t[1:]
        return f"{prefix} {first}"

    p_st = _cap1(patient.get("sample_type")) or "Serum"
    d_st = _txt(donor.get("sample_type"))
    sample_type_disp = _with_prefix("Patient", p_st)
    h_st = _with_prefix("Donor", _cap1(d_st) or "ACD whole blood")

    def _specimen(text, who):
        """One person's specimen for the details table, without the
        'Patient'/'Donor' prefix: 'Patient serum' -> 'Serum',
        'Donor ACD whole blood' -> 'ACD whole blood'.  A combined value
        ('Patients serum \\ Donor ACD whole blood') is split at the backslash/slash."""
        parts = re.split(r"\s*[\\/]\s*(?=donor)", text, flags=re.IGNORECASE)
        if who == "donor" and len(parts) > 1:
            part = parts[1]
        else:
            part = parts[0]
        part = re.sub(r"^(patient|donor)'?s?\s+", "", part.strip(), flags=re.IGNORECASE)
        return _cap1(part)

    def cell(label, value, style=None):
        return [Paragraph(lbl_caps(label), s_glbl), Spacer(1, 1.2 * mm),
                Paragraph(value, style or s_gval)]

    # Sample type cell = patient's sample type "\" husband's sample type, as on the
    # reference ("Patient serum \ Donor ACD whole blood").  A patient value that
    # already names the donor sample is used as typed.
    if "donor" in sample_type_disp.lower():
        sample_cell = sample_type_disp
    else:
        sample_cell = f"{sample_type_disp} \\ {h_st}"

    # Same order as the reference report.
    grid = [
        [cell("Patient name", _show(patient.get("name"), True), s_gname),
         cell("Age / Gender", p_age),
         cell("Sample collected on", _show(patient.get("collection_date"))),
         cell("Reported on", _show(patient.get("report_date")))],
        [cell("Doctor name", _show(patient.get("referred_by"), True)),
         cell("Hospital name", _show(patient.get("hospital_clinic"), True)),
         cell("Sample type", _esc(sample_cell)),
         cell("Sample ID", _show(patient.get("sample_number")))],
        [cell("Husband name", _show(donor.get("name"), True)),
         cell("Husband age / gender", d_age_g),
         cell("Diagnosis", _show(patient.get("diagnosis"))),
         cell("PIN", _show(patient.get("pin")))],
    ]
    grid_t = Table(grid, colWidths=[cw * 0.27, cw * 0.26, cw * 0.24, cw * 0.23])
    grid_t.setStyle(TableStyle([
        ("BOX",           (0, 0), (-1, -1), 0.9, BLACK),
        ("INNERGRID",     (0, 0), (-1, -1), 0.5, BLACK),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
    ]))
    elems += [grid_t, Spacer(1, 4 * mm)]

    # ── 2. Results ────────────────────────────────────────────────────────────
    elems.append(Paragraph("Results: Detection of HLA Class I &amp; II Donor Specific Antibodies – IgG", s_sec))
    elems.append(HRFlowable(width=cw, thickness=0.8, color=NAVY, spaceBefore=1, spaceAfter=4))

    # Patient & donor details (side by side)
    def _age_gender(ga):
        ga = _txt(ga)
        m_a = re.search(r"(\d+)\s*(?:y|yrs?|years?|\b)", ga, re.IGNORECASE)
        m_g = re.search(r"\b(male|female|m|f)\b", ga, re.IGNORECASE)
        # same age wording as the details grid ("35 Y(s)", "8 Months")
        age = _ga(ga).split(" / ")[0].split("/")[0].strip() if m_a else "NA"
        gen = ({"m": "Male", "f": "Female"}.get(m_g.group(1).lower(), m_g.group(1).title())
               if m_g else "NA")
        return age, gen

    d_ga  = _txt(donor.get("gender_age"))
    p_age_v, p_gen_v = _age_gender(patient.get("gender_age"))
    d_age, d_gen     = _age_gender(d_ga)
    d_rel = _txt(_auto_relation_from_gender(donor.get("relationship", ""), d_ga)) or "Husband"
    det_rows = [
        ["", "Patient", f"Donor ({_esc(_title_case(d_rel))})"],
        ["Name", _show(patient.get("name"), True), _show(donor.get("name"), True)],
        ["Age", p_age_v, d_age],
        ["Gender", p_gen_v, d_gen],
        ["Specimen", _esc(_specimen(sample_type_disp, "patient")) or "NA",
                     _esc(_specimen(h_st, "donor")) or "NA"],
        ["Relationship (As per self-declaration)",
         {"husband": "Wife", "wife": "Husband", "partner": "Partner",
          "spouse": "Spouse"}.get(d_rel.strip().lower(), "Patient"),
         _esc(_title_case(d_rel))],
    ]
    det_data = []
    for i, (k, pv, dv) in enumerate(det_rows):
        if i == 0:
            # section title sits in the header row's first cell (saves a line)
            det_data.append([Paragraph("Patient &amp; Donor details", s_th),
                             Paragraph(pv, s_th), Paragraph(dv, s_th)])
        else:
            det_data.append([Paragraph(k, s_td), Paragraph(pv, s_td), Paragraph(dv, s_td)])
    donor_t = Table(det_data, colWidths=[cw * 0.38, cw * 0.31, cw * 0.31])
    donor_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), C_INFO_BG),
        ("LINEBELOW",     (0, 0), (-1, 0), 0.9, BLACK),
        ("LINEBELOW",     (0, 1), (-1, -1), 0.4, RULE),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
    ]))
    elems += [donor_t, Spacer(1, 3 * mm)]

    # HLA-DSA-IgG Screen
    classes = []
    for cls, key in (("I", "class1"), ("II", "class2")):
        res  = _norm_dsa_result(dsa.get(f"{key}_result", "Negative"))
        mfi  = _txt(dsa.get(f"{key}_mfi"))
        risk = _norm_risk_level(dsa.get(f"{key}_risk"))
        classes.append({"cls": cls, "result": res, "mfi": mfi, "risk": risk,
                        "pos": _dsa_fert_is_positive(res)})

    scr = [[Paragraph("Test", s_th)] + [Paragraph(h, s_th_c) for h in ("Result", "MFI Value", "Risk Level")]]
    for c in classes:
        hexc = "%02x%02x%02x" % tuple(int(round(x * 255)) for x in
                                     (_cdc_result_color(c["result"]).red,
                                      _cdc_result_color(c["result"]).green,
                                      _cdc_result_color(c["result"]).blue))
        scr.append([
            Paragraph(f"Anti HLA-Class {c['cls']} IgG", s_td),
            Paragraph(f"<font color='#{hexc}'><b>{_esc(c['result'].upper())}</b></font>", s_td_c),
            Paragraph(_esc(c["mfi"]) or "NA", s_td_b),
            Paragraph(f"*{c['risk']}" if c["risk"] else "NA", s_td_c),
        ])
    scr_t = Table(scr, colWidths=[cw * 0.34, cw * 0.22, cw * 0.22, cw * 0.22])
    scr_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), C_INFO_BG),
        ("LEFTPADDING",   (0, 0), (0, -1), 4),
        ("LINEBELOW",     (0, 0), (-1, 0), 0.9, BLACK),
        ("LINEBELOW",     (0, 1), (-1, -1), 0.4, RULE),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
    ]))
    method = Paragraph("<b>Method:</b> HLA Cross Matching (DSA Luminex) \u2013 Luminex bead based assay",
                       st("_df_meth", F_CALI, 10, TXT, leading=12, spaceBefore=3))
    elems.append(KeepTogether([Paragraph("HLA-DSA-IgG Screen", s_sub), scr_t, method]))
    elems.append(Spacer(1, 3 * mm))

    # Comments: the form has ONE Comments box (patient card), auto-filled from the
    # risk levels and editable.  Its text is printed as is; when it is empty the
    # risk-level lines are generated here.
    comment_lines = []
    box_text = _txt(dsa.get("comments")) or _txt(patient.get("comments"))
    if box_text and box_text.lower() not in ("na", "-", "--"):
        comment_lines = [_esc(l.strip()) for l in box_text.splitlines() if l.strip()]
    else:
        for lvl in ("IV", "III", "II", "I"):
            if any(c["risk"] == lvl for c in classes) and lvl in DSA_FERT_RISK_TEXT:
                comment_lines.append(DSA_FERT_RISK_TEXT[lvl])
    rmk = _txt(patient.get("remarks"))
    if rmk:
        comment_lines.append(f"<b>Remarks :</b> {_esc(rmk)}")
    if comment_lines:
        elems.append(Paragraph("Comments", s_sub))
        for line in comment_lines:
            elems.append(Paragraph(line, st("_df_cm", F_CALI, 11, BLACK, TA_JUSTIFY, leading=13, spaceAfter=2)))

    # Impression
    rel_word = d_rel.lower() if d_rel else "husband"

    def _auto_impression():
        parts = []
        for c in classes:
            mfi, rk = c["mfi"] or "NA", c["risk"] or "NA"
            if c["pos"]:
                parts.append(f"Anti-paternal HLA Class {c['cls']} IgG detected — MFI {mfi}, Risk level {rk}.")
            else:
                parts.append(f"Anti-paternal HLA Class {c['cls']} IgG not detected (MFI {mfi}, Risk level {rk}).")
        return " ".join(parts)

    impression = _txt(dsa.get("impression")) or _auto_impression()
    imp_t = Table([[[Paragraph("Impression", s_imp_lbl), Spacer(1, 1.5 * mm),
                     Paragraph(_esc(impression), s_imp)]]], colWidths=[cw])
    imp_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#FBEAF0")),
        ("LINEBEFORE",    (0, 0), (0, -1), 3, colors.HexColor("#E79AB5")),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 12),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 10),
    ]))
    elems += [Spacer(1, 2.5 * mm), imp_t]

    elems.append(PageBreak())

    # ── 3. Page 2: label column + content column sections ────────────────────
    LBL_W = cw * 0.24
    s_side = st("_df_side", F_BOLD, 12, NAVY, leading=15)

    def section(label, flowables):
        t = Table([[Paragraph(label, s_side), flowables]], colWidths=[LBL_W, cw - LBL_W])
        t.setStyle(TableStyle([
            ("VALIGN",        (0, 0), (-1, -1), "TOP"),
            ("LINEABOVE",     (0, 0), (-1, 0), 0.5, RULE),
            ("TOPPADDING",    (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING",   (0, 0), (-1, -1), 0),
            ("RIGHTPADDING",  (1, 0), (1, -1), 0),
        ]))
        return t

    s_sub2 = st("_df_sub2", F_BOLD, 11, NAVY, leading=14, spaceBefore=4, spaceAfter=2)
    status = _txt(dsa.get("report_status")) or "Final"
    lab = [
        Paragraph(f"<font name='{F_BOLD}' size='10'>Sample received on :</font>&nbsp;&nbsp;"
                  f"{_show(patient.get('receipt_date'))}", s_small),
        Paragraph("Comments", s_sub2), Paragraph(DSA_FERT_VALIDITY_COMMENT, s_body),
        Paragraph("Reference", s_sub2), Paragraph(DSA_FERT_GUIDELINE_REF, s_body),
        Paragraph("Report status", s_sub2),
        Paragraph(f"Report Status: {_esc(status)}", s_body),
        Paragraph("KINDLY CORRELATE RESULTS WITH CLINICAL FINDINGS.", s_body),
    ]
    elems.append(section("Laboratory details", lab))

    # Interpretation
    def _auto_interp():
        c1, c2 = classes
        def detail(c):
            return f"MFI {c['mfi'] or 'NA'}; Risk level {c['risk'] or 'NA'}"
        s1 = (f"Luminex bead-based screening of the patient's serum against the {rel_word}'s lymphocytes "
              + (f"detects donor (partner)-specific HLA Class I IgG antibody ({detail(c1)})."
                 if c1["pos"] else
                 f"does not detect donor (partner)-specific HLA Class I IgG antibody ({detail(c1)})."))
        s2 = (f" Donor-specific HLA Class II IgG antibody is "
              + ("detected" if c2["pos"] else "not detected") + f" ({detail(c2)}).")
        return s1 + s2

    interp = _txt(dsa.get("interpretation")) or _auto_interp()
    elems.append(section("Interpretation", [Paragraph(_esc(interp), s_body)]))

    # Clinical insights (2 x 2)
    pos = [c for c in classes if c["pos"]]
    neg = [c for c in classes if not c["pos"]]
    if pos:
        high = any(c["risk"] == "IV" for c in pos)
        means = (f"Anti-paternal (partner-specific) HLA Class {' & '.join(c['cls'] for c in pos)} IgG "
                 f"antibody is present against the {rel_word}'s lymphocytes"
                 + (" at a high level" if high else "")
                 + " (" + "; ".join(f"MFI {c['mfi'] or 'NA'}, Risk level {c['risk'] or 'NA'}" for c in pos) + ").")
        if neg:
            means += " " + " ".join(f"Class {c['cls']} antibody is below the detection threshold "
                                    f"(MFI {c['mfi'] or 'NA'})." for c in neg)
    else:
        means = (f"No anti-paternal (partner-specific) HLA Class I or Class II IgG antibody is detected "
                 f"against the {rel_word}'s lymphocytes (Class I MFI {classes[0]['mfi'] or 'NA'}; "
                 f"Class II MFI {classes[1]['mfi'] or 'NA'}).")
    means = _txt(dsa.get("result_means")) or means

    s_ins_h = st("_df_insh", F_BOLD, 11, NAVY, leading=14, spaceAfter=3)
    s_ins   = st("_df_ins", F_CALI, 10.5, BLACK, leading=13.5)

    def insight(head, body, tag=""):
        out = [Paragraph(head, s_ins_h), Paragraph(body, s_ins)]
        if tag:
            out.append(Paragraph(spaced(tag), s_tag))
        return out

    half = (cw - LBL_W) / 2
    ins_t = Table([
        [insight("What this result means", _esc(means)),
         insight("Suggested next step", DSA_FERT_NEXT_STEP)],
        [insight("Evidence", DSA_FERT_EVIDENCE),
         insight("Paternal antibody release check", DSA_FERT_RELEASE_CHECK)],
    ], colWidths=[half, half])
    ins_t.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE",     (0, 0), (-1, -1), 0.4, RULE),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (0, -1), 10),
        ("RIGHTPADDING",  (1, 0), (1, -1), 0),
    ]))
    elems.append(section("Clinical insights", [ins_t]))

    # References
    refs = [Paragraph(f"{i}. {r}", st("_df_ref", F_CALI, 10.5, TXT, leading=13.5))
            for i, r in enumerate(DSA_FERT_REFERENCES, 1)]
    elems.append(PageBreak())   # page 3: references, sign-off, disclaimer
    elems.append(section("References", refs))

    # Disclaimer
    s_disc = st("_df_disc", F_CALI, 10, TXT, leading=13, spaceAfter=3)
    half_n = (len(DSA_FERT_DISCLAIMER) + 1) // 2
    disc_t = Table([[[Paragraph(t, s_disc) for t in DSA_FERT_DISCLAIMER[:half_n]],
                     [Paragraph(t, s_disc) for t in DSA_FERT_DISCLAIMER[half_n:]]]],
                   colWidths=[half, half])
    disc_t.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (0, -1), 10),
        ("RIGHTPADDING",  (1, 0), (1, -1), 0),
    ]))
    elems.append(Spacer(1, 2 * mm))
    elems.extend(_signature_block(case.get("signatories", []), S))
    elems.append(Spacer(1, 3 * mm))
    elems.append(section("Disclaimer", [disc_t]))
    elems.append(Spacer(1, 4 * mm))
    elems.append(Paragraph("*** End of Report ***", st("_df_end", F_BOLD, 10, BLACK, TA_CENTER, leading=12)))
    return elems



_LUMINEX_AUTO_INTERP_RE = re.compile(
    r"^The Patient \((?P<p>.*?)\) had showed about (?P<m>.*?) match "
    r"with the Donor \((?P<d>.*?)\)\.\s*$",
    re.DOTALL,
)


def _renorm_luminex_interp(text: str, p_name_norm: str, d_name_norm: str) -> str:
    m = _LUMINEX_AUTO_INTERP_RE.match((text or "").strip())
    if not m:
        return text
    return (f"The Patient ({p_name_norm}) had showed about {m.group('m')} "
            f"match with the Donor ({d_name_norm}).")


def _build_luminex_report(case: dict, S: dict) -> list:
    """Return story flowables for HLA Typing (Luminex/SSO) report."""
    patient  = case.get("patient", {})
    donors   = case.get("donors", [])
    donor    = donors[0] if donors else {}
    interp   = case.get("luminex_interpretation", "")

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")
    cw = CONTENT_W

    def _norm(v): return _title_case(_clean_display(v)) or "NA"
    def _norm_name(v): return _title_case(_clean_display(v), is_name=True) or "NA"
    def _raw(v):  return _clean_display(v) or "NA"
    def _IL(t):   return Paragraph(f"<b>{t}</b>",
                    ParagraphStyle("_lil", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IV(t):   return Paragraph(_norm(t),
                    ParagraphStyle("_liv", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IVN(t):  return Paragraph(_norm_name(t),
                    ParagraphStyle("_livn", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IR(t):   return Paragraph(_raw(t),
                    ParagraphStyle("_lir", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IC():    return Paragraph("<b>:</b>",
                    ParagraphStyle("_lic", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _E():     return Paragraph("",
                    ParagraphStyle("_lie", fontName=F_REG,  fontSize=10, textColor=BLACK, leading=12))

    elems = []

    _ttl_s = ParagraphStyle("_lx_ttl", fontName=F_BOLD, fontSize=20,
                             textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=26)
    elems.append(Paragraph("<b>HLA Typing</b>", _ttl_s))
    elems.append(Spacer(1, 3*mm))

    _lblL, _colL, _valL = cw*0.170, cw*0.016, cw*0.340
    _gap                = cw*0.075
    _lblR, _colR, _valR = cw*0.200, cw*0.016, cw*0.183
    _PAD, _MIN_GAP = 8, cw*0.024
    _dn_w = pdfmetrics.stringWidth(_norm_name(donor.get("name","")), F_BOLD, 10)
    _need = _dn_w + _PAD
    if _need > _valR:
        _deficit = _need - _valR
        _take = min(_deficit, _gap - _MIN_GAP)
        _gap -= _take; _valR += _take; _deficit -= _take
        if _deficit > 0:
            _pn_w    = pdfmetrics.stringWidth(_norm_name(patient.get("name","")), F_BOLD, 10)
            _floor_L = max(_pn_w + _PAD, cw*0.22)
            _take = min(_deficit, max(0.0, _valL - _floor_L))
            _valL -= _take; _valR += _take
    info_col_w = [_lblL, _colL, _valL, _gap, _lblR, _colR, _valR]
    info_rows = [
        [_IL("Patient name"),    _IC(), _IVN(patient.get("name","")),
         _E(), _IL("Donor name"),            _IC(), _IVN(donor.get("name",""))],
        [_IL("Gender/ Age"),     _IC(), _IR(_normalize_age(patient.get("gender_age",""))),
         _E(), _IL("Gender/ Age"),           _IC(), _IR(_normalize_age(donor.get("gender_age","")))],
        [_IL("PIN"),             _IC(), _IR(patient.get("pin","")),
         _E(), _IL("PIN"),                   _IC(), _IR(donor.get("pin",""))],
        [_IL("Sample Number"),   _IC(), _IR(patient.get("sample_number","")),
         _E(), _IL("Sample Number"),         _IC(), _IR(donor.get("sample_number",""))],
        [_IL("Diagnosis"),       _IC(), _IV(patient.get("diagnosis","") or "NA"),
         _E(), _IL("Sample receipt date"),   _IC(), _IR(patient.get("receipt_date",""))],
        [_IL("Hospital/Clinic"), _IC(), _IVN(patient.get("hospital_clinic","")),
         _E(), _IL("Report date"),           _IC(), _IR(patient.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0),  ("RIGHTPADDING",  (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0),  ("RIGHTPADDING",  (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0),  ("RIGHTPADDING",  (5,0), (5,-1), 2),
    ]))
    elems.append(info_t)
    elems.append(Spacer(1, 3*mm))

    _hdr_s = ParagraphStyle("_lx_hdr", fontName=F_BOLD, fontSize=10,
                             textColor=BLACK, alignment=TA_CENTER, leading=14)
    _det_lbl_s = ParagraphStyle("_lx_dl", fontName=F_BOLD, fontSize=10,
                                 textColor=BLACK, leading=13)
    _det_val_s = ParagraphStyle("_lx_dv", fontName=F_REG, fontSize=10,
                                 textColor=BLACK, alignment=TA_CENTER, leading=13)

    _PH_H = 26*mm

    def _photo_cell(img_bytes):
        if img_bytes:
            try:
                img = Image(io.BytesIO(img_bytes))
                tgt_w, tgt_h = 26*mm, _PH_H
                iw, ih = img.imageWidth, img.imageHeight
                scale = min(tgt_w / iw, tgt_h / ih)
                img.drawWidth  = iw * scale
                img.drawHeight = ih * scale
                return img
            except Exception:
                pass
        return Spacer(1, _PH_H)

    det_col_w = [cw*0.22, cw*0.30, cw*0.30]
    det_data = [
        [Paragraph("", _hdr_s),
         Paragraph("<b>PATIENT DETAILS</b>", _hdr_s),
         Paragraph("<b>DONOR DETAILS</b>",   _hdr_s)],
        [Paragraph("<b>Photo</b>", _det_lbl_s),
         _photo_cell(case.get("luminex_pat_photo")),
         _photo_cell(case.get("luminex_don_photo"))],
        [Paragraph("<b>Relation:</b>",           _det_lbl_s),
         Paragraph(_norm(patient.get("relation","Patient")), _det_val_s),
         Paragraph(_norm(donor.get("relation","")),          _det_val_s)],
        [Paragraph("<b>Sample Type:</b>",        _det_lbl_s),
         Paragraph(_norm(patient.get("sample_type","EDTA Blood")), _det_val_s),
         Paragraph(_norm(donor.get("sample_type","EDTA Blood")),   _det_val_s)],
        [Paragraph("<b>Date of Collection:</b>", _det_lbl_s),
         Paragraph(_raw(patient.get("collection_date","")), _det_val_s),
         Paragraph(_raw(donor.get("collection_date","")),   _det_val_s)],
    ]
    det_t = Table(det_data, colWidths=det_col_w)
    det_t.setStyle(TableStyle([
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("ALIGN",         (1,0), (-1,-1), "CENTER"),
        ("TOPPADDING",    (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 4),
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("BOX",           (0,0), (-1,-1), 1.0, colors.white),
        ("INNERGRID",     (0,0), (-1,-1), 1.0, colors.white),
        ("MINROWHEIGHT",  (0,1), (-1,1), _PH_H + 4*mm),
    ]))
    det_t.hAlign = "CENTER"
    elems.append(det_t)
    elems.append(Spacer(1, 2*mm))

    _rslt_hdr_s = ParagraphStyle("_lx_rh", fontName=F_BOLD, fontSize=13,
                                  textColor=C_NGS_TITLE, leading=16, spaceAfter=3)
    elems.append(Paragraph("<b>Typing Result</b>", _rslt_hdr_s))
    elems.append(Spacer(1, 1*mm))

    pat_hla = patient.get("hla", {})
    don_hla = donor.get("hla", {})

    def _locus_has_val(hla_dict, locus):
        a = _merged_drb345(hla_dict) if locus == "DRB345" else (hla_dict.get(locus, ["", ""]) or [])
        return any(str(x).strip() for x in a if x is not None)

    _BASE_LOCI  = ["A", "B", "C", "DRB1", "DQB1"]
    _EXTRA_LOCI = ["DPB1", "DRB345", "DQA1", "DPA1"]
    LOCI = _BASE_LOCI + [l for l in _EXTRA_LOCI
                         if _locus_has_val(pat_hla, l) or _locus_has_val(don_hla, l)]
    _th_s  = ParagraphStyle("_lx_th", fontName=F_BOLD, fontSize=10,
                             textColor=BLACK, alignment=TA_CENTER, leading=13)
    _td_s  = ParagraphStyle("_lx_td", fontName=F_REG,  fontSize=10,
                             textColor=BLACK, alignment=TA_CENTER, leading=13)
    _tsp_s = ParagraphStyle("_lx_ts", fontName=F_BOLD, fontSize=10,
                             textColor=BLACK, alignment=TA_CENTER, leading=13)

    _label_w = 0.155
    _loc_w   = (1.0 - _label_w) / len(LOCI)
    tbl_col_w = [cw*_label_w] + [cw*_loc_w] * len(LOCI)
    def _lx_hdr(l): return "HLA DRB3/4/5*" if l == "DRB345" else f"HLA-{l}*"
    hdr_row = ([Paragraph("<b>LOCUS</b>", _th_s)]
               + [Paragraph(f"<b>{_lx_hdr(l)}</b>", _th_s) for l in LOCI])

    def _pair(hla_dict, locus):
        a = _merged_drb345(hla_dict) if locus == "DRB345" else hla_dict.get(locus, ["", ""])
        v1 = _clean_display(a[0]) if a else ""
        v2 = _clean_display(a[1]) if len(a) > 1 else ""
        return (v1 or MISSING, v2 or MISSING)

    pat_name_d = _title_case(_clean_display(patient.get("name", "")), is_name=True) or "Patient"
    don_name_d = _title_case(_clean_display(donor.get("name",  "")), is_name=True) or "Donor"
    pat_pairs  = [_pair(pat_hla, l) for l in LOCI]
    don_pairs  = [_pair(don_hla, l) for l in LOCI]

    pat_span_row = [Paragraph(f"<b>{pat_name_d} (Patient)</b>", _tsp_s)] + [""] * len(LOCI)
    don_span_row = [Paragraph(f"<b>{don_name_d} (Donor)</b>",   _tsp_s)] + [""] * len(LOCI)
    pat_row1 = ([Paragraph("<b>HLA-CLASS\nI &amp; II</b>", _th_s)]
                + [Paragraph(p[0], _td_s) for p in pat_pairs])
    pat_row2 = ([Paragraph("", _td_s)]
                + [Paragraph(p[1], _td_s) for p in pat_pairs])
    don_row1 = ([Paragraph("<b>HLA-CLASS\nI &amp; II</b>", _th_s)]
                + [Paragraph(p[0], _td_s) for p in don_pairs])
    don_row2 = ([Paragraph("", _td_s)]
                + [Paragraph(p[1], _td_s) for p in don_pairs])

    tbl_data = [hdr_row, pat_span_row, pat_row1, pat_row2, don_span_row, don_row1, don_row2]
    typing_t = Table(tbl_data, colWidths=tbl_col_w)
    typing_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1,  0), C_HLA_HDR),
        ("BACKGROUND",    (0, 1), (-1,  1), C_HLA_ROW),
        ("SPAN",          (0, 1), (-1,  1)),
        ("BACKGROUND",    (0, 2), (-1,  3), C_HLA_ROW),
        ("SPAN",          (0, 2), (0,   3)),
        ("BACKGROUND",    (0, 4), (-1,  4), C_HLA_ROW),
        ("SPAN",          (0, 4), (-1,  4)),
        ("BACKGROUND",    (0, 5), (-1,  6), C_HLA_ROW),
        ("SPAN",          (0, 5), (0,   6)),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    elems.append(KeepTogether([typing_t]))

    elems.append(PageBreak())

    _sec_s  = ParagraphStyle("_lx_sec", fontName=F_BOLD, fontSize=13,
                              textColor=C_NGS_TITLE, leading=17,
                              spaceBefore=3, spaceAfter=3)
    _body_s = ParagraphStyle("_lx_bdy", fontName=F_REG,  fontSize=10,
                              leading=14, spaceAfter=3, alignment=TA_JUSTIFY)
    _rule_gap = 4
    _section_gap = 2.5 * mm

    elems.append(Paragraph("<b>Interpretation</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap))
    interp = _renorm_luminex_interp(interp, _norm_name(patient.get("name", "")), _norm_name(donor.get("name", "")))
    _interp_text = _clean_display(interp) or ""
    if _interp_text:
        elems.append(Paragraph(_interp_text, _body_s))
    elems.append(Spacer(1, _section_gap))

    _lx_remarks       = (patient.get("remarks", "") or "").strip()
    _lx_donor_remarks = (donor.get("remarks", "") or "").strip()
    _lx_comments      = (patient.get("comments", "") or "").strip()
    if _lx_remarks or _lx_donor_remarks:
        elems.append(Paragraph("<b>Remarks</b>", _sec_s))
        elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap))
        if _lx_remarks:
            elems.append(Paragraph(_lx_remarks, _body_s))
        if _lx_donor_remarks:
            elems.append(Paragraph(f"<b>Donor Remarks : </b>{_lx_donor_remarks}", _body_s))
        elems.append(Spacer(1, _section_gap))
    if _lx_comments:
        elems.append(Paragraph("<b>Comments</b>", _sec_s))
        elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap))
        elems.append(Paragraph(_lx_comments, _body_s))
        elems.append(Spacer(1, _section_gap))

    elems.append(Paragraph("<b>Test Details</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap))
    for _para in LUMINEX_TEST_DETAILS:
        elems.append(Paragraph(_para, _body_s))
    elems.append(Spacer(1, _section_gap))

    elems.append(Paragraph("<b>Disclaimer</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap))
    elems.append(Paragraph(LUMINEX_DISCLAIMER, _body_s))
    elems.append(Spacer(1, _section_gap))

    elems.append(Spacer(1, 1.5*mm))
    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems


def _build_single_luminex(case: dict, S: dict) -> list:
    """
    single_luminex — "Single Luminex": single-patient HLA typing by Luminex/SSO.

    Reuses the standard single-patient demography table (_ngs_info_table) and
    "PATIENT DETAILS" photo box (_ngs_photo_box) from the 11-Loci-with-Photo
    report, followed by a fixed 5-locus (A/B/C/DRB1/DQB1) typing table at
    serological/low resolution (e.g. "03:XX") -- unlike _build_luminex_report,
    there is no donor block and the locus columns are never extended. Page 2
    carries the same Test Details / Disclaimer / Reference boilerplate and
    signature block as the patient+donor Luminex crossmatch report.
    """
    patient = case.get("patient", {})
    nabl    = case.get("nabl", True)

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    elems = []

    # Test Details / Disclaimer / Reference / signatures used to always start
    # fresh on page 2 behind a hard PageBreak, with the demography/photo/
    # typing blocks on page 1 stretched out with large gaps to fill the page
    # they had entirely to themselves. Letting that boilerplate flow onto
    # page 1's leftover space instead (below) needed those gaps reclaimed
    # too, so they're back down near the tight 3mm loci11_photo uses.
    _ttl_s = ParagraphStyle("_slx_ttl", fontName=F_BOLD, fontSize=20,
                             textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=26)
    elems.append(Paragraph("<b>HLA Typing</b>", _ttl_s))
    elems.append(Spacer(1, 6 * mm))

    elems.append(KeepTogether([_ngs_info_table(patient, S, is_donor=False, nabl=nabl)]))
    elems.append(Spacer(1, 4))
    elems.append(_ngs_photo_box(patient, is_donor=False, photo_wh=(24 * mm, 28.8 * mm)))
    elems.append(Spacer(1, 1))

    _rslt_hdr_s = ParagraphStyle("_slx_rh", fontName=F_BOLD, fontSize=13,
                                  textColor=C_NGS_TITLE, leading=16, spaceAfter=3)
    elems.append(Paragraph("<b>Typing Result</b>", _rslt_hdr_s))
    elems.append(Spacer(1, 1))

    hla  = patient.get("hla", {})
    LOCI = ["A", "B", "C", "DRB1", "DQB1"]
    _th_s  = ParagraphStyle("_slx_th", fontName=F_BOLD, fontSize=12,
                             textColor=BLACK, alignment=TA_CENTER, leading=15)
    _td_s  = ParagraphStyle("_slx_td", fontName=F_REG,  fontSize=12,
                             textColor=BLACK, alignment=TA_CENTER, leading=15)
    _tsp_s = ParagraphStyle("_slx_ts", fontName=F_BOLD, fontSize=12,
                             textColor=BLACK, alignment=TA_CENTER, leading=15)

    _label_w  = 0.155
    _loc_w    = (1.0 - _label_w) / len(LOCI)
    tbl_col_w = [CONTENT_W * _label_w] + [CONTENT_W * _loc_w] * len(LOCI)
    hdr_row   = ([Paragraph("<b>LOCUS</b>", _th_s)]
                 + [Paragraph(f"<b>HLA-{l}*</b>", _th_s) for l in LOCI])

    def _pair(l):
        a  = hla.get(l, ["", ""]) or ["", ""]
        v1 = _clean_display(a[0]) if a[0] else ""
        v2 = _clean_display(a[1]) if len(a) > 1 and a[1] else ""
        return (v1 or MISSING, v2 or MISSING)

    pat_name_d = _title_case(_clean_display(patient.get("name", "")), is_name=True) or "Patient"
    pairs      = [_pair(l) for l in LOCI]
    pat_span_row = [Paragraph(f"<b>{pat_name_d} (Patient)</b>", _tsp_s)] + [""] * len(LOCI)
    row1 = ([Paragraph("<b>HLA-CLASS\nI &amp; II</b>", _th_s)]
            + [Paragraph(p[0], _td_s) for p in pairs])
    row2 = ([Paragraph("", _td_s)]
            + [Paragraph(p[1], _td_s) for p in pairs])

    tbl_data = [hdr_row, pat_span_row, row1, row2]
    typing_t = Table(tbl_data, colWidths=tbl_col_w)
    typing_t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1,  0), C_HLA_HDR),
        ("BACKGROUND",    (0, 1), (-1,  1), C_HLA_ROW),
        ("SPAN",          (0, 1), (-1,  1)),
        ("BACKGROUND",    (0, 2), (-1,  3), C_HLA_ROW),
        ("SPAN",          (0, 2), (0,   3)),
        ("INNERGRID",     (0, 0), (-1, -1), 1.0, colors.white),
        ("BOX",           (0, 0), (-1, -1), 1.0, colors.white),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elems.append(KeepTogether([typing_t]))
    elems.append(Spacer(1, 1))

    # No more forced break here -- Remarks/Test Details/Disclaimer/Reference
    # now flow straight on, filling whatever's left of page 1 below the
    # typing table before spilling to page 2, instead of always starting a
    # fresh page while page 1 sat mostly empty below the (now much smaller)
    # gaps above. Each section's heading+rule is kept together with at least
    # its first line so a page break can't strand a bare heading at the
    # bottom of a page; the Reference list itself (7 entries) is left free
    # to split across the page boundary like any other running text.
    _sec_s  = ParagraphStyle("_slx_sec", fontName=F_BOLD, fontSize=13,
                              textColor=C_NGS_TITLE, leading=16,
                              spaceBefore=1, spaceAfter=1)
    # allowWidows=0 makes reportlab pull an extra line back across the page
    # break instead of leaving a lone final line stranded by itself (like
    # "number of mismatches." sitting alone at the top of the next page) --
    # allowOrphans=1 is what lets it do that pull-back by moving 2 lines
    # together onto the next page rather than forcing the entire paragraph
    # over when it's short (exactly 3 lines): reportlab otherwise treats a
    # 3-line paragraph as having no room for the adjustment.
    _body_s = ParagraphStyle("_slx_bdy", fontName=F_REG,  fontSize=10,
                              leading=13, spaceAfter=1, alignment=TA_JUSTIFY,
                              allowWidows=0, allowOrphans=1)
    _rule_gap    = 1.5
    _section_gap = 1 * mm

    _remarks = (patient.get("remarks", "") or "").strip()
    if _remarks:
        elems.append(KeepTogether([
            Paragraph("<b>Remarks</b>", _sec_s),
            HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap),
            Paragraph(_remarks, _body_s),
        ]))
        elems.append(Spacer(1, _section_gap))

    elems.append(KeepTogether([
        Paragraph("<b>Test Details</b>", _sec_s),
        HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap),
        Paragraph(LUMINEX_TEST_DETAILS[0], _body_s),
    ]))
    for _para in LUMINEX_TEST_DETAILS[1:]:
        elems.append(Paragraph(_para, _body_s))
    elems.append(Spacer(1, _section_gap))

    elems.append(KeepTogether([
        Paragraph("<b>Disclaimer</b>", _sec_s),
        HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap),
        Paragraph(LUMINEX_DISCLAIMER, _body_s),
    ]))
    elems.append(Spacer(1, _section_gap))

    elems.append(KeepTogether([
        Paragraph("<b>Reference</b>", _sec_s),
        HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=_rule_gap),
        Paragraph(f"1. {LUMINEX_REFERENCES[0]}", _body_s),
    ]))
    for _i, _ref in enumerate(LUMINEX_REFERENCES[1:], 2):
        elems.append(Paragraph(f"{_i}. {_ref}", _body_s))
    elems.append(Spacer(1, _section_gap))

    elems.append(Spacer(1, 0.5 * mm))
    signatories = case.get("signatories") or hla_assets.get_default_signatories("single_luminex", nabl)
    sig_items = _signature_block(signatories, S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _sab_info_table(case: dict) -> Table:
    """Patient demography table for SAB reports.

    Drawn once per page by _HFCanvas (repeat_info=True) so it appears at the
    top of every page, matching the reference report layout.
    """
    patient = case.get("patient", {})
    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _raw(v):  return _clean_display(v) or "NA"
    def _norm(v): return _title_case(_clean_display(v)) or "NA"
    def _norm_name(v): return _title_case(_clean_display(v), is_name=True) or "NA"
    def _IL(t):   return Paragraph(f"<b>{t}</b>",
                    ParagraphStyle("_sil", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IV(t):   return Paragraph(_norm(t),
                    ParagraphStyle("_siv", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IVN(t):  return Paragraph(_norm_name(t),
                    ParagraphStyle("_sivn", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IR(t):   return Paragraph(_raw(t),
                    ParagraphStyle("_sir", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IC():    return Paragraph("<b>:</b>",
                    ParagraphStyle("_sic", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _E():     return Paragraph("",
                    ParagraphStyle("_sie", fontName=F_REG,  fontSize=10, textColor=BLACK, leading=12))

    cw = CONTENT_W
    info_col_w = [cw*0.167, cw*0.016, cw*0.340, cw*0.020, cw*0.225, cw*0.016, cw*0.216]
    info_rows = [
        [_IL("Patient name"),    _IC(), _IVN(patient.get("name","")),
         _E(), _IL("PIN"),                    _IC(), _IR(patient.get("pin",""))],
        [_IL("Gender/ Age"),     _IC(), _IR(_normalize_age(patient.get("gender_age",""))),
         _E(), _IL("Sample Number"),          _IC(), _IR(patient.get("sample_number",""))],
        [_IL("Hospital MR No"),  _IC(), _IR(patient.get("hospital_mr_no","") or "NA"),
         _E(), _IL("Sample collection date"), _IC(), _IR(patient.get("collection_date",""))],
        [_IL("Specimen"),        _IC(), _IV(patient.get("specimen","") or "Serum"),
         _E(), _IL("Sample receipt date"),    _IC(), _IR(patient.get("receipt_date",""))],
        [_IL("Hospital/Clinic"), _IC(), _IVN(patient.get("hospital_clinic","")),
         _E(), _IL("Report date"),            _IC(), _IR(patient.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 4),
        ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0), ("RIGHTPADDING", (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0), ("RIGHTPADDING", (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0), ("RIGHTPADDING", (5,0), (5,-1), 2),
    ]))
    return info_t


def _build_sab_report(case: dict, S: dict) -> list:
    """Return story flowables for SAB Class I (or II) report."""
    patient   = case.get("patient", {})
    alleles   = case.get("sab_alleles", [])
    chart_b   = case.get("sab_chart_bytes")
    sab_class = case.get("sab_class", "I")

    _pra_class_re = re.compile(r"(The SAB % PRA Class )(?:I{1,2})( is\b)", re.IGNORECASE)
    def _fix_pra_class(text):
        if not text:
            return text
        return _pra_class_re.sub(lambda m: f"{m.group(1)}{sab_class}{m.group(2)}", text)

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _raw(v):  return _clean_display(v) or "NA"
    def _norm(v): return _title_case(_clean_display(v)) or "NA"

    elems = []
    cw = CONTENT_W


    _title_s = ParagraphStyle("_sab_ttl", fontName=F_BOLD, fontSize=14,
                               textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=18)
    elems.append(Paragraph("<b>Test Report</b>", _title_s))
    elems.append(Spacer(1, 3*mm))
    _test_name   = f"HLA SINGLE ANTIGEN BEAD ASSAY FOR CLASS {sab_class} IgG ANTIBODIES"
    _box_p_s     = ParagraphStyle("_sab_bn", fontName=F_BOLD, fontSize=10,
                                   textColor=BLACK, alignment=TA_CENTER, leading=11)
    _name_box    = Table([[Paragraph(_test_name, _box_p_s)]], colWidths=[cw * 0.88])
    _name_box.setStyle(TableStyle([
        ("BOX",           (0,0), (-1,-1), 0.8, BLACK),
        ("TOPPADDING",    (0,0), (-1,-1), 2),
        ("BOTTOMPADDING", (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (0,0), (-1,-1), 8),
        ("RIGHTPADDING",  (0,0), (-1,-1), 8),
    ]))
    _name_box.hAlign = "CENTER"
    elems.append(_name_box)
    elems.append(Spacer(1, 5*mm))

    _sec_s  = ParagraphStyle("_sab_sec",  fontName=F_BOLD, fontSize=13,
                              textColor=C_NGS_TITLE, leading=16, spaceAfter=2)
    _body_s = ParagraphStyle("_sab_bdy",  fontName=F_REG,  fontSize=10,
                              leading=14, alignment=TA_JUSTIFY)
    _bull_s = ParagraphStyle("_sab_bul",  fontName=F_REG,  fontSize=10,
                              leading=14, spaceBefore=2)

    elems.append(Paragraph("<b>Methodology</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))
    elems.append(Paragraph(SAB_METHODOLOGY, _body_s))
    elems.append(Spacer(1, 4*mm))

    elems.append(Paragraph("<b>Interpretation</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))
    elems.append(Paragraph(SAB_INTERPRETATION, _body_s))
    elems.append(Spacer(1, 4*mm))

    elems.append(Paragraph("<b>Comments</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))
    for i, c in enumerate(SAB_COMMENTS_LIST, 1):
        elems.append(Paragraph(f"{i}. {c}", _bull_s))

    _rmk = _fix_pra_class(_clean_display(patient.get("remarks", "")))
    if _rmk and _rmk != MISSING:
        elems.append(Spacer(1, 4*mm))
        _rmk_s = ParagraphStyle("_sab_rmk", fontName=F_BOLD, fontSize=10, leading=14)
        elems.append(Paragraph(f"<b>Remarks:</b> {_rmk}", _rmk_s))

    elems.append(PageBreak())

    high_alleles = [(a, m) for a, m in alleles if int(m) >= 1000]
    low_alleles  = [(a, m) for a, m in alleles if int(m) <  1000]

    _cls_hdr_s = ParagraphStyle("_sab_ch", fontName=F_BOLD, fontSize=11,
                                 textColor=C_NGS_TITLE, leading=14, spaceAfter=4)
    _sub_s     = ParagraphStyle("_sab_sb", fontName=F_REG,  fontSize=10,
                                 leading=13, spaceAfter=3)
    _th_s      = ParagraphStyle("_sab_th", fontName=F_BOLD, fontSize=11,
                                 textColor=BLACK, alignment=TA_CENTER, leading=14)
    _td_s      = ParagraphStyle("_sab_td", fontName=F_REG,  fontSize=10,
                                 textColor=BLACK, alignment=TA_CENTER, leading=13)

    elems.append(Paragraph(f"Class {sab_class} Single Antigen Bead (SAB) Result", _cls_hdr_s))
    elems.append(Spacer(1, 3*mm))

    def _allele_table(rows_data):
        _acw = [cw * 0.55, cw * 0.45]
        tdata = [[Paragraph("<b>Allele Specificity</b>", _th_s),
                  Paragraph("<b>MFI</b>", _th_s)]]
        for allele, mfi in rows_data:
            tdata.append([Paragraph(str(allele), _td_s), Paragraph(str(mfi), _td_s)])
        t = _BorderedTable(tdata, colWidths=_acw, repeatRows=1)
        style_cmds = [
            ("BACKGROUND",    (0,0), (-1, 0), C_SAB_TBL_HDR),
            ("BACKGROUND",    (0,1), (-1,-1), colors.white),
            ("LINEAFTER",     (0,0), (0,-1), 0.5, colors.HexColor("#A0A0A0")),
            ("LINEBELOW",     (0,0), (-1,0), 0.5, colors.HexColor("#A0A0A0")),
            ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING",    (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ]
        t.setStyle(TableStyle(style_cmds))
        return t

    if high_alleles:
        elems.append(Paragraph(
            f"Antibodies detected against HLA Class {sab_class} antigens tested with MFI &gt;1000",
            _sub_s))
        elems.append(_allele_table(high_alleles))
        if low_alleles:
            elems.append(Spacer(1, 6*mm))

    if low_alleles:
        elems.append(Paragraph(
            f"Antibodies detected against HLA Class {sab_class} antigens tested with MFI &lt;1000",
            _sub_s))
        elems.append(_allele_table(low_alleles))

    if chart_b:
        elems.append(PageBreak())
        _ct_s = ParagraphStyle("_sab_ct", fontName=F_BOLD, fontSize=12,
                                textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=16)
        try:
            img = Image(io.BytesIO(chart_b))
            _spacer_h = 3 * mm
            _title_h  = _ct_s.leading + 2
            _block_h  = case.get("_sab_chart_max_h") or 180 * mm
            _avail_h  = max(60.0, _block_h - _title_h - _spacer_h)
            img.drawWidth  = CONTENT_W
            img.drawHeight = _avail_h
            img.hAlign = "LEFT"
            elems.append(KeepTogether([
                Paragraph("Bead Specificity Chart", _ct_s),
                Spacer(1, _spacer_h),
                img,
            ]))
        except Exception:
            elems.append(Paragraph("Bead Specificity Chart", _ct_s))

    elems.append(PageBreak())

    _cb_lbl_s  = ParagraphStyle("_sab_cbl", fontName=F_BOLD, fontSize=10, leading=14)
    _cb_val_s  = ParagraphStyle("_sab_cbv", fontName=F_REG,  fontSize=10, leading=14, spaceBefore=3)
    _cb_note_s = ParagraphStyle("_sab_cbn", fontName=F_BOLD, fontSize=10, leading=14, spaceBefore=3)
    _cmt_display = _fix_pra_class(
        _clean_display(patient.get("comments", ""))
        or _clean_display(patient.get("remarks", "")))
    _cmt_rows = [
        [Paragraph("<b>Comments:</b>", _cb_lbl_s)],
        [Paragraph(_cmt_display or "", _cb_val_s)],
        [Paragraph(f"<b>Note:</b> {SAB_NOTE}", _cb_note_s)],
    ]
    _cmt_t = Table(_cmt_rows, colWidths=[cw * 0.90])
    _cmt_t.setStyle(TableStyle([
        ("BOX",           (0,0), (-1,-1), 0.8, BLACK),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ("RIGHTPADDING",  (0,0), (-1,-1), 10),
    ]))
    _cmt_t.hAlign = "LEFT"
    elems.append(_cmt_t)
    elems.append(Spacer(1, 6*mm))

    _lim_sec_s = ParagraphStyle("_sab_ls", fontName=F_BOLD, fontSize=13,
                                 textColor=C_NGS_TITLE, leading=16, spaceAfter=2)
    _disc_s    = ParagraphStyle("_sab_ds", fontName=F_REG,  fontSize=10, leading=14,
                                 leftIndent=12, firstLineIndent=-10,
                                 alignment=TA_JUSTIFY, spaceBefore=3)
    elems.append(Paragraph("<b>Limitations &amp; Disclaimer</b>", _lim_sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))
    for lim in SAB_LIMITATIONS:
        elems.append(Paragraph(f"&#x2022; {lim}", _disc_s))
    elems.append(Spacer(1, 6*mm))

    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _build_pra_report(case: dict, S: dict) -> list:
    """Return story flowables for a Panel Reactive Antibodies (PRA) Quantitative report."""
    patient = case.get("patient", {})
    cls     = case.get("pra_class") or ("II" if case.get("report_type") == "pra_class2" else "I")
    _pct    = str(case.get("pra_percentage", "") or "").strip()
    pct     = (_pct if _pct.endswith("%") else _pct + "%") if _pct else ""
    result  = str(case.get("pra_result", "") or "").strip() or pra_result_for(_pct)

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")
    cw   = CONTENT_W
    BLUE = C_NGS_TITLE

    def _raw(v):  return _clean_display(v) or "NA"
    def _norm(v): return _title_case(_clean_display(v)) or "NA"
    def _norm_name(v): return _title_case(_clean_display(v), is_name=True) or "NA"
    def _IL(t):   return Paragraph(f"<b>{t}</b>",
                    ParagraphStyle("_pil", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IV(t):   return Paragraph(_norm(t),
                    ParagraphStyle("_piv", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IVN(t):  return Paragraph(_norm_name(t),
                    ParagraphStyle("_pivn", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IR(t):   return Paragraph(_raw(t),
                    ParagraphStyle("_pir", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IC():    return Paragraph("<b>:</b>",
                    ParagraphStyle("_pic", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _E():     return Paragraph("",
                    ParagraphStyle("_pie", fontName=F_REG,  fontSize=10, textColor=BLACK, leading=12))

    elems = []

    info_col_w = [cw*0.150, cw*0.016, cw*0.380, cw*0.020, cw*0.232, cw*0.016, cw*0.186]
    info_rows = [
        [_IL("Patient name"),    _IC(), _IVN(patient.get("name","")),
         _E(), _IL("PIN"),                    _IC(), _IR(patient.get("pin",""))],
        [_IL("Gender"),          _IC(), _IV(_expand_gender(patient.get("gender",""))),
         _E(), _IL("Sample Number"),          _IC(), _IR(patient.get("sample_number",""))],
        [_IL("Age"),             _IC(), _IR(patient.get("age","")),
         _E(), _IL("Sample collection date"), _IC(), _IR(patient.get("collection_date",""))],
        [_IL("Specimen"),        _IC(), _IV(patient.get("specimen","") or "Serum"),
         _E(), _IL("Sample receipt date"),    _IC(), _IR(patient.get("receipt_date",""))],
        [_IL("Hospital/Clinic"), _IC(), _IVN(patient.get("hospital_clinic","")),
         _E(), _IL("Report date"),            _IC(), _IR(patient.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0),  ("RIGHTPADDING",  (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0),  ("RIGHTPADDING",  (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0),  ("RIGHTPADDING",  (5,0), (5,-1), 2),
    ]))
    elems.append(info_t)
    elems.append(Spacer(1, 6*mm))

    _sec_s  = ParagraphStyle("_pra_sec", fontName=F_BOLD, fontSize=13,
                              textColor=BLUE, leading=16, spaceAfter=3)
    _body_s = ParagraphStyle("_pra_bdy", fontName=F_REG, fontSize=10,
                              leading=14, alignment=TA_JUSTIFY)
    _num_s  = ParagraphStyle("_pra_num", fontName=F_REG, fontSize=10,
                              leading=14, leftIndent=16, firstLineIndent=-16, spaceBefore=3)
    _rec_s  = ParagraphStyle("_pra_rec", fontName=F_REG, fontSize=10,
                              leading=14, leftIndent=14, firstLineIndent=-14,
                              alignment=TA_JUSTIFY, spaceBefore=4)
    _th_s   = ParagraphStyle("_pra_th", fontName=F_BOLD, fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=13)
    _td_s   = ParagraphStyle("_pra_td", fontName=F_REG,  fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=13)

    def _section(title):
        elems.append(Paragraph(f"<b>{title}</b>", _sec_s))
        elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))

    _section("Test indication")
    _pname = _title_case(_clean_display(patient.get("name", "")), is_name=True) or "The patient"
    elems.append(Paragraph(
        f"{_pname} has been referred for Panel Reactive Antibodies Class {cls}", _body_s))
    elems.append(Spacer(1, 4*mm))

    _section("Methodology")
    elems.append(Paragraph(PRA_METHODOLOGY, _body_s))
    elems.append(Spacer(1, 4*mm))

    _section("Result")
    _res_data = [
        [Paragraph("<b>Panel Reactive Antibody</b>", _th_s),
         Paragraph("<b>Percentage</b>", _th_s),
         Paragraph("<b>Result</b>", _th_s)],
        [Paragraph(f"CLASS {cls} Antibodies", _td_s),
         Paragraph(pct, _td_s),
         Paragraph(result, _td_s)],
    ]
    _res_t = Table(_res_data, colWidths=[cw*0.28, cw*0.21, cw*0.21], hAlign="CENTER")
    _res_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), C_HLA_HDR),
        ("BACKGROUND",    (0,1), (-1,-1), C_HLA_ROW),
        ("INNERGRID",     (0,0), (-1,-1), 1.0, colors.white),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",    (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    elems.append(_res_t)
    elems.append(Spacer(1, 6*mm))

    _pra_rmk = (patient.get("remarks", "") or "").strip()

    _section("Interpretation")
    _int_data = [[Paragraph("<b>Panel Reactive Antibody (PRA) Percentage</b>", _th_s),
                  Paragraph("<b>Results</b>", _th_s)]]
    for _rng, _res in PRA_INTERP_ROWS:
        _int_data.append([Paragraph(_rng, _td_s), Paragraph(_res, _td_s)])
    _int_t = Table(_int_data, colWidths=[cw*0.46, cw*0.34], hAlign="CENTER")
    _int_t.setStyle(TableStyle([
        ("BACKGROUND",     (0,0), (-1,0), C_HLA_HDR),
        ("BACKGROUND",     (0,1), (-1,-1), C_HLA_ROW),
        ("INNERGRID",      (0,0), (-1,-1), 1.0, colors.white),
        ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",     (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    elems.append(_int_t)

    elems.append(PageBreak())

    if _pra_rmk:
        _section("Remarks")
        elems.append(Paragraph(_pra_rmk, _body_s))
        elems.append(Spacer(1, 4*mm))

    _section("Comments")
    for _i, _c in enumerate(PRA_COMMENTS, 1):
        elems.append(Paragraph(f"{_i}. {_c}", _num_s))
    _pra_user_comment = (patient.get("comments", "") or "").strip()
    if _pra_user_comment:
        elems.append(Paragraph(f"{len(PRA_COMMENTS) + 1}. {_pra_user_comment}", _num_s))
    elems.append(Spacer(1, 5*mm))

    _section("Recommendations")
    for _r in PRA_RECOMMENDATIONS:
        elems.append(Paragraph(f"&#x25AA;&nbsp;&nbsp;{_r}", _rec_s))
    elems.append(Spacer(1, 5*mm))

    _section("Reference")
    for _i, _ref in enumerate(PRA_REFERENCES, 1):
        elems.append(Paragraph(f"{_i}. {_ref}", _num_s))
    elems.append(Spacer(1, 6*mm))

    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _build_mixed_pra_report(case: dict, S: dict) -> list:
    """Return story flowables for a Mixed PRA (Class I & II) Quantitative report."""
    patient = case.get("patient", {})

    def _fmt_pct(raw):
        s = str(raw or "").strip()
        if not s: return ""
        return s if s.endswith("%") else s + "%"

    pct1    = _fmt_pct(case.get("pra_percentage_1", ""))
    result1 = str(case.get("pra_result_1", "") or "").strip() or pra_result_for(str(case.get("pra_percentage_1", "") or "").strip())
    pct2    = _fmt_pct(case.get("pra_percentage_2", ""))
    result2 = str(case.get("pra_result_2", "") or "").strip() or pra_result_for(str(case.get("pra_percentage_2", "") or "").strip())

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")
    cw     = CONTENT_W
    BLUE   = C_NGS_TITLE

    def _raw(v):       return _clean_display(v) or "NA"
    def _norm(v):      return _title_case(_clean_display(v)) or "NA"
    def _norm_name(v): return _title_case(_clean_display(v), is_name=True) or "NA"
    def _IL(t):  return Paragraph(f"<b>{t}</b>",
                     ParagraphStyle("_mil", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IV(t):  return Paragraph(_norm(t),
                     ParagraphStyle("_miv", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IVN(t): return Paragraph(_norm_name(t),
                     ParagraphStyle("_mivn", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IR(t):  return Paragraph(_raw(t),
                     ParagraphStyle("_mir", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IC():   return Paragraph("<b>:</b>",
                     ParagraphStyle("_mic", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _E():    return Paragraph("",
                     ParagraphStyle("_mie", fontName=F_REG,  fontSize=10, textColor=BLACK, leading=12))

    elems = []

    info_col_w = [cw*0.150, cw*0.016, cw*0.380, cw*0.020, cw*0.232, cw*0.016, cw*0.186]
    info_rows = [
        [_IL("Patient name"),    _IC(), _IVN(patient.get("name","")),
         _E(), _IL("PIN"),                    _IC(), _IR(patient.get("pin",""))],
        [_IL("Gender"),          _IC(), _IV(_expand_gender(patient.get("gender",""))),
         _E(), _IL("Sample Number"),          _IC(), _IR(patient.get("sample_number",""))],
        [_IL("Age"),             _IC(), _IR(patient.get("age","")),
         _E(), _IL("Sample collection date"), _IC(), _IR(patient.get("collection_date",""))],
        [_IL("Specimen"),        _IC(), _IV(patient.get("specimen","") or "Serum"),
         _E(), _IL("Sample receipt date"),    _IC(), _IR(patient.get("receipt_date",""))],
        [_IL("Hospital/Clinic"), _IC(), _IVN(patient.get("hospital_clinic","")),
         _E(), _IL("Report date"),            _IC(), _IR(patient.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0),  ("RIGHTPADDING",  (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0),  ("RIGHTPADDING",  (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0),  ("RIGHTPADDING",  (5,0), (5,-1), 2),
    ]))
    elems.append(info_t)
    elems.append(Spacer(1, 6*mm))

    _sec_s  = ParagraphStyle("_mpra_sec", fontName=F_BOLD, fontSize=13,
                              textColor=BLUE, leading=16, spaceAfter=3)
    _body_s = ParagraphStyle("_mpra_bdy", fontName=F_REG, fontSize=10,
                              leading=14, alignment=TA_JUSTIFY)
    _num_s  = ParagraphStyle("_mpra_num", fontName=F_REG, fontSize=10,
                              leading=14, leftIndent=16, firstLineIndent=-16, spaceBefore=3)
    _rec_s  = ParagraphStyle("_mpra_rec", fontName=F_REG, fontSize=10,
                              leading=14, leftIndent=14, firstLineIndent=-14,
                              alignment=TA_JUSTIFY, spaceBefore=4)
    _th_s   = ParagraphStyle("_mpra_th", fontName=F_BOLD, fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=13)
    _td_s   = ParagraphStyle("_mpra_td", fontName=F_REG,  fontSize=10,
                              textColor=BLACK, alignment=TA_CENTER, leading=13)

    def _section(title):
        elems.append(Paragraph(f"<b>{title}</b>", _sec_s))
        elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=4))

    _section("Test indication")
    _pname = _title_case(_clean_display(patient.get("name", "")), is_name=True) or "The patient"
    elems.append(Paragraph(
        f"{_pname} has been referred for Panel Reactive Antibodies Class I &amp; II", _body_s))
    elems.append(Spacer(1, 4*mm))

    _section("Methodology")
    elems.append(Paragraph(PRA_METHODOLOGY, _body_s))
    elems.append(Spacer(1, 4*mm))

    _section("Result")
    _res_data = [
        [Paragraph("<b>Panel Reactive Antibody</b>", _th_s),
         Paragraph("<b>Percentage</b>", _th_s),
         Paragraph("<b>Result</b>", _th_s)],
        [Paragraph("CLASS I Antibodies",  _td_s), Paragraph(pct1, _td_s), Paragraph(result1, _td_s)],
        [Paragraph("CLASS II Antibodies", _td_s), Paragraph(pct2, _td_s), Paragraph(result2, _td_s)],
    ]
    _res_t = Table(_res_data, colWidths=[cw*0.28, cw*0.21, cw*0.21], hAlign="CENTER")
    _res_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0), C_HLA_HDR),
        ("BACKGROUND",    (0,1), (-1,-1), C_HLA_ROW),
        ("INNERGRID",     (0,0), (-1,-1), 1.0, colors.white),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",    (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    elems.append(_res_t)
    elems.append(Spacer(1, 6*mm))

    _section("Interpretation")
    _int_data = [[Paragraph("<b>Panel Reactive Antibody (PRA) Percentage</b>", _th_s),
                  Paragraph("<b>Results</b>", _th_s)]]
    for _rng, _res in PRA_INTERP_ROWS:
        _int_data.append([Paragraph(_rng, _td_s), Paragraph(_res, _td_s)])
    _int_t = Table(_int_data, colWidths=[cw*0.46, cw*0.34], hAlign="CENTER")
    _int_t.setStyle(TableStyle([
        ("BACKGROUND",     (0,0), (-1,0), C_HLA_HDR),
        ("BACKGROUND",     (0,1), (-1,-1), C_HLA_ROW),
        ("INNERGRID",      (0,0), (-1,-1), 1.0, colors.white),
        ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",     (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    elems.append(_int_t)

    elems.append(PageBreak())

    _section("Comments")
    for _i, _c in enumerate(PRA_COMMENTS, 1):
        elems.append(Paragraph(f"{_i}. {_c}", _num_s))
    _mpra_user_comment = str(patient.get("comments", "") or "").strip()
    if _mpra_user_comment:
        elems.append(Paragraph(f"{len(PRA_COMMENTS) + 1}. {_mpra_user_comment}", _num_s))
    elems.append(Spacer(1, 5*mm))

    _section("Recommendations")
    for _r in PRA_RECOMMENDATIONS:
        elems.append(Paragraph(f"&#x25AA;&nbsp;&nbsp;{_r}", _rec_s))
    elems.append(Spacer(1, 5*mm))

    _section("Reference")
    for _i, _ref in enumerate(PRA_REFERENCES, 1):
        elems.append(Paragraph(f"{_i}. {_ref}", _num_s))
    elems.append(Spacer(1, 6*mm))

    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))

    return elems



def _build_flow_report(case: dict, S: dict) -> list:
    """Return story flowables for Flow Cytometry Crossmatch report (2 pages)."""
    patient = case.get("patient", {})
    donors  = case.get("donors", [])
    donor   = donors[0] if donors else {}
    flow    = case.get("flow_results", {})

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")

    def _P(text, font=F_BOLD, size=10, color=BLACK, align=TA_LEFT, leading=None):
        return Paragraph(text, ParagraphStyle("_fp", fontName=font, fontSize=size,
            textColor=color, alignment=align, leading=leading or size + 2))

    def _norm(val): return _title_case(_clean_display(val)) or "NA"
    def _norm_name(val): return _title_case(_clean_display(val), is_name=True) or "NA"
    def _raw(val):  return _clean_display(val) or "NA"

    def _color_hex(c):
        try: return "%02x%02x%02x" % (int(round(c.red*255)), int(round(c.green*255)), int(round(c.blue*255)))
        except Exception: return "000000"

    _FLOW_BORDERLINE = colors.HexColor("#2980B9")
    def _flow_color(val):
        v = val.strip().lower()
        if "negative"   in v: return C_CDC_NEG
        if "borderline" in v: return _FLOW_BORDERLINE
        return C_CDC_POS

    elems = []

    lbl_s = ParagraphStyle("_fi_lbl", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12)
    val_s = ParagraphStyle("_fi_val", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12)
    def IL(t): return Paragraph(f"<b>{t}</b>", lbl_s)
    def IV(t): return Paragraph(_norm(t), val_s)
    def IR(t): return Paragraph(_raw(t),  val_s)
    def IC():  return Paragraph("<b>:</b>", lbl_s)
    def E():   return Paragraph("", lbl_s)

    cw = CONTENT_W
    # Widen just the demography table beyond the normal content margins (via a
    # temporary Indenter below) so a long patient/donor name has more room to
    # stay on fewer lines before the row grows tall enough to push the
    # Flowcytometry title+table block onto page 2 (see _hosp_extra_h clawback).
    _DEMO_EXTRA_W = 16 * mm
    info_col_w = _demography_col_widths(patient, donor, extra_w=_DEMO_EXTRA_W)

    _patient_name_disp = _norm_name(patient.get("name", ""))
    if _count_wrap_lines(_patient_name_disp, info_col_w[2] - 6, F_BOLD, 10) >= 3:
        # Even the usual +16mm widen isn't enough for a patient name this long
        # (typically because the donor name is also long and is eating most of
        # the shared budget) -- fall back to letting the donor name wrap onto 2
        # lines too and widening further if still needed, same as the other
        # side-by-side demography tables (_build_ngs_photo, CDC/DSA crossmatch).
        info_col_w, _DEMO_EXTRA_W = _demography_col_widths_wide_name(
            patient, donor, min_extra_w=_DEMO_EXTRA_W, max_extra_w=28 * mm)

    def IV_name(text, col_w_pts):
        return Paragraph(_norm_name(text), val_s)

    # Hospital/Clinic value renders at full font; a long name wraps onto an extra
    # line (see _fit_one_line) and the row grows taller rather than the text
    # being shrunk to fit a single line. That extra height can be just enough to
    # push the "Flowcytometry Cross match" title+table block (kept together
    # below) off page 1 entirely. To keep that block anchored on page 1
    # regardless of a wrapped Hospital/Clinic name, we measure how many extra
    # lines it actually needs and claw back the same amount of height from the
    # spacers below, so the total content height up to that point stays ~fixed.
    _hosp_val = _fit_one_line(_norm_name(patient.get("hospital_clinic","")), info_col_w[2], val_s)
    _hosp_pad_w = 4 + 2   # LEFTPADDING + RIGHTPADDING applied to the value column
    _, _hosp_h = _hosp_val.wrap(info_col_w[2] - _hosp_pad_w, 1000)
    _hosp_extra_h = max(0.0, _hosp_h - val_s.leading)

    info_rows = [
        [IL("Patient name"),    IC(), IV_name(patient.get("name",""), info_col_w[2]), E(), IL("Donor name"),          IC(), IV_name(donor.get("name",""), info_col_w[6])],
        [IL("Gender/ Age"),     IC(), IR(_normalize_age(patient.get("gender_age",""))),  E(), IL("Gender/ Age"),         IC(), IR(_normalize_age(donor.get("gender_age","")))],
        [IL("PIN"),             IC(), IR(patient.get("pin","")),             E(), IL("PIN"),                 IC(), IR(donor.get("pin","NA"))],
        [IL("Sample Number"),   IC(), IR(patient.get("sample_number","")),   E(), IL("Sample Number"),       IC(), IR(donor.get("sample_number","NA"))],
        [IL("Diagnosis"),       IC(), IV(patient.get("diagnosis","")),       E(), IL("Sample receipt date"), IC(), IR(donor.get("receipt_date",""))],
        [IL("Hospital/Clinic"), IC(), _hosp_val, E(), IL("Report date"), IC(), IR(donor.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0), ("RIGHTPADDING",  (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0), ("RIGHTPADDING",  (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0), ("RIGHTPADDING",  (5,0), (5,-1), 2),
    ]))
    # Reclaim half of _DEMO_EXTRA_W from each margin so the table renders wider
    # on both sides, then restore the normal margins right after so nothing
    # else in the report (results table, signatures, ...) is affected.
    elems.append(Indenter(left=-_DEMO_EXTRA_W/2, right=-_DEMO_EXTRA_W/2))
    elems.append(info_t)
    elems.append(Indenter(left=_DEMO_EXTRA_W/2, right=_DEMO_EXTRA_W/2))
    _SPACER_FLOOR = 0.3
    _spacer1_h = max(_SPACER_FLOOR, 4*mm - _hosp_extra_h)
    _hosp_extra_h = max(0.0, _hosp_extra_h - (4*mm - _spacer1_h))
    elems.append(Spacer(1, _spacer1_h))

    _ph_w = 30*mm; _ph_h = 36*mm; _pc_w = 54*mm; _lbl_w = 38*mm
    _GREY = C_INFO_BG

    def _photo_cell(pb):
        if pb:
            try:
                img = Image(io.BytesIO(pb), width=_ph_w, height=_ph_h)
                img.hAlign = "CENTER"
                return img
            except Exception: pass
        _emp = Table([[""]], colWidths=[_ph_w], rowHeights=[_ph_h])
        _emp.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#D0D0D0"))]))
        _emp.hAlign = "CENTER"
        return _emp

    photo_rows = [
        [Paragraph("", lbl_s),
         _P("PATIENT DETAILS", F_BOLD, 11, BLACK, TA_CENTER),
         _P("DONOR DETAILS",   F_BOLD, 11, BLACK, TA_CENTER)],
        [_P("Photo",            F_BOLD, 10, BLACK, TA_LEFT),
         _photo_cell(patient.get("photo_bytes")),
         _photo_cell(donor.get("photo_bytes"))],
        [_P("Sample type",      F_REG, 10, BLACK, TA_LEFT),
         _P(_raw(patient.get("sample_type","Serum")),                        F_REG, 10, BLACK, TA_CENTER),
         _P(_raw(donor.get("sample_type","Sodium Heparin Whole Blood")),     F_REG, 10, BLACK, TA_CENTER)],
        [_P("Date of Collection", F_REG, 10, BLACK, TA_LEFT),
         _P(_raw(patient.get("collection_date","")), F_REG, 10, BLACK, TA_CENTER),
         _P(_raw(donor.get("collection_date","")),   F_REG, 10, BLACK, TA_CENTER)],
    ]
    photo_t = Table(photo_rows, colWidths=[_lbl_w, _pc_w, _pc_w],
                    rowHeights=[None, _ph_h + 8, None, None])
    photo_t.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,-1), _GREY),
        ("BACKGROUND",  (0,0), (-1, 0), colors.white),
        ("ALIGN",       (1,1), (2, 1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",    (0,0), (-1,-1), 4), ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 4),
        ("INNERGRID",   (0,0), (-1,-1), 0.5, colors.white),
        ("BOX",         (0,0), (-1,-1), 0.5, colors.white),
    ]))
    photo_t.hAlign = "CENTER"
    elems.append(photo_t)
    _spacer2_h = max(_SPACER_FLOOR, 2*mm - _hosp_extra_h)
    _hosp_extra_h = max(0.0, _hosp_extra_h - (2*mm - _spacer2_h))
    elems.append(Spacer(1, _spacer2_h))

    _rel = _norm(_auto_relation_from_gender(donor.get("relationship", ""), donor.get("gender_age", "")))
    if _rel and _rel != "NA":
        _rel_s = ParagraphStyle("_frel", fontName=F_BOLD, fontSize=10, textColor=BLACK,
                                 alignment=TA_CENTER, leading=14)
        _rel_t = Table([[Paragraph(f"<b>Relationship Of The Donor With Recipient:</b>  {_rel}", _rel_s)]],
                       colWidths=[CONTENT_W])
        _rel_t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,-1), C_CDC_REL_BG),
            ("TOPPADDING",    (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        elems.append(_rel_t)
        elems.append(Spacer(1, max(_SPACER_FLOOR, 2*mm - _hosp_extra_h)))

    _section_title_s = ParagraphStyle("_fst", fontName=F_BOLD, fontSize=16,
                                       textColor=C_NGS_TITLE, alignment=TA_CENTER, leading=20)

    t_antibody    = flow.get("t_antibody", "T-CELLS (CD3)")
    t_mcs         = flow.get("t_mcs", "<45")
    t_interp      = flow.get("t_interpretation", "Negative")
    b_antibody    = flow.get("b_antibody", "B-CELLS (CD19)")
    b_mcs         = flow.get("b_mcs", "<86")
    b_interp      = flow.get("b_interpretation", "Negative")

    _tbl_col_w    = [cw*0.22, cw*0.10, cw*0.19, cw*0.49]
    _HDR_BG       = colors.HexColor("#1F3864")
    _hdr_s  = ParagraphStyle("_fth", fontName=F_BOLD, fontSize=10,
                               textColor=colors.white, alignment=TA_CENTER, leading=12)
    _ab_s   = ParagraphStyle("_fab", fontName=F_BOLD, fontSize=10,
                               textColor=BLACK, alignment=TA_CENTER, leading=12)
    _mcs_s  = ParagraphStyle("_fmc", fontName=F_BOLD, fontSize=10,
                               alignment=TA_CENTER, leading=12)
    _int_s  = ParagraphStyle("_fin", fontName=F_BOLD, fontSize=10,
                               alignment=TA_CENTER, leading=12)
    _ref_s  = ParagraphStyle("_frf", fontName=F_BOLD, fontSize=9,
                               alignment=TA_LEFT, leading=12, leftIndent=4)

    def _mcs_para(val, interp_val):
        """Render MCS value colored to match the interpretation result."""
        col = _color_hex(_flow_color(interp_val))
        return Paragraph(f"<font color='#{col}'><b>{val}</b></font>", _mcs_s)

    def _interp_para(val):
        col = _color_hex(_flow_color(val))
        return Paragraph(f"<font color='#{col}'><b>{val.upper()}</b></font>", _int_s)

    def _ref_para(lines):
        """Build multi-colored reference lines for the REFERENCES cell."""
        parts = []
        for line in lines:
            v = line.strip().lower()
            if "negative"   in v: col = _color_hex(C_CDC_NEG)
            elif "borderline" in v: col = _color_hex(_FLOW_BORDERLINE)
            else:                   col = _color_hex(C_CDC_POS)
            parts.append(f"<font color='#{col}'><b>{line.strip()}</b></font>")
        return Paragraph("<br/>".join(parts), _ref_s)

    t_ref_lines = ["T-CELLS MCS<45 NEGATIVE", "T-CELLS MCS 45-60 BORDERLINE", "T-CELLS MCS>60 POSITIVE"]
    b_ref_lines = ["B-CELLS MCS<86 NEGATIVE", "B-CELLS MCS 86-116 BORDERLINE", "B-CELLS MCS>116 POSITIVE"]

    res_data = [
        [Paragraph("<b>ANTIBODY AGAINST</b>", _hdr_s),
         Paragraph("<b>MCS</b>", _hdr_s),
         Paragraph("<b>INTERPRETATION</b>", _hdr_s),
         Paragraph("<b>REFERENCES</b>", _hdr_s)],
        [Paragraph(f"<b>{t_antibody}</b>", _ab_s),
         _mcs_para(t_mcs, t_interp),
         _interp_para(t_interp),
         _ref_para(t_ref_lines)],
        [Paragraph(f"<b>{b_antibody}</b>", _ab_s),
         _mcs_para(b_mcs, b_interp),
         _interp_para(b_interp),
         _ref_para(b_ref_lines)],
    ]
    res_t = Table(res_data, colWidths=_tbl_col_w)
    res_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1, 0), _HDR_BG),
        ("BACKGROUND",    (0,1), (-1,-1), colors.white),
        ("INNERGRID",     (0,0), (-1,-1), 0.5, colors.HexColor("#808080")),
        ("BOX",           (0,0), (-1,-1), 0.5, colors.HexColor("#808080")),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",    (0,0), (-1,-1), 4),
        ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ("LEFTPADDING",   (0,0), (-1,-1), 4),
        ("RIGHTPADDING",  (0,0), (-1,-1), 4),
    ]))
    elems.append(KeepTogether([
        Paragraph("<b>Flowcytometry Cross match for T &amp; B Lymphocytes</b>", _section_title_s),
        Spacer(1, 1*mm),
        res_t,
    ]))

    elems.append(PageBreak())

    _sec_s    = ParagraphStyle("_fsh", fontName=F_BOLD, fontSize=14,
                                textColor=C_NGS_TITLE, leading=18, spaceAfter=2)
    _body_s   = ParagraphStyle("_fbdy", fontName=F_REG,  fontSize=10,
                                leading=14, alignment=TA_JUSTIFY)
    _num_s    = ParagraphStyle("_fnum", fontName=F_REG,  fontSize=10,
                                leading=14, leftIndent=18, firstLineIndent=-10,
                                alignment=TA_JUSTIFY, spaceBefore=3)
    _head_l_s = ParagraphStyle("_fhl", fontName=F_BOLD, fontSize=20,
                                textColor=C_NGS_TITLE, leading=24, spaceAfter=2)

    elems.append(Paragraph("<b>Interpretation</b>", _sec_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=6))

    def _overall(t, b):
        for v in (t, b):
            if "positive" in v.strip().lower(): return "Positive"
        for v in (t, b):
            if "borderline" in v.strip().lower(): return "Borderline"
        return "Negative"

    _manual_interp = flow.get("interpretation", "").strip()
    if _manual_interp:
        elems.append(Paragraph(_manual_interp, _body_s))
    else:
        t_col = _color_hex(_flow_color(t_interp))
        b_col = _color_hex(_flow_color(b_interp))
        elems.append(Paragraph(
            f"Flow Cytometry Cross match is "
            f"<font color='#{t_col}'>{t_interp}</font> for T cells and "
            f"<font color='#{b_col}'>{b_interp}</font> for B cells.",
            _body_s))
    elems.append(Spacer(1, 3*mm))

    _flow_pat_rmk   = (patient.get("remarks", "") or "").strip()
    _flow_donor_rmk = (donor.get("remarks", "") or "").strip()
    if _flow_pat_rmk or _flow_donor_rmk:
        elems.append(Paragraph("<b>Remarks</b>", _head_l_s))
        elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=6))
        if _flow_pat_rmk:
            elems.append(Paragraph(f"<b>Remarks : </b>{_flow_pat_rmk}", _body_s))
        if _flow_donor_rmk:
            elems.append(Paragraph(f"<b>Donor Remarks : </b>{_flow_donor_rmk}", _body_s))
        elems.append(Spacer(1, 3*mm))

    elems.append(Paragraph("<b>Comments</b>", _head_l_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=6))
    for c in FLOW_COMMENTS:
        elems.append(Paragraph(f"&#x2022; {c}", _num_s))
        _flow_user_comment = str(patient.get("comments", "") or "").strip()
    if _flow_user_comment and _flow_user_comment.lower() not in ("nan","none","na","-","--"):
        elems.append(Paragraph(f"\u2022 {_flow_user_comment}",
            ParagraphStyle("_fuc", fontName=F_REG, fontSize=10, leading=14, spaceBefore=3,
                           leftIndent=18, firstLineIndent=-10, alignment=TA_JUSTIFY)))
    elems.append(Spacer(1, 3*mm))

    elems.append(Paragraph("<b>Disclaimer</b>", _head_l_s))
    elems.append(HRFlowable(width=CONTENT_W, thickness=0.8, color=colors.grey, spaceAfter=6))
    for d in FLOW_DISCLAIMER:
        elems.append(Paragraph(f"&#x2022; {d}", _num_s))
    elems.append(Spacer(1, 4*mm))

    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))
    return elems



def _build_kir_report(case: dict, S: dict) -> list:
    """Return story flowables for KIR Genotyping report."""
    patient = case.get("patient", {})

    F_BOLD = _f("SegoeUI-Bold", "Helvetica-Bold")
    F_REG  = _f("SegoeUI",      "Helvetica")
    cw = CONTENT_W

    def _raw(v):  return _clean_display(v) or "NA"
    def _norm(v): return _title_case(_clean_display(v)) or "NA"
    def _norm_name(v): return _title_case(_clean_display(v), is_name=True) or "NA"
    def _IL(t):   return Paragraph(f"<b>{t}</b>",
                    ParagraphStyle("_kil", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IV(t):   return Paragraph(_norm(t),
                    ParagraphStyle("_kiv", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IVN(t):  return Paragraph(_norm_name(t),
                    ParagraphStyle("_kivn", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IR(t):   return Paragraph(_raw(t),
                    ParagraphStyle("_kir", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _IC():    return Paragraph("<b>:</b>",
                    ParagraphStyle("_kic", fontName=F_BOLD, fontSize=10, textColor=BLACK, leading=12))
    def _E():     return Paragraph("",
                    ParagraphStyle("_kie", fontName=F_REG,  fontSize=10, textColor=BLACK, leading=12))

    elems = []

    info_col_w = [cw*0.167, cw*0.016, cw*0.340, cw*0.020, cw*0.225, cw*0.016, cw*0.216]
    info_rows = [
        [_IL("Patient name"),    _IC(), _IVN(patient.get("name","")),
         _E(), _IL("PIN"),                    _IC(), _IR(patient.get("pin",""))],
        [_IL("Gender/ Age"),     _IC(), _IR(_normalize_age(patient.get("gender_age",""))),
         _E(), _IL("Sample Number"),          _IC(), _IR(patient.get("sample_number",""))],
        [_IL("Hospital MR No"),  _IC(), _IR(patient.get("hospital_mr_no","") or "NA"),
         _E(), _IL("Sample collection date"), _IC(), _IR(patient.get("collection_date",""))],
        [_IL("Specimen"),        _IC(), _IV(patient.get("specimen","") or "Blood EDTA"),
         _E(), _IL("Sample receipt date"),    _IC(), _IR(patient.get("receipt_date",""))],
        [_IL("Hospital/Clinic"), _IC(), _IVN(patient.get("hospital_clinic","")),
         _E(), _IL("Report date"),            _IC(), _IR(patient.get("report_date",""))],
    ]
    info_t = Table(info_rows, colWidths=info_col_w)
    info_t.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), C_INFO_BG),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
        ("TOPPADDING",    (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 4), ("RIGHTPADDING",  (0,0), (-1,-1), 2),
        ("LEFTPADDING",   (1,0), (1,-1), 0),  ("RIGHTPADDING",  (1,0), (1,-1), 2),
        ("LEFTPADDING",   (3,0), (3,-1), 0),  ("RIGHTPADDING",  (3,0), (3,-1), 0),
        ("LEFTPADDING",   (5,0), (5,-1), 0),  ("RIGHTPADDING",  (5,0), (5,-1), 2),
    ]))
    elems.append(info_t)
    elems.append(Spacer(1, 5*mm))

    _sec_s  = ParagraphStyle("_kir_sec",  fontName=F_BOLD, fontSize=13,
                              textColor=C_NGS_TITLE, leading=16, spaceAfter=2)
    _body_s = ParagraphStyle("_kir_bdy",  fontName=F_REG,  fontSize=10,
                              leading=14, alignment=TA_JUSTIFY)
    _note_s = ParagraphStyle("_kir_note", fontName=F_REG,  fontSize=9,
                              leading=12, fontStyle="italic" if False else "normal")

    elems.append(Paragraph("<b>Method</b>", _sec_s))
    elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))
    elems.append(Paragraph(KIR_METHOD, _body_s))
    elems.append(Spacer(1, 5*mm))

    elems.append(Paragraph("<b>Result</b>", _sec_s))
    elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))

    genes = case.get("kir_genes", {})
    override = case.get("kir_genotype_override", "Auto")
    genotype = override if override and override != "Auto" else _kir_calc_genotype(genes)

    _genotype_s = ParagraphStyle("_kir_gt", fontName=F_REG, fontSize=10, leading=14)
    elems.append(Paragraph(f"The KIR genotype of the Sample - <b>{genotype}</b>", _genotype_s))
    elems.append(Spacer(1, 3*mm))

    _th_s = ParagraphStyle("_kir_th", fontName=F_BOLD, fontSize=8.5,
                            textColor=BLACK, alignment=TA_CENTER, leading=11)
    _td_s = ParagraphStyle("_kir_td", fontName=F_BOLD, fontSize=10,
                            textColor=BLACK, alignment=TA_CENTER, leading=13)

    gene_col_w = [cw * 0.072] + [cw * (0.928 / 16)] * 16
    hdr_row  = [Paragraph("<b>Gene</b>", _th_s)] + [Paragraph(f"<b>{g}</b>", _th_s) for g in KIR_GENES]
    val_row  = [Paragraph("<b>Result</b>", _th_s)] + [
        Paragraph(f"<b>{genes.get(g, 'â')}</b>", _td_s) for g in KIR_GENES
    ]
    gene_tbl = Table([hdr_row, val_row], colWidths=gene_col_w)
    gene_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), colors.white),
        ("TEXTCOLOR",     (0, 0), (-1, -1), BLACK),
        ("BOX",           (0, 0), (-1, -1), 0.25, BLACK),
        ("INNERGRID",     (0, 0), (-1, -1), 0.13, BLACK),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]))
    elems.append(gene_tbl)
    elems.append(Spacer(1, 2*mm))
    elems.append(Paragraph(KIR_FOOTNOTE, _note_s))
    elems.append(Spacer(1, 5*mm))

    elems.append(Paragraph("<b>Interpretation of the result</b>", _sec_s))
    elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))
    custom_interp = case.get("kir_interpretation", "").strip()
    if custom_interp:
        if custom_interp.endswith(KIR_INTERP_DISCLAIMER):
            custom_interp = custom_interp[:-len(KIR_INTERP_DISCLAIMER)].strip()
        interp_paras = [p.strip() for p in custom_interp.split("\n\n") if p.strip()]
    else:
        interp_paras = [_kir_interp_first_line(genotype)]
    interp_paras.append(KIR_INTERP_DISCLAIMER)
    for para in interp_paras:
        elems.append(Paragraph(para, _body_s))
        elems.append(Spacer(1, 3*mm))

    _kir_remarks  = (patient.get("remarks", "") or "").strip()
    _kir_comments = (patient.get("comments", "") or "").strip()
    if _kir_remarks:
        elems.append(Paragraph("<b>Remarks</b>", _sec_s))
        elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))
        elems.append(Paragraph(_kir_remarks, _body_s))
        elems.append(Spacer(1, 4*mm))
    if _kir_comments:
        elems.append(Paragraph("<b>Comments</b>", _sec_s))
        elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))
        elems.append(Paragraph(_kir_comments, _body_s))
        elems.append(Spacer(1, 4*mm))

    elems.append(PageBreak())
    elems.append(Paragraph("<b>Test details</b>", _sec_s))
    elems.append(HRFlowable(width=cw, thickness=0.8, color=colors.grey, spaceAfter=4))
    for para in KIR_TEST_DETAILS.split("\n"):
        para = para.strip()
        if para:
            elems.append(Paragraph(para, _body_s))
            elems.append(Spacer(1, 3*mm))
    elems.append(Spacer(1, 6*mm))

    sig_items = _signature_block(case.get("signatories", []), S)
    if sig_items:
        elems.append(KeepTogether(sig_items))
    return elems



def generate_pdf(case: dict, output_path: str) -> str:
    """
    Generate a PDF for the given case dict and save to output_path.
    The report type (single_hla / transplant_donor / rpl_couple) is read directly
    from case["report_type"] â set automatically by hla_data_parser.py.
    Returns output_path.
    """
    _register_fonts()
    S = _styles()

    _RESEARCH_NAMES.clear()
    _research = False
    _people = [case.get("patient") or {}, case.get("donor") or {}]
    _people += [v for k, v in case.items() if isinstance(v, dict) and k not in ("patient", "donor")]
    for _p in _people:
        if not isinstance(_p, dict):
            continue
        _ctx = " ".join(str(_p.get(k) or "") for k in ("hospital_clinic", "referred_by", "hospital"))
        if "research" in _ctx.lower():
            _research = True
    for _p in _people:
        _raw_nm = str(_p.get("name") or "").strip() if isinstance(_p, dict) else ""
        _nm = _raw_nm.lower()
        # Keep a name in CAPS if it was typed fully in capitals, or the sample is a research one.
        if _nm and _nm != "\u2014" and (_research or (_raw_nm.isupper() and any(c.isalpha() for c in _raw_nm))):
            _RESEARCH_NAMES.add(_nm)

    report_type = case.get("report_type", "single_hla")
    nabl        = case.get("nabl", True)
    with_logo   = case.get("with_logo", True)

    TITLES = {
        "single_hla":       "HLA Typing High Resolution",
        "single_hla_photo": "HLA Typing High Resolution",
        "transplant_donor": "HLA Typing High Resolution",
        "ngs_photo":        "HLA Typing High Resolution",
        "loci11":           "HLA Typing High Resolution",
        "loci11_photo":     "HLA Typing High Resolution",
        "loci11_photo_v2":  "HLA Typing High Resolution",
        "rpl_couple":       "HLA Typing \u2013 NGS High Resolution Typing",
        "couple_analysis":  "",   # title drawn by _build_couple_analysis
        "single_rpl":       "HLA Typing \u2013 NGS High Resolution Typing",
        "cdc_crossmatch":   "Complement Dependent Cytotoxicity (CDC) Cross match",
        "dsa_crossmatch":   "Donor Specific Antibody Crossmatch",
        "dsa_fertility":    "Paternal Antibody \u2013 HLA Cross Matching (DSA Luminex)",
        "sab_class1":       "",
        "sab_class2":       "",
        "flow_crossmatch":  "Flow Cytometry Cross match",
        "luminex_typing":   "",
        "single_luminex":   "",
        "kir_genotyping":   "KIR Genotyping",
        "kir_genotyping_v2": "",  # title drawn by hla_kir_template.build_kir_v2
        "pra_class1":       "Panel Reactive Antibodies (PRA) Class I Quantitative",
        "pra_class2":       "Panel Reactive Antibodies (PRA) Class II Quantitative",
        "single_locus":     "",
        "hla_c":            "",
        "mixed_pra":        "Panel Reactive Antibodies (PRA) Class I & II  Quantitative",
    }
    title = TITLES.get(report_type, "HLA Typing Report")

    title_style = S["title_rpl"] if report_type in ("rpl_couple", "single_rpl") else S["title_ngs"]
    title_para  = Paragraph(title, title_style)

    from PIL import Image as PILImage

    raw  = hla_assets.get_image_bytes(hla_assets.HEADER_NONNABL_B64)
    pil  = PILImage.open(io.BytesIO(raw))
    ow, oh   = pil.size
    banner_h = (oh / ow) * CONTENT_W

    raw_f    = hla_assets.get_image_bytes(hla_assets.FOOTER_BAR_B64)
    pil_f    = PILImage.open(io.BytesIO(raw_f))
    fw, fh   = pil_f.size
    footer_h = (fh / fw) * CONTENT_W

    _top_gap      = (1.5 * mm if report_type in ("luminex_typing", "single_luminex", "single_locus", "hla_c",
                                                 "couple_analysis", "kir_genotyping_v2")
                     else 4 * mm)
    top_margin    = MARGIN_T + banner_h + _top_gap

    _is_sab = report_type in ("sab_class1", "sab_class2")
    _sab_info_offset = 0
    if _is_sab:
        _sab_info_h = _sab_info_table(case).wrap(CONTENT_W, PAGE_H)[1]
        _sab_info_offset = top_margin
        top_margin += _sab_info_h + 5 * mm
    _PAGE_NUM_AREA = 4 * mm
    _cdc_dsa_extra = 6 * mm if report_type in ("cdc_crossmatch", "dsa_crossmatch") else 0
    bottom_margin = (MARGIN_B + footer_h + _PAGE_NUM_AREA + 2 * mm
                     + _qr_reserve(report_type) + _cdc_dsa_extra)

    _FRAME_PAD = 6
    if _is_sab:
        _pageno_top   = MARGIN_B + footer_h + QR_ZONE - 3 * mm + 9
        bottom_margin = _pageno_top + 1 - _FRAME_PAD

    if report_type in ("couple_analysis", "kir_genotyping_v2"):
        case["_ca_frame_h"] = (PAGE_H - top_margin - bottom_margin) - 2 * _FRAME_PAD - 2
    if _is_sab:
        case["_sab_chart_max_h"] = (PAGE_H - top_margin - bottom_margin) - 2 * _FRAME_PAD + 2

    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        leftMargin=MARGIN_L, rightMargin=MARGIN_R,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
    )

    if report_type in ("single_hla", "single_hla_photo"):
        body = _build_ngs_single(case, S)
    elif report_type == "transplant_donor":
        body = _build_ngs_transplant(case, S)
    elif report_type == "ngs_photo":
        body = _build_ngs_photo(case, S)
    elif report_type in ("loci11", "loci11_photo"):
        body = _build_ngs_transplant(case, S)
    elif report_type == "loci11_photo_v2":
        body = _build_loci11_photo_v2(case, S)
    elif report_type == "rpl_couple":
        body = _build_rpl_couple(case, S)
    elif report_type == "couple_analysis":
        body = _build_couple_analysis(case, S)
    elif report_type == "single_rpl":
        body = _build_single_rpl(case, S)
    elif report_type == "cdc_crossmatch":
        body = _build_cdc_report(case, S)
    elif report_type == "dsa_crossmatch":
        body = _build_dsa_report(case, S)
    elif report_type == "dsa_fertility":
        body = _build_dsa_fertility_report(case, S)
    elif report_type in ("sab_class1", "sab_class2"):
        body = _build_sab_report(case, S)
    elif report_type == "flow_crossmatch":
        body = _build_flow_report(case, S)
    elif report_type == "luminex_typing":
        body = _build_luminex_report(case, S)
    elif report_type == "single_luminex":
        body = _build_single_luminex(case, S)
    elif report_type == "kir_genotyping":
        body = _build_kir_report(case, S)
    elif report_type == "kir_genotyping_v2":
        from hla_kir_template import build_kir_v2
        body = build_kir_v2(case, S)
    elif report_type in ("pra_class1", "pra_class2"):
        body = _build_pra_report(case, S)
    elif report_type == "single_locus":
        body = _build_single_locus(case, S)
    elif report_type == "hla_c":
        body = _build_hla_c(case, S)
    elif report_type == "mixed_pra":
        body = _build_mixed_pra_report(case, S)
    else:
        body = _build_ngs_single(case, S)

    if title.strip():
        story = [title_para, Spacer(1, 1 * mm)] + body
    else:
        story = body

    cb = _HFCanvas(case, title, banner_h, footer_h, total_pages=1,
                   repeat_info=_is_sab, repeat_top_offset=_sab_info_offset)
    numbered_canvas_class = _make_numbered_canvas_class(cb)
    doc.build(story, canvasmaker=numbered_canvas_class)
    return output_path



def make_filename(case: dict) -> str:
    def safe(s):
        return re.sub(r"[^\w.\-]", "_", str(s).strip()).strip("_") or "Unknown"

    def safe_readable(s):
        s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", str(s))
        return re.sub(r"\s+", " ", s).strip(" .") or "Unknown"

    report_type = case.get("report_type", "")

    if report_type in ("sab_class1", "sab_class2"):
        name = safe_readable(case["patient"].get("name", ""))
        cls  = case.get("sab_class") or ("II" if report_type == "sab_class2" else "I")
        logo = "WITH LOGO" if case.get("with_logo", True) else "WITHOUT LOGO"
        return f"{name}_SAB _Class {cls}_{logo}.pdf"

    if report_type in ("pra_class1", "pra_class2"):
        name = safe_readable(case["patient"].get("name", ""))
        cls  = case.get("pra_class") or ("II" if report_type == "pra_class2" else "I")
        logo = "WITH LOGO" if case.get("with_logo", True) else "WITHOUT LOGO"
        return f"{name}_PRA_Class {cls}_{logo}.pdf"

    if report_type == "mixed_pra":
        name = safe_readable(case["patient"].get("name", ""))
        logo = "with logo" if case.get("with_logo", True) else "without logo"
        return f"{name}_MIXED PRA Quantitative _{logo}.pdf"

    p = safe(case["patient"].get("name", ""))
    donors = "_".join(
        safe(d.get("name", ""))
        for d in case.get("donors", [])
        if str(d.get("name", "")).strip()
    )
    rtype = {"single_hla": "HLA_NGS", "transplant_donor": "HLA_NGS",
             "ngs_photo": "HLA_NGS_PHOTO", "loci11": "HLA_NGS",
             "loci11_photo": "HLA_NGS_PHOTO", "loci11_photo_v2": "HLA_NGS_PHOTO",
             "single_hla_photo": "HLA_NGS_PHOTO",
             "rpl_couple": "RPL", "couple_analysis": "COUPLE_ANALYSIS", "single_rpl": "RPL_SINGLE", "cdc_crossmatch": "CDC",
             "dsa_crossmatch": "DSA", "dsa_fertility": "DSA_FERTILITY", "sab_class1": "SAB_C1", "sab_class2": "SAB_C2",
             "flow_crossmatch": "FLOW", "luminex_typing": "HLA_LUMINEX",
             "single_luminex": "HLA_LUMINEX_SINGLE",
             "kir_genotyping": "KIR", "kir_genotyping_v2": "KIR", "pra_class1": "PRA_C1",
             "pra_class2": "PRA_C2", "single_locus": "SINGLE_LOCUS",
             "hla_c": "HLA_C", "mixed_pra": "PRA_MIXED"}.get(report_type, "HLA")
    logo  = "WITH_LOGO" if case.get("with_logo", True) else "WITHOUT_LOGO"
    parts = [p] + ([donors] if donors else []) + [rtype, logo]
    if report_type in ("loci11", "loci11_photo", "loci11_photo_v2"):
        parts.append("11_loci")
    return "_".join(parts) + ".pdf"


def unique_output_path(out_dir: str, filename: str) -> str:
    """Return a collision-free path: if filename already exists in out_dir,
    append _(2), _(3), â¦ until a free slot is found."""
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(out_dir, filename)
    counter = 2
    while os.path.exists(candidate):
        candidate = os.path.join(out_dir, f"{base}_({counter}){ext}")
        counter += 1
    return candidate

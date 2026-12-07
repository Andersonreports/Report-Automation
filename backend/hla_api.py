
import os
import io
import re
import copy
import json
import uuid
import base64
import shutil
import traceback
from typing import Optional

import pandas as pd
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from hla_template import generate_pdf, make_filename, unique_output_path, _ca_is_male
from hla_data_parser import (
    parse_excel, get_case_summary,
    c_supertype, compute_rpl_reference,
    parse_patient_and_result_csv,
    parse_result_csv,
    build_allele_detail_workbook,
)
from hla_sab_parser import parse_sab_excel, parse_sab_allele_text, sab_pra_sentence
import hla_assets

_BASE       = os.path.dirname(os.path.abspath(__file__))
HLA_REPORT_DIR = os.path.join(_BASE, "reports-hla")
HLA_TEMP_DIR   = os.path.join(_BASE, "temp")
HLA_DRAFT_DIR  = os.path.join(_BASE, "drafts", "HLA")
HLA_UPLOAD_DIR = os.path.join(_BASE, "uploads", "hla_excel")
HLA_SAB_UPLOAD_DIR = os.path.join(_BASE, "uploads", "hla_sab_excel")
HLA_SETTINGS_FILE = os.path.join(_BASE, "drafts", "HLA", "hla_settings.json")
# Kept outside reports-hla/temp/drafts on purpose: those directories are swept
# by main.py's 24h cleanup job, but a link to one of these sheets is embedded
# in a generated PDF and must keep working for as long as that PDF is shared.
HLA_ALLELE_DETAIL_DIR = os.path.join(_BASE, "hla-allele-details")

for d in (HLA_REPORT_DIR, HLA_TEMP_DIR, HLA_DRAFT_DIR, HLA_UPLOAD_DIR, HLA_SAB_UPLOAD_DIR,
          HLA_ALLELE_DETAIL_DIR):
    os.makedirs(d, exist_ok=True)

# Report types that get the auto-built full-resolution allele-detail workbook
# and its "For more allele details click here" link.
RPL_REPORT_TYPES = ("rpl_couple", "single_rpl", "couple_analysis")


def _safe_filename_part(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", (s or "").strip()).strip("_") or "sample"


def _allele_detail_url(filename: str) -> str:
    base = os.environ.get("APP_BASE_URL", "").strip().rstrip("/")
    path = f"/hla/allele-detail/{filename}"
    return f"{base}{path}" if base else path


def _is_auto_allele_detail_url(url: str) -> bool:
    return bool(url) and "/hla/allele-detail/" in url


def _maybe_attach_allele_detail_link(case: dict) -> None:
    """For RPL cases, (re)build the full-resolution allele-detail workbook from
    the case's current HLA data and point the patient's gsheet_url at it, so
    the PDF's "For more allele details click here" link opens it directly.

    A gsheet_url the lab typed in by hand (not one of our own generated links)
    is left alone -- it's an explicit override of the auto-generated sheet."""
    if case.get("report_type") not in RPL_REPORT_TYPES:
        return
    patient = case.get("patient") or {}
    current = (patient.get("gsheet_url") or "").strip()
    if current and not _is_auto_allele_detail_url(current):
        return
    if not (patient.get("hla_full") or patient.get("hla")):
        return
    donor = next(iter(case.get("donors") or []), None)
    try:
        content = build_allele_detail_workbook(patient, donor)
    except Exception:
        traceback.print_exc()
        return
    ident = patient.get("pin") or patient.get("sample_number") or patient.get("name") or uuid.uuid4().hex[:8]
    filename = f"{_safe_filename_part(ident)}.xlsx"
    try:
        with open(os.path.join(HLA_ALLELE_DETAIL_DIR, filename), "wb") as f:
            f.write(content)
    except Exception:
        traceback.print_exc()
        return
    patient["gsheet_url"] = _allele_detail_url(filename)


def _attach_allele_detail_links(cases: list) -> None:
    for case in cases:
        _maybe_attach_allele_detail_link(case)

router = APIRouter(prefix="/hla", tags=["hla"])

REPORT_TEMPLATES = [
    {"name": "With CL",                                    "report_type": "single_hla"},
    {"name": "With CL with Photo",                         "report_type": "single_hla_photo"},
    {"name": "RPL",                                        "report_type": "rpl_couple"},
    {"name": "Couple Analysis",                            "report_type": "couple_analysis"},
    {"name": "Single RPL",                                 "report_type": "single_rpl"},
    {"name": "Single Locus",                               "report_type": "single_locus"},
    {"name": "HLA-C",                                      "report_type": "hla_c"},
    {"name": "HLA Typing High Resolution (Transplant Donor)", "report_type": "transplant_donor"},
    {"name": "HLA (NGS with Photo)",                       "report_type": "ngs_photo"},
    {"name": "HLA Typing High Resolution (11 Loci)",       "report_type": "loci11"},
    {"name": "HLA Typing High Resolution (11 Loci with Photo)", "report_type": "loci11_photo"},
    {"name": "HLA Typing High Resolution (11 Loci with Photo - New Template)", "report_type": "loci11_photo_v2"},
    {"name": "CDC",                                        "report_type": "cdc_crossmatch"},
    {"name": "DSA",                                        "report_type": "dsa_crossmatch"},
    {"name": "DSA Fertility",                              "report_type": "dsa_fertility"},
    {"name": "SAB Class I",                                "report_type": "sab_class1"},
    {"name": "SAB Class II",                               "report_type": "sab_class2"},
    {"name": "Flow",                                       "report_type": "flow_crossmatch"},
    {"name": "HLA Typing (Luminex)",                       "report_type": "luminex_typing"},
    {"name": "Single Luminex",                             "report_type": "single_luminex"},
    {"name": "KIR Genotyping",                             "report_type": "kir_genotyping"},
    {"name": "KIR Genotyping (New Template)",              "report_type": "kir_genotyping_v2"},
    {"name": "PRA Class I",                               "report_type": "pra_class1"},
    {"name": "PRA Class II",                               "report_type": "pra_class2"},
    {"name": "Mixed PRA",                                  "report_type": "mixed_pra"},
]
TEMPLATE_NAMES    = [t["name"]        for t in REPORT_TEMPLATES]
TEMPLATE_TO_RTYPE = {t["name"]:        t["report_type"] for t in REPORT_TEMPLATES}
RTYPE_TO_TEMPLATE = {t["report_type"]: t["name"]        for t in REPORT_TEMPLATES}

DEFAULT_SIG_COUNTS = {
    "single_hla":       3,
    "single_hla_photo": 2,
    "rpl_couple":       2,
    "couple_analysis":  2,
    "single_rpl":       2,
    "single_locus":     2,
    "hla_c":            2,
    "transplant_donor": 2,
    "ngs_photo":        2,
    "loci11":           3,
    "loci11_photo":     3,
    "loci11_photo_v2":  2,
    "cdc_crossmatch":   2,
    "dsa_crossmatch":   2,
    "dsa_fertility":    2,
    "sab_class1":       2,
    "sab_class2":       2,
    "flow_crossmatch":  2,
    "luminex_typing":   2,
    "single_luminex":   2,
    "kir_genotyping":   2,
    "kir_genotyping_v2": 2,
    "pra_class1":      2,
    "pra_class2":       2,
    "mixed_pra":        2,
}

DEFAULT_SIGNATORIES = [
    {"name": "Ms. S Aruna Devi",      "title": "Team Lead – Transplant Immunogenetics<br/>(Reviewed By)"},
    {"name": "Nikhala Shree S, Ph.D", "title": "Molecular Biologist"},
    {"name": "Dr. B. Rayvathy",       "title": "Consultant Microbiologist"},
]

HLA_LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1", "DRB3", "DPA1", "DQA1"]



def _load_settings() -> dict:
    if os.path.exists(HLA_SETTINGS_FILE):
        try:
            with open(HLA_SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_settings_file(data: dict):
    with open(HLA_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _get_signatories() -> list:
    s = _load_settings()
    return s.get("signatories", DEFAULT_SIGNATORIES)


def _get_sig_counts() -> dict:
    s = _load_settings()
    counts = dict(DEFAULT_SIG_COUNTS)
    counts.update(s.get("sig_counts", {}))
    return counts



def _decode_b64_field(obj: dict, key: str) -> None:
    val = obj.get(key)
    if isinstance(val, str) and val:
        try:
            obj[key] = base64.b64decode(val)
        except Exception:
            obj[key] = None


def paternal_hla_c_risk(groups: str) -> str:
    """Paternal HLA-C based risk from the husband's KIR-ligand groups:
    C1 C1 -> Low, C1 C2 -> Moderate, C2 C2 -> High (number of paternal C2
    alleles the fetus can inherit). Blank unless both groups are known."""
    toks = re.findall(r"C\s*([12])", str(groups or ""), flags=re.I)
    if len(toks) != 2:
        return ""
    return {0: "Low", 1: "Moderate", 2: "High"}[toks.count("2")]


def _hla_c_group_from_alleles(person: dict) -> str:
    """'C1, C2'-style KIR-ligand group derived from a person's HLA-C alleles."""
    hla = (person or {}).get("hla") or {}
    pair = hla.get("C") or hla.get("HLA-C") or []
    groups = []
    for a in pair[:2]:
        a = str(a or "").strip()
        if not a or a in ("-", "nan"):
            continue
        a = re.sub(r"^(HLA-)?C\*?", "", a, flags=re.I)
        try:
            g = c_supertype(f"C*{a}")
        except Exception:
            g = None
        if g:
            groups.append(g)
    return ", ".join(groups)


COUPLE_MATCH_LOCI = ["A", "B", "C", "DRB1", "DQB1", "DPB1"]


def _same_allele(a: str, b: str) -> bool:
    """Equal at the resolution both calls share ('06:02' == '06:02:01:01')."""
    fa, fb = a.split(":"), b.split(":")
    n = min(len(fa), len(fb))
    return fa[:n] == fb[:n]


def _couple_allele_match(patient: dict, donor: dict) -> dict:
    """'N of M' shared alleles between spouses over the six RPL loci, comparing
    each allele as reported (prefix stripped). Per locus the overlap is a
    multiset intersection, so a homozygous partner can't count one allele
    twice. Loci not typed in both partners are left out of M. Empty dict when
    no locus is typed in both."""
    def norm(a):
        a = str(a or "").strip()
        if not a or a in ("-", "nan", "None"):
            return ""
        return re.sub(r"^(HLA-)?[A-Z0-9]+\*", "", a, flags=re.I)

    matched = total = 0
    for locus in COUPLE_MATCH_LOCI:
        p = [norm(a) for a in ((patient or {}).get("hla") or {}).get(locus) or []][:2]
        d = [norm(a) for a in ((donor or {}).get("hla") or {}).get(locus) or []][:2]
        p, d = [a for a in p if a], [a for a in d if a]
        if not p or not d:
            continue
        # A single reported allele means homozygous at that locus.
        if len(p) == 1: p = p * 2
        if len(d) == 1: d = d * 2
        remaining = list(d)
        for a in p:
            hit = next((b for b in remaining if _same_allele(a, b)), None)
            if hit is not None:
                remaining.remove(hit)
                matched += 1
        total += 2
    if not total:
        return {}
    return {"match_str": f"{matched} of {total}",
            "match_pct": f"{round(matched / total * 100)}%"}


def _auto_compute_derived_fields(case: dict) -> None:
    # New batches can still carry the former IMGT release from their Excel
    # template.  Update only the two retired kit defaults; any other explicit
    # release remains a deliberate per-case override.
    methodology = (case.get("methodology") or "").lower()
    kit = (case.get("kit") or "").lower()
    release = (case.get("imgt_release") or "").strip()
    if "immucor" in kit or "immucor" in methodology or "mia fora" in methodology:
        if release in ("3.56", "3.56.0"):
            case["imgt_release"] = "3.62"
    elif "gendx" in kit or "surfseq" in methodology:
        if release == "3.62":
            case["imgt_release"] = "3.64"

    rtype = case.get("report_type", "")
    if rtype in ("rpl_couple", "couple_analysis"):
        ref = dict(case.get("rpl_reference") or {})
        match_override      = (ref.get("match_pct_override") or "").strip()
        class2_override     = (ref.get("class2_pct_override") or "").strip()
        hla_c_patient_manual = (ref.get("hla_c_patient") or "").strip()
        hla_c_donor_manual   = (ref.get("hla_c_donor") or "").strip()

        # Re-derive from the donor's *current* Match field and HLA on every
        # request. The Match value is editable in both the manual form and the
        # batch editor, but an imported case already carries an rpl_reference
        # computed from the sheet -- only filling it in when it was blank meant
        # a typed or corrected Match was silently ignored by the report.
        patient = case.get("patient", {})
        donors  = case.get("donors", [])
        donor   = donors[0] if donors else {}
        try:
            computed = compute_rpl_reference(patient, donor)
        except Exception:
            computed = {}
        if rtype == "couple_analysis" and not computed.get("match_str"):
            # Patient-list imports have no "N of 12" Match field: count the
            # shared alleles from the typed results instead.
            computed.update(_couple_allele_match(patient, donor))
        if computed.get("match_str"):
            ref["match_str"] = computed["match_str"]
            ref["match_pct"] = computed["match_pct"]
        if computed.get("class2_pct"):
            ref["class2_pct"] = computed["class2_pct"]
        for key, val in computed.items():
            if not str(ref.get(key) or "").strip():
                ref[key] = val

        if match_override:
            ref["match_pct"] = match_override if match_override.endswith("%") else f"{match_override}%"
        if class2_override:
            ref["class2_pct"] = class2_override if class2_override.endswith("%") else f"{class2_override}%"
        if hla_c_patient_manual:
            ref["hla_c_patient"] = hla_c_patient_manual
        if hla_c_donor_manual:
            ref["hla_c_donor"] = hla_c_donor_manual
        if rtype == "couple_analysis":
            # Couple Analysis prints both HLA-C genotypes prominently, so fall
            # back to deriving them from the typed HLA-C alleles when neither
            # the sheet nor the form supplied one.
            for key, person in (("hla_c_patient", patient), ("hla_c_donor", donor)):
                if not str(ref.get(key) or "").strip():
                    ref[key] = _hla_c_group_from_alleles(person)
            # Auto risk from the husband's (paternal) HLA-C groups; a value
            # picked in the form's dropdown still overrides it in the PDF.
            male_key = "hla_c_patient" if _ca_is_male(patient) and not _ca_is_male(donor) else "hla_c_donor"
            ref["paternal_hla_c_risk_auto"] = paternal_hla_c_risk(ref.get(male_key, ""))
        case["rpl_reference"] = ref
    elif rtype == "single_rpl":
        ref = case.get("rpl_reference") or {}
        if not (ref.get("hla_c_patient") or "").strip():
            patient = case.get("patient", {})
            pc = (patient.get("hla") or {}).get("HLA-C", ["", ""])
            try:
                ct1 = c_supertype(pc[0]) if pc and pc[0] else None
                ct2 = c_supertype(pc[1]) if pc and len(pc) > 1 and pc[1] else None
                parts = [s for s in [ct1, ct2] if s]
                case.setdefault("rpl_reference", {})["hla_c_patient"] = ", ".join(parts) if parts else ""
            except Exception:
                pass

    _maybe_attach_allele_detail_link(case)


def _decode_case_binary_fields(case: dict) -> None:
    _decode_b64_field(case, "sab_chart_bytes")
    if isinstance(case.get("patient"), dict):
        _decode_b64_field(case["patient"], "photo_bytes")
    for d in case.get("donors", []):
        if isinstance(d, dict):
            _decode_b64_field(d, "photo_bytes")
    _decode_b64_field(case, "luminex_pat_photo")
    _decode_b64_field(case, "luminex_don_photo")



def _build_signatories(report_type: str, nabl: bool, sig_counts: dict,
                       signatories: list, sig_name_overrides: dict = None) -> list:
    n = sig_counts.get(report_type, DEFAULT_SIG_COUNTS.get(report_type, 2))
    sig_source = (hla_assets.get_default_signatories(report_type, nabl)
                  if report_type in ("loci11", "loci11_photo", "loci11_photo_v2")
                  else signatories)
    out = []
    for sig in sig_source[:n]:
        sign_info = hla_assets.SIGN_BY_NAME.get(sig["name"])
        if sign_info is None:
            sign_info = next(iter(hla_assets.SIGN_BY_NAME.values()))
        entry = {
            "name":     sig["name"],
            "title":    sig["title"],
            "sign_b64": sign_info["sign_b64"],
            "is_png":   sign_info["is_png"],
        }
        out.append(entry)
    if sig_name_overrides:
        _title_lookup = {s["name"]: s["title"] for s in DEFAULT_SIGNATORIES}
        for slot_str, sig_name in sig_name_overrides.items():
            try:
                slot_i = int(slot_str)
                sign_info = hla_assets.SIGN_BY_NAME.get(sig_name)
                if sign_info and 0 <= slot_i < len(out):
                    out[slot_i]["sign_b64"] = sign_info["sign_b64"]
                    out[slot_i]["is_png"]   = sign_info["is_png"]
                    out[slot_i]["name"]     = sig_name
                    if sig_name in _title_lookup:
                        out[slot_i]["title"] = _title_lookup[sig_name]
            except Exception:
                pass
    return out



def _has_insufficient_data(person: dict) -> bool:
    if person.get("_has_insufficient_hla", False):
        return True
    import re
    hla = person.get("hla", {})
    for alleles in hla.values():
        for a in (alleles or []):
            if a and re.search(r"insufficient\s*data", str(a), re.IGNORECASE):
                return True
    return False



@router.get("/templates")
def get_templates():
    return {"templates": REPORT_TEMPLATES, "sig_names": list(hla_assets.SIGN_BY_NAME.keys())}


@router.get("/settings")
def get_settings():
    s = _load_settings()
    return {
        "signatories": s.get("signatories", DEFAULT_SIGNATORIES),
        "sig_counts":  {**DEFAULT_SIG_COUNTS, **s.get("sig_counts", {})},
        "with_logo":   s.get("with_logo", True),
        "nabl":        s.get("nabl", True),
        "signature_stamp": s.get("signature_stamp", False),
    }


@router.post("/settings")
async def save_settings(request_body: dict):
    existing = _load_settings()
    existing.update(request_body)
    _save_settings_file(existing)
    return {"ok": True}


@router.post("/preview")
async def preview(request_body: dict):
    case = request_body.get("case", {})
    if not case:
        raise HTTPException(400, "case is required")

    settings = _load_settings()
    sig_counts   = {**DEFAULT_SIG_COUNTS, **settings.get("sig_counts", {})}
    signatories  = settings.get("signatories", DEFAULT_SIGNATORIES)
    rtype        = case.get("report_type", "single_hla")
    nabl         = case.get("nabl", True)
    sig_stamp    = case.get("signature_stamp", settings.get("signature_stamp", False))

    c = copy.deepcopy(case)
    _decode_case_binary_fields(c)
    _auto_compute_derived_fields(c)
    c["signatories"]  = _build_signatories(rtype, nabl, sig_counts, signatories,
                                            c.pop("sig_name_overrides", {}))
    if sig_stamp and any("rayvathy" in s["name"].lower() for s in c["signatories"]):
        for s in c["signatories"]:
            if "rayvathy" in s["name"].lower():
                s["seal_b64"] = hla_assets.SEAL_REVATHY_B64

    try:
        fname = make_filename(c)
    except Exception:
        fname = "preview"
    file_id  = f"{fname}_{uuid.uuid4().hex[:8]}.pdf"
    tmp_path = os.path.join(HLA_TEMP_DIR, file_id)

    try:
        generate_pdf(c, tmp_path)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))

    return {
        "preview_url": f"/hla/preview-file/{file_id}",
        # Echoes whatever _auto_compute_derived_fields put (or left) in
        # gsheet_url, so the UI can show the same allele-detail link the PDF
        # just got rendered with, instead of the input looking un-filled.
        "patient_gsheet_url": (c.get("patient") or {}).get("gsheet_url", ""),
    }


@router.get("/preview-file/{filename}")
def preview_file(filename: str):
    path = os.path.join(HLA_TEMP_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Preview not found")
    return FileResponse(path, media_type="application/pdf")


@router.post("/generate")
async def generate(request_body: dict):
    case       = request_body.get("case", {})
    output_dir = request_body.get("output_dir") or None
    if not case:
        raise HTTPException(400, "case is required")

    settings    = _load_settings()
    sig_counts  = {**DEFAULT_SIG_COUNTS, **settings.get("sig_counts", {})}
    signatories = settings.get("signatories", DEFAULT_SIGNATORIES)
    rtype       = case.get("report_type", "single_hla")
    nabl        = case.get("nabl", True)
    sig_stamp   = case.get("signature_stamp", settings.get("signature_stamp", False))

    c = copy.deepcopy(case)
    _decode_case_binary_fields(c)
    _auto_compute_derived_fields(c)
    c["signatories"] = _build_signatories(rtype, nabl, sig_counts, signatories,
                                           c.pop("sig_name_overrides", {}))
    if sig_stamp and any("rayvathy" in s["name"].lower() for s in c["signatories"]):
        for s in c["signatories"]:
            if "rayvathy" in s["name"].lower():
                s["seal_b64"] = hla_assets.SEAL_REVATHY_B64

    try:
        fname    = make_filename(c)
        tmp_id   = fname + "_" + str(uuid.uuid4())[:8] + ".pdf"
        tmp_path = os.path.join(HLA_TEMP_DIR, tmp_id)
        generate_pdf(c, tmp_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            out_path = unique_output_path(output_dir, fname)
            shutil.copy(tmp_path, out_path)
            fname = os.path.basename(out_path)
        return {"ok": True, "filename": fname, "download_url": f"/hla/preview-file/{tmp_id}"}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))


@router.post("/generate-bulk")
async def generate_bulk(request_body: dict):
    cases      = request_body.get("cases", [])
    output_dir = request_body.get("output_dir") or None
    with_logo  = request_body.get("with_logo", True)
    sig_stamp  = request_body.get("signature_stamp", False)
    # nabl sent by the frontend reflects the global checkbox at generate time;
    # fall back to per-case value if the request predates this field.
    req_nabl   = request_body.get("nabl", None)

    settings    = _load_settings()
    sig_counts  = {**DEFAULT_SIG_COUNTS, **settings.get("sig_counts", {})}
    signatories = settings.get("signatories", DEFAULT_SIGNATORIES)

    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    success, failed = [], []

    for case in cases:
        c = copy.deepcopy(case)
        _decode_case_binary_fields(c)
        _auto_compute_derived_fields(c)
        c["with_logo"]       = with_logo
        c["signature_stamp"] = sig_stamp
        rtype = c.get("report_type", "single_hla")
        nabl  = req_nabl if req_nabl is not None else c.get("nabl", True)
        c["nabl"] = nabl

        if rtype not in ("sab_class1", "sab_class2") and _has_insufficient_data(c.get("patient", {})):
            failed.append({"filename": c.get("patient", {}).get("name", "?"), "error": "Insufficient Data"})
            continue

        c["signatories"] = _build_signatories(rtype, nabl, sig_counts, signatories,
                                               c.pop("sig_name_overrides", {}))
        if sig_stamp and any("rayvathy" in s["name"].lower() for s in c["signatories"]):
            for s in c["signatories"]:
                if "rayvathy" in s["name"].lower():
                    s["seal_b64"] = hla_assets.SEAL_REVATHY_B64

        fname    = make_filename(c)
        tmp_id   = fname + "_" + str(uuid.uuid4())[:8] + ".pdf"
        tmp_path = os.path.join(HLA_TEMP_DIR, tmp_id)
        try:
            generate_pdf(c, tmp_path)
            if output_dir:
                out_path = unique_output_path(output_dir, fname)
                shutil.copy(tmp_path, out_path)
                fname = os.path.basename(out_path)
            success.append({"filename": fname, "download_url": f"/hla/preview-file/{tmp_id}"})
        except Exception as e:
            traceback.print_exc()
            failed.append({"filename": fname, "error": str(e)})

    return {"success": success, "failed": failed}


_PDF_LABEL_KEYS = [
    ("Patient name", "_person_name"),
    ("Donor name", "_donor_marker"),
    ("Gender / Age", "gender_age"),
    ("Gender/ Age", "gender_age"),
    ("Hospital MR No", "hospital_mr_no"),
    ("Diagnosis", "diagnosis"),
    ("Referred By", "referred_by"),
    ("Hospital/Clinic", "hospital_clinic"),
    ("Hospital / Clinic", "hospital_clinic"),
    ("Relationship stated/Claimed", "_relationship"),
    ("Relationship", "_relationship"),
    ("PIN", "pin"),
    ("Sample Number", "sample_number"),
    ("Specimen", "specimen"),
    ("Sample collection date", "collection_date"),
    ("Collection Date", "collection_date"),
    ("Sample receipt date", "receipt_date"),
    ("Report date", "report_date"),
]


def _extract_patient_donor_from_pdf(content: bytes) -> dict:
    import pdfplumber

    text_parts = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    text = " ".join(text_parts).replace("\n", " ")
    text = text.replace("—", "").replace("�", "")
    text = re.sub(r"LOCUS\b.*?(?=Donor name\s*:|Patient name\s*:|$)", " ", text,
                  flags=re.IGNORECASE)

    labels_sorted = sorted(_PDF_LABEL_KEYS, key=lambda kv: -len(kv[0]))
    label_alt = "|".join(re.escape(lbl) for lbl, _ in labels_sorted)
    pattern = re.compile(
        rf"({label_alt})\s*:\s*(.*?)(?=\s*(?:{label_alt})\s*:|$)",
        re.IGNORECASE,
    )
    label_to_key = {lbl.lower(): key for lbl, key in _PDF_LABEL_KEYS}

    matches = list(pattern.finditer(text))
    donor_start = next((m.start() for m in matches if m.group(1).lower() == "donor name"), None)

    def _collect(field_matches):
        out = {}
        for m in field_matches:
            key = label_to_key.get(m.group(1).lower())
            value = m.group(2).strip()
            if not key or key.startswith("_") or not value:
                continue
            out[key] = value
        return out

    if donor_start is not None:
        patient_fields = _collect(m for m in matches if m.start() < donor_start)
        donor_fields = _collect(m for m in matches if m.start() >= donor_start)
        name_match = next((m for m in matches if m.group(1).lower() == "donor name" and m.start() >= donor_start), None)
        if name_match:
            donor_fields["name"] = name_match.group(2).strip()
    else:
        patient_fields = _collect(matches)
        donor_fields = None

    name_match = next((m for m in matches if m.group(1).lower() == "patient name"), None)
    if name_match:
        patient_fields["name"] = name_match.group(2).strip()

    return {
        "report_type": "transplant_donor" if donor_fields else "single_hla",
        "patient": patient_fields,
        "donors": [donor_fields] if donor_fields else [],
    }


@router.post("/pdf-to-draft")
async def pdf_to_draft(file: UploadFile = File(...)):
    content = await file.read()
    try:
        case = _extract_patient_donor_from_pdf(content)
    except Exception as e:
        raise HTTPException(400, f"Could not read this PDF: {e}")
    if not case["patient"].get("name"):
        raise HTTPException(422, "Could not find a 'Patient name' field in this PDF.")
    return {"ok": True, "rtype": case["report_type"], "case": case}


def _serialize_cases(cases: list) -> list:
    serialized = []
    for case in cases:
        c = copy.deepcopy(case)
        pat = c.get("patient") or {}
        if isinstance(pat.get("photo_bytes"), (bytes, bytearray)):
            pat["photo_bytes"] = base64.b64encode(pat["photo_bytes"]).decode()
        for d in c.get("donors", []):
            if isinstance(d.get("photo_bytes"), (bytes, bytearray)):
                d["photo_bytes"] = base64.b64encode(d["photo_bytes"]).decode()
        for lx_key in ("luminex_pat_photo", "luminex_don_photo"):
            if isinstance(c.get(lx_key), (bytes, bytearray)):
                c[lx_key] = base64.b64encode(c[lx_key]).decode()
        if isinstance(c.get("sab_chart_bytes"), (bytes, bytearray)):
            c["sab_chart_bytes"] = base64.b64encode(c["sab_chart_bytes"]).decode()
        serialized.append(c)
    return serialized


@router.post("/parse-excel")
async def parse_excel_file(
    file: UploadFile = File(...),
    nabl: bool = Form(True),
):
    tmp_path = os.path.join(HLA_UPLOAD_DIR, file.filename or "upload.xlsx")
    try:
        content = await file.read()
        with open(tmp_path, "wb") as f:
            f.write(content)
        cases = parse_excel(tmp_path, nabl=nabl)
        if not cases:
            try:
                sheet_names = pd.ExcelFile(tmp_path).sheet_names
            except Exception:
                sheet_names = []
            try:
                is_result_file = bool(parse_result_csv(tmp_path))
            except Exception:
                is_result_file = False
            if is_result_file:
                raise HTTPException(
                    400,
                    "This looks like an allele Result file (Table export), not a Patient "
                    "List. Upload your Patient List in the first box and drop this file in "
                    "the Result file box (second box) to cross-match them.",
                )
            raise HTTPException(
                400,
                "No HLA cases could be recognised in this file. Sheets found: "
                f"{', '.join(sheet_names) or 'none'}. Expected an HLA typing export "
                "('patient-donor detail' + 'result data'/'complete csv data' sheets), "
                "or a CDC/DSA/Flow/Luminex/PRA/KIR crossmatch workbook — check the "
                "filename/sheet layout matches one of the supported formats (see User Guide).",
            )
        _attach_allele_detail_links(cases)
        return {"cases": _serialize_cases(cases), "summary": get_case_summary(cases)}
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


@router.post("/parse-patient-result-csv")
async def parse_patient_result_csv(
    patient_file: UploadFile = File(...),
    result_file: UploadFile = File(...),
    nabl: bool = Form(True),
):
    patient_path = os.path.join(HLA_UPLOAD_DIR, patient_file.filename or "patients.csv")
    result_path = os.path.join(HLA_UPLOAD_DIR, result_file.filename or "results.csv")
    try:
        with open(patient_path, "wb") as f:
            f.write(await patient_file.read())
        with open(result_path, "wb") as f:
            f.write(await result_file.read())

        cases = parse_patient_and_result_csv(patient_path, result_path, nabl=nabl)
        if not cases:
            result_lookup = parse_result_csv(result_path)
            n_results = len(result_lookup)
            sample_ids = sorted({
                sid for e in result_lookup.values() for sid in e.get("sample_ids", []) if sid
            })
            patient_cases = parse_excel(patient_path, nabl=nabl)
            n_patients = len(patient_cases)
            pins = sorted({
                p.get("pin", "")
                for c in patient_cases
                for p in ([c["patient"]] + c.get("donors", []))
                if p.get("pin")
            })
            raise HTTPException(
                400,
                f"No patients could be matched by Patient ID (PIN). Patient list: {n_patients} "
                f"patient(s) parsed, PINs include: {', '.join(pins[:5]) or 'none'}"
                f"{'…' if len(pins) > 5 else ''}. Result CSV: {n_results} sample(s) parsed, "
                f"identifiers include: {', '.join(sample_ids[:5]) or 'none'}"
                f"{'…' if len(sample_ids) > 5 else ''}. None of the PINs above appear in the "
                "Result CSV's sample identifiers — check that this Result CSV is actually the "
                "one exported for this batch.",
            )
        _attach_allele_detail_links(cases)
        return {"cases": _serialize_cases(cases), "summary": get_case_summary(cases)}
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))
    finally:
        for p in (patient_path, result_path):
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass


@router.post("/compute-rpl-reference")
async def compute_rpl(request_body: dict):
    patient = request_body.get("patient", {})
    donor   = request_body.get("donor", {})
    ref     = compute_rpl_reference(patient, donor)
    return ref


@router.post("/parse-sab-excel")
async def parse_sab_excel_file(
    file: UploadFile = File(...),
    kit: str = Form("kit1"),
):
    tmp_path = os.path.join(HLA_SAB_UPLOAD_DIR, file.filename or "sab_upload.xlsx")
    try:
        content = await file.read()
        with open(tmp_path, "wb") as f:
            f.write(content)
        data = parse_sab_excel(tmp_path, kit=kit)
        chart_bytes = data.get("chart_bytes")
        return {
            "patient":     data.get("patient", {}),
            "alleles":     data.get("alleles", []),
            "chart_bytes": base64.b64encode(chart_bytes).decode() if chart_bytes else None,
            "pra_pct":     data.get("pra_pct"),
            "sab_class":   data.get("sab_class"),
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Failed to parse SAB Excel file: {e}")
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


@router.post("/parse-sab-allele-text")
async def parse_sab_allele_text_endpoint(request_body: dict):
    text = request_body.get("text", "")
    return {"alleles": parse_sab_allele_text(text)}


@router.post("/c-supertype")
async def get_c_supertype(request_body: dict):
    allele = request_body.get("allele", "")
    return {"supertype": c_supertype(allele)}



@router.get("/download")
def download_report(path: str):
    if not os.path.exists(path):
        raise HTTPException(404, "File not found")
    return FileResponse(path, media_type="application/pdf",
                        filename=os.path.basename(path))


@router.get("/allele-detail/{filename}")
def get_allele_detail_sheet(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(400, "Invalid filename")
    path = os.path.join(HLA_ALLELE_DETAIL_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Allele detail sheet not found")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )

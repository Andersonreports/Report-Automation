# -*- coding: utf-8 -*-
import pdfplumber
from pgta_classify import auto_map_cnvs
from pgta_docx_generator import PGTADocxGenerator
from pgta_template import PGTAReportTemplate
from tera_template import TERAReportGenerator
import os
import io
import re
import time
import uuid
import json
import math
import base64
import shutil
import difflib
import asyncio
from datetime import datetime
from typing import List

from fastapi import FastAPI, UploadFile, File, Request, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
import pandas as pd

# override=True: with `uvicorn --reload` the worker inherits the environment of
# the process that first started, so without it a changed .env value (e.g.
# APP_BASE_URL) was ignored until the whole server was stopped and restarted.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"), override=True)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.environ.get("FRONTEND_DIR") or os.path.join(
    os.path.dirname(BASE_DIR), "frontend")

REPORT_DIR = os.path.join(BASE_DIR, "reports")
PGTA_REPORT_DIR = os.path.join(BASE_DIR, "reports-pgta")
TEMP_DIR = os.path.join(BASE_DIR, "temp")
PGTA_CNV_DIR = os.path.join(BASE_DIR, "uploads", "pgta_cnv")

for d in (REPORT_DIR, PGTA_REPORT_DIR, TEMP_DIR, PGTA_CNV_DIR):
    os.makedirs(d, exist_ok=True)

TEMP_CLEANUP_INTERVAL_SECONDS = 24 * 60 * 60
TEMP_MAX_AGE_SECONDS = 24 * 60 * 60


def _cleanup_old_files():
    now = time.time()
    cleanup_dirs = [TEMP_DIR, REPORT_DIR, PGTA_REPORT_DIR, os.path.join(BASE_DIR, "drafts")] + [
        os.path.join(BASE_DIR, name)
        for name in ("reports-nipt", "reports-hla", "reports-karyotype")
    ]
    for base in cleanup_dirs:
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base, topdown=False):
            for name in filenames:
                if name == "hla_settings.json":
                    continue  # persistent app settings, not a draft -- never age out
                fp = os.path.join(dirpath, name)
                try:
                    if now - os.path.getmtime(fp) >= TEMP_MAX_AGE_SECONDS:
                        os.remove(fp)
                except OSError:
                    pass
            if dirpath != base:
                try:
                    os.rmdir(dirpath)
                except OSError:
                    pass


async def _cleanup_loop():
    while True:
        try:
            await asyncio.to_thread(_cleanup_old_files)
        except Exception as e:
            print(f"[Cleanup] failed: {e}")
        await asyncio.sleep(TEMP_CLEANUP_INTERVAL_SECONDS)


try:
    from report_comparator import PGTAReportComparator
    _comparator_ok = True
except Exception:
    _comparator_ok = False

_nipt_err_msg = None
try:
    from nipt_template import NIPTReportTemplate
    from nipt_docx_generator import NIPTDocxGenerator
    _nipt_ok = True
except Exception as _nipt_err:
    _nipt_ok = False
    _nipt_err_msg = f"{type(_nipt_err).__name__}: {_nipt_err}"
    print(f"[NIPT] generators not loaded: {_nipt_err_msg}")

try:
    from cytogenetics_api import router as cytogenetics_router
    _cytogenetics_ok = True
except Exception as _cytogenetics_err:
    _cytogenetics_ok = False
    print(f"[Cytogenetics] router not loaded: {_cytogenetics_err}")

try:
    from hla_api import router as hla_router
    _hla_ok = True
except Exception as _hla_err:
    _hla_ok = False
    print(f"[HLA] router not loaded: {_hla_err}")

_access_err_msg = None
try:
    from access_api import router as access_router
    _access_ok = True
except Exception as _access_err:
    _access_ok = False
    _access_err_msg = str(_access_err)
    print(f"[Access] router not loaded: {_access_err}")

_mysql_enabled = False
upload_pdf = upload_pgta_file = save_report = None
pgta_autosave_save = pgta_autosave_get = None
try:
    from mysql_client import (
        mysql_enabled as _mysql_enabled, upload_pdf, save_report, upload_pgta_file,
        pgta_autosave_save, pgta_autosave_get,
    )
except Exception:
    pass

app = FastAPI(title="Anderson Report Automation", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r".*",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def _start_cleanup_loop():
    asyncio.create_task(_cleanup_loop())

app.mount("/reports",      StaticFiles(directory=REPORT_DIR),      name="reports")
app.mount("/reports-pgta", StaticFiles(directory=PGTA_REPORT_DIR),
          name="reports-pgta")

_fonts_dir = os.path.join(BASE_DIR, "assets", "pgta", "fonts")
_assets_dir = os.path.join(BASE_DIR, "assets", "pgta")
if os.path.isdir(_fonts_dir):
    app.mount("/pgta-fonts",  StaticFiles(directory=_fonts_dir),
              name="pgta-fonts")
if os.path.isdir(_assets_dir):
    app.mount("/pgta-assets", StaticFiles(directory=_assets_dir),
              name="pgta-assets")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")



def _serve(filename: str):
    p = os.path.join(FRONTEND_DIR, filename)
    if os.path.exists(p):
        return FileResponse(p, media_type="text/html",
                            headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    raise HTTPException(404, f"{filename} not found")


@app.api_route("/",          methods=["GET", "HEAD"])
@app.api_route("/login.html", methods=["GET", "HEAD"])
@app.api_route("/login",      methods=["GET", "HEAD"])
def login_page(): return _serve("login.html")


@app.get("/otp.html")
@app.get("/otp")
def otp_page(): return _serve("otp.html")


@app.get("/admin.html")
@app.get("/admin")
def admin_page(): return _serve("admin.html")


@app.get("/index.html")
@app.get("/home")
def root(): return _serve("index.html")


@app.get("/portal.html")
@app.get("/portal")
def portal_page(): return _serve("portal.html")


@app.get("/cmc.html")
@app.get("/cmc")
def cmc_page(): return _serve("cmc.html")


@app.get("/cytogenetics.html")
@app.get("/cytogenetics")
def cytogenetics_page(): return _serve("cytogenetics.html")


@app.get("/dashboard")
def tera_page(): return _serve("tera.html")


@app.get("/tera")
@app.get("/tera.html")
def tera_page2(): return _serve("tera.html")


@app.get("/pgta")
@app.get("/pgta.html")
def pgta_page(): return _serve("pgta.html")


@app.get("/nipt")
@app.get("/nipt.html")
def nipt_page(): return _serve("nipt.html")


@app.get("/billing")
@app.get("/billing.html")
def billing_page(): return _serve("billing.html")



@app.get("/xlsx.full.min.js")
def xlsx_js():
    p = os.path.join(FRONTEND_DIR, "xlsx.full.min.js")
    if os.path.exists(p):
        return FileResponse(p, media_type="application/javascript")
    raise HTTPException(404, "xlsx.full.min.js not found")


@app.get("/styles.css")
def styles_css():
    p = os.path.join(FRONTEND_DIR, "styles.css")
    if os.path.exists(p):
        return FileResponse(p, media_type="text/css")
    raise HTTPException(404, "styles.css not found")


@app.get("/Head_logo.jpg")
def head_logo():
    p = os.path.join(FRONTEND_DIR, "Head_logo.jpg")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/jpeg")
    raise HTTPException(404, "Head_logo.jpg not found")


@app.get("/Sign_sec.png")
def sign_sec_png():
    p = os.path.join(FRONTEND_DIR, "Sign_sec.png")
    if os.path.exists(p):
        return FileResponse(p, media_type="image/png")
    raise HTTPException(404, "Sign_sec.png not found")



def _safe_name(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9 ]', '', str(name).strip()).replace(' ', '_')


def _biopsy_ordinal(biopsy_no: str) -> str:
    m = re.search(r'(\d+)', str(biopsy_no))
    n = int(m.group(1)) if m else 1
    sfx = {1: "st", 2: "nd", 3: "rd"}.get(n if n < 20 else n % 10, "th")
    return f"{n}{sfx} biopsy"


def _build_tera_filename(row: dict, with_logo: bool) -> str:
    patient = _safe_name(row.get("Patient Name", "Unknown"))
    biopsy = _biopsy_ordinal(row.get("Biopsy No.", "1"))
    logo = "with_logo" if with_logo else "without_logo"
    return f"TERA/{patient}_{biopsy}_TERA_report_{logo}.pdf"


def _resolve_cnv_images(embryos: list) -> tuple:
    tmp_paths = []
    for emb in embryos:
        b64 = (emb.get("cnv_image_b64") or "").strip()
        if not b64:
            continue
        try:
            if "," in b64:
                b64 = b64.split(",", 1)[1]
            img_bytes = base64.b64decode(b64)
            tmp_name = f"cnv_{uuid.uuid4().hex}.png"
            tmp_path = os.path.join(TEMP_DIR, tmp_name)
            with open(tmp_path, "wb") as f:
                f.write(img_bytes)
            emb["cnv_image_path"] = tmp_path
            tmp_paths.append(tmp_path)
        except Exception as exc:
            print(f"[cnv_resolve] embryo '{emb.get('embryo_id', '?')}': {exc}")
    return embryos, tmp_paths


def _upload_in_background(filepath: str, filename: str):
    try:
        if upload_pgta_file:
            upload_pgta_file(filepath, filename)
    except Exception as e:
        print(f"[background upload] {filename}: {e}")



@app.post("/preview")
async def preview_report(data: dict):
    with_logo = data.get("logo_option", "without_logo") == "with_logo"
    try:
        fname = os.path.basename(os.path.splitext(_build_tera_filename(data, with_logo))[0])
    except Exception:
        fname = "preview"
    file_id = f"{fname}_{uuid.uuid4().hex[:8]}.pdf"
    filepath = os.path.join(TEMP_DIR, file_id)
    gen = TERAReportGenerator(data, TEMP_DIR, with_logo=with_logo)
    gen.filepath = filepath
    gen.filename = file_id
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, lambda: gen.generate(pages=3))
    return {"preview_url": f"/preview-file/{file_id}"}


@app.get("/preview-file/{filename}")
def preview_file(filename: str):
    path = os.path.join(TEMP_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Preview not found")
    return FileResponse(path, media_type="application/pdf")


@app.post("/generate")
async def generate_report(data: dict):
    try:
        with_logo = data.get("logo_option", "without_logo") == "with_logo"
        file_name = _build_tera_filename(data, with_logo)
        gen = TERAReportGenerator(data, REPORT_DIR, with_logo=with_logo)
        pdf_path = gen.generate()
        if not pdf_path or not os.path.exists(pdf_path):
            return {"error": "PDF not generated"}
        file_url = upload_pdf(
            pdf_path, file_name) if upload_pdf else f"/reports/{os.path.basename(pdf_path)}"
        return {"status": "success", "file_url": file_url}
    except Exception as e:
        return {"error": str(e)}


@app.post("/generate-bulk")
async def generate_bulk(request: Request):
    data = await request.json()
    output_files, errors = [], []
    for row in data:
        patient_name = row.get("Patient Name", "Unknown")
        try:
            with_logo = row.get("logo_option", "without_logo") == "with_logo"
            file_name = _build_tera_filename(row, with_logo)
            gen = TERAReportGenerator(row, REPORT_DIR, with_logo=with_logo)
            pdf_path = gen.generate()
            file_url = upload_pdf(
                pdf_path, file_name) if upload_pdf else f"/reports/{os.path.basename(pdf_path)}"
            output_files.append(
                {"file_name": os.path.basename(pdf_path), "file_url": file_url})
        except Exception as e:
            errors.append({"patient": patient_name, "error": str(e)})
    return {"generated": output_files, "errors": errors}


@app.post("/upload-excel")
async def upload_excel(file: UploadFile = File(...)):
    try:
        is_csv = (file.filename or "").lower().endswith(".csv")
        df = pd.read_csv(file.file) if is_csv else pd.read_excel(file.file)

        def _safe(v):
            if v is None:
                return None
            try:
                if pd.isna(v):
                    return None
            except (TypeError, ValueError):
                pass
            if hasattr(v, "item"):
                v = v.item()
            if hasattr(v, "isoformat"):
                return str(v)
            if isinstance(v, float):
                return round(v, 2)
            return v

        rows = [{k: _safe(v) for k, v in r.items()}
                for r in df.to_dict(orient="records")]
        return {"rows": rows}
    except Exception as e:
        return {"error": str(e), "rows": []}



@app.post("/tera/compare")
async def tera_compare(manual: UploadFile = File(...), automated: UploadFile = File(...)):
    def extract(data, fname):
        if fname.lower().endswith(".pdf"):
            try:
                lines = []
                with pdfplumber.open(io.BytesIO(data)) as pdf:
                    for pg in pdf.pages:
                        t = pg.extract_text()
                        if t:
                            lines.extend(t.splitlines())
                return [l.strip() for l in lines if l.strip()]
            except Exception as e:
                return [f"[PDF error: {e}]"]
        elif fname.lower().endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                return [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            except Exception as e:
                return [f"[DOCX error: {e}]"]
        return ["[Unsupported format]"]

    mb, ab = await manual.read(), await automated.read()
    ml, al = extract(mb, manual.filename), extract(ab, automated.filename)
    d = difflib.HtmlDiff(wrapcolumn=80)
    html = d.make_table(ml, al, fromdesc=f"Manual — {manual.filename}",
                        todesc=f"Automated — {automated.filename}", context=True, numlines=3)
    changes = [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, ml, al).get_opcodes() if t != "equal"]
    return {"html_diff": html, "total_changes": len(changes), "match": len(changes) == 0,
            "manual_file": manual.filename, "auto_file": automated.filename}




def _norm(s): return re.sub(r'\s+', ' ', s).strip()


def _word_diff(a, b):
    sm = difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False)
    return [((" ".join(a.split()[i1:i2])), (" ".join(b.split()[j1:j2])))
            for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


@app.post("/compare-pdf")
async def compare_pdf(file1: UploadFile = File(...), file2: UploadFile = File(...)):
    d1, d2 = await file1.read(), await file2.read()
    sections = []
    with pdfplumber.open(io.BytesIO(d1)) as ld, pdfplumber.open(io.BytesIO(d2)) as rd:
        n1, n2 = len(ld.pages), len(rd.pages)
        pc_msg = f"Manual: {n1} pages — Automated: {n2} pages." if n1 != n2 else f"Both PDFs have {n1} pages. ✓"
        sections.append(("Page Count", [pc_msg]))
        total_pages = max(n1, n2)
        total_diffs = 0
        for i in range(total_pages):
            lt = _norm(ld.pages[i].extract_text() or "") if i < n1 else ""
            rt = _norm(rd.pages[i].extract_text() or "") if i < n2 else ""
            if lt == rt:
                issues = ["Full page text is identical. ✓"]
            else:
                diff_pairs = _word_diff(lt, rt)
                total_diffs += len(diff_pairs)
                issues = [f"<span style='color:#c0392b'>{len(diff_pairs)} difference(s)</span>"] + [
                    f"  <tt>Manual:</tt> <span style='background:#fde8e8'>{lw or '(empty)'}</span> → <tt>Auto:</tt> <span style='background:#e8f5e9'>{rw or '(empty)'}</span>"
                    for lw, rw in diff_pairs[:20]
                ]
            sections.append((f"Page {i+1}", issues))
    rows = "".join(
        f"<div style='margin-bottom:14px;border:1px solid #ddd;border-radius:6px;overflow:hidden;'>"
        f"<div style='background:{'#fde8e8' if any('color:#c0392b' in x for x in iss) else '#e8f5e9'};padding:8px 12px;font-weight:bold;color:{'#c0392b' if any('color:#c0392b' in x for x in iss) else '#196F3D'};font-size:14px;'>{lbl}</div>"
        f"<div style='padding:8px 14px;font-family:monospace;font-size:12px;line-height:1.8;'>{''.join(f'<div>{x}</div>' for x in iss)
                                                                                               }</div></div>"
        for lbl, iss in sections
    )
    html = f"<html><body style='font-family:Segoe UI,Arial,sans-serif;background:#f8f9fa;color:#333;padding:16px;'>{rows}</body></html>"
    return {"html": html, "differences": [], "total_pages": total_pages}



@app.post("/pgta/upload-cnv")
async def pgta_upload_cnv(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ('.png', '.jpg', '.jpeg'):
        return {"error": "Only PNG/JPG images allowed"}
    unique_name = str(uuid.uuid4()) + ext
    save_path = os.path.join(PGTA_CNV_DIR, unique_name)
    with open(save_path, "wb") as f:
        f.write(await file.read())
    return {"path": save_path, "name": unique_name, "url": f"/pgta/cnv-image/{unique_name}"}


@app.get("/pgta/cnv-image/{filename}")
def pgta_get_cnv_image(filename: str):
    path = os.path.join(PGTA_CNV_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Image not found")
    return FileResponse(path)


@app.post("/pgta/preview")
async def pgta_preview(request: Request):
    try:
        data = await request.json()
        patient_data = data.get("patient_data", {})
        p_parts = [p for p in re.sub(r'[^a-zA-Z0-9 ]', '', str(patient_data.get("patient_name", "") or "")).strip().split() if p]
        name_seg = p_parts[0].upper() if p_parts else "PREVIEW"

        def _id_seg(value):
            raw = re.sub(r'\.0+$', '', str(value or '').strip())
            return re.sub(r'[^A-Za-z0-9]', '', raw)

        sample_seg = _id_seg(patient_data.get("sample_number", ""))
        file_id = f"PGTA_{sample_seg}_{name_seg}_{uuid.uuid4().hex[:8]}.pdf" if sample_seg else f"PGTA_{name_seg}_{uuid.uuid4().hex[:8]}.pdf"
        filepath = os.path.join(TEMP_DIR, file_id)
        embryos = data.get("embryos_data", [])
        embryos, tmp = _resolve_cnv_images(embryos)
        PGTAReportTemplate().generate_pdf(
            filepath, data.get("patient_data", {}), embryos,
            show_logo=data.get("show_logo", True), show_grid=data.get("show_grid", False)
        )
        for p in tmp:
            try:
                os.remove(p)
            except:
                pass
        return {"preview_url": f"/pgta/preview-file/{file_id}"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


@app.get("/pgta/preview-file/{filename}")
def pgta_preview_file(filename: str):
    path = os.path.join(TEMP_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Preview not found")
    return FileResponse(path, media_type="application/pdf")


@app.post("/pgta/generate")
async def pgta_generate(request: Request, background_tasks: BackgroundTasks):
    try:
        data = await request.json()
        patient_info = data.get("patient_info") or data.get("patient_data", {})
        embryos = data.get("embryos") or data.get("embryos_data", [])
        options = data.get("options", {})
        show_logo = options.get("show_logo", True)
        show_grid = options.get("show_grid", False)
        formats = options.get("formats", ["pdf"])

        embryos, tmp_cnv = _resolve_cnv_images(embryos)

        def _parts(raw):
            return [p for p in re.sub(r'[^a-zA-Z0-9 ]', '', str(raw or '')).strip().split() if p]

        p_parts = _parts(patient_info.get("patient_name", ""))
        s_parts = _parts(patient_info.get("spouse_name",  ""))
        p_first = p_parts[0].upper() if p_parts else "UNKNOWN"
        p_init = p_parts[-1][0].upper() if len(p_parts) > 1 else (p_parts[0]
                                                                  [0].upper() if p_parts else "X")
        s_raw = str(patient_info.get("spouse_name", "") or "").strip().upper()
        if s_parts and s_raw not in ("WO", "W/O", "NA", "N/A", ""):
            s_first = s_parts[0].upper()
            s_init = s_parts[-1][0].upper() if len(
                s_parts) > 1 else s_parts[0][0].upper()
            name_seg = f"{p_first}_{s_first}_{p_init}_{s_init}"
        else:
            name_seg = f"{p_first}_{p_init}"

        logo_tag = "withlogo" if show_logo else "withoutlogo"

        def _id_seg(value):
            """An identifier as a filename segment: strip the trailing '.0' a
            spreadsheet import leaves behind, then drop anything non-alphanumeric."""
            raw = re.sub(r'\.0+$', '', str(value or '').strip())
            return re.sub(r'[^A-Za-z0-9]', '', raw)

        # <sample number>_<patient name>_PGTA_<logo tag>. The sample number leads
        # so reports sort and search by the lab's own identifier; it is dropped
        # from the name when it wasn't entered.
        sample_seg = _id_seg(patient_info.get("sample_number"))
        base_fn = "_".join(s for s in (sample_seg, name_seg, "PGTA", logo_tag) if s)
        results = {}

        if "pdf" in formats:
            fn = base_fn + ".pdf"
            fp = os.path.join(PGTA_REPORT_DIR, fn)
            PGTAReportTemplate().generate_pdf(fp, patient_info, embryos,
                                              show_logo=show_logo, show_grid=show_grid)
            if upload_pgta_file:
                background_tasks.add_task(_upload_in_background, fp, fn)
            results["pdf"] = {"file": fn, "url": f"/reports-pgta/{fn}", "download_url": f"/pgta/download/{fn}"}

        if "docx" in formats:
            fn = base_fn + ".docx"
            fp = os.path.join(PGTA_REPORT_DIR, fn)
            PGTADocxGenerator(assets_dir=os.path.join(BASE_DIR, "assets", "pgta")).generate_docx(
                fp, patient_info, embryos, show_logo=show_logo, show_grid=show_grid)
            if upload_pgta_file:
                background_tasks.add_task(_upload_in_background, fp, fn)
            results["docx"] = {"file": fn, "url": f"/reports-pgta/{fn}", "download_url": f"/pgta/download/{fn}"}

        for p in tmp_cnv:
            try:
                os.remove(p)
            except:
                pass

        # Copy the reports into the user's chosen folder. Only absolute paths
        # are honoured: the browser folder picker yields a bare folder name
        # (written client-side instead), which must not be resolved against
        # the server's working directory.
        response = {"status": "success", "results": results}
        output_dir = str(data.get("output_dir") or "").strip().strip('"')
        if output_dir and os.path.isabs(output_dir):
            try:
                os.makedirs(output_dir, exist_ok=True)
                for info in results.values():
                    dest = os.path.join(output_dir, info["file"])
                    shutil.copyfile(os.path.join(PGTA_REPORT_DIR, info["file"]), dest)
                    info["saved_path"] = dest
                response["saved_dir"] = output_dir
            except Exception as e:
                import traceback
                traceback.print_exc()
                response["save_error"] = f"Could not save to {output_dir}: {e}"

        return response
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


@app.get("/pgta/download/{filename}")
def pgta_download(filename: str):
    path = os.path.join(PGTA_REPORT_DIR, os.path.basename(filename))
    if not os.path.exists(path):
        raise HTTPException(404, "File not found")
    media_type = ("application/pdf" if filename.lower().endswith(".pdf")
                  else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    return FileResponse(path, media_type=media_type, filename=filename)



async def _parse_pgta_excel_core(contents: bytes):
    xl = pd.ExcelFile(io.BytesIO(contents))
    sheets = xl.sheet_names
    sheets_lower = [s.lower().strip() for s in sheets]

    def clean_val(row, keys, default=''):
        if isinstance(keys, str):
            keys = [keys]
        for k in keys:
            if k in row:
                v = row[k]
                if pd.isna(v):
                    continue
                s = str(v).strip(' \t\r\f\v')
                if s.lower() in ('nan', 'none', 'nat', 'null'):
                    continue
                if s:
                    return s
        return default

    def fmt_date(val):
        if not val:
            return ""
        s = str(val).split(' ')[0]
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(s, fmt).strftime("%d-%m-%Y")
            except:
                continue
        return s.replace('/', '-')

    def norm(s):
        s = str(s or '').upper().strip()
        for pfx in ('MRS.', 'MR.', 'SMT.', 'DR.', 'MS.', 'MISS.', 'PROF.', 'R.', 'S.', 'K.', 'M.', 'D.', 'P.', 'A.', 'B.', 'C.', 'G.', 'H.', 'J.', 'L.', 'N.', 'T.', 'V.', 'W.'):
            if s.startswith(pfx):
                s = s[len(pfx):].strip()
                break
        s = re.sub(r'\([^)]*\)', '', s)
        return re.sub(r'[^A-Z0-9]', '', s)

    def norm_pin(s):
        # Uppercase + strip non-alphanumerics ONLY. Unlike norm() it does not
        # drop leading initials or parenthesised text, so composite Patient
        # Nos like "260739312-RPT" survive intact for comparison.
        return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())

    def pin_matches(a, b):
        # Both already norm_pin'd. Exact, or substring either way so a repeat
        # sample's suffixed PIN ("260739312-RPT") still matches its patient.
        if not a or not b:
            return False
        return a == b or (len(a) >= 4 and a in b) or (len(b) >= 4 and b in a)

    def sample_name_ids(sname):
        # Identifiers a Sample name can carry: the dash-delimited prefixes of
        # the part before "_". "AG-1234-E1_S9" -> {"AG","AG1234","AG1234E1"}.
        # A PIN must EQUAL one of these, so "1234" cannot grab "AG12345-E1".
        ids, acc = set(), ''
        for part in str(sname or '').split('_')[0].split('-'):
            acc += part
            n = norm_pin(acc)
            if n:
                ids.add(n)
        return ids

    def sample_name_segments(sname):
        # The individual dash-delimited segments, so a PIN sitting further
        # along the name ("AG-12345-E1") still matches -- whole segment only.
        return {n for n in (norm_pin(p) for p in
                            str(sname or '').split('_')[0].split('-')) if n}

    def name_short(n):
        # Some Details sheets append a lone trailing initial (a spouse's first
        # letter) that the generated Sample name drops. Used as a lower tier
        # only -- applied blindly it truncates real surnames.
        if len(n) > 3 and not n[-2:-1].isdigit() and n[-1] in 'CDRSGKMNPTVW' and len(n[:-1]) >= 3:
            return n[:-1]
        return n

    def first_name_token(full_name):
        s = str(full_name or '').upper().strip()
        for pfx in ('MRS.', 'MR.', 'SMT.', 'DR.', 'MS.', 'MISS.', 'PROF.'):
            if s.startswith(pfx):
                s = s[len(pfx):].strip()
                break
        s = re.sub(r'\([^)]*\)', '', s)
        tok = s.split()[0] if s.split() else s
        return re.sub(r'[^A-Z0-9]', '', tok)

    def short_embryo_id(sname, matched_patient=None):
        # "PATIENT-V1_extra" -> "V1": strip the patient-name prefix and any
        # trailing "_..." suffix from a composite bulk-import sample name.
        # Only stripped when the text before the dash actually matches the
        # matched patient's name/first token -- otherwise the dash is part
        # of the embryo tag itself (e.g. "BP-1") and must be kept verbatim.
        base = sname.split('_')[0] if '_' in sname else sname
        if '-' in base and matched_patient is not None:
            prefix, _, rest = base.partition('-')
            prefix_n = norm(prefix)
            name_n = matched_patient.get("_name_n", "")
            first_tok = matched_patient.get("_first_tok", "")
            pid_n = matched_patient.get("_pid_n", "")
            if rest and prefix_n and (
                (name_n and (prefix_n == name_n or name_n.startswith(prefix_n))) or
                (first_tok and prefix_n == first_tok) or
                (pid_n and (prefix_n == pid_n or pid_n.startswith(prefix_n)))
            ):
                return rest
        return base

    det_i = next((i for i, s in enumerate(
        sheets_lower) if 'detail' in s), None)
    sum_i = next((i for i, s in enumerate(
        sheets_lower) if 'summary' in s), None)
    if det_i is None and sum_i is None and len(sheets) >= 2:
        det_i, sum_i = 0, 1
    elif det_i is None and len(sheets) == 1:
        sum_i = 0

    det_df = sum_df = None
    if det_i is not None:
        det_df = xl.parse(sheets[det_i])
        det_df.columns = [str(c).strip() for c in det_df.columns]
    if sum_i is not None:
        try:
            df_full = xl.parse(sheets[sum_i], header=None)
            hdr = next((r for r, row in df_full.iterrows()
                        if any('sample name' in str(v).lower() for v in row.values)), 0)
            sum_df = xl.parse(sheets[sum_i], header=hdr)
            sum_df.columns = [str(c).strip() for c in sum_df.columns]
        except Exception:
            sum_df = xl.parse(sheets[sum_i])
            sum_df.columns = [str(c).strip() for c in sum_df.columns]

    patients = []

    if det_df is not None:
        for _, row in det_df.iterrows():
            name = clean_val(row, ['Patient Name', 'patient_name', 'Name'])
            if not name:
                continue
            pid = clean_val(
                row, ['Sample ID', 'Patient ID', 'sample_id', 'PIN', 'pin'])
            b_date = fmt_date(
                clean_val(row, ['Date of Biopsy', 'Biopsy Date']))
            r_date = fmt_date(clean_val(
                row, ['Date Sample Received', 'Receipt Date', 'Sample Receipt Date']))
            p = {
                "patient_name":        name,
                "sample_number":       clean_val(row, ['Sample Number', 'Sample No', 'Sample No.', 'Accession Number', 'Acc. No.'], ''),
                "hospital_clinic":     clean_val(row, ['Center name', 'Center Name', 'Hospital', 'Clinic']),
                "biopsy_date":         b_date,
                "sample_receipt_date": r_date,
                "biopsy_performed_by": clean_val(row, ['EMBRYOLOGIST NAME', 'Embryologist Name', 'Biologist']),
                "spouse_name":         clean_val(row, ['Spouse Name', 'Husband Name', 'Partner Name', 'spouse_name'], 'w/o'),
                "pin":                 pid,
                "age":                 clean_val(row, ['Age', 'age', 'Patient Age']),
                "referring_clinician": clean_val(row, ['Referring Clinician', 'referring_clinician', 'Doctor']),
                "specimen":            clean_val(row, ['Specimen', 'Specimen Type', 'Sample Type'], 'DAY 5 TROPHECTODERM BIOPSY'),
                "report_date":         datetime.now().strftime('%d-%m-%Y'),
                "indication":          clean_val(row, ['Indication', 'indication', 'Clinical Indication']),
                "embryos":             []
            }
            p["_pid_n"] = norm_pin(pid)
            p["_name_n"] = norm(name)
            p["_name_short"] = name_short(norm(name))
            p["_first_tok"] = first_name_token(name)
            patients.append(p)

    if sum_df is not None:
        matched_samples = set()
        for _, row in sum_df.iterrows():
            sname = clean_val(
                row, ['Sample name', 'Sample Name', 'sample_name', 'Sample ID'])
            if not sname or sname in matched_samples:
                continue
            # Tiers a row can be tied to a patient by, strongest first (same
            # rules as the PGT-A frontend). Most lab Result sheets carry no PIN
            # at all and name samples after the patient, so the name tiers are
            # the everyday path -- but the row is resolved to the single
            # HIGHEST-scoring patient and a tie is refused, so a row can no
            # longer land on whichever similarly-named patient came first.
            row_pin = norm_pin(clean_val(
                row, ['PIN', 'PIN No', 'PIN No.', 'PIN Number',
                      'Patient No', 'Patient No.', 'Patient ID', 'Patient_ID']))
            sample_ids = sample_name_ids(sname)
            sample_segs = sample_name_segments(sname)
            norm_s = norm(sname)
            s_ft = norm_pin(sname.split('_')[0].split('-')[0])

            def match_score(p):
                pin_n, name_n = p["_pid_n"], p["_name_n"]
                short_n, ftok = p["_name_short"], p["_first_tok"]
                # A PIN column on the Result sheet is authoritative: when both
                # sides have a PIN they must agree, and no name tier may
                # rescue a disagreement.
                if row_pin and pin_n:
                    return 100 if pin_matches(pin_n, row_pin) else 0
                if pin_n and pin_n in sample_ids:
                    return 90
                if len(pin_n) >= 3 and pin_n in sample_segs:
                    return 85
                if name_n and s_ft == name_n:
                    return 80
                if short_n and short_n != name_n and s_ft == short_n:
                    return 70
                if len(s_ft) >= 5 and len(name_n) > len(s_ft) and name_n.startswith(s_ft):
                    return 60
                if len(name_n) >= 4 and norm_s.startswith(name_n):
                    rest = norm_s[len(name_n):]
                    if rest == '' or rest[0].isdigit() or len(rest) <= 3:
                        return 55
                if len(ftok) >= 4 and s_ft == ftok:
                    return 50
                return 0

            matched, best, tied = None, 0, False
            for p in patients:
                score = match_score(p)
                if not score:
                    continue
                if score > best:
                    matched, best, tied = p, score, False
                elif score == best:
                    tied = True
            if tied:
                matched = None

            emb = {
                "embryo_id":           short_embryo_id(sname, matched),
                "result_summary":      clean_val(row, ['Result', 'result', 'Summary']),
                "interpretation":      clean_val(row, ['Conclusion', 'Interpretation', 'interpretation']),
                "mtcopy":              clean_val(row, ['MTcopy', 'MT Copy', 'mtcopy', 'MT']),
                "autosomes":           clean_val(row, ['AUTOSOMES', 'Autosomes', 'autosomes', 'Aneuploidy']),
                "sex_chromosomes":     clean_val(row, ['SEX', 'Sex Chromosomes', 'sex_chromosomes', 'Sex'], 'Normal'),
                "result_description":  clean_val(row, ['Result', 'result_description']),
                "chromosome_statuses": {},
                "mosaic_percentages":  {},
                "inconclusive_comment": ""
            }

            # No match (or an ambiguous one) means no report — the old "if
            # there's only one patient, give them the row" fallback stays gone,
            # since it attached results to a patient nothing pointed at.
            if matched:
                matched_samples.add(sname)
                matched["embryos"].append(emb)

    for p in patients:
        p.pop("_pid_n", None)
        p.pop("_name_n", None)
        p.pop("_name_short", None)
        p.pop("_first_tok", None)

    return {"patients": patients, "sheet_names": sheets}


@app.post("/pgta/parse-excel")
async def pgta_parse_excel(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        return await _parse_pgta_excel_core(contents)
    except Exception as e:
        return {"error": str(e)}


@app.post("/pgta/parse-excel-bulk")
async def pgta_parse_excel_bulk(files: List[UploadFile] = File(...)):
    try:
        excel_file = next((f for f in files if os.path.splitext(
            f.filename or "")[1].lower() in ('.xlsx', '.xls')), None)
        image_files = [f for f in files if os.path.splitext(
            f.filename or "")[1].lower() in ('.png', '.jpg', '.jpeg')]
        if not excel_file:
            return {"error": "No Excel file found"}
        data = await _parse_pgta_excel_core(await excel_file.read())
        patients = data.get("patients", [])
        all_embs = [e for p in patients for e in p.get("embryos", [])]
        mapped = auto_map_cnvs(all_embs, [f.filename for f in image_files])
        for f in image_files:
            if any(e.get("cnv_image_name") == f.filename for e in all_embs):
                content = await f.read()
                uname = str(uuid.uuid4()) + \
                    os.path.splitext(f.filename)[1].lower()
                spath = os.path.join(PGTA_CNV_DIR, uname)
                with open(spath, "wb") as out:
                    out.write(content)
                for e in all_embs:
                    if e.get("cnv_image_name") == f.filename:
                        e["cnv_image_path"] = spath
                        e["cnv_image_url"] = f"/pgta/cnv-image/{uname}"
                        e["cnv_image_b64"] = "data:image/png;base64," + \
                            base64.b64encode(content).decode()
        return {"patients": patients, "sheet_names": data.get("sheet_names", []), "mapped_count": mapped}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}




@app.post("/pgta/autosave")
async def pgta_autosave_push(request: Request):
    if not (_mysql_enabled and pgta_autosave_save):
        raise HTTPException(503, "MySQL is not configured — shared autosave is unavailable.")
    body = await request.json()
    draft_key = (body.get("draft_key") or "").strip().lower()
    mode = (body.get("mode") or "").strip()
    if not draft_key or mode not in ("manual", "bulk"):
        raise HTTPException(400, "draft_key and a valid mode ('manual' or 'bulk') are required.")
    result = pgta_autosave_save(draft_key, mode, json.dumps(body.get("data") or {}))
    return result


@app.get("/pgta/autosave")
async def pgta_autosave_pull(draft_key: str, mode: str):
    if not (_mysql_enabled and pgta_autosave_get):
        raise HTTPException(503, "MySQL is not configured — shared autosave is unavailable.")
    row = pgta_autosave_get(draft_key.strip().lower(), mode)
    if not row:
        raise HTTPException(404, "No autosave found.")
    return {"data": json.loads(row["data"]), "updated_at": row["updated_at"]}



@app.post("/pgta/compare")
async def pgta_compare(manual: UploadFile = File(...), automated: UploadFile = File(...)):
    def extract(data, fname):
        if fname.lower().endswith(".pdf"):
            try:
                lines = []
                with pdfplumber.open(io.BytesIO(data)) as pdf:
                    for pg in pdf.pages:
                        t = pg.extract_text()
                        if t:
                            lines.extend(t.splitlines())
                return [l.strip() for l in lines if l.strip()]
            except Exception as e:
                return [f"[PDF error: {e}]"]
        elif fname.lower().endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                return [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            except Exception as e:
                return [f"[DOCX error: {e}]"]
        return ["[Unsupported format]"]

    mb, ab = await manual.read(), await automated.read()
    ml, al = extract(mb, manual.filename), extract(ab, automated.filename)
    d = difflib.HtmlDiff(wrapcolumn=80)
    html = d.make_table(ml, al, fromdesc=f"Manual — {manual.filename}",
                        todesc=f"Automated — {automated.filename}", context=True, numlines=3)
    changes = [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, ml, al).get_opcodes() if t != "equal"]
    return {"html_diff": html, "total_changes": len(changes), "match": len(changes) == 0}



@app.get("/open-folder-dialog")
async def open_folder_dialog():
    import asyncio
    import platform
    import shutil
    import subprocess

    system = platform.system()

    def _run_windows():
        # The browser sandbox has no API that hands back a real filesystem
        # path for a chosen folder, so this shells out to Windows for a
        # native picker. System.Windows.Forms.FolderBrowserDialog (even with
        # AutoUpgradeEnabled) renders the old Windows-XP-era tree-view
        # dialog when hosted from a plain PowerShell process instead of the
        # modern Explorer-style picker, so this calls the Win32
        # IFileOpenDialog COM API directly (FOS_PICKFOLDERS) -- the same
        # picker every modern Windows app uses -- falling back to the
        # classic dialog only if that COM call fails for some reason.
        ps = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        script = r'''
$code = @"
using System;
using System.Runtime.InteropServices;

namespace NativeFolderPicker
{
    [ComImport, Guid("d57c7288-d4ad-4768-be02-9d969532d960"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    internal interface IFileOpenDialog
    {
        [PreserveSig] int Show(IntPtr parent);
        void SetFileTypes(uint cFileTypes, IntPtr rgFilterSpec);
        void SetFileTypeIndex(uint iFileType);
        void GetFileTypeIndex(out uint piFileType);
        void Advise(IntPtr pfde, out uint pdwCookie);
        void Unadvise(uint dwCookie);
        void SetOptions(uint fos);
        void GetOptions(out uint pfos);
        void SetDefaultFolder(IShellItem psi);
        void SetFolder(IShellItem psi);
        void GetFolder(out IShellItem ppsi);
        void GetCurrentSelection(out IShellItem ppsi);
        void SetFileName(string pszName);
        void GetFileName(out IntPtr pszName);
        void SetTitle(string pszTitle);
        void SetOkButtonLabel(string pszText);
        void SetFileNameLabel(string pszLabel);
        void GetResult(out IShellItem ppsi);
        void AddPlace(IShellItem psi, uint alignment);
        void SetDefaultExtension(string pszDefaultExtension);
        void Close(int hr);
        void SetClientGuid(ref Guid guid);
        void ClearClientData();
        void SetFilter(IntPtr pFilter);
        void GetResults(out IntPtr ppenum);
        void GetSelectedItems(out IntPtr ppsai);
    }

    [ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    internal interface IShellItem
    {
        void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
        void GetParent(out IShellItem ppsi);
        void GetDisplayName(int sigdnName, out IntPtr ppszName);
        void GetAttributes(uint sfgaoMask, out uint psfgaoAttribs);
        void Compare(IShellItem psi, uint hint, out int piOrder);
    }

    [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")]
    internal class FileOpenDialogRCW { }

    public static class FolderPicker
    {
        private const uint FOS_PICKFOLDERS = 0x00000020;
        private const uint FOS_FORCEFILESYSTEM = 0x00000040;
        private const int SIGDN_FILESYSPATH = unchecked((int)0x80058000);

        public static string Pick(string title)
        {
            var dialog = (IFileOpenDialog)new FileOpenDialogRCW();
            try
            {
                dialog.SetOptions(FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM);
                if (!string.IsNullOrEmpty(title)) dialog.SetTitle(title);
                int hr = dialog.Show(IntPtr.Zero);
                if (hr != 0) return null;
                IShellItem item;
                dialog.GetResult(out item);
                IntPtr pathPtr;
                item.GetDisplayName(SIGDN_FILESYSPATH, out pathPtr);
                string path = Marshal.PtrToStringAuto(pathPtr);
                Marshal.FreeCoTaskMem(pathPtr);
                Marshal.ReleaseComObject(item);
                return path;
            }
            finally
            {
                Marshal.ReleaseComObject(dialog);
            }
        }
    }
}
"@

try {
    Add-Type -TypeDefinition $code -Language CSharp -ErrorAction Stop
    # A bare powershell.exe process has no manifest opting into themed
    # (ComCtl32 v6) controls, so the dialog's buttons/edit box -- and its
    # window chrome -- render in the flat, square-cornered, unthemed style
    # instead of matching the rest of Windows. EnableVisualStyles() applies
    # that manifest's activation context to this process before the dialog
    # is created, which is what gives it the normal Fluent/rounded look.
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $result = [NativeFolderPicker.FolderPicker]::Pick("Select Output Folder")
    if ($result) { Write-Output $result }
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    $owner.Size = New-Object System.Drawing.Size(1,1)
    $owner.StartPosition = 'CenterScreen'
    $owner.Show()
    $owner.Activate()
    $d = New-Object System.Windows.Forms.FolderBrowserDialog
    $d.Description = 'Select Output Folder'
    $d.ShowNewFolderButton = $true
    $d.AutoUpgradeEnabled = $true
    if ($d.ShowDialog($owner) -eq 'OK') { Write-Output $d.SelectedPath }
    $owner.Dispose()
}
'''
        res = subprocess.run([ps, "-NoProfile", "-Command", script],
                              capture_output=True, text=True, timeout=120)
        return res.stdout.strip()

    def _run_macos():
        script = 'POSIX path of (choose folder with prompt "Select Output Folder")'
        res = subprocess.run(["osascript", "-e", script],
                              capture_output=True, text=True, timeout=120)
        if res.returncode != 0:
            return ""
        return res.stdout.strip()

    def _run_linux():
        if shutil.which("zenity"):
            res = subprocess.run(
                ["zenity", "--file-selection", "--directory",
                 "--title=Select Output Folder"],
                capture_output=True, text=True, timeout=120)
        elif shutil.which("kdialog"):
            res = subprocess.run(
                ["kdialog", "--getexistingdirectory", os.path.expanduser("~"),
                 "--title", "Select Output Folder"],
                capture_output=True, text=True, timeout=120)
        else:
            raise RuntimeError(
                "No folder-dialog tool found (install 'zenity' or 'kdialog')")
        if res.returncode != 0:
            return ""
        return res.stdout.strip()

    try:
        if system == "Windows":
            runner = _run_windows
        elif system == "Darwin":
            runner = _run_macos
        elif system == "Linux":
            runner = _run_linux
        else:
            return {"error": f"Unsupported OS: {system}"}
        path = await asyncio.get_event_loop().run_in_executor(None, runner)
        return {"path": path}
    except Exception as e:
        return {"error": str(e)}



@app.get("/health")
def health():
    return {
        "status": "ok",
        "mysql": _mysql_enabled,
        "access_ok": _access_ok,
        "access_error": _access_err_msg,
        "nipt_ok": _nipt_ok,
        "nipt_error": _nipt_err_msg,
        "timestamp": datetime.now().isoformat(),
    }



NIPT_REPORT_DIR = os.path.join(BASE_DIR, "reports-nipt")
os.makedirs(NIPT_REPORT_DIR, exist_ok=True)

app.mount("/reports-nipt", StaticFiles(directory=NIPT_REPORT_DIR),
          name="reports-nipt")


@app.get("/nipt/download/{filename}")
def nipt_download_file(filename: str):
    safe = os.path.basename(filename)
    fp = os.path.join(NIPT_REPORT_DIR, safe)
    if not os.path.exists(fp):
        raise HTTPException(404, "File not found")
    media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document" \
        if safe.endswith(".docx") else "application/pdf"
    return FileResponse(fp, media_type=media,
                        headers={"Content-Disposition": f'attachment; filename="{safe}"'})



_HOSPITAL_ACRONYMS = {
    'AIIMS', 'JIPMER', 'NIMHANS', 'PGIMER', 'SGPGI', 'NIMS', 'AFMC', 'CMC', 'MGM', 'KMC',
    'GMC', 'RMC', 'SMS', 'IMS', 'PGI', 'KIMS', 'RIMS', 'MIMS', 'SIMS', 'JSS', 'SDM', 'ESI',
    'ESIC', 'AMC', 'SRMC', 'TNMC', 'IVF', 'IUI', 'ICSI', 'FET', 'ART', 'ENT', 'ICU', 'NICU',
    'PICU', 'OPD', 'IPD', 'MRI', 'CT',
}


def _title_case_words(value: str) -> str:
    def _w(w):
        # Alphanumeric tokens (e.g. hospital/MRD codes like "Mdr07072") stay full caps.
        if any(c.isdigit() for c in w) and any(c.isalpha() for c in w):
            return w.upper()
        return w[:1].upper() + w[1:].lower()
    text = " ".join(_w(w) for w in str(value or "").strip().split())
    text = re.sub(r"\b(Mr|Mrs|Ms|Dr)\.\s*([a-z])",
                  lambda m: f"{m.group(1)}. {m.group(2).upper()}", text)
    # Hospital codes appended in parentheses, e.g. "Jane Doe (sdcgh12cf)",
    # must always render in full caps regardless of how they were typed.
    return re.sub(r"\(([^)]*)\)", lambda m: f"({m.group(1).upper()})", text)


def _fmt_hospital(value: str) -> str:
    def _w(w):
        u = w.upper()
        if u in _HOSPITAL_ACRONYMS:
            return u
        if w.isalpha() and not any(c in 'aeiouAEIOU' for c in w):
            return u
        return w.capitalize()
    return " ".join(_w(t) for t in str(value or "").strip().split())


def _norm_patient(p: dict) -> dict:
    for k in ("name", "clinician"):
        if k in p:
            p[k] = _title_case_words(p.get(k, ""))
    if "hospital" in p:
        p["hospital"] = _fmt_hospital(p.get("hospital", ""))
    if "preg_status" in p:
        # e.g. "TWIN" / "twin" / "TwIn" -> "Twin"
        p["preg_status"] = str(p.get("preg_status", "")).strip().capitalize()
    if "clinician_qual" in p:
        p["clinician_qual"] = re.sub(r'[A-Za-z]+', lambda m: m.group().upper(),
                                     str(p.get("clinician_qual", "")))
    return p


def _nipt_base_filename(name: str, with_logo: bool, template: int = 1) -> str:
    n = _title_case_words(name) or "Patient"
    n = re.sub(r'[<>:"/\\|?*]+', "", n)
    n = re.sub(r"\s+", "_", n).strip("_.") or "Patient"
    tmpl_tag = "_T2" if template == 2 else ""
    return f"{n}_NIPT_Report{tmpl_tag}_{'with_logo' if with_logo else 'without_logo'}"


def _safe_float(v):
    if v is None:
        return 0.0
    try:
        f = float(v)
        return 0.0 if math.isnan(f) else f
    except:
        return 0.0


def _norm_id(v) -> str:
    s = str(v).strip()
    try:
        f = float(s)
        if f == int(f):
            return str(int(f))
    except:
        pass
    return s



@app.post("/nipt/preview")
async def nipt_preview(request: Request):
    if not _nipt_ok:
        return {"error": f"NIPT generators not loaded on server ({_nipt_err_msg})"}
    try:
        data = await request.json()
        p_info = _norm_patient(dict(data.get("patient_data", {})))
        show_logo = bool(data.get("show_logo", True))
        template = int(data.get("template", 1) or 1)
        try:
            fname = _nipt_base_filename(p_info.get("name", ""), show_logo, template)
        except Exception:
            fname = "preview"
        file_id = f"{fname}_{uuid.uuid4().hex[:8]}.pdf"
        filepath = os.path.join(TEMP_DIR, file_id)
        z_scores = {k: _safe_float(v)
                    for k, v in data.get("z_scores", {}).items()}
        NIPTReportTemplate(filepath, template=template).generate(
            p_info, z_scores, with_logo=show_logo)
        return {"preview_url": f"/nipt/preview-file/{file_id}"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


@app.get("/nipt/preview-file/{filename}")
def nipt_preview_file(filename: str):
    path = os.path.join(TEMP_DIR, filename)
    if not os.path.exists(path):
        raise HTTPException(404, "Preview not found")
    return FileResponse(path, media_type="application/pdf")



@app.post("/nipt/generate")
async def nipt_generate(request: Request):
    if not _nipt_ok:
        return {"error": f"NIPT generators not loaded on server ({_nipt_err_msg})"}
    try:
        data = await request.json()
        p_info = _norm_patient(dict(data.get("patient_data", {})))
        z_scores = {k: _safe_float(v)
                    for k, v in data.get("z_scores", {}).items()}
        options = data.get("options", {})
        show_logo = bool(options.get("show_logo", True))
        formats = options.get("formats", ["pdf"])
        template = int(options.get("template", 1) or 1)

        output_folder = str(options.get("output_folder", "") or "").strip()
        base = _nipt_base_filename(p_info.get("name", ""), show_logo, template)
        results = {}

        if "pdf" in formats:
            fn = base + ".pdf"
            fp = os.path.join(NIPT_REPORT_DIR, fn)
            NIPTReportTemplate(fp, template=template).generate(
                p_info, z_scores, with_logo=show_logo)
            results["pdf"] = {"file": fn, "url": f"/reports-nipt/{fn}"}

        if "docx" in formats:
            fn = base + ".docx"
            fp = os.path.join(NIPT_REPORT_DIR, fn)
            NIPTDocxGenerator(fp, template=template).generate(
                p_info, z_scores, with_logo=show_logo)
            results["docx"] = {"file": fn, "url": f"/reports-nipt/{fn}"}

        saved_to = None
        if output_folder and os.path.isdir(output_folder):
            import shutil
            for info in results.values():
                shutil.copy2(os.path.join(NIPT_REPORT_DIR, info["file"]),
                             os.path.join(output_folder, info["file"]))
            saved_to = output_folder

        return {"status": "success", "results": results, "saved_to": saved_to}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}



@app.post("/nipt/generate-batch")
async def nipt_generate_batch(request: Request):
    if not _nipt_ok:
        return {"error": f"NIPT generators not loaded on server ({_nipt_err_msg})"}
    try:
        data     = await request.json()
        patients = data.get("patients", [])
        options  = data.get("options", {})
        show_logo = bool(options.get("show_logo", True))
        formats   = options.get("formats", ["pdf"])
        template  = int(options.get("template", 1) or 1)
        output_folder = str(options.get("output_folder", "") or "").strip()

        def _gen_one(pat):
            p_info   = _norm_patient(dict(pat))
            z_scores = {k: _safe_float(v) for k, v in pat.items()
                        if k.startswith("chr")}
            base = _nipt_base_filename(p_info.get("name", ""), show_logo, template)
            out  = {}
            if "pdf" in formats:
                fn = base + ".pdf"
                fp = os.path.join(NIPT_REPORT_DIR, fn)
                NIPTReportTemplate(fp, template=template).generate(p_info, z_scores, with_logo=show_logo)
                out["pdf"] = {"file": fn, "url": f"/reports-nipt/{fn}"}
            if "docx" in formats:
                fn = base + ".docx"
                fp = os.path.join(NIPT_REPORT_DIR, fn)
                NIPTDocxGenerator(fp, template=template).generate(p_info, z_scores, with_logo=show_logo)
                out["docx"] = {"file": fn, "url": f"/reports-nipt/{fn}"}
            if output_folder and os.path.isdir(output_folder):
                import shutil
                for info in out.values():
                    shutil.copy2(os.path.join(NIPT_REPORT_DIR, info["file"]),
                                 os.path.join(output_folder, info["file"]))
            return {"name": p_info.get("name", ""), "results": out}

        import concurrent.futures
        loop    = asyncio.get_event_loop()
        results = []
        errors  = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {loop.run_in_executor(pool, _gen_one, pat): pat for pat in patients}
            for fut in asyncio.as_completed(futs):
                try:
                    results.append(await fut)
                except Exception as e:
                    errors.append(str(e))

        saved_to = output_folder if (output_folder and os.path.isdir(output_folder)) else None
        return {"status": "success", "results": results, "errors": errors, "saved_to": saved_to}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}



@app.post("/nipt/parse-excel")
async def nipt_parse_excel(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        xls = pd.ExcelFile(io.BytesIO(contents))
        sname = "Sheet1" if "Sheet1" in xls.sheet_names else xls.sheet_names[0]
        df = pd.read_excel(xls, sname)
        df.columns = [str(c).strip() for c in df.columns]

        if "QC" in df.columns:
            df = df[df["QC"].astype(str).str.strip(
            ).str.lower() == "pass"].reset_index(drop=True)

        if "Sheet2" in xls.sheet_names:
            df_z = pd.read_excel(xls, "Sheet2")
            df_z.columns = [str(c).strip() for c in df_z.columns]
            col_rename = {}
            for col in df_z.columns:
                norm = str(col).strip().lower().replace(
                    ' ', '').replace('_', '').replace('-', '')
                for i in range(1, 23):
                    if norm in (f"chr{i}", f"chromosome{i}", f"chrom{i}"):
                        col_rename[col] = f"chr{i}"
                        break
                else:
                    if norm in ('chrx', 'chromosomex', 'chromx'):
                        col_rename[col] = 'chrX'
                    elif norm in ('fetaldna', 'fetalfraction', 'fetaldnafraction',
                                  'fetaldna%', 'fetalfraction%', 'ff'):
                        col_rename[col] = 'Fetal DNA'
            if col_rename:
                df_z = df_z.rename(columns=col_rename)

            id1 = next(
                (c for c in ["Sample ID", "Sample Name"] if c in df.columns),   None)
            id2 = next(
                (c for c in ["Sample ID", "Sample"] if c in df_z.columns), None)
            if id1 and id2:
                df[id1] = df[id1].apply(_norm_id)
                df_z[id2] = df_z[id2].apply(_norm_id)
                df = pd.merge(df, df_z, left_on=id1, right_on=id2,
                              how="left").reset_index(drop=True)

        raw = df.to_dict("records")
        patients = []
        for row in raw:
            ff = _safe_float(row.get("Fetal DNA", row.get("FF", 0)))
            ff_pct = ff * 100 if ff < 1 else ff

            def _s(v):
                if v is None:
                    return ""
                try:
                    if pd.isna(v):
                        return ""
                except:
                    pass
                s = str(v).replace(" 00:00:00", "").split(" /")[0].strip()
                return "" if s.lower() in ("nan", "nat", "none", "null") else s

            p = {
                "name":            _title_case_words(_s(row.get("Patient Name", row.get("Sample Name", "")))),
                "pin":             _s(row.get("PIN", row.get("Sample Name", ""))),
                "dob":             _s(row.get("Date of Birth", row.get("DOB", row.get("Date of birth/Age", "")))),
                "age":             _s(row.get("Age", "")),
                "ga":              _s(row.get("Gestational Age", "")),
                "sample_id":       _s(row.get("Sample ID", row.get("Sample Name", ""))),
                "collection_date": _s(row.get("Collection date", row.get("Col Date", ""))),
                "received_date":   _s(row.get("Received date", row.get("Rec Date", ""))),
                "preg_status":     _s(row.get("Pregnancy status", row.get("Status", ""))),
                "preg_type":       _s(row.get("Pregnancy type", "")),
                "clinician":       _title_case_words(_s(row.get("Referring Clinician", row.get("Ref Doctor", "")))),
                "clinician_qual":  _s(row.get("Qualification", row.get("Clinician Qualification", ""))),
                "hospital":        _fmt_hospital(_s(row.get("Hospital", ""))),
                "indication":      _s(row.get("Indication", "")),
                "specimen":        _s(row.get("Specimen", "")),
                "ff":              str(ff_pct),
            }
            for i in range(1, 23):
                val = _safe_float(row.get(f"chr{i}", 0))
                p[f"chr{i}"] = f"{math.trunc(val * 100) / 100:.2f}"
            p["chrX"] = f"{math.trunc(_safe_float(row.get('chrX', 0)) * 100) / 100:.2f}"
            patients.append(p)

        return {"patients": patients, "count": len(patients)}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e), "patients": []}



@app.post("/nipt/compare-pdf")
async def nipt_compare_pdf(manual: UploadFile = File(...), automated: UploadFile = File(...)):
    def extract(data, fname):
        if fname.lower().endswith(".pdf"):
            try:
                pages, lines = [], []
                with pdfplumber.open(io.BytesIO(data)) as pdf:
                    for pg in pdf.pages:
                        t = pg.extract_text() or ""
                        pages.append(_norm(t))
                        lines.extend([l.strip()
                                     for l in t.splitlines() if l.strip()])
                return pages, lines
            except Exception as e:
                return [], [f"[PDF error: {e}]"]
        elif fname.lower().endswith(".docx"):
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                lines = [p.text.strip()
                         for p in doc.paragraphs if p.text.strip()]
                return [], lines
            except Exception as e:
                return [], [f"[DOCX error: {e}]"]
        return [], ["[Unsupported format]"]

    mb, ab = await manual.read(), await automated.read()
    mp, ml = extract(mb, manual.filename)
    ap, al = extract(ab, automated.filename)
    d = difflib.HtmlDiff(wrapcolumn=80)
    html = d.make_table(ml, al,
                        fromdesc=f"Manual — {manual.filename}",
                        todesc=f"Automated — {automated.filename}",
                        context=True, numlines=3)
    changes = [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in
               difflib.SequenceMatcher(None, ml, al).get_opcodes() if t != "equal"]
    total_pages = max(len(mp), len(ap)) if mp or ap else 1
    return {
        "html_diff": html,
        "total_changes": len(changes),
        "match": len(changes) == 0,
        "total_pages": total_pages,
        "manual_file": manual.filename,
        "auto_file": automated.filename
    }



@app.post("/nipt/compare-dir")
async def nipt_compare_dir(request: Request):
    try:
        body = await request.json()
        m_dir = body.get("manual_dir", "")
        a_dir = body.get("auto_dir", "")
        if not os.path.isdir(m_dir) or not os.path.isdir(a_dir):
            return {"error": "One or both directories do not exist on the server"}
        mf = {f for f in os.listdir(m_dir) if f.lower().endswith(".pdf")}
        af = {f for f in os.listdir(a_dir) if f.lower().endswith(".pdf")}
        only_m = sorted(mf - af)
        only_a = sorted(af - mf)
        matched = sorted(mf & af)
        rows = [
            f"<h2 style='color:#1F497D'>Directory Comparison Report</h2>"
            f"<p><b>Manual:</b> {m_dir}<br><b>Automated:</b> {a_dir}</p>"
            f"<p>Total: {len(mf | af)} files | Matched: {len(matched)} | "
            f"Manual only: {len(only_m)} | Auto only: {len(only_a)}</p><hr>"
        ]
        if only_m:
            rows.append("<h3 style='color:#d97706'>Only in Manual:</h3><ul>" +
                        "".join(f"<li>{f}</li>" for f in only_m) + "</ul>")
        if only_a:
            rows.append("<h3 style='color:#7c3aed'>Only in Automated:</h3><ul>" +
                        "".join(f"<li>{f}</li>" for f in only_a) + "</ul>")
        if matched:
            rows.append(f"<h3 style='color:#16a34a'>Matched Pairs ({len(matched)}):</h3><ul>" +
                        "".join(f"<li><b>{f}</b> — matched by name</li>" for f in matched) + "</ul>")
        return {"html": "".join(rows)}
    except Exception as e:
        return {"error": str(e)}



@app.get("/nipt/storage/list")
async def nipt_storage_list():
    try:
        files = sorted([f for f in os.listdir(NIPT_REPORT_DIR)
                       if not f.startswith(".")], reverse=True)
        return {"items": [{"name": f, "url": f"/reports-nipt/{f}"} for f in files]}
    except Exception as exc:
        raise HTTPException(500, str(exc))


try:
    from karyotype_api import register_karyotype_routes
    register_karyotype_routes(app)
    print("[KARYOTYPE] routes loaded")
except Exception as _karyo_err:
    print(f"[KARYOTYPE] routes not loaded: {_karyo_err}")

if _cytogenetics_ok:
    app.include_router(cytogenetics_router)
    print("[Cytogenetics] routes loaded")

if _hla_ok:
    app.include_router(hla_router)
    _hla_fonts_dir = os.path.join(BASE_DIR, "assets", "hla", "fonts")
    if os.path.isdir(_hla_fonts_dir):
        app.mount("/hla-fonts", StaticFiles(directory=_hla_fonts_dir), name="hla-fonts")
    print("[HLA] routes loaded")

if _access_ok:
    app.include_router(access_router)
    print("[Access] routes loaded" + ("" if _mysql_enabled else " (MySQL not configured yet)"))


@app.get("/hla")
@app.get("/hla.html")
def hla_page():
    p = os.path.join(FRONTEND_DIR, "hla.html")
    if os.path.exists(p):
        return FileResponse(p, media_type="text/html",
                            headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    raise HTTPException(404, "hla.html not found")


@app.get("/hla.js")
def hla_js():
    p = os.path.join(FRONTEND_DIR, "hla.js")
    if os.path.exists(p):
        return FileResponse(p, media_type="application/javascript",
                            headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    raise HTTPException(404, "hla.js not found")

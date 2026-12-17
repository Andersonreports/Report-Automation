"""CMC Cytogenetics report tool, ported into this app as its own report type.

Mirrors the standalone tool's Flask routes (upload-variants / defaults / preview /
export) as a FastAPI router under /cytogenetics, reusing cytogenetics_core/ unchanged.
"""
import os
import shutil
import tempfile
import threading
import traceback

from fastapi import APIRouter, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse

from cytogenetics_core import variants as vr
from cytogenetics_core.models import ReportData, today_str
from cytogenetics_core.pdf import docx_to_pdf, pdf_pages_png
from cytogenetics_core.renderer import (
    MITO_DEFAULT, NO_VARIANT_SUMMARY, default_texts, file_stem, render_docx,
)
from cytogenetics_core.renderer import kind as variant_kind

router = APIRouter(prefix="/cytogenetics", tags=["cytogenetics"])

CLASSES = ["Pathogenic", "Likely Pathogenic", "Variant of Uncertain Significance",
           "Pathogenic (carrier state)", "Drug response", "Likely Benign", "Benign"]


def _later_rmtree(path: str, delay: int = 60) -> None:
    threading.Timer(delay, lambda: shutil.rmtree(path, ignore_errors=True)).start()


def _error(e: Exception, status: int = 500):
    traceback.print_exc()
    return JSONResponse({"error": str(e)}, status_code=status)


@router.get("/api/init")
async def api_init():
    return {
        "today": today_str(), "classes": CLASSES,
        "mito_default": MITO_DEFAULT, "no_variant_summary": NO_VARIANT_SUMMARY,
    }


@router.post("/api/upload-variants")
async def api_upload_variants(file: UploadFile = File(...)):
    tmp = tempfile.mkdtemp(prefix="cyto_xlsx_")
    try:
        path = os.path.join(tmp, "variants.xlsx")
        with open(path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        found = vr.read_variants(path)
    except vr.VariantError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:  # noqa: BLE001 - shown to the user
        return _error(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for v in found:     # the boxes the form edits, starting from the Excel's values
        v["genomic_position"] = vr.genomic_text(v)
        v["class_options"] = vr.classification_options(v)
        v["consequence_default"] = ("" if vr.sequence_ontology(v) == "-"
                                    else f"{vr.sequence_ontology(v)} Variant")
        v["region_default"] = vr.region(v)
        v["omim_phenotype"] = ""    # the description is typed by the user, not pre-filled
        v["finding"] = "secondary" if vr.is_secondary(v) else ""
        v["kind"] = "" if variant_kind(v) == "snv" else variant_kind(v)
        v.setdefault("gene_name", "")
        v.setdefault("hgnc", "")
        v.setdefault("consequence", "")
    return {"variants": found}


@router.post("/api/defaults")
async def api_defaults(body: dict):
    try:
        return default_texts(ReportData.from_dict((body or {}).get("data", {})))
    except Exception as e:  # noqa: BLE001
        return _error(e)


@router.post("/api/preview")
async def api_preview(body: dict):
    body = body or {}
    tmp = tempfile.mkdtemp(prefix="cyto_preview_")
    try:
        data = ReportData.from_dict(body.get("data", {}))
        docx = render_docx(data, os.path.join(tmp, "preview.docx"))
        pdf = docx_to_pdf(docx, tmp)
        width = max(400, min(int(body.get("width") or 900), 1600))
        return {"pages": pdf_pages_png(pdf, width)}
    except Exception as e:  # noqa: BLE001 - shown in the preview panel
        return _error(e)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@router.post("/api/export")
async def api_export(body: dict):
    body = body or {}
    kind = body.get("kind", "docx")
    tmp = tempfile.mkdtemp(prefix="cyto_export_")
    try:
        data = ReportData.from_dict(body.get("data", {}))
        stem = file_stem(data)
        docx = render_docx(data, os.path.join(tmp, stem + ".docx"))
        if kind == "pdf":
            path, mime = docx_to_pdf(docx, tmp), "application/pdf"
        else:
            path = docx
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        _later_rmtree(tmp)
        return FileResponse(path, media_type=mime, filename=os.path.basename(path))
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(tmp, ignore_errors=True)
        return _error(e)

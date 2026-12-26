# -*- coding: utf-8 -*-
"""
Easy Go - PDF processing engine (PyMuPDF / fitz)
Pipeline (same order as the reference program behaviour):
  1) pick pages  (per-file custom range, else all pages)
  2) batch page deletion (global files only, '#' = last page)
  3) empty-file check  -> warning
  4) scaling
  5) page numbering
  6) compression on save
  7) optional merge
"""
import os
import re
import shutil
import subprocess

try:
    import pymupdf as fitz
except ImportError:
    import fitz  # PyMuPDF (قديم)


# ---------------------------------------------------------------- page spec
def parse_page_spec(spec: str, total_pages: int) -> list[int]:
    """
    Parse a page specification into a sorted list of 0-based page indexes.

    Examples (total_pages=20):
        "1-15"  -> [0..14]
        "5"     -> [4]
        "1,#"   -> [0, 19]          (# = last page)
        "2,4-6" -> [1, 3, 4, 5]
        ""      -> all pages
    Out-of-range numbers are ignored safely.
    """
    if total_pages <= 0:
        return []
    spec = (spec or "").strip()
    if not spec:
        return list(range(total_pages))

    def to_page(token: str):
        token = token.strip()
        if token == "#":
            return total_pages  # 1-based last page
        if token.isdigit():
            return int(token)
        return None

    pages = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = to_page(a_s), to_page(b_s)
            if a is None or b is None:
                continue
            lo, hi = min(a, b), max(a, b)
            for p in range(lo, hi + 1):
                if 1 <= p <= total_pages:
                    pages.add(p - 1)
        else:
            p = to_page(part)
            if p is not None and 1 <= p <= total_pages:
                pages.add(p - 1)
    return sorted(pages)


def page_count_of(pdf_path: str) -> int:
    try:
        with fitz.open(pdf_path) as doc:
            return doc.page_count
    except Exception:
        return 0


# ---------------------------------------------------------------- conversion
def convert_to_pdf(src: str, out_dir: str) -> str:
    """
    Convert Word/PowerPoint/images to PDF using LibreOffice (headless) if available.
    PDFs are returned unchanged. Raises RuntimeError with an Arabic message on failure.
    """
    ext = os.path.splitext(src)[1].lower()
    if ext == ".pdf":
        return src
    if ext not in {".doc", ".docx", ".ppt", ".pptx", ".odt", ".odp", ".rtf",
                   ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}:
        raise RuntimeError(f"صيغة غير مدعومة: {ext}")

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    # common Windows install path
    if not soffice:
        cand = r"C:\Program Files\LibreOffice\program\soffice.exe"
        if os.path.exists(cand):
            soffice = cand
    if not soffice:
        raise RuntimeError(
            "لتحويل ملفات Word/PowerPoint نحتاج برنامج LibreOffice المجاني. "
            "ثبّته من libreoffice.org أو حوّل الملف إلى PDF يدوياً."
        )
    os.makedirs(out_dir, exist_ok=True)
    r = subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", out_dir, src],
        capture_output=True, text=True, timeout=300,
    )
    base = os.path.splitext(os.path.basename(src))[0] + ".pdf"
    out = os.path.join(out_dir, base)
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(f"فشل تحويل الملف: {os.path.basename(src)}")
    return out


# ---------------------------------------------------------------- processing
def process_one(pdf_path: str, out_path: str, *,
                pages_spec: str = "",
                delete_spec: str = "",
                is_custom: bool = False,
                scale: int = 100,
                numbering: bool = False,
                compress: str = "none") -> dict:
    """
    Process a single PDF -> out_path.
    Returns dict(pages=N) ; raises ValueError('EMPTY') if result has no pages.
    """
    with fitz.open(pdf_path) as src:
        total = src.page_count
        keep = parse_page_spec(pages_spec, total)

        # batch deletion applies only to non-custom files (reference behaviour)
        if delete_spec and not is_custom:
            to_delete_1based = {p + 1 for p in parse_page_spec(delete_spec, total)}
            keep = [p for p in keep if (p + 1) not in to_delete_1based]

        if not keep:
            raise ValueError("EMPTY")

        out = fitz.open()
        if scale == 100:
            for p in keep:
                out.insert_pdf(src, from_page=p, to_page=p)
        else:
            factor = scale / 100.0
            for p in keep:
                page = src[p]
                rect = page.rect
                new_page = out.new_page(width=rect.width, height=rect.height)
                w, h = rect.width * factor, rect.height * factor
                x0 = (rect.width - w) / 2
                y0 = (rect.height - h) / 2
                new_page.show_pdf_page(fitz.Rect(x0, y0, x0 + w, y0 + h), src, p)

        if numbering:
            for i, page in enumerate(out, start=1):
                r = page.rect
                label = str(i)
                tw = fitz.get_text_length(label, fontsize=11)
                page.insert_text(
                    fitz.Point((r.width - tw) / 2, r.height - 18),
                    label, fontsize=11, color=(0, 0, 0),
                )

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        save_kw = dict(garbage=4, deflate=True, deflate_images=True)
        if compress == "advanced":
            save_kw.update(clean=True)
        out.save(out_path, **save_kw)
        n = out.page_count
        out.close()
        return {"pages": n, "source_pages": total}


def merge_pdfs(pdf_paths: list[str], out_path: str) -> str:
    merged = fitz.open()
    for p in pdf_paths:
        with fitz.open(p) as d:
            merged.insert_pdf(d)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    merged.save(out_path, garbage=4, deflate=True)
    merged.close()
    return out_path


def sheets_for(total_printed_pages: int, duplex: bool, nup: int = 1) -> int:
    """Sheets = ceil(pages / (nup * (2 if duplex else 1)))"""
    per_sheet = max(1, nup) * (2 if duplex else 1)
    return -(-total_printed_pages // per_sheet)

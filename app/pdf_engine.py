# -*- coding: utf-8 -*-
"""
Easy Go - PDF processing engine (PyMuPDF)
Pipeline:
  1) pick pages  (per-file custom range, else all pages)
  2) batch page deletion (global files only, '#' = last page)
  3) empty-file check  -> warning
  4) scaling
  5) page numbering
  6) compression on save
  7) optional merge

Conversion to PDF:
  - PDF      : as-is
  - Images   : built-in (Pillow/PyMuPDF) - no external tool needed
  - Word/PPT : Microsoft Office COM if available, else LibreOffice if available,
               else a clear Arabic error. (LibreOffice is ~700MB and cannot be
               bundled inside the EXE reasonably; Office is already on most PCs.)
"""
import os
import shutil
import subprocess
import sys

try:
    import pymupdf as fitz
except ImportError:
    import fitz  # PyMuPDF (قديم)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".gif", ".webp"}
OFFICE_EXTS = {".doc", ".docx", ".ppt", ".pptx", ".odt", ".odp", ".rtf", ".xls", ".xlsx"}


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
    Arabic comma (،) is accepted as separator. Out-of-range numbers ignored.
    A reversed range like "15-1" is accepted and treated as "1-15".
    """
    if total_pages <= 0:
        return []
    spec = (spec or "").strip().replace("،", ",").replace(" ", "")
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


def validate_page_spec(spec: str, total_pages: int) -> list[str]:
    """Return Arabic warnings for an invalid/empty/out-of-range spec (no side effects)."""
    warns = []
    if not (spec or "").strip():
        return warns
    parsed = parse_page_spec(spec, total_pages)
    if not parsed:
        warns.append(f"نطاق الصفحات «{spec}» لا يحتوي أي صفحة صالحة من 1 إلى {total_pages}.")
    return warns


def needs_password(pdf_path: str) -> bool:
    try:
        with fitz.open(pdf_path) as doc:
            return bool(doc.needs_pass)
    except Exception:
        return False


def page_count_of(pdf_path: str) -> int:
    try:
        with fitz.open(pdf_path) as doc:
            if doc.needs_pass:
                return 0
            return doc.page_count
    except Exception:
        return 0


# ---------------------------------------------------------------- conversion
def _bundled_sumatra_dir() -> str:
    """Folder bundled next to / inside the EXE (PyInstaller _MEIPASS or exe dir)."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable))
    return base


def _image_to_pdf(src: str, out_dir: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(src))[0] + ".pdf"
    out = os.path.join(out_dir, base)
    doc = fitz.open()
    # PyMuPDF can open images directly; build one PDF page sized to each image.
    try:
        img_doc = fitz.open(src)
    except Exception as e:
        raise RuntimeError(f"تعذر تحويل الصورة: {os.path.basename(src)} ({e})")
    for i in range(img_doc.page_count):
        page = img_doc[i]
        pix = page.get_pixmap()
        # page size in points ~ pixels at 72dpi keeps A4-ish proportions sane
        rect = fitz.Rect(0, 0, pix.width, pix.height)
        new_page = doc.new_page(width=rect.width, height=rect.height)
        new_page.insert_image(rect, pixmap=pix)
    img_doc.close()
    doc.save(out, garbage=4, deflate=True)
    doc.close()
    return out


def _convert_with_libreoffice(src: str, out_dir: str) -> str | None:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        for cand in (r"C:\Program Files\LibreOffice\program\soffice.exe",
                     r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"):
            if os.path.exists(cand):
                soffice = cand
                break
    if not soffice:
        return None
    os.makedirs(out_dir, exist_ok=True)
    try:
        r = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", out_dir, src],
            capture_output=True, text=True, timeout=300,
        )
    except Exception:
        return None
    base = os.path.splitext(os.path.basename(src))[0] + ".pdf"
    out = os.path.join(out_dir, base)
    if r.returncode == 0 and os.path.exists(out):
        return out
    return None


def _convert_with_office_com(src: str, out_dir: str) -> str | None:
    """Word/PowerPoint -> PDF via Microsoft Office COM automation (Windows only)."""
    if not sys.platform.startswith("win"):
        return None
    ext = os.path.splitext(src)[1].lower()
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(src))[0] + ".pdf"
    out = os.path.join(out_dir, base)
    try:
        import win32com.client  # type: ignore
    except Exception:
        return None
    app = None
    try:
        if ext in (".doc", ".docx", ".rtf", ".odt"):
            app = win32com.client.DispatchEx("Word.Application")
            app.Visible = False
            doc = app.Documents.Open(os.path.abspath(src), ReadOnly=True)
            doc.SaveAs(os.path.abspath(out), FileFormat=17)  # 17 = wdFormatPDF
            doc.Close(False)
        elif ext in (".ppt", ".pptx", ".odp"):
            app = win32com.client.DispatchEx("PowerPoint.Application")
            pres = app.Presentations.Open(os.path.abspath(src), ReadOnly=True, WithWindow=False)
            pres.SaveAs(os.path.abspath(out), 32)  # 32 = ppSaveAsPDF
            pres.Close()
        elif ext in (".xls", ".xlsx"):
            app = win32com.client.DispatchEx("Excel.Application")
            app.Visible = False
            app.DisplayAlerts = False
            wb = app.Workbooks.Open(os.path.abspath(src), ReadOnly=True)
            wb.ExportAsFixedFormat(0, os.path.abspath(out))  # 0 = xlTypePDF
            wb.Close(False)
        else:
            return None
    except Exception:
        return None
    finally:
        try:
            if app is not None:
                app.Quit()
        except Exception:
            pass
    return out if os.path.exists(out) else None


def convert_to_pdf(src: str, out_dir: str) -> str:
    """
    Convert any supported file to PDF.
    PDF as-is; images built-in; Office docs via Office COM then LibreOffice.
    Raises RuntimeError with an Arabic message on failure.
    """
    ext = os.path.splitext(src)[1].lower()
    if ext == ".pdf":
        return src
    if ext in IMAGE_EXTS:
        return _image_to_pdf(src, out_dir)
    if ext in OFFICE_EXTS:
        out = _convert_with_office_com(src, out_dir)
        if out:
            return out
        out = _convert_with_libreoffice(src, out_dir)
        if out:
            return out
        raise RuntimeError(
            f"تعذر تحويل الملف «{os.path.basename(src)}» إلى PDF. "
            "ثبّت Microsoft Office أو LibreOffice المجاني على الجهاز، أو حوّل الملف إلى PDF يدوياً."
        )
    raise RuntimeError(f"صيغة غير مدعومة: {ext} — الصيغ المدعومة: PDF, Word, PowerPoint, Excel, صور")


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
    Scale is clamped to 10..400 to avoid absurd output sizes.
    """
    scale = max(10, min(400, int(scale) if scale else 100))
    if needs_password(pdf_path):
        raise RuntimeError("الملف مقفل بكلمة مرور، فك القفل الأول ثم جرّب تاني.")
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
        tmp_path = out_path + ".tmp.pdf"
        out.save(tmp_path, **save_kw)
        n = out.page_count
        out.close()
        os.replace(tmp_path, out_path)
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

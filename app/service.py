# -*- coding: utf-8 -*-
"""Easy Go - orchestration service: load -> process -> distribute -> print -> report
Fixes vs v1:
  - processed/converted output names are made unique (index prefix) so two files
    with the same name from different folders never overwrite each other.
  - per-file page specs are validated with an Arabic warning before processing.
  - parallel sending is capped (max 8 workers) but printer count is unlimited.
"""
import os
from concurrent.futures import ThreadPoolExecutor

from app import pdf_engine, printer as printer_mod
from app.distributor import build_jobs
from app.models import GlobalSettings, ProcessResult

MAX_WORKERS = 8

def _L(settings, ar, en):
    return en if getattr(settings, "language", "ar") == "en" else ar


def _safe_name(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._- " else "_" for c in name).strip() or "file"


def run_job(files, settings: GlobalSettings, printers: list[str],
            mode: str = "files", work_dir: str = "output",
            dry_run: bool = False, log=None) -> ProcessResult:
    log = log or (lambda m: None)
    res = ProcessResult()
    converted_dir = os.path.join(work_dir, "converted")
    processed_dir = os.path.join(work_dir, "processed")
    os.makedirs(work_dir, exist_ok=True)

    processed = []

    for idx, f in enumerate(files, start=1):
        name = f.name or os.path.basename(f.path)
        try:
            # 1) conversion
            if settings.save_converted or os.path.splitext(f.path)[1].lower() != ".pdf":
                pdf_path = pdf_engine.convert_to_pdf(f.path, converted_dir)
            else:
                pdf_path = f.path
            f.pdf_path = pdf_path
            total = pdf_engine.page_count_of(pdf_path)
            f.page_count = total
            if total == 0:
                res.errors.append(_L(settings, f"تعذر فتح الملف: {name}", f"Could not open file: {name}"))
                continue

            # validate custom page spec early with a clear Arabic warning
            if f.has_custom and f.custom_pages:
                for w in pdf_engine.validate_page_spec(f.custom_pages, total):
                    res.warnings.append(f"الملف «{name}»: {w}")

            # 2) processing - unique output name (index prefix prevents collisions)
            safe = _safe_name(os.path.splitext(name)[0])
            out_path = os.path.join(processed_dir, f"{idx:03d}_{safe}_processed.pdf")
            info = pdf_engine.process_one(
                pdf_path, out_path,
                pages_spec=f.effective_pages_spec,
                delete_spec=settings.delete_pages_spec,
                is_custom=f.has_custom,
                scale=settings.scale,
                numbering=settings.numbering,
                compress=settings.compress,
            )
            copies = f.effective_copies(settings.copies)
            processed.append({
                "name": name, "pdf_path": out_path,
                "copies": copies, "pages": info["pages"],
                "source_pages": total,
            })
            res.ok_files.append(f)
            res.total_original_pages += info["pages"]
            log(_L(settings, f"تم تجهيز: {name} ({info['pages']} صفحة × {copies} نسخة)", f"Prepared: {name} ({info['pages']} page(s) × {copies} cop(y/ies))"))
        except ValueError as e:
            if str(e) == "EMPTY":
                if getattr(settings, "language", "ar") == "en":
                    res.warnings.append(
                        f"Warning: \u201c{name}\u201d is empty after applying page deletion/range settings — skipped. "
                        f"Please review the delete-pages or page-range settings for this file."
                    )
                else:
                    res.warnings.append(
                        f"تحذير: الملف «{name}» أصبح فارغاً بعد إعدادات الحذف/الصفحات — تم تخطيه. "
                        f"راجع إعدادات حذف الصفحات أو نطاق الصفحات لهذا الملف."
                    )
                log(_L(settings, f"تحذير: {name} فارغ — تم تخطيه", f"Warning: {name} is empty — skipped"))
            else:
                res.errors.append(_L(settings, f"خطأ في الملف «{name}»: {e}", f"Error in file \u201c{name}\u201d: {e}"))
        except Exception as e:
            res.errors.append(_L(settings, f"خطأ في الملف «{name}»: {e}", f"Error in file \u201c{name}\u201d: {e}"))

    if not processed:
        res.errors.append(_L(settings, "لا توجد ملفات صالحة للطباعة.", "No printable files."))
        return res

    # 3) merge (optional)
    if settings.merge_all and len(processed) > 1:
        merged_path = os.path.join(processed_dir, "merged_all.pdf")
        pdf_engine.merge_pdfs([p["pdf_path"] for p in processed], merged_path)
        res.merged_path = merged_path
        log(_L(settings, f"تم دمج كل الملفات في: {merged_path}", f"All files merged into: {merged_path}"))

    # 4) distribution - unlimited printer count (Windows spooler queues them)
    if not printers:
        printers = ["(لم تُختر طابعة — وضع تجريبي)"]
    jobs = build_jobs(processed, printers, mode)

    # 5) totals
    res.total_printed_pages = sum(j.page_count * j.copies for j in jobs)
    res.total_sheets = pdf_engine.sheets_for(res.total_printed_pages, settings.duplex, nup=1)

    # 6) sending (parallel, capped workers; dry-run just logs)
    if dry_run:
        for j in jobs:
            msg = printer_mod.print_job(
                j.pdf_path, j.printer, j.copies,
                duplex=settings.duplex, flip=settings.duplex_flip,
                paper=settings.paper, grayscale=settings.grayscale,
                orientation=settings.orientation, scale=settings.scale,
                dry_run=True, language=getattr(settings, 'language', 'ar'),
            )
            log(msg)
    else:
        def _send(j):
            return printer_mod.print_job(
                j.pdf_path, j.printer, j.copies,
                duplex=settings.duplex, flip=settings.duplex_flip,
                paper=settings.paper, grayscale=settings.grayscale,
                orientation=settings.orientation, scale=settings.scale,
                dry_run=False, language=getattr(settings, 'language', 'ar'),
            )
        with ThreadPoolExecutor(max_workers=max(1, min(MAX_WORKERS, len(jobs)))) as ex:
            futs = [(j, ex.submit(_send, j)) for j in jobs]
            for j, fut in futs:
                try:
                    log(f"«{j.source_name}» ← {fut.result()}")
                except Exception as e:
                    res.errors.append(_L(settings, f"فشل إرسال «{j.source_name}» إلى «{j.printer}»: {e}", f"Failed to send \u201c{j.source_name}\u201d to \u201c{j.printer}\u201d: {e}"))

    return res


def report_text(res: ProcessResult, printers: list[str], settings: GlobalSettings) -> str:
    used = len([p for p in printers if not p.startswith("(")]) or len(printers)
    if getattr(settings, "language", "ar") == "en":
        lines = [
            "Job completed successfully" if not res.errors else "Job completed with warnings",
            "-" * 28,
            f"Printers used: {used}",
            f"Files processed: {len(res.ok_files)}",
            f"Pages after preprocessing: {res.total_original_pages}",
            f"Total pages to print (incl. copies): {res.total_printed_pages}",
            f"Print mode: {'Two-sided (duplex)' if settings.duplex else 'Single-sided'}",
            f"Total sheets required: {res.total_sheets}",
        ]
        if res.merged_path:
            lines.append(f"Merged file: {res.merged_path}")
        if res.warnings:
            lines.append("\nWarnings:")
            lines += [f"• {w}" for w in res.warnings]
        if res.errors:
            lines.append("\nErrors:")
            lines += [f"• {e}" for e in res.errors]
        return "\n".join(lines)
    lines = [
        "تمت الطباعة بنجاح" if not res.errors else "انتهى التنفيذ مع ملاحظات",
        "—" * 28,
        f"عدد الطابعات المستخدمة: {used}",
        f"عدد الملفات المطبوعة: {len(res.ok_files)}",
        f"إجمالي الصفحات (بعد التجهيز): {res.total_original_pages}",
        f"إجمالي الصفحات المطبوعة (مع النسخ): {res.total_printed_pages}",
        f"نوع الطباعة: {'على الوجهين (وش وظهر)' if settings.duplex else 'على وجه واحد'}",
        f"إجمالي عدد الأوراق: {res.total_sheets}",
    ]
    if res.merged_path:
        lines.append(f"الملف المدمج: {res.merged_path}")
    if res.warnings:
        lines.append("\nتحذيرات:")
        lines += [f"• {w}" for w in res.warnings]
    if res.errors:
        lines.append("\nأخطاء:")
        lines += [f"• {e}" for e in res.errors]
    return "\n".join(lines)

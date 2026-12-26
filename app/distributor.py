# -*- coding: utf-8 -*-
"""Easy Go - job distribution across printers"""
from app.models import PrintJob


def split_copies(copies: int, n_printers: int) -> list[int]:
    """Split copies as evenly as possible. 100 over 2 -> [50, 50]; 10 over 3 -> [4,3,3]"""
    if n_printers <= 0:
        return []
    base, rem = divmod(max(copies, 0), n_printers)
    return [base + (1 if i < rem else 0) for i in range(n_printers)]


def distribute_files(processed: list[dict], printers: list[str]) -> list[PrintJob]:
    """
    Round-robin by FILE: each file goes whole (with all its copies) to one printer.
    processed items: dict(name, pdf_path, copies, pages)
    """
    jobs = []
    if not printers:
        return jobs
    for i, item in enumerate(processed):
        printer = printers[i % len(printers)]
        jobs.append(PrintJob(
            source_name=item["name"], pdf_path=item["pdf_path"],
            printer=printer, copies=item["copies"], page_count=item["pages"],
        ))
    return jobs


def distribute_copies(processed: list[dict], printers: list[str]) -> list[PrintJob]:
    """
    Split COPIES: every file's copies are spread across all printers.
    processed items: dict(name, pdf_path, copies, pages)
    """
    jobs = []
    if not printers:
        return jobs
    for item in processed:
        parts = split_copies(item["copies"], len(printers))
        for printer, c in zip(printers, parts):
            if c > 0:
                jobs.append(PrintJob(
                    source_name=item["name"], pdf_path=item["pdf_path"],
                    printer=printer, copies=c, page_count=item["pages"],
                ))
    return jobs


def build_jobs(processed: list[dict], printers: list[str], mode: str) -> list[PrintJob]:
    """mode: 'files' (default) | 'copies'"""
    if mode == "copies":
        return distribute_copies(processed, printers)
    return distribute_files(processed, printers)

# -*- coding: utf-8 -*-
"""Easy Go core tests - run: python -m pytest tests -q  (or plain python)"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import fitz

from app.pdf_engine import parse_page_spec, process_one, sheets_for
from app.distributor import split_copies, build_jobs
from app.models import FileItem, GlobalSettings
from app.service import run_job


def make_pdf(path, pages):
    doc = fitz.open()
    for i in range(pages):
        p = doc.new_page(width=595, height=842)
        p.insert_text((72, 72), f"Page {i+1}")
    doc.save(path)
    doc.close()


def test_parse():
    assert parse_page_spec("", 20) == list(range(20))
    assert parse_page_spec("1-15", 20) == list(range(15))
    assert parse_page_spec("5", 20) == [4]
    assert parse_page_spec("1,#", 20) == [0, 19]
    assert parse_page_spec("1,#", 39) == [0, 38]
    assert parse_page_spec("2,4-6", 20) == [1, 3, 4, 5]
    assert parse_page_spec("1-3,99", 10) == [0, 1, 2]
    print("parse_page_spec OK")


def test_process():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "a.pdf"); make_pdf(src, 20)
        out = os.path.join(d, "o.pdf")
        r = process_one(src, out, pages_spec="1-15")
        assert r["pages"] == 15
        # batch delete first+last on non-custom file of 20 -> 18
        r = process_one(src, out, delete_spec="1,#", is_custom=False)
        assert r["pages"] == 18
        # custom file ignores batch deletion
        r = process_one(src, out, pages_spec="1-15", delete_spec="1,#", is_custom=True)
        assert r["pages"] == 15
        # numbering + scale keep page count
        r = process_one(src, out, scale=90, numbering=True)
        assert r["pages"] == 20
        # empty file raises
        small = os.path.join(d, "s.pdf"); make_pdf(small, 2)
        try:
            process_one(small, out, delete_spec="1,#")
            raise AssertionError("expected EMPTY")
        except ValueError as e:
            assert str(e) == "EMPTY"
        print("process_one OK")


def test_sheets():
    assert sheets_for(224, duplex=True) == 112
    assert sheets_for(110, duplex=False) == 110
    assert sheets_for(192, duplex=True) == 96
    print("sheets_for OK")


def test_distribute():
    assert split_copies(100, 2) == [50, 50]
    assert split_copies(10, 3) == [4, 3, 3]
    items = [{"name": f"f{i}", "pdf_path": "x.pdf", "copies": 3 if i == 0 else 1, "pages": 10}
             for i in range(10)]
    jobs = build_jobs(items, ["P1", "P2"], "files")
    assert len(jobs) == 10
    assert sum(1 for j in jobs if j.printer == "P1") == 5
    assert sum(1 for j in jobs if j.printer == "P2") == 5
    assert jobs[0].copies == 3  # whole file, copies not split
    jobs2 = build_jobs(items[:1], ["P1", "P2"], "copies")
    assert [j.copies for j in jobs2] == [2, 1]  # 3 copies split 2+1
    print("distribution OK")


def test_service_dryrun():
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, n in enumerate([19, 39, 2]):
            p = os.path.join(d, f"f{i}.pdf"); make_pdf(p, n); paths.append(p)
        files = [FileItem(path=p, name=os.path.basename(p)) for p in paths]
        files[0].has_custom = True; files[0].custom_pages = "1-15"; files[0].custom_copies = 3
        settings = GlobalSettings(copies=1, duplex=True, scale=90, numbering=True,
                                  delete_pages_spec="1")
        logs = []
        res = run_job(files, settings, ["PrinterA", "PrinterB"], mode="files",
                      work_dir=os.path.join(d, "out"), dry_run=True, log=logs.append)
        assert len(res.ok_files) == 3, res.errors
        assert not res.errors, res.errors
        # file0 custom 15pp x3 =45 ; file1 39-1=38 x1 ; file2 2-1=1 x1  -> printed 84, sheets 42
        assert res.total_printed_pages == 84, res.total_printed_pages
        assert res.total_sheets == 42, res.total_sheets
        print("service dry-run OK ->", res.total_printed_pages, res.total_sheets)


if __name__ == "__main__":
    test_parse(); test_process(); test_sheets(); test_distribute(); test_service_dryrun()
    print("\nALL TESTS PASSED")

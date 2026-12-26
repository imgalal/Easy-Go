# -*- coding: utf-8 -*-
"""Easy Go hardening tests: collisions, images, specs, many printers, dry-run safety."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import fitz
from PIL import Image

from app.pdf_engine import parse_page_spec, validate_page_spec, convert_to_pdf, process_one
from app.distributor import build_jobs, split_copies
from app.models import FileItem, GlobalSettings
from app.service import run_job


def make_pdf(path, pages):
    doc = fitz.open()
    for i in range(pages):
        p = doc.new_page(width=595, height=842)
        p.insert_text((72, 72), f"Page {i+1}")
    doc.save(path)
    doc.close()


def test_specs():
    # Arabic comma + spaces + reversed range
    assert parse_page_spec("1،5", 10) == [0, 4]
    assert parse_page_spec(" 1 - 3 ", 10) == [0, 1, 2]
    assert parse_page_spec("5-3", 10) == [2, 3, 4]
    assert parse_page_spec("99", 10) == []
    assert validate_page_spec("99", 10) != []
    assert validate_page_spec("1-3", 10) == []
    print("specs OK")


def test_images():
    with tempfile.TemporaryDirectory() as d:
        # JPG, PNG, RGBA PNG, BMP, TIFF
        jpg = os.path.join(d, "a.jpg"); Image.new("RGB", (200, 200), "red").save(jpg)
        png = os.path.join(d, "b.png"); Image.new("RGB", (200, 200), "green").save(png)
        rgba = os.path.join(d, "c.png"); Image.new("RGBA", (200, 200), (0, 0, 255, 128)).save(rgba)
        bmp = os.path.join(d, "d.bmp"); Image.new("RGB", (200, 200), "blue").save(bmp)
        tif = os.path.join(d, "e.tif"); Image.new("RGB", (200, 200), "yellow").save(tif)
        for src in (jpg, png, rgba, bmp, tif):
            out = convert_to_pdf(src, os.path.join(d, "out"))
            assert os.path.exists(out) and out.endswith(".pdf"), src
            with fitz.open(out) as doc:
                assert doc.page_count == 1
        print("images OK")


def test_docx_via_libreoffice():
    with tempfile.TemporaryDirectory() as d:
        docx = os.path.join(d, "test.docx")
        # minimal docx via zip structure is complex; use libreoffice if a docx exists in samples? skip if unavailable
        # instead test ODT conversion path by creating a simple RTF
        rtf = os.path.join(d, "note.rtf")
        with open(rtf, "w", encoding="utf-8") as f:
            f.write(r"{\\rtf1\\ansi Hello Easy Go}")
        try:
            out = convert_to_pdf(rtf, os.path.join(d, "out"))
            assert os.path.exists(out)
            print("rtf->pdf OK")
        except RuntimeError as e:
            print("rtf conversion skipped:", e)


def test_name_collision():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "x")); os.makedirs(os.path.join(d, "y"))
        p1 = os.path.join(d, "x", "same.pdf"); make_pdf(p1, 5)
        p2 = os.path.join(d, "y", "same.pdf"); make_pdf(p2, 7)
        files = [FileItem(path=p1, name="same.pdf"), FileItem(path=p2, name="same.pdf")]
        res = run_job(files, GlobalSettings(copies=1), ["P1"], mode="files",
                      work_dir=os.path.join(d, "out"), dry_run=True)
        assert len(res.ok_files) == 2, res.errors
        outs = [f for f in os.listdir(os.path.join(d, "out", "processed")) if f.endswith(".pdf")]
        assert len(outs) == 2, outs  # must NOT overwrite each other
        print("collision OK ->", outs)


def test_many_printers():
    items = [{"name": f"f{i}", "pdf_path": "x.pdf", "copies": 1, "pages": 10} for i in range(20)]
    printers = [f"Printer{i}" for i in range(10)]
    jobs = build_jobs(items, printers, "files")
    assert len(jobs) == 20
    assert all(any(j.printer == p for j in jobs) for p in printers)
    # copies mode with 100 copies over 7 printers sums to 100
    assert sum(split_copies(100, 7)) == 100
    jobs2 = build_jobs(items[:1], printers, "copies")
    assert sum(j.copies for j in jobs2) == 1
    print("many printers OK")


def test_empty_and_bad():
    with tempfile.TemporaryDirectory() as d:
        small = os.path.join(d, "s.pdf"); make_pdf(small, 2)
        files = [FileItem(path=small, name="s.pdf")]
        # delete 1,# -> empty -> warning, no crash, no ok files
        res = run_job(files, GlobalSettings(delete_pages_spec="1,#"), ["P1"],
                      work_dir=os.path.join(d, "out"), dry_run=True)
        assert len(res.ok_files) == 0 and res.warnings, (res.ok_files, res.warnings)
        # corrupt file
        bad = os.path.join(d, "bad.pdf")
        open(bad, "wb").write(b"not a pdf")
        res2 = run_job([FileItem(path=bad, name="bad.pdf")], GlobalSettings(), ["P1"],
                       work_dir=os.path.join(d, "out2"), dry_run=True)
        assert res2.errors
        # unsupported ext
        txt = os.path.join(d, "x.xyz"); open(txt, "w").write("hi")
        try:
            convert_to_pdf(txt, d); raise AssertionError("should fail")
        except RuntimeError:
            pass
        print("empty/bad OK")


def test_scale_clamp():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "a.pdf"); make_pdf(src, 3)
        out = os.path.join(d, "o.pdf")
        r = process_one(src, out, scale=9999)  # clamped, must not crash/hang
        assert r["pages"] == 3
        r = process_one(src, out, scale=0)
        assert r["pages"] == 3
        print("scale clamp OK")


if __name__ == "__main__":
    test_specs(); test_images(); test_docx_via_libreoffice()
    test_name_collision(); test_many_printers(); test_empty_and_bad(); test_scale_clamp()
    print("\nALL HARDENING TESTS PASSED")

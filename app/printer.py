# -*- coding: utf-8 -*-
"""
Easy Go - Windows printer layer.
Sending order:
  1) Bundled SumatraPDF (inside/next to the EXE) -> best control (copies/duplex/paper)
  2) Installed SumatraPDF if present
  3) Windows ShellExecute "printto" fallback (uses default settings)
Dry-run mode never touches a real printer.
Printer count: unlimited (whatever Windows has installed/enumerated).
"""
import os
import shutil
import subprocess
import sys

IS_WINDOWS = sys.platform.startswith("win")


def _bundle_dir() -> str:
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable))


def list_printers() -> list[str]:
    """Installed printer names on Windows (via pywin32). Empty list elsewhere."""
    if not IS_WINDOWS:
        return []
    try:
        import win32print
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        printers = win32print.EnumPrinters(flags)
        names = []
        for p in printers:
            name = p[2]
            if name and name not in names:
                names.append(name)
        return names
    except Exception:
        return []


def find_sumatra() -> str | None:
    # 1) bundled with the EXE (tools/SumatraPDF.exe or next to it)
    for cand in (
        os.path.join(_bundle_dir(), "SumatraPDF.exe"),
        os.path.join(_bundle_dir(), "tools", "SumatraPDF.exe"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "SumatraPDF.exe"),
    ):
        if os.path.exists(cand):
            return cand
    # 2) installed / PATH
    exe = shutil.which("SumatraPDF")
    if exe:
        return exe
    for cand in (
        r"C:\Program Files\SumatraPDF\SumatraPDF.exe",
        r"C:\Program Files (x86)\SumatraPDF\SumatraPDF.exe",
        os.path.join(os.path.expanduser("~"), r"AppData\Local\SumatraPDF\SumatraPDF.exe"),
    ):
        if os.path.exists(cand):
            return cand
    return None


def _sumatra_settings(copies: int, duplex: bool, flip: str, paper: str,
                      grayscale: bool, orientation: str, scale: int) -> str:
    parts = []
    if copies and copies != 1:
        parts.append(f"copies={copies}")
    if duplex:
        parts.append("duplexlong" if flip == "long" else "duplexshort")
    if paper:
        parts.append(f"paper={paper}")
    if orientation == "landscape":
        parts.append("orientation=landscape")
    if grayscale:
        parts.append("color=mono")
    if scale and scale != 100:
        parts.append(f"scale={scale}%")
    return ",".join(parts)


def print_job(pdf_path: str, printer: str, copies: int = 1, *,
              duplex: bool = False, flip: str = "long", paper: str = "A4",
              grayscale: bool = False, orientation: str = "portrait",
              scale: int = 100, dry_run: bool = False, language: str = "ar") -> str:
    settings = _sumatra_settings(copies, duplex, flip, paper, grayscale, orientation, scale)

    en = language == "en"
    if dry_run:
        if en:
            return f"[Dry run] {os.path.basename(pdf_path)} → \u201c{printer}\u201d | copies={copies} | settings=({settings or 'defaults'})"
        return f"[تجريبي] سيتم إرسال {os.path.basename(pdf_path)} إلى «{printer}» نسخ={copies} إعدادات=({settings or 'افتراضية'})"

    if not IS_WINDOWS:
        raise RuntimeError("Real printing is available on Windows only. Use Dry Run on this device." if en else "الطباعة الفعلية متاحة على ويندوز فقط. استخدم الوضع التجريبي على هذا الجهاز.")

    sumatra = find_sumatra()
    if sumatra:
        cmd = [sumatra, "-print-to", printer, "-silent", "-exit-when-done"]
        if settings:
            cmd += ["-print-settings", settings]
        cmd.append(os.path.abspath(pdf_path))
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode == 0:
            return f"Sent to \u201c{printer}\u201d" if en else f"تم الإرسال إلى «{printer}»"
        raise RuntimeError(f"SumatraPDF failed ({r.returncode}): {(r.stderr or r.stdout or '').strip()[:200]}" if en else f"SumatraPDF فشل ({r.returncode}): {(r.stderr or r.stdout or '').strip()[:200]}")

    try:
        import win32api
        win32api.ShellExecute(0, "printto", os.path.abspath(pdf_path),
                              f'"{printer}"', os.path.dirname(os.path.abspath(pdf_path)), 0)
        return f"Sent to \u201c{printer}\u201d (via Windows default handler)" if en else f"تم الإرسال إلى «{printer}» (بالطريقة الافتراضية لويندوز)"
    except Exception as e:
        raise RuntimeError(f"Failed to send to printer \u201c{printer}\u201d: {e}" if en else f"فشل الإرسال للطابعة «{printer}»: {e}")

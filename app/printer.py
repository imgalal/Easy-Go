# -*- coding: utf-8 -*-
"""
Easy Go - Windows printer layer.
Order of sending a job:
  1) SumatraPDF (if found)  -> best control (copies/duplex/paper)
  2) Windows ShellExecute "printto" -> fallback, uses default app settings
Dry-run mode never touches a real printer (used for safe first tests).
"""
import os
import shutil
import subprocess
import sys

IS_WINDOWS = sys.platform.startswith("win")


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
    exe = shutil.which("SumatraPDF")
    if exe:
        return exe
    candidates = [
        r"C:\Program Files\SumatraPDF\SumatraPDF.exe",
        r"C:\Program Files (x86)\SumatraPDF\SumatraPDF.exe",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "SumatraPDF.exe"),
        os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "SumatraPDF.exe"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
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
              scale: int = 100, dry_run: bool = False) -> str:
    """
    Send one PDF to one printer. Returns a status string (Arabic/technical).
    dry_run=True -> only returns what WOULD be sent (safe test mode).
    """
    settings = _sumatra_settings(copies, duplex, flip, paper, grayscale, orientation, scale)

    if dry_run:
        return f"[تجريبي] سيتم إرسال {os.path.basename(pdf_path)} إلى «{printer}» نسخ={copies} إعدادات=({settings or 'افتراضية'})"

    if not IS_WINDOWS:
        raise RuntimeError("الطباعة الفعلية متاحة على ويندوز فقط. استخدم الوضع التجريبي على هذا الجهاز.")

    sumatra = find_sumatra()
    if sumatra:
        cmd = [sumatra, "-print-to", printer, "-silent"]
        if settings:
            cmd += ["-print-settings", settings]
        cmd.append(pdf_path)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode == 0:
            return f"تم الإرسال إلى «{printer}»"
        raise RuntimeError(f"SumatraPDF فشل ({r.returncode}): {(r.stderr or r.stdout or '').strip()[:200]}")

    # fallback: Windows default handler (printto) - copies/settings from defaults
    try:
        import win32api
        win32api.ShellExecute(0, "printto", os.path.abspath(pdf_path),
                              f'"{printer}"', os.path.dirname(os.path.abspath(pdf_path)), 0)
        return f"تم الإرسال إلى «{printer}» (بالطريقة الافتراضية لويندوز)"
    except Exception as e:
        raise RuntimeError(f"فشل الإرسال للطابعة «{printer}»: {e}")

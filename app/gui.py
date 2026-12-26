# -*- coding: utf-8 -*-
"""Easy Go - modern colorful Arabic GUI (PySide6, RTL)"""
import json
import os
import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from app import printer as printer_mod
from app.models import FileItem, GlobalSettings, ProcessResult
from app.service import run_job, report_text

APP_NAME = "Easy Go"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".easygo_groups.json")

# ---- modern palette (light, friendly, high contrast)
STYLE = """
QMainWindow { background: #EEF2F7; }
QWidget { font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 13px; color: #1F2937; }
QGroupBox {
    font-weight: bold; font-size: 14px; color: #0B5FA5;
    border: 2px solid #B9D6F2; border-radius: 12px; margin-top: 18px;
    padding: 18px 12px 12px 12px; background: #FFFFFF;
}
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top right; right: 18px; padding: 2px 10px; background: #EEF2F7; }
QPushButton {
    background: #E8F1FA; border: 1px solid #B9D6F2; border-radius: 9px;
    padding: 8px 14px; font-weight: bold; color: #0B5FA5;
}
QPushButton:hover { background: #D6E9FA; }
QPushButton:disabled { background: #E5E7EB; color: #9CA3AF; }
QPushButton#primaryBtn {
    background: #0B5FA5; color: white; border: 1px solid #0B5FA5; font-size: 15px;
}
QPushButton#primaryBtn:hover { background: #0A4E86; }
QPushButton#successBtn {
    background: #0E9F6E; color: white; border: 1px solid #0E9F6E; font-size: 15px;
}
QPushButton#successBtn:hover { background: #0B7F58; }
QLineEdit, QComboBox, QSpinBox {
    background: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 6px 8px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border: 2px solid #0B5FA5; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 18px; height: 18px; }
QTableWidget {
    background: white; gridline-color: #E2E8F0; border: 1px solid #CBD5E1;
    border-radius: 10px; selection-background-color: #BFE3FF; selection-color: #1F2937;
}
QHeaderView::section {
    background: #0B5FA5; color: white; font-weight: bold; border: none; padding: 7px;
}
QTextEdit {
    background: #0F172A; color: #A5F3FC; border-radius: 10px; border: 1px solid #334155;
    font-family: Consolas, monospace; font-size: 12px;
}
QProgressBar {
    border: 1px solid #CBD5E1; border-radius: 8px; background: white; text-align: center;
    min-height: 18px; font-weight: bold;
}
QProgressBar::chunk { background: #0E9F6E; border-radius: 7px; }
"""


# ---- language (Arabic / English)
LANG_PATH = os.path.join(os.path.expanduser("~"), ".easygo_lang.json")
CURRENT_LANG = "ar"
TR = {
 "Easy Go — الطباعة الجماعية الذكية": "Easy Go — Batch Printing",
 "حمّل ملفات كتيرة مرة واحدة • وزّعها على كل طابعاتك في نفس اللحظة": "Add multiple files • Print across all your printers simultaneously",
 "الملفات": "Files", "اسم الملف": "File", "الصفحات": "Pages", "الصفحات المحددة": "Page range", "النسخ": "Copies",
 "تحميل ملفات...": "Add Files…", "إعدادات الملف المحدد...": "File Settings…", "حذف الملف المحدد": "Remove Selected", "مسح الكل": "Clear All",
 "خيارات دمج ومعالجة الملفات": "Merge and Preprocessing",
 "ترقيم صفحات كل ملف (للفصل والتدبيس بسهولة)": "Add page numbers to each file (for easy collating and stapling)",
 "دمج وحفظ الملفات في ملف واحد": "Merge all files into a single PDF",
 "حفظ الملفات المحولة إلى PDF": "Save converted PDFs",
 "حفظ الملفات بعد المعالجة": "Save processed files",
 "حذف صفحات من كل ملف": "Delete pages from each file",
 "مثال: 1,#  — الرمز # يعني آخر صفحة في كل ملف": "e.g. 1,#  —  # = last page of each file",
 "الضغط:": "Compression:", "بدون ضغط": "None", "ضغط عادي": "Standard", "ضغط متقدم (حتى 85%-)": "Advanced (up to −85%)",
 "خيارات الطباعة": "Print Settings",
 "الطباعة مباشرة بعد المعالجة": "Print immediately after preprocessing",
 "الطباعة أبيض وأسود": "Grayscale (black and white)",
 "الطباعة على الوجهين (وش وظهر)": "Two-sided printing (duplex)",
 "اتجاه قلب الصفحة:": "Duplex binding:", "القلب على الاتجاه الطويل": "Long-edge binding", "القلب على الاتجاه القصير": "Short-edge binding",
 "حجم الورق:": "Paper size:", "اتجاه الصفحة:": "Orientation:", "طولي": "Portrait", "عرضي": "Landscape",
 "مقياس الصفحة:": "Scaling:", "عدد النسخ الإجمالي:": "Copies:",
 "الطابعات والتوزيع": "Printers and Job Distribution",
 "الطباعة على أكثر من طابعة في نفس الوقت": "Distribute jobs across multiple printers simultaneously",
 "الطابعة / المجموعة:": "Printer / Group:", "مجموعات الطابعات...": "Manage Printer Groups…",
 "توزيع النسخ على الطبعات المختارة (بدل توزيع الملفات)": "Split copies across selected printers (instead of splitting files)",
 "تنبيه: لم يتم العثور على طابعات على هذا الجهاز. على ويندوز ستظهر كل طابعاتك هنا تلقائياً.": "No printers detected on this system. On Windows, all installed printers will appear here automatically.",
 "جاهز": "Ready", "بدء معالجة الملفات (معاينة تجريبية آمنة)": "Dry Run — Preview", "طباعة": "Print",
 "سجل التنفيذ سيظهر هنا...": "Job log will appear here…",
 "إعدادات الملف:": "File Settings:", "صفحات الطباعة:": "Pages to print:", "عدد النسخ لهذا الملف:": "Copies (this file):",
 "اتركه فارغاً = كل الصفحات. مثال: 1-15 أو 5": "Leave empty for all pages. e.g. 1-15 or 5",
 "الافتراضي (من الإعدادات العامة)": "Default (use global setting)",
 "حفظ وخروج": "OK", "إلغاء": "Cancel",
 "مجموعات الطابعات": "Printer groups", "المجموعات المحفوظة:": "Saved groups:", "اسم المجموعة الجديدة": "New group name",
 "إضافة مجموعة": "Add Group", "اختر الطابعات للمجموعة المحددة:": "Select printers for the chosen group:",
 "لا توجد طابعات مكتشفة على هذا الجهاز بعد. على ويندوز ستظهر كل طابعاتك هنا.": "No printers detected yet. On Windows, all your printers will appear here.",
 "حفظ المجموعة المحددة": "Save Group", "حذف المجموعة المحددة": "Delete Group", "إغلاق": "Close",
 "طابعة": "printer(s)", "مجموعة:": "Group:",
 "(لا توجد مجموعات — أنشئ مجموعة من زر مجموعات الطابعات)": "(No groups — create one from the Printer groups button)",
 "(لا توجد طابعات مكتشفة)": "(No printers found)",
 "الكل": "All pages", "افتراضي": "Default", "اكتمل التنفيذ ✓": "Done ✓", "جاري التنفيذ...": "Running...",
 "اللغة:": "Language:",
 "اكتب اسم المجموعة أولاً.": "Enter a group name first.",
 "اختر مجموعة من القائمة أولاً (أو أضف واحدة).": "Select a group from the list first (or add a new one).",
 "تم حفظ المجموعة": "Group saved:",
 "اختر ملفاً من القائمة أولاً.": "Select a file from the list first.",
 "حمّل ملفاً واحداً على الأقل أولاً.": "Add at least one file first.",
 "اختر طابعة أو مجموعة طابعات أولاً.": "Select a printer or a printer group first.",
 "فيه شغل شغال دلوقتي، استنى يخلص الأول.": "A job is already running — please wait for it to finish.",
 "دي طباعة حقيقية على الطابعات المختارة. متأكد؟\n(لو عايز تجرب من غير طباعة استخدم زرار المعاينة التجريبية)": "This will print for real on the selected printers. Continue?\n(Use Dry Run to preview without printing.)",
 "اختر الملفات": "Select Files",
 "ملفات مدعومة (*.pdf *.docx *.doc *.pptx *.ppt *.xlsx *.xls *.jpg *.jpeg *.png *.bmp *.tif *.tiff *.gif *.webp);;الكل (*.*)": "Supported files (*.pdf *.docx *.doc *.pptx *.ppt *.xlsx *.xls *.jpg *.jpeg *.png *.bmp *.tif *.tiff *.gif *.webp);;All files (*.*)",
 "خطأ غير متوقع:": "Unexpected error:",
 "Easy Go — الطباعة على أكثر من طابعة": "Easy Go — Multi-Printer Batch Printing",
 "اللغة / Language:": "Language:",
}
EN_AR = {v: k for k, v in TR.items()}

def _load_lang():
    global CURRENT_LANG
    try:
        with open(LANG_PATH, encoding="utf-8") as fh:
            CURRENT_LANG = json.load(fh).get("lang", "ar")
    except Exception:
        CURRENT_LANG = "ar"
    if CURRENT_LANG not in ("ar", "en"):
        CURRENT_LANG = "ar"
    return CURRENT_LANG

def _save_lang(lang):
    global CURRENT_LANG
    CURRENT_LANG = lang
    try:
        with open(LANG_PATH, "w", encoding="utf-8") as fh:
            json.dump({"lang": lang}, fh)
    except Exception:
        pass

def t(ar):
    return TR.get(ar, ar) if CURRENT_LANG == "en" else ar

def _conv(text, lang):
    if not text:
        return text
    if lang == "en":
        # Qt renders a single and as a mnemonic (underline/hidden). Escape it
        # only for widgets that interpret mnemonics; QGroupBox titles do NOT,
        # so the doubling is applied per-widget in apply_language instead.
        return TR.get(text, text)
    return EN_AR.get(text, text)

_ORIG_TEXT = {}

def _orig(widget, getter):
    """Return the widget's original Arabic text (cached on first sight)."""
    key = id(widget)
    if key not in _ORIG_TEXT:
        _ORIG_TEXT[key] = getter()
    return _ORIG_TEXT[key]

def _esc(text):
    """Escape and for mnemonic-aware widgets (buttons/labels/checkboxes)."""
    return text.replace(" and ", " && ") if text else text

def apply_language(root, lang):
    try:
        root.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
    except Exception:
        pass
    for w in root.findChildren(QWidget):
        if isinstance(w, QGroupBox):
            w.setTitle(_conv(_orig(w, w.title), lang))
        elif isinstance(w, (QLabel, QCheckBox, QPushButton)):
            w.setText(_esc(_conv(_orig(w, w.text), lang)))
        elif isinstance(w, QComboBox):
            for i in range(w.count()):
                k = (id(w), i)
                if k not in _ORIG_TEXT:
                    _ORIG_TEXT[k] = w.itemText(i)
                w.setItemText(i, _conv(_ORIG_TEXT[k], lang))
        elif isinstance(w, QLineEdit):
            w.setPlaceholderText(_conv(_orig(w, w.placeholderText), lang))
        elif isinstance(w, QTextEdit):
            w.setPlaceholderText(_conv(_orig(w, w.placeholderText), lang))
        elif isinstance(w, QSpinBox):
            try:
                w.setSpecialValueText(_conv(_orig(w, w.specialValueText), lang))
            except Exception:
                pass
        elif isinstance(w, QTableWidget):
            for i in range(w.columnCount()):
                it = w.horizontalHeaderItem(i)
                if it:
                    it.setText(_conv(it.text(), lang))

_load_lang()


def load_groups() -> dict:
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def save_groups(groups: dict):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(groups, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


class FileSettingsDialog(QDialog):
    def __init__(self, item: FileItem, parent=None):
        super().__init__(parent)
        self.item = item
        self.setWindowTitle(f"{t('إعدادات الملف:')} {item.name}")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet(STYLE)
        layout = QFormLayout(self)
        self.pages_edit = QLineEdit(item.custom_pages if item.has_custom else "")
        self.pages_edit.setPlaceholderText("اتركه فارغاً = كل الصفحات. مثال: 1-15 أو 5")
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(0, 9999)
        self.copies_spin.setValue(item.custom_copies if item.has_custom else 0)
        self.copies_spin.setSpecialValueText("الافتراضي (من الإعدادات العامة)")
        layout.addRow("صفحات الطباعة:", self.pages_edit)
        layout.addRow("عدد النسخ لهذا الملف:", self.copies_spin)
        btns = QHBoxLayout()
        ok = QPushButton("حفظ وخروج"); ok.setObjectName("primaryBtn")
        ok.clicked.connect(self._save)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        btns.addWidget(ok); btns.addWidget(cancel)
        layout.addRow(btns)
        if CURRENT_LANG == "en":
            apply_language(self, "en")

    def _save(self):
        self.item.custom_pages = self.pages_edit.text().strip()
        self.item.custom_copies = self.copies_spin.value()
        self.item.has_custom = bool(self.item.custom_pages or self.item.custom_copies)
        self.accept()


class GroupsDialog(QDialog):
    def __init__(self, printers: list[str], parent=None):
        super().__init__(parent)
        self.printers = printers
        self.groups = load_groups()
        self.setWindowTitle("مجموعات الطابعات")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet(STYLE)
        self.resize(540, 440)
        lay = QVBoxLayout(self)

        self.list = QListWidget()
        self._refresh()
        lay.addWidget(QLabel("المجموعات المحفوظة:"))
        lay.addWidget(self.list)

        row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("اسم المجموعة الجديدة")
        add = QPushButton("إضافة مجموعة")
        add.clicked.connect(self._add)
        row.addWidget(self.name_edit); row.addWidget(add)
        lay.addLayout(row)

        lay.addWidget(QLabel("اختر الطابعات للمجموعة المحددة:"))
        self.checks = {}
        for p in printers:
            cb = QCheckBox(p)
            self.checks[p] = cb
            lay.addWidget(cb)
        if not printers:
            lay.addWidget(QLabel("لا توجد طابعات مكتشفة على هذا الجهاز بعد. على ويندوز ستظهر كل طابعاتك هنا."))

        row2 = QHBoxLayout()
        save = QPushButton("حفظ المجموعة المحددة"); save.setObjectName("primaryBtn")
        save.clicked.connect(self._save_selected)
        delete = QPushButton("حذف المجموعة المحددة")
        delete.clicked.connect(self._delete_selected)
        close = QPushButton("إغلاق")
        close.clicked.connect(self.accept)
        row2.addWidget(save); row2.addWidget(delete); row2.addWidget(close)
        lay.addLayout(row2)
        self.list.itemSelectionChanged.connect(self._on_select)
        if CURRENT_LANG == "en":
            apply_language(self, "en")

    def _refresh(self):
        self.list.clear()
        for name, members in self.groups.items():
            QListWidgetItem(f"{name}  ({len(members)} {t('طابعة')})", self.list)

    def _selected_name(self):
        item = self.list.currentItem()
        if not item:
            return None
        return item.text().rsplit("  (", 1)[0].strip()

    def _on_select(self):
        name = self._selected_name()
        members = set(self.groups.get(name, [])) if name else set()
        for p, cb in self.checks.items():
            cb.setChecked(p in members)

    def _add(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, APP_NAME, t("اكتب اسم المجموعة أولاً."))
            return
        self.groups.setdefault(name, [])
        save_groups(self.groups)
        self._refresh()
        self.name_edit.clear()

    def _save_selected(self):
        name = self._selected_name()
        if not name:
            QMessageBox.warning(self, APP_NAME, t("اختر مجموعة من القائمة أولاً (أو أضف واحدة)."))
            return
        self.groups[name] = [p for p, cb in self.checks.items() if cb.isChecked()]
        save_groups(self.groups)
        self._refresh()
        QMessageBox.information(self, APP_NAME, f"{t('تم حفظ المجموعة')} «{name}».")

    def _delete_selected(self):
        name = self._selected_name()
        if name and name in self.groups:
            del self.groups[name]
            save_groups(self.groups)
            self._refresh()


class RunWorker(QThread):
    """Runs the job off the UI thread so the window never freezes."""
    log = Signal(str)
    done = Signal(object)

    def __init__(self, files, settings, printers, mode, work_dir, dry_run, parent=None):
        super().__init__(parent)
        self._args = (files, settings, printers, mode, work_dir, dry_run)

    def run(self):
        files, settings, printers, mode, work_dir, dry_run = self._args
        try:
            res = run_job(files, settings, printers, mode=mode, work_dir=work_dir,
                          dry_run=dry_run, log=self.log.emit)
        except Exception as e:
            res = ProcessResult()
            res.errors.append(f"خطأ غير متوقع: {e}")
        self.done.emit(res)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.files: list[FileItem] = []
        self.all_printers = printer_mod.list_printers()
        self.groups = load_groups()
        self._worker = None
        self._step_total = 0
        self._step_done = 0
        self.setWindowTitle(f"{APP_NAME} — الطباعة على أكثر من طابعة")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setStyleSheet(STYLE)
        self.resize(1020, 760)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(10)
        root.setContentsMargins(14, 14, 14, 14)

        # ---- header banner
        header = QFrame()
        header.setStyleSheet("QFrame{background:#0B5FA5;border-radius:14px;}")
        hl = QHBoxLayout(header)
        title = QLabel("Easy Go — الطباعة الجماعية الذكية")
        title.setStyleSheet("color:white;font-size:20px;font-weight:bold;background:transparent;")
        subtitle = QLabel("حمّل ملفات كتيرة مرة واحدة • وزّعها على كل طابعاتك في نفس اللحظة")
        subtitle.setStyleSheet("color:#BFDBFE;font-size:13px;background:transparent;")
        text_col = QVBoxLayout()
        text_col.addWidget(title); text_col.addWidget(subtitle)
        hl.addLayout(text_col)
        lang_lbl = QLabel("اللغة / Language:")
        lang_lbl.setStyleSheet("color:white;font-weight:bold;background:transparent;")
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["العربية", "English"])
        self.lang_combo.setFixedWidth(130)
        hl.addWidget(lang_lbl); hl.addWidget(self.lang_combo)
        root.addWidget(header)

        # ---- files
        files_box = QGroupBox("الملفات")
        fl = QVBoxLayout(files_box)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["اسم الملف", "الصفحات", "الصفحات المحددة", "النسخ"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 330)
        self.table.setColumnWidth(1, 80)
        self.table.setColumnWidth(2, 150)
        self.table.setColumnWidth(3, 100)
        self.table.verticalHeader().setVisible(False)
        fl.addWidget(self.table)
        btns = QHBoxLayout()
        add_btn = QPushButton("تحميل ملفات..."); add_btn.setObjectName("primaryBtn")
        add_btn.clicked.connect(self._add_files)
        settings_btn = QPushButton("إعدادات الملف المحدد...")
        settings_btn.clicked.connect(self._edit_selected)
        remove_btn = QPushButton("حذف الملف المحدد")
        remove_btn.clicked.connect(self._remove_selected)
        clear_btn = QPushButton("مسح الكل")
        clear_btn.clicked.connect(self._clear)
        for b in (add_btn, settings_btn, remove_btn, clear_btn):
            btns.addWidget(b)
        fl.addLayout(btns)
        root.addWidget(files_box)

        # ---- processing options
        proc_box = QGroupBox("خيارات دمج ومعالجة الملفات")
        pf = QFormLayout(proc_box)
        self.chk_numbering = QCheckBox("ترقيم صفحات كل ملف (للفصل والتدبيس بسهولة)")
        self.chk_merge = QCheckBox("دمج وحفظ الملفات في ملف واحد")
        self.chk_save_converted = QCheckBox("حفظ الملفات المحولة إلى PDF")
        self.chk_save_processed = QCheckBox("حفظ الملفات بعد المعالجة")
        self.chk_delete = QCheckBox("حذف صفحات من كل ملف")
        self.delete_edit = QLineEdit()
        self.delete_edit.setPlaceholderText("مثال: 1,#  — الرمز # يعني آخر صفحة في كل ملف")
        self.compress_combo = QComboBox()
        self.compress_combo.addItems(["بدون ضغط", "ضغط عادي", "ضغط متقدم (حتى 85%-)"])
        pf.addRow(self.chk_numbering)
        pf.addRow(self.chk_merge)
        pf.addRow(self.chk_save_converted)
        pf.addRow(self.chk_save_processed)
        pf.addRow(self.chk_delete, self.delete_edit)
        pf.addRow("الضغط:", self.compress_combo)
        root.addWidget(proc_box)

        # ---- print options
        print_box = QGroupBox("خيارات الطباعة")
        pf2 = QFormLayout(print_box)
        self.chk_direct = QCheckBox("الطباعة مباشرة بعد المعالجة")
        self.chk_direct.setChecked(True)
        self.chk_gray = QCheckBox("الطباعة أبيض وأسود")
        self.chk_duplex = QCheckBox("الطباعة على الوجهين (وش وظهر)")
        self.flip_combo = QComboBox()
        self.flip_combo.addItems(["القلب على الاتجاه الطويل", "القلب على الاتجاه القصير"])
        self.paper_combo = QComboBox()
        self.paper_combo.addItems(["A4", "A3", "A5", "Letter", "Legal"])
        self.orient_combo = QComboBox()
        self.orient_combo.addItems(["طولي", "عرضي"])
        self.scale_spin = QSpinBox()
        self.scale_spin.setRange(10, 400); self.scale_spin.setValue(100)
        self.scale_spin.setSuffix(" %")
        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, 9999); self.copies_spin.setValue(1)
        pf2.addRow(self.chk_direct)
        pf2.addRow(self.chk_gray)
        pf2.addRow(self.chk_duplex)
        pf2.addRow("اتجاه قلب الصفحة:", self.flip_combo)
        pf2.addRow("حجم الورق:", self.paper_combo)
        pf2.addRow("اتجاه الصفحة:", self.orient_combo)
        pf2.addRow("مقياس الصفحة:", self.scale_spin)
        pf2.addRow("عدد النسخ الإجمالي:", self.copies_spin)
        root.addWidget(print_box)

        # ---- printers / groups
        prn_box = QGroupBox("الطابعات والتوزيع")
        pf3 = QFormLayout(prn_box)
        self.chk_multi = QCheckBox("الطباعة على أكثر من طابعة في نفس الوقت")
        self.chk_multi.toggled.connect(self._refresh_printer_choices)
        self.printer_combo = QComboBox()
        self.chk_dist_copies = QCheckBox("توزيع النسخ على الطبعات المختارة (بدل توزيع الملفات)")
        groups_btn = QPushButton("مجموعات الطابعات...")
        groups_btn.clicked.connect(self._open_groups)
        pf3.addRow(self.chk_multi)
        pf3.addRow("الطابعة / المجموعة:", self.printer_combo)
        pf3.addRow(groups_btn)
        pf3.addRow(self.chk_dist_copies)
        if not self.all_printers:
            pf3.addRow(QLabel("تنبيه: لم يتم العثور على طابعات على هذا الجهاز. على ويندوز ستظهر كل طابعاتك هنا تلقائياً."))
        root.addWidget(prn_box)
        self._refresh_printer_choices()
        self.lang_combo.currentIndexChanged.connect(self._set_language)

        # ---- progress + actions
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat(t("جاهز"))
        root.addWidget(self.progress)

        act = QHBoxLayout()
        self.btn_preview = QPushButton("بدء معالجة الملفات (معاينة تجريبية آمنة)")
        self.btn_preview.clicked.connect(lambda: self._run(dry_run=True))
        self.btn_print = QPushButton("طباعة")
        self.btn_print.setObjectName("successBtn")
        self.btn_print.clicked.connect(lambda: self._run(dry_run=False))
        act.addWidget(self.btn_preview); act.addWidget(self.btn_print)
        root.addLayout(act)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(150)
        self.log_edit.setPlaceholderText("سجل التنفيذ سيظهر هنا...")
        root.addWidget(self.log_edit)

        # Apply the saved language only after the whole UI exists.
        if CURRENT_LANG == "en":
            self.lang_combo.setCurrentIndex(1)

    # ---------------- language
    def _set_language(self, idx):
        lang = "en" if idx == 1 else "ar"
        _save_lang(lang)
        apply_language(self, lang)
        self.setWindowTitle(f"{APP_NAME} — {t('الطباعة على أكثر من طابعة')}" if False else (f"{APP_NAME} — الطباعة على أكثر من طابعة" if lang == "ar" else f"{APP_NAME} — Multi-Printer Batch Printing"))

    # ---------------- files
    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, t("اختر الملفات"),
            os.path.expanduser("~"),
            t("ملفات مدعومة (*.pdf *.docx *.doc *.pptx *.ppt *.xlsx *.xls *.jpg *.jpeg *.png *.bmp *.tif *.tiff *.gif *.webp);;الكل (*.*)"),
        )
        for p in paths:
            self.files.append(FileItem(path=p, name=os.path.basename(p)))
        self._refresh_table()

    def _refresh_table(self):
        self.table.setRowCount(len(self.files))
        for i, f in enumerate(self.files):
            self.table.setItem(i, 0, QTableWidgetItem(f.name))
            self.table.setItem(i, 1, QTableWidgetItem(str(f.page_count or "—")))
            self.table.setItem(i, 2, QTableWidgetItem(f.custom_pages if f.has_custom else t("الكل")))
            self.table.setItem(i, 3, QTableWidgetItem(str(f.custom_copies) if f.has_custom and f.custom_copies else t("افتراضي")))
            if f.has_custom:
                for c in range(4):
                    it = self.table.item(i, c)
                    if it:
                        it.setBackground(QColor("#FFF3CD"))
                        it.setFont(QFont("Segoe UI", 10, QFont.Bold))

    def _selected_index(self):
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def _edit_selected(self):
        idx = self._selected_index()
        if idx < 0:
            QMessageBox.warning(self, APP_NAME, t("اختر ملفاً من القائمة أولاً."))
            return
        dlg = FileSettingsDialog(self.files[idx], self)
        if dlg.exec():
            self._refresh_table()

    def _remove_selected(self):
        idx = self._selected_index()
        if idx >= 0:
            del self.files[idx]
            self._refresh_table()

    def _clear(self):
        self.files.clear()
        self._refresh_table()

    # ---------------- printers
    def _refresh_printer_choices(self):
        self.printer_combo.clear()
        if self.chk_multi.isChecked():
            for name, members in load_groups().items():
                self.printer_combo.addItem(f"{t('مجموعة:')} {name} ({len(members)} {t('طابعة')})", ("group", name))
            if self.printer_combo.count() == 0:
                self.printer_combo.addItem("(لا توجد مجموعات — أنشئ مجموعة من زر مجموعات الطابعات)")
        else:
            for p in self.all_printers:
                self.printer_combo.addItem(p, ("single", p))
            if self.printer_combo.count() == 0:
                self.printer_combo.addItem("(لا توجد طابعات مكتشفة)")

    def _open_groups(self):
        dlg = GroupsDialog(self.all_printers, self)
        dlg.exec()
        self.groups = load_groups()
        self._refresh_printer_choices()

    def _selected_printers(self) -> list[str]:
        data = self.printer_combo.currentData()
        if not data:
            return list(self.all_printers[:1])
        kind, value = data
        if kind == "group":
            return list(load_groups().get(value, []))
        return [value]

    # ---------------- run
    def _collect_settings(self) -> GlobalSettings:
        return GlobalSettings(
            copies=self.copies_spin.value(),
            duplex=self.chk_duplex.isChecked(),
            duplex_flip="long" if self.flip_combo.currentIndex() == 0 else "short",
            grayscale=self.chk_gray.isChecked(),
            paper=self.paper_combo.currentText(),
            scale=self.scale_spin.value(),
            orientation="portrait" if self.orient_combo.currentIndex() == 0 else "landscape",
            numbering=self.chk_numbering.isChecked(),
            delete_pages_spec=self.delete_edit.text().strip() if self.chk_delete.isChecked() else "",
            compress=["none", "normal", "advanced"][self.compress_combo.currentIndex()],
            merge_all=self.chk_merge.isChecked(),
            save_converted=self.chk_save_converted.isChecked(),
            save_processed=self.chk_save_processed.isChecked(),
            language=CURRENT_LANG,
        )

    def _on_log(self, msg: str):
        self.log_edit.append(msg)
        self._step_done += 1
        if self._step_total > 0:
            pct = min(100, int(self._step_done * 100 / self._step_total))
            self.progress.setValue(pct)
            self.progress.setFormat(f"{msg[:60]} — {pct}%")

    def _run(self, dry_run: bool):
        if not self.files:
            QMessageBox.warning(self, APP_NAME, t("حمّل ملفاً واحداً على الأقل أولاً."))
            return
        printers = self._selected_printers()
        if not printers:
            QMessageBox.warning(self, APP_NAME, t("اختر طابعة أو مجموعة طابعات أولاً."))
            return
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.warning(self, APP_NAME, t("فيه شغل شغال دلوقتي، استنى يخلص الأول."))
            return
        if not dry_run:
            ans = QMessageBox.question(
                self, APP_NAME,
                "دي طباعة حقيقية على الطابعات المختارة. متأكد؟\n"
                "(لو عايز تجرب من غير طباعة استخدم زرار المعاينة التجريبية)",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if ans != QMessageBox.Yes:
                return
        settings = self._collect_settings()
        mode = "copies" if self.chk_dist_copies.isChecked() else "files"
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
        work_dir = os.path.join(base_dir, "EasyGo_output")
        self.log_edit.clear()
        self._step_total = max(1, len(self.files) * 2)
        self._step_done = 0
        self.progress.setValue(0)
        self.progress.setFormat(t("جاري التنفيذ..."))
        self.btn_print.setEnabled(False)
        self.btn_preview.setEnabled(False)
        self._worker = RunWorker(self.files, settings, printers, mode, work_dir, dry_run, self)
        self._worker.log.connect(self._on_log)
        self._worker.done.connect(lambda res: self._on_done(res, printers, settings))
        self._worker.start()

    def _on_done(self, res, printers, settings):
        self.btn_print.setEnabled(True)
        self.btn_preview.setEnabled(True)
        self.progress.setValue(100)
        self.progress.setFormat(t("اكتمل التنفيذ ✓"))
        self._refresh_table()
        text = report_text(res, printers, settings)
        self.log_edit.append("\n" + text)
        QMessageBox.information(self, APP_NAME, text)


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Easy Go - Arabic GUI (PySide6, RTL)"""
import json
import os
import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from app import printer as printer_mod
from app.models import FileItem, GlobalSettings
from app.service import run_job, report_text

APP_NAME = "Easy Go"
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".easygo_groups.json")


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
        self.setWindowTitle(f"إعدادات الملف: {item.name}")
        self.setLayoutDirection(Qt.RightToLeft)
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
        ok = QPushButton("حفظ وخروج")
        ok.clicked.connect(self._save)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        btns.addWidget(ok); btns.addWidget(cancel)
        layout.addRow(btns)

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
        self._worker = None
        self.setWindowTitle("مجموعات الطابعات")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(520, 420)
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

        row2 = QHBoxLayout()
        save = QPushButton("حفظ المجموعة المحددة")
        save.clicked.connect(self._save_selected)
        delete = QPushButton("حذف المجموعة المحددة")
        delete.clicked.connect(self._delete_selected)
        close = QPushButton("إغلاق")
        close.clicked.connect(self.accept)
        row2.addWidget(save); row2.addWidget(delete); row2.addWidget(close)
        lay.addLayout(row2)
        self.list.itemSelectionChanged.connect(self._on_select)

    def _refresh(self):
        self.list.clear()
        for name, members in self.groups.items():
            QListWidgetItem(f"{name}  ({len(members)} طابعة)", self.list)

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
            QMessageBox.warning(self, APP_NAME, "اكتب اسم المجموعة أولاً.")
            return
        self.groups.setdefault(name, [])
        save_groups(self.groups)
        self._refresh()
        self.name_edit.clear()

    def _save_selected(self):
        name = self._selected_name()
        if not name:
            QMessageBox.warning(self, APP_NAME, "اختر مجموعة من القائمة أولاً (أو أضف واحدة).")
            return
        self.groups[name] = [p for p, cb in self.checks.items() if cb.isChecked()]
        save_groups(self.groups)
        self._refresh()
        QMessageBox.information(self, APP_NAME, f"تم حفظ المجموعة «{name}».")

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
        except Exception as e:  # last-resort guard, never crash the UI
            from app.models import ProcessResult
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
        self.setWindowTitle(f"{APP_NAME} — الطباعة على أكثر من طابعة")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(980, 720)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # ---- files
        files_box = QGroupBox("الملفات")
        fl = QVBoxLayout(files_box)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["اسم الملف", "الصفحات", "الصفحات المحددة", "النسخ"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 340)
        fl.addWidget(self.table)
        btns = QHBoxLayout()
        add_btn = QPushButton("تحميل ملفات...")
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
        self.chk_numbering = QCheckBox("ترقيم صفحات كل ملف")
        self.chk_merge = QCheckBox("دمج وحفظ الملفات في ملف واحد")
        self.chk_save_converted = QCheckBox("حفظ الملفات المحولة إلى PDF")
        self.chk_save_processed = QCheckBox("حفظ الملفات بعد المعالجة")
        self.chk_delete = QCheckBox("حذف صفحات من كل ملف")
        self.delete_edit = QLineEdit()
        self.delete_edit.setPlaceholderText("مثال: 1,#  — الرمز # يعني آخر صفحة في كل ملف")
        self.compress_combo = QComboBox()
        self.compress_combo.addItems(["بدون ضغط", "ضغط عادي", "ضغط متقدم"])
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
        self.chk_multi = QCheckBox("الطباعة على أكثر من طابعة")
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
            pf3.addRow(QLabel("تنبيه: لم يتم العثور على طابعات. على ويندوز ستظهر كل طابعاتك هنا تلقائياً."))
        root.addWidget(prn_box)
        self._refresh_printer_choices()

        # ---- actions
        act = QHBoxLayout()
        self.btn_preview = QPushButton("بدء معالجة الملفات (معاينة تجريبية)")
        self.btn_preview.clicked.connect(lambda: self._run(dry_run=True))
        self.btn_print = QPushButton("طباعة")
        self.btn_print.clicked.connect(lambda: self._run(dry_run=False))
        act.addWidget(self.btn_preview); act.addWidget(self.btn_print)
        root.addLayout(act)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(160)
        root.addWidget(self.log_edit)

    # ---------------- files
    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "اختر الملفات",
            os.path.expanduser("~"),
            "ملفات مدعومة (*.pdf *.docx *.doc *.pptx *.ppt *.jpg *.jpeg *.png *.bmp *.tif *.tiff);;الكل (*.*)",
        )
        for p in paths:
            self.files.append(FileItem(path=p, name=os.path.basename(p)))
        self._refresh_table()

    def _refresh_table(self):
        self.table.setRowCount(len(self.files))
        for i, f in enumerate(self.files):
            self.table.setItem(i, 0, QTableWidgetItem(f.name))
            self.table.setItem(i, 1, QTableWidgetItem(str(f.page_count or "—")))
            self.table.setItem(i, 2, QTableWidgetItem(f.custom_pages if f.has_custom else "الكل"))
            self.table.setItem(i, 3, QTableWidgetItem(str(f.custom_copies) if f.has_custom and f.custom_copies else "افتراضي"))

    def _selected_index(self):
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else -1

    def _edit_selected(self):
        idx = self._selected_index()
        if idx < 0:
            QMessageBox.warning(self, APP_NAME, "اختر ملفاً من القائمة أولاً.")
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
                self.printer_combo.addItem(f"مجموعة: {name} ({len(members)})", ("group", name))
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
            flip="long" if self.flip_combo.currentIndex() == 0 else "short",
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
        )

    def _run(self, dry_run: bool):
        if not self.files:
            QMessageBox.warning(self, APP_NAME, "حمّل ملفاً واحداً على الأقل أولاً.")
            return
        printers = self._selected_printers()
        if not printers:
            QMessageBox.warning(self, APP_NAME, "اختر طابعة أو مجموعة طابعات أولاً.")
            return
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.warning(self, APP_NAME, "فيه شغل شغال دلوقتي، استنى يخلص الأول.")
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
        base_dir = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.argv[0]))
        # frozen EXE: write next to the EXE file, not inside the temp bundle
        if getattr(sys, "frozen", False):
            base_dir = os.path.dirname(os.path.abspath(sys.executable))
        work_dir = os.path.join(base_dir, "EasyGo_output")
        self.log_edit.clear()
        self.btn_print.setEnabled(False)
        self.btn_preview.setEnabled(False)
        self._worker = RunWorker(self.files, settings, printers, mode, work_dir, dry_run, self)
        self._worker.log.connect(self.log_edit.append)
        self._worker.done.connect(lambda res: self._on_done(res, printers, settings))
        self._worker.start()

    def _on_done(self, res, printers, settings):
        self.btn_print.setEnabled(True)
        self.btn_preview.setEnabled(True)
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

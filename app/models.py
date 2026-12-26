# -*- coding: utf-8 -*-
"""Easy Go - Data models"""
from dataclasses import dataclass, field


@dataclass
class FileItem:
    path: str                      # original file path
    pdf_path: str = ""             # path after conversion to PDF (same as path for PDFs)
    name: str = ""
    page_count: int = 0
    # per-file custom settings (None = use global)
    custom_pages: str = ""         # e.g. "1-15" or "5"  (empty = all pages)
    custom_copies: int = 0         # 0 = use global copies
    has_custom: bool = False

    @property
    def effective_pages_spec(self) -> str:
        return self.custom_pages if self.has_custom else ""

    def effective_copies(self, global_copies: int = 1) -> int:
        if self.has_custom and self.custom_copies and self.custom_copies > 0:
            return self.custom_copies
        return global_copies


@dataclass
class GlobalSettings:
    copies: int = 1
    duplex: bool = False
    duplex_flip: str = "long"      # long | short  (اتجاه قلب الصفحة)
    grayscale: bool = False
    paper: str = "A4"              # A3 A4 A5 Letter ...
    scale: int = 100               # percent
    orientation: str = "portrait"  # portrait | landscape
    # processing options
    numbering: bool = False
    delete_pages_spec: str = ""    # e.g. "1,#"  (# = last page)
    compress: str = "none"         # none | normal | advanced
    merge_all: bool = False
    save_converted: bool = False
    save_processed: bool = False
    language: str = "ar"   # ar | en (UI/report language)


@dataclass
class PrintJob:
    source_name: str
    pdf_path: str                  # processed PDF to print
    printer: str
    copies: int = 1
    page_count: int = 0            # pages in processed pdf


@dataclass
class ProcessResult:
    ok_files: list = field(default_factory=list)    # list[FileItem-like dict]
    warnings: list = field(default_factory=list)    # strings (Arabic)
    errors: list = field(default_factory=list)      # strings (Arabic)
    total_original_pages: int = 0
    total_printed_pages: int = 0   # after copies
    total_sheets: int = 0
    merged_path: str = ""

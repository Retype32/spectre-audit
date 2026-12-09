"""
pages/discovery — AmountDiscoveryPage.
"""

import datetime
import logging
import os

from openpyxl import load_workbook

try:
    import xlrd
except ImportError:
    xlrd = None

from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget
)

from config import EXTERNAL_REPORTS_BASE_FOLDER, EXTERNAL_REPORTS_CONFIG, XLRD_AVAILABLE
from utils import msg_err, msg_info, msg_warn
from utils_core import clean_id, parse_date
from widgets import Card, DataTable, DetailDialog, FieldLabel, StatusPill, run_in_background


def _to_float(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        try:
            return float(v)
        except (ValueError, TypeError):
            return None
    s = str(v).strip()
    if not s:
        return None
    cleaned = (
        s.replace("\u20ac", "").replace("$", "").replace("\u00a3", "")
        .replace(",", "").replace(" ", "")
    )
    try:
        return float(cleaned)
    except ValueError:
        return None


def _read_xlsx(fp):
    try:
        wb = load_workbook(fp, data_only=True, read_only=True)
        ws = wb.worksheets[0]
        b2 = ws["B2"].value
        rows = []
        for i, r in enumerate(ws.iter_rows(min_row=1, max_col=6, values_only=True), start=1):
            r = list(r) + [None] * (6 - len(r))
            rows.append((i, r[0], r[1], r[2], r[3], r[4], r[5]))
        try:
            wb.close()
        except OSError as exc:
            logging.debug("Discovery: wb.close failed for %s: %s", fp, exc)
        return b2, rows
    except Exception as e:
        logging.warning("Discovery: cannot read xlsx %s: %s", fp, e)
        return None, []


def _read_xls(fp):
    if not XLRD_AVAILABLE or xlrd is None:
        return None, []
    try:
        wb = xlrd.open_workbook(fp)
        ws = wb.sheet_by_index(0)
        b2 = None
        if ws.nrows > 1 and ws.ncols > 1:
            cv = ws.cell_value(1, 1)
            ct = ws.cell_type(1, 1)
            if ct == 3:
                try:
                    tup = xlrd.xldate_as_tuple(cv, wb.datemode)
                    b2 = datetime.datetime(*tup)
                except (ValueError, TypeError):
                    b2 = cv
            else:
                b2 = cv
        rows = []
        for i in range(ws.nrows):
            vals = [ws.cell_value(i, c) if c < ws.ncols else None for c in range(6)]
            rows.append((i + 1, vals[0], vals[1], vals[2], vals[3], vals[4], vals[5]))
        return b2, rows
    except Exception as e:
        logging.warning("Discovery: cannot read xls %s: %s", fp, e)
        return None, []


def _run_discovery_worker(cust1_base, yr, sd, ed, f_id, f_name, f_amount_raw, f_amount_num):
    """Background folder & workbook search for AmountDiscoveryPage."""
    files_seen = files_in_range = files_skipped = matches = 0
    records = []
    table_rows = []

    for loc in EXTERNAL_REPORTS_CONFIG.keys():
        lf = os.path.join(cust1_base, loc, yr)
        if not os.path.exists(lf):
            continue
        for root, _, files in os.walk(lf):
            for fname in files:
                if fname.startswith("~$"):
                    continue
                low = fname.lower()
                if not low.endswith((".xls", ".xlsx")):
                    continue
                fp = os.path.join(root, fname)
                files_seen += 1

                b2_raw, rows = _read_xls(fp) if low.endswith(".xls") else _read_xlsx(fp)
                if not rows:
                    files_skipped += 1
                    continue
                b2_date = parse_date(b2_raw)
                if b2_date is None:
                    files_skipped += 1
                    continue
                if not (sd <= b2_date <= ed):
                    continue
                files_in_range += 1

                rep_date_str = b2_date.strftime("%d/%m/%Y")
                for (row_idx, a, b, c_val, d, e, f) in rows:
                    amount_num = _to_float(d)
                    if amount_num is None or amount_num <= 0:
                        continue

                    if f_id and clean_id(a) != f_id:
                        continue

                    if f_name:
                        b_str = "" if b is None else str(b).lower()
                        if f_name not in b_str:
                            continue

                    if f_amount_raw:
                        if f_amount_num is not None:
                            if amount_num != f_amount_num:
                                continue
                        elif str(d).strip() != f_amount_raw:
                            continue

                    loc_id_disp = clean_id(a)
                    loc_name_disp = "" if b is None else str(b)
                    amount_disp = int(d) if isinstance(d, float) and d.is_integer() else d

                    rec = {
                        "Date": rep_date_str,
                        "Location ID": loc_id_disp,
                        "Location Name": loc_name_disp,
                        "Expected Notes": c_val,
                        "Actual Notes": d,
                        "Col E": e,
                        "Col F": f,
                        "Report Name": fname,
                        "Report Folder Path": root,
                        "Full Path": fp,
                        "Region": loc,
                        "_line": row_idx,
                    }
                    records.append(rec)
                    table_rows.append((
                        {
                            "Date": rep_date_str,
                            "Location ID": loc_id_disp,
                            "Location Name": loc_name_disp,
                            "Amount": amount_disp,
                            "Report Name": fname,
                            "Folder Path": root,
                        },
                        {"_rd": rec},
                    ))
                    matches += 1

    return {
        "records": records,
        "table_rows": table_rows,
        "files_seen": files_seen,
        "files_in_range": files_in_range,
        "files_skipped": files_skipped,
        "matches": matches,
    }


class AmountDiscoveryPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._active_worker = None
        outer = QVBoxLayout(self); outer.setContentsMargins(20, 16, 20, 16); outer.setSpacing(14)

        cfg = Card("Search", "search Customer1 reports by date range + optional Location ID / Name / Amount")
        r1 = QHBoxLayout(); r1.setSpacing(10)
        r1.addWidget(FieldLabel("Start"))
        self.start = QLineEdit(); self.start.setPlaceholderText("DD/MM/YYYY"); self.start.setMaximumWidth(150)
        r1.addWidget(self.start)
        r1.addWidget(FieldLabel("End"))
        self.end = QLineEdit(); self.end.setPlaceholderText("DD/MM/YYYY"); self.end.setMaximumWidth(150)
        r1.addWidget(self.end)
        r1.addWidget(FieldLabel("Year"))
        cy = datetime.datetime.now().year
        self.year_combo = QComboBox()
        for y in range(cy - 2, cy + 2):
            self.year_combo.addItem(str(y))
        self.year_combo.setCurrentText(str(cy)); self.year_combo.setMaximumWidth(110)
        r1.addWidget(self.year_combo)
        r1.addStretch()
        cfg.body.addLayout(r1)

        r2 = QHBoxLayout(); r2.setSpacing(10)
        r2.addWidget(FieldLabel("Location ID"))
        self.f_id = QLineEdit(); self.f_id.setPlaceholderText("e.g. 12345 (exact)"); self.f_id.setMaximumWidth(180)
        r2.addWidget(self.f_id)
        r2.addWidget(FieldLabel("Loc Name"))
        self.f_name = QLineEdit(); self.f_name.setPlaceholderText("partial, case-insensitive"); self.f_name.setMaximumWidth(260)
        r2.addWidget(self.f_name)
        r2.addWidget(FieldLabel("Amount"))
        self.f_amount = QLineEdit(); self.f_amount.setPlaceholderText("exact"); self.f_amount.setMaximumWidth(140)
        r2.addWidget(self.f_amount)
        r2.addStretch()
        cfg.body.addLayout(r2)

        r3 = QHBoxLayout(); r3.setSpacing(10)
        self._search_btn = QPushButton("Search"); self._search_btn.setObjectName("primary")
        self._search_btn.setMinimumHeight(36); self._search_btn.setMinimumWidth(140)
        self._search_btn.clicked.connect(self.run_discovery); r3.addWidget(self._search_btn)
        cb = QPushButton("Clear"); cb.setMinimumHeight(36); cb.setMinimumWidth(100)
        cb.clicked.connect(self.clear_results); r3.addWidget(cb)
        r3.addWidget(QLabel("  uses Customer1 Path from External Reports tab"))
        r3.addStretch()
        self.status = StatusPill("Enter date range, optional filters, click Search", "muted")
        r3.addWidget(self.status)
        cfg.body.addLayout(r3)
        outer.addWidget(cfg)

        rc = Card("Results", "double-click a row to view full Excel line")
        self.table = DataTable(("Date", "Location ID", "Location Name", "Amount", "Report Name", "Folder Path"))
        self.table.set_column_width("Date", 100)
        self.table.set_column_width("Location ID", 110)
        self.table.set_column_width("Location Name", 220)
        self.table.set_column_width("Amount", 110)
        self.table.set_column_width("Report Name", 280)
        self.table.rowDoubleClicked.connect(self._show_detail)
        rc.body.addWidget(self.table)
        outer.addWidget(rc, 1)

    def clear_results(self):
        self.table.clear(); self.app.discovery_results = []
        self.status.set("Cleared", "muted")

    def run_discovery(self):
        self.table.clear(); self.app.discovery_results = []
        sd_str = self.start.text().strip()
        ed_str = self.end.text().strip()
        if not sd_str or not ed_str:
            msg_warn(self, "Missing", "Enter both Start and End Date"); return
        try:
            sd = datetime.datetime.strptime(sd_str, "%d/%m/%Y").date()
            ed = datetime.datetime.strptime(ed_str, "%d/%m/%Y").date()
        except ValueError:
            msg_err(self, "Invalid", "Use DD/MM/YYYY for both dates"); return
        if sd > ed:
            msg_err(self, "Invalid", "Start must be ≤ End"); return

        f_id = self.f_id.text().strip()
        f_name = self.f_name.text().strip().lower()
        f_amount_raw = self.f_amount.text().strip()
        f_amount_num = _to_float(f_amount_raw) if f_amount_raw else None

        yr = self.year_combo.currentText()
        ext_page = self.app.pages.get("external")
        cust1_base = ext_page.customer1_path.text().strip() if ext_page else EXTERNAL_REPORTS_BASE_FOLDER
        if not cust1_base or not os.path.exists(cust1_base):
            msg_err(self, "Path", f"Customer1 Path does not exist: {cust1_base}"); return

        self._search_btn.setEnabled(False)
        self.status.set(f"Scanning {yr} {sd_str}–{ed_str}...", "warning")

        def _on_done(payload):
            self.app.discovery_results = payload["records"]
            for row, meta in payload["table_rows"]:
                self.table.add_row(row, meta=meta)
            matches = payload["matches"]
            files_in_range = payload["files_in_range"]
            files_seen = payload["files_seen"]
            files_skipped = payload["files_skipped"]
            self.status.set(
                f"{matches} match(es) | {files_in_range}/{files_seen} files in range | {files_skipped} skipped",
                "success" if matches else "warning",
            )
            if matches == 0:
                msg_info(
                    self,
                    "No Matches",
                    f"No matching rows found.\n\n"
                    f"Files scanned: {files_seen}\nFiles in date range: {files_in_range}\n"
                    f"Files skipped: {files_skipped}",
                )

        def _on_err(exc):
            msg_err(self, "Error", str(exc))
            self.status.set(f"Error: {exc}", "danger")

        def _on_finish():
            self._search_btn.setEnabled(True)
            self._active_worker = None

        self._active_worker = run_in_background(
            _run_discovery_worker,
            cust1_base, yr, sd, ed, f_id, f_name, f_amount_raw, f_amount_num,
            on_result=_on_done,
            on_error=_on_err,
            on_finished=_on_finish,
        )

    def _show_detail(self, displayed):
        rep = displayed.get("Report Name")
        date = displayed.get("Date")
        for rec in self.app.discovery_results:
            if rec.get("Report Name") == rep and rec.get("Date") == date:
                if displayed.get("Location ID") == rec.get("Location ID"):
                    title = (
                        f"{rec.get('Location Name') or rec.get('Location ID') or 'Row'} · "
                        f"Line {rec.get('_line', '?')}"
                    )
                    ordered = {
                        "Date":               rec.get("Date", ""),
                        "Location ID (A)":    rec.get("Location ID", ""),
                        "Location Name (B)":  rec.get("Location Name", ""),
                        "Expected Notes (C)": rec.get("Expected Notes", ""),
                        "Actual Notes (D)":   rec.get("Actual Notes", ""),
                        "Col E":              rec.get("Col E", ""),
                        "Col F":              rec.get("Col F", ""),
                        "Report Name":        rec.get("Report Name", ""),
                        "Report Folder Path": rec.get("Report Folder Path", ""),
                        "Full Path":          rec.get("Full Path", ""),
                        "Region":             rec.get("Region", ""),
                        "_line":              rec.get("_line", ""),
                    }
                    DetailDialog.show_row(self.app, title, ordered)
                    return

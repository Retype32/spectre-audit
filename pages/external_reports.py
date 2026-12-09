"""
pages/external_reports — ExternalReportsPage.
"""

import datetime
import logging
import os
import re
import shutil

from openpyxl import load_workbook

try:
    import xlrd
except ImportError:
    xlrd = None

from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget
)

from config import (
    CUSTOMER2_BASE,
    DAILY_LEDGER_FOLDER,
    DEFAULT_LEDGER_TEMPLATE,
    DEFAULT_OPERATOR_TAG,
    EXTERNAL_REPORTS_BASE_FOLDER,
    EXTERNAL_REPORTS_CONFIG,
    REGION2_ALT_AMOUNTS,
    XLRD_AVAILABLE,
)
from utils import msg_err, msg_info, msg_warn, msg_yes, open_file_in_default_app
from utils_core import parse_date
from widgets import Card, DataTable, FieldLabel, StatusPill, run_in_background


def _file_matches_date(fp: str, filename: str, scan_date: datetime.date) -> bool:
    """Match a report file by filename date (DD.MM.YYYY) first, falling back to mtime."""
    match = re.search(r"\d{2}\.\d{2}\.\d{4}", filename)
    if match:
        parsed = parse_date(match.group())
        if parsed is not None:
            return parsed == scan_date
    try:
        return datetime.datetime.fromtimestamp(os.path.getmtime(fp)).date() == scan_date
    except OSError:
        return False


def _scan_external_reports_worker(cust1_base: str, cust2_base: str, cdest: str, yr: str, scan_date: datetime.date):
    """Pure-Python scan of Customer1 & Customer2 folders (safe to run off UI thread)."""
    os.makedirs(cdest, exist_ok=True)
    results = []
    table_rows = []
    ff, fc = 0, 0

    for loc, cfg in EXTERNAL_REPORTS_CONFIG.items():
        lf = os.path.join(cust1_base, loc, yr)
        if not os.path.exists(lf):
            continue
        for root, _, files in os.walk(lf):
            for file in files:
                if file.startswith("~$") or not file.lower().endswith((".xls", ".xlsx")):
                    continue
                fp = os.path.join(root, file)
                if not _file_matches_date(fp, file, scan_date):
                    continue
                ff += 1
                try:
                    nm = os.path.basename(fp)
                    dst = os.path.join(cdest, nm)
                    base, ext = os.path.splitext(nm)
                    i = 1
                    while os.path.exists(dst):
                        dst = os.path.join(cdest, f"{base} ({i}){ext}")
                        i += 1
                    shutil.copy2(fp, dst)
                    fc += 1
                except OSError as exc:
                    logging.warning("Copy error %s: %s", fp, exc)

                match = re.search(r"\d{2}\.\d{2}\.\d{4}", file)
                fdate = match.group() if match else scan_date.strftime("%d.%m.%Y")
                is_alt = "ALT" in file.upper()
                cl, st, en = cfg["tickets"]
                if loc == "Region2" and is_alt:
                    amcfg = REGION2_ALT_AMOUNTS
                    dloc = "Customer1 Region2 Alt"
                    st, en = 7, 39
                else:
                    amcfg = cfg["amounts"]
                    dloc = f"Customer1 {loc}"
                dens = {k: 0 for k in amcfg}
                tc = 0
                try:
                    if file.lower().endswith(".xls") and XLRD_AVAILABLE and xlrd is not None:
                        wb = xlrd.open_workbook(fp)
                        ws = wb.sheet_by_index(0)
                        ci = ord(cl) - 65
                        for r in range(st - 1, en):
                            if r < ws.nrows and ws.cell_value(r, ci) not in ("", None):
                                tc += 1
                        for d, cell in amcfg.items():
                            if isinstance(cell, str):
                                rr, cc2 = int(cell[1:]) - 1, ord(cell[0]) - 65
                                if rr < ws.nrows:
                                    dens[d] = ws.cell_value(rr, cc2) or 0
                    else:
                        wb = load_workbook(fp, data_only=True)
                        ws = wb.worksheets[0]
                        for r in range(st, en + 1):
                            if ws[f"{cl}{r}"].value not in ("", None):
                                tc += 1
                        for d, cell in amcfg.items():
                            if isinstance(cell, str):
                                dens[d] = ws[cell].value or 0
                except Exception as exc:
                    logging.error("Read error %s: %s", fp, exc)
                    continue

                res = {
                    "location": dloc,
                    "tickets": tc,
                    "date": fdate,
                    "amounts": [dens.get(d, 0) for d in ["500", "200", "100", "50", "20", "10", "5"]],
                    "coins": dens.get("Coins", ""),
                    "text": f"{DEFAULT_OPERATOR_TAG} {dloc} ({tc}) {fdate}",
                }
                results.append(res)
                table_rows.append({
                    "Location": dloc, "Tickets": tc, "Date": fdate,
                    "500": dens.get("500", 0), "200": dens.get("200", 0),
                    "100": dens.get("100", 0), "50": dens.get("50", 0),
                    "20": dens.get("20", 0), "10": dens.get("10", 0),
                    "5": dens.get("5", 0), "Coins": dens.get("Coins", ""),
                })

    c2_year_dir = os.path.join(cust2_base, yr)
    if os.path.exists(c2_year_dir):
        for root, _, files in os.walk(c2_year_dir):
            for file in files:
                if file.startswith("~$") or not file.lower().endswith((".xls", ".xlsx")):
                    continue
                fp = os.path.join(root, file)
                if not _file_matches_date(fp, file, scan_date):
                    continue
                ff += 1
                match = re.search(r"\d{2}\.\d{2}\.\d{4}", file)
                fdate = match.group() if match else scan_date.strftime("%d.%m.%Y")
                dens = {d: 0 for d in ["500", "200", "100", "50", "20", "10", "5"]}
                coins = ""
                tc = 0
                try:
                    if file.lower().endswith(".xls") and XLRD_AVAILABLE and xlrd is not None:
                        wb = xlrd.open_workbook(fp)
                        ws = wb.sheet_by_index(0)
                        for r in range(9, 48):
                            if r < ws.nrows and ws.cell_value(r, 1) not in ("", None):
                                tc += 1
                        if ws.nrows > 51:
                            for idx2, d in enumerate(["500", "200", "100", "50", "20", "10", "5"]):
                                dens[d] = ws.cell_value(51, 3 + idx2) or 0
                            coins = ws.cell_value(51, 11) or ""
                    else:
                        wb = load_workbook(fp, data_only=True)
                        ws = wb.worksheets[0]
                        for r in range(10, 49):
                            if ws[f"B{r}"].value not in ("", None):
                                tc += 1
                        for ch, d in zip("DEFGHIJ", ["500", "200", "100", "50", "20", "10", "5"]):
                            dens[d] = ws[f"{ch}52"].value or 0
                        coins = ws["L52"].value or ""
                except Exception as exc:
                    logging.error("Customer2 error %s: %s", fp, exc)
                    continue

                res = {
                    "location": "Customer2",
                    "tickets": tc,
                    "date": fdate,
                    "amounts": [dens[d] for d in ["500", "200", "100", "50", "20", "10", "5"]],
                    "coins": coins,
                    "text": f"{DEFAULT_OPERATOR_TAG} Customer2 ({tc}) {fdate}",
                }
                results.append(res)
                table_rows.append({
                    "Location": "Customer2", "Tickets": tc, "Date": fdate,
                    "500": dens["500"], "200": dens["200"], "100": dens["100"],
                    "50": dens["50"], "20": dens["20"], "10": dens["10"],
                    "5": dens["5"], "Coins": coins,
                })

    return {"results": results, "table_rows": table_rows, "ff": ff, "fc": fc}


class ExternalReportsPage(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._active_worker = None
        outer = QVBoxLayout(self); outer.setContentsMargins(20, 16, 20, 16); outer.setSpacing(14)

        # Config card
        cfg = Card("Scan Configuration")
        r1 = QHBoxLayout(); r1.setSpacing(10)
        r1.addWidget(FieldLabel("Scan Date"))
        self.scan_date = QLineEdit(); self.scan_date.setPlaceholderText("DD/MM/YYYY"); self.scan_date.setMaximumWidth(140)
        r1.addWidget(self.scan_date)
        r1.addWidget(FieldLabel("Year"))
        cy = datetime.datetime.now().year
        self.year_combo = QComboBox()
        for y in range(cy - 2, cy + 2):
            self.year_combo.addItem(str(y))
        self.year_combo.setCurrentText(str(cy)); self.year_combo.setMaximumWidth(110)
        r1.addWidget(self.year_combo)
        r1.addWidget(FieldLabel("Ledger Date"))
        self.ledger_date = QLineEdit(); self.ledger_date.setPlaceholderText("DD/MM/YYYY"); self.ledger_date.setMaximumWidth(140)
        r1.addWidget(self.ledger_date)
        r1.addStretch()
        self._scan_btn = QPushButton("Scan Files"); self._scan_btn.setObjectName("primary"); self._scan_btn.setMinimumWidth(140)
        self._scan_btn.clicked.connect(self.scan_external_files); r1.addWidget(self._scan_btn)
        cfg.body.addLayout(r1)

        def _path_row(label, default):
            lay = QHBoxLayout(); lay.setSpacing(8)
            lay.addWidget(FieldLabel(label))
            ent = QLineEdit(); ent.setText(default); ent.setMinimumWidth(420)
            lay.addWidget(ent, 1)
            br = QPushButton("..."); br.setMaximumWidth(40)
            br.clicked.connect(lambda: self._browse(ent))
            lay.addWidget(br)
            cfg.body.addLayout(lay)
            return ent

        self.customer1_path = _path_row("Customer1 Path", EXTERNAL_REPORTS_BASE_FOLDER)
        self.customer2_path = _path_row("Customer2", CUSTOMER2_BASE)
        desktop_default = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Desktop")
        self.copy_path = _path_row("Copy To", os.path.join(desktop_default, "External Reports"))

        ledger_row = QHBoxLayout(); ledger_row.setSpacing(8)
        ledger_row.addWidget(FieldLabel("Ledger Folder"))
        self.ledger_folder = QLineEdit(); self.ledger_folder.setText(DAILY_LEDGER_FOLDER); self.ledger_folder.setMinimumWidth(280)
        ledger_row.addWidget(self.ledger_folder)
        ledger_row.addWidget(FieldLabel("Template"))
        self.ledger_template = QLineEdit(); self.ledger_template.setText(DEFAULT_LEDGER_TEMPLATE)
        self.ledger_template.setMinimumWidth(280)
        ledger_row.addWidget(self.ledger_template, 1)
        cfg.body.addLayout(ledger_row)
        outer.addWidget(cfg)

        results_card = Card("Scan Results", "")
        self.results_table = DataTable(("Location", "Tickets", "Date",
                                        "500", "200", "100", "50", "20", "10", "5", "Coins"))
        self.results_table.set_column_width("Location", 160)
        for c in ("Tickets", "Date"):
            self.results_table.set_column_width(c, 80)
        for c in ("500", "200", "100", "50", "20", "10", "5", "Coins"):
            self.results_table.set_column_width(c, 60)
        results_card.body.addWidget(self.results_table)
        outer.addWidget(results_card, 1)

        action_card = Card()
        al = QHBoxLayout(); al.setSpacing(10)
        cb = QPushButton("Copy to Clipboard"); cb.clicked.connect(self.copy_results_to_clipboard); al.addWidget(cb)
        db = QPushButton("Create Daily Ledger"); db.setObjectName("success"); db.clicked.connect(self.create_ledger); al.addWidget(db)
        al.addStretch()
        self.status = StatusPill("Enter date, select year, click Scan", "muted")
        al.addWidget(self.status)
        action_card.body.addLayout(al)
        outer.addWidget(action_card)

    def _browse(self, line_edit):
        d = QFileDialog.getExistingDirectory(self, "Select Folder")
        if d:
            line_edit.setText(d)

    def scan_external_files(self):
        self.results_table.clear()
        self.app.external_results = []
        ds = self.scan_date.text().strip()
        if not ds:
            msg_warn(self, "Missing", "Enter scan date"); return
        try:
            scan_date = datetime.datetime.strptime(ds, "%d/%m/%Y").date()
        except ValueError:
            msg_err(self, "Invalid", "Use DD/MM/YYYY"); return

        yr = self.year_combo.currentText()
        cust1_base = self.customer1_path.text().strip()
        cust2_base = self.customer2_path.text().strip()
        cdest = self.copy_path.text().strip()

        self._scan_btn.setEnabled(False)
        self.status.set(f"Scanning {yr}...", "warning")

        def _on_done(payload):
            self.app.external_results = payload["results"]
            for row in payload["table_rows"]:
                self.results_table.add_row(row)
            ff, fc = payload["ff"], payload["fc"]
            self.status.set(f"✓ {ff} files in {yr} ({fc} copied)", "success")
            if not self.app.external_results:
                msg_info(self, "None", f"No files for {ds} in {yr}")
            else:
                msg_info(self, "Done", f"{len(self.app.external_results)} entries · {fc} copied")

        def _on_err(exc):
            msg_err(self, "Error", str(exc))
            self.status.set(f"Error: {exc}", "danger")

        def _on_finish():
            self._scan_btn.setEnabled(True)
            self._active_worker = None

        self._active_worker = run_in_background(
            _scan_external_reports_worker,
            cust1_base, cust2_base, cdest, yr, scan_date,
            on_result=_on_done,
            on_error=_on_err,
            on_finished=_on_finish,
        )

    def copy_results_to_clipboard(self):
        if not self.app.external_results:
            msg_warn(self, "No Data", "Run scan first"); return
        lines = []
        for r in self.app.external_results:
            lines.append(r["text"])
            lines.append("\t".join(str(a) for a in r["amounts"]))
            if r["coins"] != "":
                lines.append(f"Coins:\t{r['coins']}")
            lines.append("-" * 50)
        QApplication.clipboard().setText("\n".join(lines))
        msg_info(self, "Copied", "Copied to clipboard")

    def create_ledger(self):
        if not self.app.external_results:
            msg_warn(self, "No Data", "Run scan first"); return
        try:
            dds = self.ledger_date.text().strip()
            if not dds:
                msg_warn(self, "Missing", "Enter ledger date"); return
            try:
                dd = datetime.datetime.strptime(dds, "%d/%m/%Y").date()
            except ValueError:
                msg_err(self, "Invalid", "Use DD/MM/YYYY"); return
            db = self.ledger_folder.text().strip()
            tn = self.ledger_template.text().strip()
            yf = os.path.join(db, str(dd.year))
            mf = os.path.join(yf, f"{dd.month}. {dd.strftime('%B')} {dd.year}")
            os.makedirs(mf, exist_ok=True)
            dfn = f"Mini Ledger Master {dd.strftime('%d.%m.%Y')}.xlsx"
            dp = os.path.join(mf, dfn)
            if os.path.exists(dp) and not msg_yes(self, "Exists", f"Overwrite?\n{dp}"):
                return
            desktop_default = os.path.join(os.environ.get("USERPROFILE", os.path.expanduser("~")), "Desktop")
            tp = os.path.join(desktop_default, tn)
            if not os.path.exists(tp):
                tp, _ = QFileDialog.getOpenFileName(self, "Select Template", tn, "Excel (*.xlsx);;All (*.*)")
                if not tp:
                    return
            shutil.copy2(tp, dp)
            wb = load_workbook(dp)
            dstr = dd.strftime("%d.%m.%Y")
            for tab in ("Vault COIN", "Vault NOTES"):
                if tab in wb.sheetnames:
                    wb[tab]["H3"] = dstr
            if len(wb.worksheets) > 6:
                ws = wb.worksheets[6]
                row = 16
                for r in self.app.external_results:
                    ws[f"A{row}"] = r["text"]
                    for i, val in enumerate(r["amounts"], start=2):
                        if val and val != 0:
                            ws.cell(row=row, column=i, value=val)
                    if r["coins"] != "" and r["coins"] != 0:
                        ws[f"T{row}"] = r["coins"]
                    row += 1
            wb.save(dp)
            msg_info(self, "Created", f"Daily ledger saved to:\n{dp}")
            if msg_yes(self, "Open?", "Open daily ledger?"):
                open_file_in_default_app(dp)
        except Exception as e:
            logging.exception("Unhandled exception"); msg_err(self, "Error", str(e))

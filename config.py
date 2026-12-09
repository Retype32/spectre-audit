"""
config.py — application-wide constants, paths, and version info.

Edit this file to change folder paths, switch between TEST and production
mode, or update Automation Process 2 paths. No business logic lives here.
"""
import os
import datetime
import logging
from pathlib import Path

# =============================================================================
# APP CONFIG
# =============================================================================

APP_VERSION = "Spectre v2.0"
VERSION_MODE = "TEST"  # "TEST" → uses Desktop/Audit_System_Files ; else use SPECTRE_BASE_PATH

if VERSION_MODE == "TEST":
    DESKTOP = os.path.join(os.environ.get('USERPROFILE', os.path.expanduser('~')), 'Desktop')
    BASE_PATH = os.path.join(DESKTOP, "Audit_System_Files")
else:
    BASE_PATH = os.path.normpath(
        os.environ.get("SPECTRE_BASE_PATH", os.path.join(os.path.expanduser("~"), "Audit_System_Files"))
    )

# Optional password for destructive actions in Cashier Database.
# Set the SPECTRE_ADMIN_PASSWORD environment variable before launching.
ADMIN_PASSWORD = os.environ.get("SPECTRE_ADMIN_PASSWORD", "")

REQUIRED_FOLDERS = ["Cashiers Database", "Discrepancies Database",
                    "Slip Audits", "Integrity Reports", "logs"]


def init_workspace(base_path: str | None = None) -> None:
    """Create the required working subdirectories under base_path."""
    root = base_path or BASE_PATH
    for folder in REQUIRED_FOLDERS:
        try:
            os.makedirs(os.path.join(root, folder), exist_ok=True)
        except OSError as exc:
            logging.warning("init_workspace: could not create %s: %s", folder, exc)


# Core DB / column names (Integrity module)
PREFERENCES_FILE        = os.path.join(BASE_PATH, "preferences.json")
DATABASE_FILE           = os.path.join(BASE_PATH, "Cashiers Database", "Database.csv")
DISCREPANCY_DB_PATH     = os.path.join(BASE_PATH, "Discrepancies Database")
SLIP_AUDIT_PATH         = os.path.join(BASE_PATH, "Slip Audits")
SLIP_HISTORY_DB         = os.path.join(SLIP_AUDIT_PATH, "Audit_Database.csv")
PERFORMANCE_HISTORY_DB  = os.path.join(SLIP_AUDIT_PATH, "Performance_History.csv")
CUSTOMER_DISC_DB        = os.path.join(DISCREPANCY_DB_PATH, "Customer_Discrepancy_DB.csv")
DUPLICATE_VERDICTS_DB   = os.path.join(DISCREPANCY_DB_PATH, "duplicate_verdicts.csv")
ALL_DISC_DB             = os.path.join(DISCREPANCY_DB_PATH, "All_Discrepancies_DB.csv")
MISTAKES_DB             = os.path.join(DISCREPANCY_DB_PATH, "mistakes.csv")

# Mistake types and their penalty severity (points deducted from final score)
MISTAKE_TYPES = {
    "duplicate_slip":     {"label": "Duplicate Slip",      "points": 12},
    "miscredit":          {"label": "Miscredit",           "points": 12},
    "money_lost":         {"label": "Money Lost",          "points": 15},
    "slip_not_processed": {"label": "Slip Not Processed",  "points":  8},
    "small_mistake":      {"label": "Small Mistake",       "points":  3},
}

EXPECTED_TOTAL = "Expected Total"
OPERATOR = "Operator Id"
WALLET = "Wallet Number"
LODGEMENT = "Lodgement Slip Number"
AMOUNT = "Total Processed"
COL_DISC = "Discrepancy"
DATE_COL = "Processed Date"
CUSTOMER_ID  = "Customer ID"
CUSTOMER_LOC = "Customer Location"

# External / Secondary Processing Reports config (per-region workbook cell mappings)
EXTERNAL_REPORTS_CONFIG = {
    "Region1": {"tickets": ("C", 7, 34),  "amounts": {"500": 0, "200": 0, "100": "I13", "50": "I14", "20": "I15", "10": "I16", "5": "I17", "Coins": "I19"}},
    "Region2": {"tickets": ("C", 7, 214), "amounts": {"500": 0, "200": 0, "100": "I9",  "50": "I10", "20": "I11", "10": "I12", "5": "I13"}},
    "Region3": {"tickets": ("C", 7, 45),  "amounts": {"500": 0, "200": 0, "100": 0,     "50": "I9",  "20": "I10", "10": "I11", "5": "I12", "Coins": "I14"}},
    "Region4": {"tickets": ("C", 7, 34),  "amounts": {"500": 0, "200": 0, "100": "I9",  "50": "I10", "20": "I11", "10": "I12", "5": "I13", "Coins": "I15"}},
    "Region5": {"tickets": ("C", 7, 30),  "amounts": {"500": 0, "200": 0, "100": "I9",  "50": "I10", "20": "I11", "10": "I12", "5": "I13", "Coins": "I15"}},
}
REGION2_ALT_AMOUNTS = {"500": 0, "200": 0, "100": 0, "50": "I9", "20": "I10", "10": "I11", "5": "I12"}
EXTERNAL_REPORTS_BASE_FOLDER = os.path.join(BASE_PATH, "External Reports", "Customer1")
CUSTOMER2_BASE = os.path.join(BASE_PATH, "External Reports", "Customer2")
DAILY_LEDGER_FOLDER = os.path.join(BASE_PATH, "Daily Ledgers")
DEFAULT_LEDGER_TEMPLATE = "Mini Ledger Master Template.xlsx"
DEFAULT_OPERATOR_TAG = os.environ.get("SPECTRE_OPERATOR_TAG", "Cashier1 10001 (Station1)")

# Automation Process 2 paths
AUTO2_DATABASE_PATH = Path(BASE_PATH) / "Automation Process 2" / "Database.xlsx"
AUTO2_TEMPLATE_PATH = Path(BASE_PATH) / "Automation Process 2" / "Form Template.xlsx"
AUTO2_TRACKER_DIR   = Path(BASE_PATH) / "Automation Process 2"
AUTO2_OUTPUT_BASE   = Path(BASE_PATH) / "Automation Process 2" / "Output Forms"
_CURRENT_YEAR = datetime.date.today().year
AUTO2_ALLOWED_YEARS = [str(y) for y in range(_CURRENT_YEAR, _CURRENT_YEAR + 5)]


# =============================================================================
# LOGGING
# =============================================================================
def setup_logging():
    """Initialise the workspace folders and rotating log file in BASE_PATH/logs/.
    Called once from main.py at startup."""
    init_workspace()
    log_dir = os.path.join(BASE_PATH, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f"spectre_{datetime.date.today().strftime('%Y%m')}.log")
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)-7s | %(message)s',
        handlers=[logging.FileHandler(log_file, encoding='utf-8'), logging.StreamHandler()]
    )
    logging.info("=" * 60)
    logging.info(f"{APP_VERSION} starting (mode={VERSION_MODE})")


# =============================================================================
# OPTIONAL .xls SUPPORT
# =============================================================================
try:
    import xlrd  # noqa: F401
    XLRD_AVAILABLE = True
except ImportError:
    XLRD_AVAILABLE = False

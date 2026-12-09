"""
utils_core.py — Pure-Python helpers with NO Qt dependency.

These functions are safe to import in headless / test environments.
utils.py re-exports them for backwards compatibility.
"""
import datetime
import logging
import os
import re
import tempfile

import pandas as pd

_DATE_COLS = ["Processed Date", "Date", "Transaction Date", "Created Date"]
_DATE_FMTS = (
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d/%m/%y",
    "%d.%m.%y",
)
_EXTRACT_DATE_FMTS = ("%d/%m/%Y", "%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y", "%m/%d/%Y")


def clean_id(value) -> str:
    """Normalise numeric/float IDs such as 12345678.0 -> '12345678'."""
    if value is None:
        return ""
    s = str(value).strip()
    if not s or s.lower() in ("nan", "none"):
        return ""
    if s.endswith(".0"):
        s = s[:-2]
    try:
        f = float(s)
        if not pd.isna(f) and f.is_integer():
            return str(int(f))
    except (ValueError, TypeError):
        pass
    return s


def parse_date(value, formats: tuple[str, ...] = _DATE_FMTS) -> datetime.date | None:
    """Parse a date from a string, date/datetime object, or Excel serial number."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if hasattr(value, "date") and callable(value.date):
        try:
            d = value.date()
            if isinstance(d, datetime.date):
                return d
        except (TypeError, ValueError):
            pass
    if isinstance(value, (int, float)) and not pd.isna(value):
        try:
            return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(value))))
        except (OverflowError, ValueError):
            return None

    raw = str(value).strip()
    if not raw or raw.lower() in ("nan", "none", "nat"):
        return None
    token = raw.split()[0]
    for fmt in formats:
        try:
            return datetime.datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


def atomic_write_csv(df: pd.DataFrame, path: str | os.PathLike, index: bool = False) -> None:
    """Write a DataFrame to CSV atomically via a temporary file + os.replace()."""
    target = os.fspath(path)
    parent = os.path.dirname(os.path.abspath(target))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".csv_", suffix=".tmp", dir=parent)
    os.close(fd)
    try:
        df.to_csv(tmp_path, index=index)
        os.replace(tmp_path, target)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def load_db_map(database_file: str) -> dict:
    """Load Cashier ID -> Name map from a Database.csv path.

    Returns an empty dict if the file is missing.
    Raises ValueError if the file exists but is missing required columns.
    Logs a warning for individual rows whose ID cannot be normalised.
    """
    if not os.path.exists(database_file):
        logging.debug("load_db_map: database file not found at %r", database_file)
        return {}

    try:
        db = pd.read_csv(database_file, dtype=str)
    except Exception as exc:
        logging.error("load_db_map: could not read %r: %s", database_file, exc)
        raise

    missing = [c for c in ("Number", "Name") if c not in db.columns]
    if missing:
        msg = (
            f"load_db_map: {database_file!r} is missing required "
            f"column(s): {missing}.  Found: {list(db.columns)}"
        )
        logging.error(msg)
        raise ValueError(msg)

    db["Number"] = db["Number"].fillna("").str.strip()
    db["Name"] = db["Name"].fillna("").str.strip()
    db = db[(db["Number"] != "") & (db["Name"] != "")]

    out = {}
    for _, r in db.iterrows():
        n = r["Number"]
        if n.endswith(".0"):
            n = n[:-2]
        try:
            n = str(int(float(n)))
        except ValueError:
            logging.warning(
                "load_db_map: could not normalise ID %r — kept as-is", r["Number"]
            )
        out[n] = r["Name"]

    logging.debug("load_db_map: loaded %d cashier mappings", len(out))
    return out


def extract_report_date(df, date_col_primary: str = "Processed Date") -> str:
    """Extract a representative date string (DD.MM.YYYY) from a report dataframe.

    Tries the primary column first, then fallback column names, and a
    prioritised list of date formats.  Falls back to today's date and logs a
    warning so the fallback is visible in the log.
    """
    date_cols = [date_col_primary] + [c for c in _DATE_COLS if c != date_col_primary]

    for col in date_cols:
        if col not in df.columns:
            continue
        dates = df[col].dropna()
        if dates.empty:
            continue
        dv = dates.iloc[0]
        parsed = parse_date(dv, formats=_EXTRACT_DATE_FMTS)
        if parsed is not None:
            return parsed.strftime("%d.%m.%Y")
        logging.warning(
            "extract_report_date: value %r in column %r did not match any known format %s",
            dv,
            col,
            _EXTRACT_DATE_FMTS,
        )

    fallback = datetime.datetime.now().strftime("%d.%m.%Y")
    logging.warning(
        "extract_report_date: no parseable date column found (tried %s). Falling back to today: %s",
        date_cols,
        fallback,
    )
    return fallback


def load_transaction_report(
    path: str,
    xlrd_available: bool = True,
    operator_col: str = "Operator Id",
    wallet_col: str = "Wallet Number",
    lodgement_col: str = "Lodgement Slip Number",
    amount_col: str = "Total Processed",
) -> tuple[pd.DataFrame, str]:
    """Load an Excel/CSV report and auto-detect Cash Processing vs Type 2 Processing System."""
    low = path.lower()
    if low.endswith(".csv"):
        raw_df = pd.read_csv(path, encoding="utf-8", low_memory=False)
    elif low.endswith(".xls") and xlrd_available:
        raw_df = pd.read_excel(path, engine="xlrd")
    else:
        raw_df = pd.read_excel(path)

    if raw_df.empty:
        raise ValueError("File is empty")

    is_type2 = False
    df = None
    for i in range(min(15, len(raw_df))):
        rv = [str(x).strip() for x in raw_df.iloc[i].values]
        if any(ind in v for v in rv for ind in ("Container Seal", "Lodgement Number", "Seal")):
            df = raw_df.iloc[i + 1 :].copy()
            df.columns = raw_df.iloc[i].values
            df = df.rename(
                columns={
                    "User": operator_col,
                    "Seal": wallet_col,
                    "Lodgement Number": lodgement_col,
                    "Counted": amount_col,
                }
            )
            is_type2 = True
            break

    if df is None:
        df = raw_df.copy()

    source_kind = "Type 2 Processing System" if is_type2 else "Cash Processing"
    return df, source_kind


def analyze_integrity(
    raw_df: pd.DataFrame,
    cmap: dict | None = None,
    operator_col: str = "Operator Id",
    wallet_col: str = "Wallet Number",
    lodgement_col: str = "Lodgement Slip Number",
    amount_col: str = "Total Processed",
) -> dict:
    """Clean a transaction DataFrame and detect exact duplicates, suspicious patterns, and shared wallets."""
    if operator_col not in raw_df.columns:
        raise ValueError(f"'{operator_col}' not found")
    if amount_col not in raw_df.columns:
        raise ValueError(f"'{amount_col}' not found")

    df = raw_df.copy()
    report_date = extract_report_date(df)

    df = df.dropna(subset=[operator_col, amount_col])
    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce")
    df = df.dropna(subset=[amount_col])
    df[amount_col] = df[amount_col].round(2)
    df = df[df[amount_col] >= 1.0]

    if df.empty:
        return {
            "df": df,
            "report_date": report_date,
            "exact_dup_rows": [],
            "sus_rows": [],
            "shared_wallet_rows": [],
            "dup_pairs": 0,
            "sus_pairs": 0,
            "shared_count": 0,
        }

    denoms = [
        c
        for c in df.columns
        if any(x in str(c).lower() for x in ("100", "50", "20", "10", "5", "2", "1", "0.5", "0.2"))
    ]
    for col in denoms:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df[operator_col] = df[operator_col].map(clean_id)
    if wallet_col in df.columns:
        df[wallet_col] = (
            df[wallet_col].astype(str).str.strip().replace(["nan", "None", ""], "[EMPTY]")
        )
    else:
        df[wallet_col] = "[EMPTY]"

    df[lodgement_col] = (
        df[lodgement_col].astype(str).str.strip() if lodgement_col in df.columns else "[N/A]"
    )

    lookup = cmap or {}
    df["Cashier Name"] = df[operator_col].map(lookup).fillna(df[operator_col])

    def _row_dict(idx, row):
        d = {"_line": idx + 2}
        for col in row.index:
            d[col] = row[col]
        return d

    hr_keys = [k for k in [operator_col, wallet_col, lodgement_col, amount_col] + denoms if k in df.columns]
    exact = df[df.duplicated(subset=hr_keys, keep=False)].copy()

    sus_keys = [operator_col, wallet_col, amount_col]
    all_pot = df[df.duplicated(subset=sus_keys, keep=False)].copy()
    sus = all_pot[~all_pot.index.isin(exact.index)].copy()

    exact_dup_rows = []
    if not exact.empty:
        for _, grp in exact.groupby(hr_keys, dropna=False):
            if len(grp) < 2:
                continue
            for idx, r in grp.iterrows():
                exact_dup_rows.append(_row_dict(idx, r))

    sus_rows = []
    if not sus.empty:
        for _, grp in sus.groupby(sus_keys, dropna=False):
            if len(grp) < 2:
                continue
            for idx, r in grp.iterrows():
                sus_rows.append(_row_dict(idx, r))

    shared_wallet_rows = []
    shared_count = 0
    if wallet_col in df.columns:
        wc = df[df[wallet_col] != "[EMPTY]"].groupby(wallet_col)[operator_col].nunique()
        sw = wc[wc > 1]
        shared_count = len(sw)
        if shared_count:
            shared_wallet_rows = [
                _row_dict(i, r) for i, r in df[df[wallet_col].isin(sw.index)].iterrows()
            ]

    return {
        "df": df,
        "report_date": report_date,
        "exact_dup_rows": exact_dup_rows,
        "sus_rows": sus_rows,
        "shared_wallet_rows": shared_wallet_rows,
        "dup_pairs": len(exact) // 2 if len(exact) else 0,
        "sus_pairs": len(sus) // 2 if len(sus) else 0,
        "shared_count": shared_count,
    }


def parse_denoms(text: str) -> dict:
    """Parse free-text denomination breakdown (e.g. '€100 in 50s, €10.50 in coins') into a dict."""
    res = {k: 0.0 for k in ("500", "200", "100", "50", "20", "10", "5", "coins")}
    if not text:
        return res
    s = text.strip().replace("\u2019", "'").replace("\u20ac ", "\u20ac")
    parts = re.split(r",\s*", s)
    for p in parts:
        m_coins = re.search(r"\u20ac\s*([\d\.,]+)\s+in\s+coins?", p, re.IGNORECASE)
        m_note = re.search(r"\u20ac\s*([\d\.,]+)\s+in\s+(\d{1,3})'?s?", p, re.IGNORECASE)
        if m_coins:
            amt = float(m_coins.group(1).replace(",", "."))
            res["coins"] = round(res["coins"] + amt, 2)
        elif m_note:
            amt = float(m_note.group(1).replace(",", "."))
            d = m_note.group(2)
            if d in res:
                res[d] = round(res[d] + amt, 2)
    return res

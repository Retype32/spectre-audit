"""
verdicts.py — Duplicate verdict persistence helpers.

Pure-Python, no Qt dependency.  Shared by integrity.py (which writes
verdicts) and any analytics module that needs to read them.
"""
import datetime
import logging
import os

import pandas as pd

from config import DUPLICATE_VERDICTS_DB
from utils_core import atomic_write_csv


def verdict_key(report_date, op_id, slip, amount) -> str:
    """Return a stable string key for one duplicate group."""
    return f"{report_date}|{op_id}|{slip}|{round(float(amount), 2)}"


def load_verdicts(db_path: str | None = None) -> dict:
    """Return {key: 'confirmed' | 'cleared'} from the verdicts CSV."""
    target = db_path or DUPLICATE_VERDICTS_DB
    try:
        if os.path.exists(target):
            vdf = pd.read_csv(target, dtype=str)
            return dict(zip(vdf["key"].fillna(""), vdf["verdict"].fillna("")))
    except (OSError, ValueError, KeyError) as exc:
        logging.warning("load_verdicts: could not read %r: %s", target, exc)
    return {}


def save_verdict(key: str, cashier: str, verdict: str, db_path: str | None = None) -> None:
    """Upsert one verdict row into the verdicts CSV atomically."""
    target = db_path or DUPLICATE_VERDICTS_DB
    try:
        entry = {
            "key":         key,
            "cashier":     cashier,
            "verdict":     verdict,
            "reviewed_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        if os.path.exists(target):
            vdf = pd.read_csv(target, dtype=str)
            vdf = vdf[vdf["key"] != key]
            vdf = pd.concat([vdf, pd.DataFrame([entry])], ignore_index=True)
        else:
            vdf = pd.DataFrame([entry])
        atomic_write_csv(vdf, target, index=False)
    except Exception:
        logging.exception("save_verdict")

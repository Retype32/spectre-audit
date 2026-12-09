"""widgets package — reusable Qt components."""
from widgets.cards import Card, FieldLabel, StatCard, StatusPill, make_section_card
from widgets.data_table import DataFrameModel, DataTable
from widgets.dialogs import DetailDialog, FilteredRowsDialog
from widgets.worker import FunctionWorker, run_in_background

__all__ = [
    "Card", "StatCard", "FieldLabel", "StatusPill", "make_section_card",
    "DataFrameModel", "DataTable",
    "DetailDialog", "FilteredRowsDialog",
    "FunctionWorker", "run_in_background",
]

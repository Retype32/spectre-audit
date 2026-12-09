"""
widgets/worker.py — Lightweight QThreadPool worker for non-blocking background I/O.

Always keep Qt widget access on the main thread: pass plain Python inputs
to the worker function and handle UI updates in the on_result / on_error callbacks.
"""
import logging

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class WorkerSignals(QObject):
    finished = Signal()
    error = Signal(object)
    result = Signal(object)


class FunctionWorker(QRunnable):
    """Execute a pure-Python callable on Qt's global thread pool."""

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            res = self.fn(*self.args, **self.kwargs)
        except Exception as exc:
            logging.exception("Background worker error")
            self.signals.error.emit(exc)
        else:
            self.signals.result.emit(res)
        finally:
            self.signals.finished.emit()


def run_in_background(fn, *args, on_result=None, on_error=None, on_finished=None, **kwargs):
    """Schedule fn(*args, **kwargs) on the global QThreadPool and wire callbacks."""
    worker = FunctionWorker(fn, *args, **kwargs)
    if on_result is not None:
        worker.signals.result.connect(on_result)
    if on_error is not None:
        worker.signals.error.connect(on_error)
    if on_finished is not None:
        worker.signals.finished.connect(on_finished)
    QThreadPool.globalInstance().start(worker)
    return worker

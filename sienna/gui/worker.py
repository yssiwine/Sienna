"""Runs the solvers in a background thread so the window stays responsive."""
import time
import traceback

from PySide6.QtCore import QObject, QThread, Signal

from ..core import run, Cancelled


class SolverWorker(QObject):
    progress = Signal(str, float, str, object)  # kind, fraction, message, live data
    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, P, mesh=None):
        super().__init__()
        self.P = P
        self.mesh = mesh
        self._stop = False
        self._last = 0.0

    def stop(self):
        self._stop = True

    def _progress(self, kind, fr, msg, live=None):
        if self._stop:
            raise Cancelled()
        now = time.time()
        if live is not None or now - self._last > 0.12 or fr >= 1:
            self._last = now
            self.progress.emit(kind, fr, msg, live)

    def run(self):
        try:
            studies = run(self.P, self._progress, mesh=self.mesh)
            if self._stop:
                self.cancelled.emit()
            else:
                self.done.emit(studies)
        except Cancelled:
            self.cancelled.emit()
        except Exception as e:  # report any solver error in the log
            traceback.print_exc()
            self.failed.emit("%s: %s" % (type(e).__name__, e))


def start_worker(P, mesh, on_progress, on_done, on_failed, on_cancelled):
    thread = QThread()
    worker = SolverWorker(P, mesh)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.progress.connect(on_progress)
    worker.done.connect(on_done)
    worker.failed.connect(on_failed)
    worker.cancelled.connect(on_cancelled)
    for sig in (worker.done, worker.failed, worker.cancelled):
        sig.connect(thread.quit)
    thread.start()
    return thread, worker

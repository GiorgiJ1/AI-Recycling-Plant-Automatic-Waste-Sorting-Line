import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal


class AppContext(QObject):
    """Shared by all windows: the model, the controller, the plant and one timer."""

    ticked = pyqtSignal()

    def __init__(self, classifier, controller, plant, interval_ms=30, profile=False):
        super().__init__()
        self.classifier = classifier
        self.controller = controller
        self.plant = plant
        self.speed_factor = 1.0          # simulation speed (1.0 = normal)
        self.profile = profile

        self._last = time.monotonic()
        self._reset_profile(self._last)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start(interval_ms)

    def _on_timer(self):
        now = time.monotonic()
        period = now - self._last
        self._last = now
        dt = min(period, 0.1)             # never jump more than 0.1 s

        t0 = time.perf_counter()
        self.plant.tick(dt * self.speed_factor)
        t1 = time.perf_counter()
        self.ticked.emit()
        t2 = time.perf_counter()

        if self.profile:
            self._record(now, period, t1 - t0, t2 - t1)

    # ---------- profiling (python src/scada_app.py --profile) ----------
    def _reset_profile(self, now):
        self._p_start = now
        self._p_n = 0
        self._p_period = [0.0, 0.0]     # sum, max
        self._p_tick = [0.0, 0.0]
        self._p_emit = [0.0, 0.0]

    @staticmethod
    def _add(stat, value):
        stat[0] += value
        stat[1] = max(stat[1], value)

    def _record(self, now, period, tick_s, emit_s):
        self._p_n += 1
        self._add(self._p_period, period)
        self._add(self._p_tick, tick_s)
        self._add(self._p_emit, emit_s)

        if now - self._p_start >= 1.0:
            n = self._p_n
            print(
                f"fps {n:3d} | frame period avg {self._p_period[0] / n * 1000:5.1f} "
                f"max {self._p_period[1] * 1000:6.1f} ms | "
                f"simulation avg {self._p_tick[0] / n * 1000:5.1f} max {self._p_tick[1] * 1000:6.1f} ms | "
                f"window refresh avg {self._p_emit[0] / n * 1000:5.1f} max {self._p_emit[1] * 1000:6.1f} ms"
            )
            self._reset_profile(now)
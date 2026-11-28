import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal


class AppContext(QObject):
    """Shared by all windows: the model, the controller, the plant and one timer."""

    ticked = pyqtSignal()

    def __init__(self, classifier, controller, plant, interval_ms=30):
        super().__init__()
        self.classifier = classifier
        self.controller = controller
        self.plant = plant
        self.speed_factor = 1.0          # simulation speed (1.0 = normal)

        self._last = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_timer)
        self.timer.start(interval_ms)

    def _on_timer(self):
        now = time.monotonic()
        dt = min(now - self._last, 0.1)   # never jump more than 0.1 s
        self._last = now
        self.plant.tick(dt * self.speed_factor)
        self.ticked.emit()
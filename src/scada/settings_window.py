from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

# Measured on the validation set with threshold_sweep.py:
# threshold in percent -> (share of items the AI accepts %, accuracy of those items %)
SWEEP = {
    0: (100.0, 84.4), 5: (100.0, 84.4), 10: (100.0, 84.4), 15: (100.0, 84.4), 20: (100.0, 84.4),
    25: (99.9, 84.4), 30: (99.4, 84.7), 35: (97.9, 85.7), 40: (95.9, 86.7), 45: (92.6, 87.9),
    50: (88.7, 89.1), 55: (84.4, 90.5), 60: (79.6, 92.3), 65: (73.9, 94.0), 70: (68.5, 95.0),
    75: (61.6, 96.3), 80: (54.8, 96.9), 85: (41.7, 97.5), 90: (23.9, 98.3),
}


def effect_text(percent):
    if percent > 92:
        return "Above 90%: not measured in the validation sweep. Almost every item goes to the trash bin."
    key = int(round(percent / 5.0)) * 5
    accepted, accuracy = SWEEP[key]
    return (f"Measured on the validation set at about {key}%: the AI accepts {accepted:.1f}% of the items, "
            f"and {accuracy:.1f}% of those are sorted correctly. The rest goes to the trash bin.")


class SettingsWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("Settings window")
        self.resize(640, 560)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        layout.addWidget(self._build_rule_group())
        layout.addWidget(self._build_plant_group())
        layout.addWidget(self._build_actions_group())
        layout.addStretch(1)

    # ------------------------------------------------------------ groups
    def _build_rule_group(self):
        c = self.ctx.controller
        box = QGroupBox("Sorting rule: confidence threshold")
        layout = QVBoxLayout(box)

        row = QHBoxLayout()
        self.thr_slider = QSlider(Qt.Orientation.Horizontal)
        self.thr_slider.setRange(0, 95)
        self.thr_slider.setValue(int(round(c.threshold * 100)))
        self.thr_value = QLabel()
        self.thr_value.setMinimumWidth(50)
        self.thr_value.setStyleSheet("font-weight: bold; font-size: 16px;")
        row.addWidget(self.thr_slider, 1)
        row.addWidget(self.thr_value)
        layout.addLayout(row)

        self.thr_effect = QLabel()
        self.thr_effect.setWordWrap(True)
        self.thr_effect.setObjectName("muted")
        layout.addWidget(self.thr_effect)

        explain = QLabel("Items below the threshold go to the trash bin. "
                         "A higher threshold gives cleaner recycling bins but sorts fewer items automatically.")
        explain.setWordWrap(True)
        explain.setObjectName("muted")
        layout.addWidget(explain)

        self._update_threshold_labels(self.thr_slider.value())
        self.thr_slider.valueChanged.connect(self._on_threshold)
        self.thr_slider.sliderReleased.connect(
            lambda: self.ctx.plant.add_event(f"Settings: confidence threshold = {self.thr_slider.value()}%"))
        return box

    def _build_plant_group(self):
        c = self.ctx.controller
        p = self.ctx.plant
        box = QGroupBox("Plant")
        grid = QGridLayout(box)
        grid.setColumnStretch(1, 1)
        grid.setVerticalSpacing(10)

        # bin capacity
        grid.addWidget(QLabel("Bin capacity (items)"), 0, 0)
        self.capacity_spin = QSpinBox()
        self.capacity_spin.setRange(1, 1000)
        self.capacity_spin.setValue(c.bin_capacity)
        grid.addWidget(self.capacity_spin, 0, 1)

        # feed interval
        grid.addWidget(QLabel("Feed interval"), 1, 0)
        self.feed_slider = QSlider(Qt.Orientation.Horizontal)
        self.feed_slider.setRange(5, 50)
        self.feed_slider.setValue(max(5, min(50, int(round(p.feed_interval * 10)))))
        self.feed_label = QLabel()
        self.feed_label.setMinimumWidth(60)
        grid.addWidget(self.feed_slider, 1, 1)
        grid.addWidget(self.feed_label, 1, 2)

        # simulation speed
        grid.addWidget(QLabel("Simulation speed"), 2, 0)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(5, 50)
        self.speed_slider.setValue(max(5, min(50, int(round(self.ctx.speed_factor * 10)))))
        self.speed_label = QLabel()
        self.speed_label.setMinimumWidth(60)
        grid.addWidget(self.speed_slider, 2, 1)
        grid.addWidget(self.speed_label, 2, 2)

        # feeding on/off
        self.feed_check = QCheckBox("Feed new items onto the belt")
        self.feed_check.setChecked(p.feeding)
        grid.addWidget(self.feed_check, 3, 0, 1, 3)

        self._update_feed_label(self.feed_slider.value())
        self._update_speed_label(self.speed_slider.value())

        self.capacity_spin.valueChanged.connect(self._on_capacity)
        self.feed_slider.valueChanged.connect(self._on_feed_interval)
        self.speed_slider.valueChanged.connect(self._on_speed)
        self.feed_check.toggled.connect(self._on_feeding)
        return box

    def _build_actions_group(self):
        box = QGroupBox("Actions")
        row = QHBoxLayout(box)
        empty_btn = QPushButton("Empty all bins")
        empty_btn.clicked.connect(self._empty_bins)
        reset_btn = QPushButton("Reset statistics")
        reset_btn.clicked.connect(self._reset_stats)
        row.addWidget(empty_btn)
        row.addWidget(reset_btn)
        return box

    # ------------------------------------------------------------ handlers
    def _update_threshold_labels(self, value):
        self.thr_value.setText(f"{value}%")
        self.thr_effect.setText(effect_text(value))

    def _on_threshold(self, value):
        self.ctx.controller.threshold = value / 100.0
        self._update_threshold_labels(value)

    def _on_capacity(self, value):
        self.ctx.controller.bin_capacity = value
        self.ctx.plant.add_event(f"Settings: bin capacity = {value}")

    def _update_feed_label(self, value):
        self.feed_label.setText(f"{value / 10:.1f} s")

    def _on_feed_interval(self, value):
        self.ctx.plant.feed_interval = value / 10.0
        self._update_feed_label(value)

    def _update_speed_label(self, value):
        self.speed_label.setText(f"x{value / 10:.1f}")

    def _on_speed(self, value):
        self.ctx.speed_factor = value / 10.0
        self._update_speed_label(value)

    def _on_feeding(self, checked):
        self.ctx.plant.feeding = checked
        self.ctx.plant.add_event("Settings: feeding " + ("ON" if checked else "OFF"))

    def _empty_bins(self):
        c = self.ctx.controller
        for name in c.bins:
            c.empty_bin(name)
        self.ctx.plant.add_event("Settings: all bins emptied")

    def _reset_stats(self):
        c = self.ctx.controller
        p = self.ctx.plant
        p.stats = {"spawned": 0, "delivered": 0, "correct": 0, "missed": 0}
        p.history.clear()
        p.delivered_log.clear()
        for name in c.bins:
            p.delivered_by_bin[name] = 0
            p.correct_by_bin[name] = 0
            c.bin_counts[name] = 0
            c.predicted_counts[name] = 0
        c.total_sorted = 0
        c.low_confidence = 0
        c.bin_full_alarms = 0
        c.alarm = c.emergency
        p.add_event("Settings: statistics reset")
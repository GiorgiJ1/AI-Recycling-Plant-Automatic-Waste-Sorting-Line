import time

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from scada.theme import AMBER, GREEN, GREY, RED, set_led

IMAGE_SIZE = 300


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self._shown_item_id = None
        self._last_event_n = 0

        self.setWindowTitle("AI Recycling Plant - SCADA main window")
        self.resize(1150, 760)
        self._build_ui()

        ctx.ticked.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel("AI RECYCLING PLANT")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        self.led_mode = QLabel()
        self.led_conveyor = QLabel()
        self.led_alarm = QLabel()
        for led in (self.led_mode, self.led_conveyor, self.led_alarm):
            header.addWidget(led)
        root.addLayout(header)

        middle = QHBoxLayout()
        middle.addWidget(self._build_camera_group())
        right = QVBoxLayout()
        right.addWidget(self._build_controls_group())
        right.addWidget(self._build_counters_group())
        right.addStretch(1)
        middle.addLayout(right, 1)
        root.addLayout(middle, 1)

        root.addWidget(self._build_log_group(), 1)

    def _build_camera_group(self):
        box = QGroupBox("Camera station")
        layout = QVBoxLayout(box)

        self.image_label = QLabel("no item at the camera yet")
        self.image_label.setObjectName("imageBox")
        self.image_label.setFixedSize(IMAGE_SIZE, IMAGE_SIZE)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.item_label = QLabel("Item: -")
        self.pred_label = QLabel("AI prediction: -")
        self.conf_bar = QProgressBar()
        self.conf_bar.setRange(0, 100)
        self.conf_bar.setValue(0)
        self.conf_bar.setFormat("confidence %p%")
        self.bin_label = QLabel("Target bin: -")
        self.truth_label = QLabel("Ground truth (simulation): -")

        for widget in (self.item_label, self.pred_label, self.conf_bar,
                       self.bin_label, self.truth_label):
            layout.addWidget(widget)
        layout.addStretch(1)
        return box

    def _make_button(self, text, name, handler):
        button = QPushButton(text)
        if name:
            button.setObjectName(name)
        button.clicked.connect(handler)
        return button

    def _build_controls_group(self):
        box = QGroupBox("Line control")
        grid = QGridLayout(box)

        self.start_btn = self._make_button("START (auto)", "startBtn", self._on_start)
        self.stop_btn = self._make_button("STOP", "", self._on_stop)
        self.manual_btn = self._make_button("MANUAL", "manualBtn", self._on_manual)
        self.estop_btn = self._make_button("EMERGENCY STOP", "estopBtn", self._on_estop)
        self.reset_btn = self._make_button("RESET EMERGENCY", "", self._on_reset)
        self.empty_btn = self._make_button("EMPTY FULL BINS", "", self._on_empty)

        grid.addWidget(self.start_btn, 0, 0)
        grid.addWidget(self.stop_btn, 0, 1)
        grid.addWidget(self.manual_btn, 1, 0)
        grid.addWidget(self.estop_btn, 1, 1)
        grid.addWidget(self.reset_btn, 2, 0)
        grid.addWidget(self.empty_btn, 2, 1)
        return box

    def _build_counters_group(self):
        box = QGroupBox("Counters")
        grid = QGridLayout(box)

        self.counter_labels = {}
        names = [
            "Classified at camera",
            "Accepted by AI",
            "Low confidence -> trash",
            "Delivered to bins",
            "Delivered correctly",
            "Missed at belt end",
            "Bin-full alarms",
            "Items on belt",
        ]
        for row, name in enumerate(names):
            grid.addWidget(QLabel(name), row, 0)
            value = QLabel("0")
            value.setObjectName("value")
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(value, row, 1)
            self.counter_labels[name] = value

        self.bins_label = QLabel()
        self.bins_label.setObjectName("mono")
        grid.addWidget(self.bins_label, len(names), 0, 1, 2)
        return box

    def _build_log_group(self):
        box = QGroupBox("Event log")
        layout = QVBoxLayout(box)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        layout.addWidget(self.log)
        return box

    # ------------------------------------------------------------ operator buttons
    def _on_start(self):
        if self.ctx.controller.start():
            self.ctx.plant.add_event("Operator: START (auto mode)")
        else:
            self.ctx.plant.add_event("Cannot start: reset the emergency stop and empty full bins first")

    def _on_stop(self):
        self.ctx.controller.stop()
        self.ctx.plant.add_event("Operator: STOP")

    def _on_manual(self):
        if self.ctx.controller.set_manual():
            self.ctx.plant.add_event("Operator: MANUAL mode (the AI does not sort)")
        else:
            self.ctx.plant.add_event("Cannot switch to manual: reset the emergency stop and empty full bins first")

    def _on_estop(self):
        self.ctx.controller.emergency_stop()
        self.ctx.plant.add_event("EMERGENCY STOP pressed")

    def _on_reset(self):
        self.ctx.controller.reset_emergency()
        self.ctx.plant.add_event("Emergency stop reset")

    def _on_empty(self):
        controller = self.ctx.controller
        full = [b for b in controller.bins if controller.is_bin_full(b)]
        for name in full:
            controller.empty_bin(name)
        if full:
            self.ctx.plant.add_event("Operator emptied: " + ", ".join(full))

    # ------------------------------------------------------------ refresh (every timer tick)
    def refresh(self):
        c = self.ctx.controller
        p = self.ctx.plant
        snap = c.snapshot()

        # status lights
        if c.emergency:
            set_led(self.led_mode, "EMERGENCY STOP", RED)
        elif c.mode == "auto":
            set_led(self.led_mode, "MODE: AUTO", GREEN)
        elif c.mode == "manual":
            set_led(self.led_mode, "MODE: MANUAL", AMBER)
        else:
            set_led(self.led_mode, "MODE: STOP", GREY)
        set_led(self.led_conveyor, "CONVEYOR ON" if c.conveyor_on else "CONVEYOR OFF",
                GREEN if c.conveyor_on else GREY)
        set_led(self.led_alarm, "ALARM" if c.alarm else "NO ALARM", RED if c.alarm else GREY)

        # buttons
        blocked = c.emergency or c.alarm
        self.start_btn.setEnabled(not blocked and c.mode != "auto")
        self.manual_btn.setEnabled(not blocked and c.mode != "manual")
        self.stop_btn.setEnabled(c.mode != "stop")
        self.estop_btn.setEnabled(not c.emergency)
        self.reset_btn.setEnabled(c.emergency)
        self.empty_btn.setEnabled(c.any_bin_full())

        # counters
        stats = p.stats
        values = {
            "Classified at camera": snap["total_sorted"],
            "Accepted by AI": snap["total_sorted"] - snap["low_confidence"],
            "Low confidence -> trash": snap["low_confidence"],
            "Delivered to bins": stats["delivered"],
            "Delivered correctly": stats["correct"],
            "Missed at belt end": stats["missed"],
            "Bin-full alarms": snap["bin_full_alarms"],
            "Items on belt": len(p.items),
        }
        for name, value in values.items():
            self.counter_labels[name].setText(str(value))

        lines = []
        for name in c.bins:
            flag = "  FULL" if snap["bin_full"][name] else ""
            lines.append(f"{name:10s} {snap['bin_counts'][name]:4d} / {snap['bin_capacity']}{flag}")
        self.bins_label.setText("\n".join(lines))

        self._update_camera()
        self._update_log()

    def _update_camera(self):
        last = self.ctx.plant.last_camera
        if not last or last["item_id"] == self._shown_item_id:
            return
        self._shown_item_id = last["item_id"]

        pixmap = QPixmap(last["path"])
        if not pixmap.isNull():
            self.image_label.setPixmap(
                pixmap.scaled(IMAGE_SIZE, IMAGE_SIZE,
                              Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
            )

        threshold = self.ctx.controller.threshold
        confident = last["confidence"] >= threshold
        self.item_label.setText(f"Item: #{last['item_id']}")
        self.pred_label.setText(f"AI prediction: {last['predicted']}")
        self.conf_bar.setValue(int(round(last["confidence"] * 100)))
        self.conf_bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {GREEN if confident else AMBER}; }}"
        )

        extra = "" if confident else "  (low confidence)"
        self.bin_label.setText(f"Target bin: {last['target_bin']}{extra}")

        correct = last["target_bin"] == last["true_label"]
        self.truth_label.setText(
            f"Ground truth (simulation): {last['true_label']}  ->  "
            f"{'correct' if correct else 'WRONG'}"
        )
        self.truth_label.setStyleSheet(f"color: {GREEN if correct else RED}; font-weight: bold;")

    def _update_log(self):
        for n, text in self.ctx.plant.events:
            if n > self._last_event_n:
                stamp = time.strftime("%H:%M:%S")
                self.log.appendPlainText(f"[{stamp}] {text}")
                self._last_event_n = n
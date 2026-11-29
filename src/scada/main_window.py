import time

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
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

from scada.theme import AMBER, BLUE, GREEN, GREY, RED, set_chip, set_led

IMAGE_SIZE = 200

COUNTER_TILES = [
    ("classified", "Classified"),
    ("accepted", "Accepted by AI"),
    ("low", "Low confidence"),
    ("delivered", "Delivered"),
    ("correct", "Correct"),
    ("missed", "Missed"),
    ("alarms", "Bin alarms"),
    ("belt", "On belt"),
]

# key, menu text, shortcut, is it built yet?
WINDOW_ENTRIES = [
    ("process1", "Process window 1 - conveyor", "F2", True),
    ("process2", "Process window 2 - AI and instruments", "F3", True),
    ("stats", "Statistics window", "F4", True),
    ("plc", "PLC simulation window", "F5", True),
    ("settings", "Settings window", "F6", True),
]


def _set_bar_color(bar, color):
    if getattr(bar, "_color", None) == color:
        return
    bar._color = color
    bar.setStyleSheet(
        f"QProgressBar::chunk {{ background-color: {color}; border-radius: 4px; }}"
    )


class MainWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self._shown_item_id = None
        self._last_event_n = 0
        self.bin_rows = {}
        self.counter_values = {}
        self.sub_windows = {}

        self.setWindowTitle("AI Recycling Plant - SCADA main window")
        self.resize(1000, 660)
        self._build_menu()
        self._build_ui()

        ctx.ticked.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------ menu and sub windows
    def _build_menu(self):
        menu = self.menuBar().addMenu("Windows")
        for key, text, shortcut, ready in WINDOW_ENTRIES:
            action = QAction(text, self)
            action.setShortcut(shortcut)
            action.setEnabled(ready)
            action.triggered.connect(lambda checked=False, k=key: self.open_window(k))
            menu.addAction(action)

    def open_window(self, key):
        window = self.sub_windows.get(key)
        if window is None:
            if key == "process1":
                from scada.process_window import ProcessWindow1
                window = ProcessWindow1(self.ctx)
            elif key == "process2":
                from scada.process_window2 import ProcessWindow2
                window = ProcessWindow2(self.ctx)
            elif key == "stats":
                from scada.statistics_window import StatisticsWindow
                window = StatisticsWindow(self.ctx)
            elif key == "plc":
                from scada.plc_window import PlcWindow
                window = PlcWindow(self.ctx)
            elif key == "settings":
                from scada.settings_window import SettingsWindow
                window = SettingsWindow(self.ctx)
            else:
                return
            self.sub_windows[key] = window
        window.show()
        window.raise_()
        window.activateWindow()

    def closeEvent(self, event):
        for window in self.sub_windows.values():
            window.close()
        event.accept()

    # ------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 6, 10, 8)
        root.setSpacing(8)

        root.addLayout(self._build_header())
        root.addLayout(self._build_toolbar())

        middle = QHBoxLayout()
        middle.setSpacing(8)
        middle.addWidget(self._build_camera_group())
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addWidget(self._build_counters_group())
        right.addWidget(self._build_bins_group(), 1)
        middle.addLayout(right, 1)
        root.addLayout(middle, 1)

        root.addWidget(self._build_log_group())

    def _build_header(self):
        row = QHBoxLayout()
        title = QLabel("AI RECYCLING PLANT")
        title.setObjectName("title")
        row.addWidget(title)
        row.addStretch(1)
        self.led_mode = QLabel()
        self.led_conveyor = QLabel()
        self.led_alarm = QLabel()
        for led in (self.led_mode, self.led_conveyor, self.led_alarm):
            row.addWidget(led)
        return row

    def _make_button(self, text, name, handler, tip):
        button = QPushButton(text)
        if name:
            button.setObjectName(name)
        button.setToolTip(tip)
        button.setMinimumHeight(34)
        button.clicked.connect(handler)
        return button

    def _build_toolbar(self):
        row = QHBoxLayout()
        row.setSpacing(6)

        self.start_btn = self._make_button(
            "START", "startBtn", self._on_start, "Start the line in auto mode (the AI sorts)")
        self.manual_btn = self._make_button(
            "MANUAL", "manualBtn", self._on_manual, "Belt runs, the AI does not sort")
        self.stop_btn = self._make_button(
            "STOP", "", self._on_stop, "Stop the belt")
        self.estop_btn = self._make_button(
            "EMERGENCY STOP", "estopBtn", self._on_estop, "Stop everything at once")
        self.reset_btn = self._make_button(
            "RESET E-STOP", "", self._on_reset, "Release the emergency stop")
        self.empty_btn = self._make_button(
            "EMPTY BINS", "", self._on_empty, "Empty all full bins")

        for button in (self.start_btn, self.manual_btn, self.stop_btn):
            row.addWidget(button, 1)
        row.addSpacing(24)
        for button in (self.estop_btn, self.reset_btn, self.empty_btn):
            row.addWidget(button, 1)
        return row

    def _build_camera_group(self):
        box = QGroupBox("Camera station")
        box.setFixedWidth(IMAGE_SIZE + 34)
        layout = QVBoxLayout(box)
        layout.setSpacing(4)

        self.image_label = QLabel("no item yet")
        self.image_label.setObjectName("imageBox")
        self.image_label.setFixedSize(IMAGE_SIZE, IMAGE_SIZE)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.image_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.item_label = QLabel("Item: -")
        self.item_label.setObjectName("muted")
        self.pred_label = QLabel("-")
        self.pred_label.setObjectName("predBig")
        self.conf_bar = QProgressBar()
        self.conf_bar.setRange(0, 100)
        self.conf_bar.setValue(0)
        self.conf_bar.setFormat("confidence %p%")
        self.bin_label = QLabel("Target bin: -")
        self.truth_label = QLabel("Truth: -")
        self.truth_label.setObjectName("muted")

        for widget in (self.item_label, self.pred_label, self.conf_bar,
                       self.bin_label, self.truth_label):
            layout.addWidget(widget)
        layout.addStretch(1)
        return box

    def _build_counters_group(self):
        box = QGroupBox("Counters")
        grid = QGridLayout(box)
        grid.setSpacing(6)

        for i, (key, caption) in enumerate(COUNTER_TILES):
            tile = QFrame()
            tile.setObjectName("tile")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(8, 4, 8, 4)
            tile_layout.setSpacing(0)

            caption_label = QLabel(caption)
            caption_label.setObjectName("tileCaption")
            value_label = QLabel("0")
            value_label.setObjectName("tileValue")
            tile_layout.addWidget(caption_label)
            tile_layout.addWidget(value_label)

            grid.addWidget(tile, i // 4, i % 4)
            self.counter_values[key] = value_label
        return box

    def _build_bins_group(self):
        box = QGroupBox("Bins and diverters")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnStretch(2, 1)

        for row, name in enumerate(self.ctx.controller.bins):
            chip = QLabel(f"D{row + 1}")
            chip.setFixedWidth(34)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_label = QLabel(name)
            name_label.setMinimumWidth(80)
            bar = QProgressBar()
            bar.setTextVisible(True)

            grid.addWidget(chip, row, 0)
            grid.addWidget(name_label, row, 1)
            grid.addWidget(bar, row, 2)
            self.bin_rows[name] = (chip, bar)
        return box

    def _build_log_group(self):
        box = QGroupBox("Event log")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(6, 4, 6, 4)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(500)
        self.log.setFixedHeight(100)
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
            "classified": snap["total_sorted"],
            "accepted": snap["total_sorted"] - snap["low_confidence"],
            "low": snap["low_confidence"],
            "delivered": stats["delivered"],
            "correct": stats["correct"],
            "missed": stats["missed"],
            "alarms": snap["bin_full_alarms"],
            "belt": len(p.items),
        }
        for key, value in values.items():
            self.counter_values[key].setText(str(value))

        # bins and diverter lights
        capacity = max(1, snap["bin_capacity"])
        for index, name in enumerate(c.bins):
            chip, bar = self.bin_rows[name]
            count = snap["bin_counts"][name]
            full = snap["bin_full"][name]

            bar.setMaximum(capacity)
            bar.setValue(min(count, capacity))
            bar.setFormat(f"{count} / {capacity}" + ("   FULL" if full else ""))
            if full:
                _set_bar_color(bar, RED)
            elif count / capacity >= 0.7:
                _set_bar_color(bar, AMBER)
            else:
                _set_bar_color(bar, BLUE)

            set_chip(chip, f"D{index + 1}", GREEN if snap["diverters"][name] else GREY)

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
        self.item_label.setText(f"Item #{last['item_id']}")
        self.pred_label.setText(last["predicted"])
        self.conf_bar.setValue(int(round(last["confidence"] * 100)))
        self.conf_bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {GREEN if confident else AMBER}; "
            f"border-radius: 4px; }}"
        )

        extra = "" if confident else "  (low confidence)"
        self.bin_label.setText(f"-> bin: {last['target_bin']}{extra}")

        correct = last["target_bin"] == last["true_label"]
        self.truth_label.setText(
            f"Truth: {last['true_label']}  ({'correct' if correct else 'WRONG'})"
        )
        self.truth_label.setStyleSheet(
            f"color: {GREEN if correct else RED}; font-weight: bold; font-size: 12px;"
        )

    def _update_log(self):
        for n, text in self.ctx.plant.events:
            if n > self._last_event_n:
                stamp = time.strftime("%H:%M:%S")
                self.log.appendPlainText(f"[{stamp}] {text}")
                self._last_event_n = n
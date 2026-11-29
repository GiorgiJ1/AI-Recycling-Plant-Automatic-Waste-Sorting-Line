import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from scada.theme import AMBER, BLUE, GREEN, GREY, MUTED, RED, set_chip

RUNGS = [
    "AUTO   := START_PB AND NOT ALARM AND NOT E_STOP",
    "MOTOR  := (AUTO OR MANUAL) AND NOT ALARM",
    "AI_REQ := ITEM_AT_CAMERA AND AUTO",
    "DIV[n] := AI_CLASS = n AND AI_CONF >= THRESHOLD",
    "TRASH  := AI_CONF < THRESHOLD   (uncertain item)",
    "ALARM  := ANY_BIN_FULL OR E_STOP",
]
RUNG_COLORS = [GREEN, GREEN, BLUE, GREEN, AMBER, RED]
MONO = "font-family: monospace; font-size: 12px;"


class PlcWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("PLC simulation window")
        self.resize(1180, 640)

        self._scan_count = 0
        self._last_t = time.monotonic()
        self._scan_ms = 0.0

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)
        root.addWidget(self._build_inputs(), 3)
        root.addWidget(self._arrow())
        root.addWidget(self._build_cpu(), 4)
        root.addWidget(self._arrow())
        root.addWidget(self._build_outputs(), 3)

        ctx.ticked.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------ building blocks
    def _arrow(self):
        label = QLabel("\u25BA")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"font-size: 26px; color: {MUTED};")
        label.setFixedWidth(30)
        return label

    def _signal_row(self, grid, row, address, name):
        addr = QLabel(address)
        addr.setObjectName("muted")
        addr.setStyleSheet(MONO)
        label = QLabel(name)
        label.setStyleSheet(MONO)
        chip = QLabel()
        chip.setFixedWidth(48)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(addr, row, 0)
        grid.addWidget(label, row, 1)
        grid.addWidget(chip, row, 2)
        return chip

    @staticmethod
    def _set_bool(chip, on, color):
        set_chip(chip, "ON" if on else "OFF", color if on else GREY)

    def _build_inputs(self):
        box = QGroupBox("PLC input signals")
        layout = QVBoxLayout(box)

        buttons = QGridLayout()
        self.btn_start = QPushButton("I0.0  START_PB")
        self.btn_start.setObjectName("startBtn")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_manual = QPushButton("I0.1  MANUAL_PB")
        self.btn_manual.setObjectName("manualBtn")
        self.btn_manual.clicked.connect(self._on_manual)
        self.btn_stop = QPushButton("I0.2  STOP_PB")
        self.btn_stop.clicked.connect(self._on_stop)
        self.btn_estop = QPushButton("I0.3  E_STOP")
        self.btn_estop.setObjectName("estopBtn")
        self.btn_estop.setCheckable(True)
        self.btn_estop.toggled.connect(self._on_estop)
        for i, button in enumerate((self.btn_start, self.btn_manual, self.btn_stop, self.btn_estop)):
            button.setMinimumHeight(36)
            buttons.addWidget(button, i // 2, i % 2)
        layout.addLayout(buttons)

        sensors = QGroupBox("Sensors")
        grid = QGridLayout(sensors)
        grid.setHorizontalSpacing(8)
        self.i_camera = self._signal_row(grid, 0, "I1.0", "ITEM_AT_CAMERA")
        self.i_full = {}
        for i, name in enumerate(self.ctx.controller.bins):
            self.i_full[name] = self._signal_row(grid, i + 1, f"I1.{i + 1}", f"BIN_FULL_{name.upper()}")
        layout.addWidget(sensors)

        registers = QGroupBox("Registers from the AI")
        reg_grid = QGridLayout(registers)
        reg_grid.setHorizontalSpacing(8)
        self.iw_class = self._register_row(reg_grid, 0, "IW10", "AI_CLASS")
        self.iw_conf = self._register_row(reg_grid, 1, "IW12", "AI_CONF")
        layout.addWidget(registers)
        layout.addStretch(1)
        return box

    def _register_row(self, grid, row, address, name):
        addr = QLabel(address)
        addr.setStyleSheet(MONO)
        addr.setObjectName("muted")
        label = QLabel(name)
        label.setStyleSheet(MONO)
        value = QLabel("-")
        value.setStyleSheet(MONO + " font-weight: bold;")
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(addr, row, 0)
        grid.addWidget(label, row, 1)
        grid.addWidget(value, row, 2)
        grid.setColumnStretch(2, 1)
        return value

    def _build_cpu(self):
        box = QGroupBox("PLC (CPU, simulated)")
        layout = QVBoxLayout(box)

        header = QHBoxLayout()
        self.cpu_chip = QLabel()
        self.cpu_chip.setFixedWidth(70)
        self.cpu_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.cpu_chip)
        header.addStretch(1)
        self.scan_label = QLabel("scan cycles: 0")
        self.scan_label.setObjectName("muted")
        header.addWidget(self.scan_label)
        layout.addLayout(header)

        rungs_box = QGroupBox("Program (live)")
        grid = QGridLayout(rungs_box)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.rung_chips = []
        for i, text in enumerate(RUNGS):
            number = QLabel(f"R{i + 1}")
            number.setObjectName("muted")
            code = QLabel(text)
            code.setStyleSheet(MONO)
            chip = QLabel()
            chip.setFixedWidth(48)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(number, i, 0)
            grid.addWidget(code, i, 1)
            grid.addWidget(chip, i, 2)
            self.rung_chips.append(chip)
        layout.addWidget(rungs_box)

        hint = QLabel(
            "The PLC reads the input signals, runs the program every scan cycle, and writes the output signals.\n"
            "The AI is connected as a smart sensor: it delivers a class number and a confidence value."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return box

    def _build_outputs(self):
        box = QGroupBox("PLC output signals")
        layout = QVBoxLayout(box)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        self.q_motor = self._signal_row(grid, 0, "Q0.0", "MOTOR")

        self.div_chips = {}
        self.div_buttons = {}
        for i, name in enumerate(self.ctx.controller.bins):
            chip = self._signal_row(grid, i + 1, f"Q0.{i + 1}", f"DIVERTER_{i + 1} ({name})")
            button = QPushButton("FORCE")
            button.setCheckable(True)
            button.setFixedWidth(72)
            button.toggled.connect(lambda checked, n=name: self._on_force(n, checked))
            grid.addWidget(button, i + 1, 3)
            self.div_chips[name] = chip
            self.div_buttons[name] = button

        self.q_alarm = self._signal_row(grid, len(self.ctx.controller.bins) + 1, "Q1.0", "ALARM_LAMP")
        layout.addLayout(grid)

        hint = QLabel("Press MANUAL_PB to force the diverters by hand. "
                      "Items that pass a switched-on diverter are pushed into its bin.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)
        return box

    # ------------------------------------------------------------ input handlers
    def _log(self, text):
        self.ctx.plant.add_event(text)

    def _on_start(self):
        ok = self.ctx.controller.start()
        self._log("PLC: START_PB pressed" if ok
                  else "PLC: START_PB refused (alarm or emergency stop is active)")

    def _on_manual(self):
        ok = self.ctx.controller.set_manual()
        self._log("PLC: MANUAL_PB pressed" if ok
                  else "PLC: MANUAL_PB refused (alarm or emergency stop is active)")

    def _on_stop(self):
        self.ctx.controller.stop()
        self._log("PLC: STOP_PB pressed")

    def _on_estop(self, checked):
        c = self.ctx.controller
        if checked and not c.emergency:
            c.emergency_stop()
            self._log("PLC: E_STOP pressed")
        elif not checked and c.emergency:
            c.reset_emergency()
            self._log("PLC: E_STOP released")

    def _on_force(self, name, checked):
        ok = self.ctx.controller.manual_diverter(name, checked)
        if ok:
            self._log(f"PLC: DIVERTER ({name}) forced {'ON' if checked else 'OFF'}")

    # ------------------------------------------------------------ refresh (every timer tick)
    def refresh(self):
        c = self.ctx.controller
        p = self.ctx.plant
        last = p.last_camera
        busy = any(i.state == "at_camera" for i in p.items)

        # scan counter and scan time
        now = time.monotonic()
        self._scan_ms = 0.9 * self._scan_ms + 0.1 * (now - self._last_t) * 1000.0
        self._last_t = now
        self._scan_count += 1
        if self._scan_count % 10 == 0:
            self.scan_label.setText(f"scan cycles: {self._scan_count}    scan time: {self._scan_ms:.0f} ms")

        # CPU state
        if c.emergency or c.alarm:
            set_chip(self.cpu_chip, "FAULT", RED)
        elif c.mode == "stop":
            set_chip(self.cpu_chip, "STOP", GREY)
        else:
            set_chip(self.cpu_chip, "RUN", GREEN)

        # inputs
        if self.btn_estop.isChecked() != c.emergency:
            self.btn_estop.blockSignals(True)
            self.btn_estop.setChecked(c.emergency)
            self.btn_estop.blockSignals(False)
        self.btn_estop.setText("I0.3  E_STOP: PRESSED" if c.emergency else "I0.3  E_STOP")

        self._set_bool(self.i_camera, busy, BLUE)
        for name, chip in self.i_full.items():
            self._set_bool(chip, c.is_bin_full(name), RED)

        if last:
            self.iw_class.setText(f"{c.bins.index(last['predicted'])}  ({last['predicted']})")
            self.iw_conf.setText(f"{last['confidence'] * 100:.0f} %")
        else:
            self.iw_class.setText("-")
            self.iw_conf.setText("-")

        # program rungs
        states = [
            c.mode == "auto",
            c.conveyor_on,
            busy and c.mode == "auto",
            c.mode == "auto" and any(c.diverters.values()),
            bool(last and last["action"] == "low_confidence"),
            c.alarm,
        ]
        for chip, on, color in zip(self.rung_chips, states, RUNG_COLORS):
            self._set_bool(chip, on, color)

        # outputs
        self._set_bool(self.q_motor, c.conveyor_on, GREEN)
        manual_ok = c.mode == "manual" and not c.emergency
        for name, chip in self.div_chips.items():
            self._set_bool(chip, c.diverters[name], GREEN)
            button = self.div_buttons[name]
            button.setEnabled(manual_ok)
            if button.isChecked() != c.diverters[name]:
                button.blockSignals(True)
                button.setChecked(c.diverters[name])
                button.blockSignals(False)
        self._set_bool(self.q_alarm, c.alarm, RED)
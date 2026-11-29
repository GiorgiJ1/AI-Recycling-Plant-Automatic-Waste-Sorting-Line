import time

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QMainWindow,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from scada.process_window import CLASS_COLORS
from scada.theme import AMBER, BLUE, GREEN, MUTED, TEXT

PANEL = "#1d232d"


def _style_axes(ax, title):
    ax.set_facecolor("#0f1319")
    ax.set_title(title, color=TEXT, fontsize=10)
    ax.tick_params(colors=MUTED, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#3a4454")
    ax.grid(True, color="#2d3540", linewidth=0.6)


def _no_data(ax, text="no data yet"):
    ax.text(0.5, 0.5, text, color=MUTED, ha="center", va="center", transform=ax.transAxes)


class StatisticsWindow(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self._last_update = 0.0
        self._signature = None

        self.setWindowTitle("Statistics window")
        self.resize(1150, 720)

        central = QWidget()
        self.setCentralWidget(central)
        grid = QGridLayout(central)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(8)

        # left: signals over time
        self.fig_time = Figure(facecolor=PANEL)
        self.canvas_time = FigureCanvasQTAgg(self.fig_time)
        self.ax_conf, self.ax_acc = self.fig_time.subplots(2, 1)
        self.fig_time.subplots_adjust(left=0.08, right=0.97, top=0.93, bottom=0.08, hspace=0.45)
        time_box = QGroupBox("Signals over time")
        time_layout = QVBoxLayout(time_box)
        time_layout.addWidget(self.canvas_time)
        grid.addWidget(time_box, 0, 0, 2, 1)

        # right top: pie chart
        self.fig_pie = Figure(facecolor=PANEL)
        self.canvas_pie = FigureCanvasQTAgg(self.fig_pie)
        self.ax_pie = self.fig_pie.add_subplot(111)
        pie_box = QGroupBox("Share of delivered items")
        pie_layout = QVBoxLayout(pie_box)
        pie_layout.addWidget(self.canvas_pie)
        grid.addWidget(pie_box, 0, 1)

        # right bottom: tables
        table_box = QGroupBox("Statistics table")
        table_layout = QVBoxLayout(table_box)
        self.signal_table = self._make_table(["Signal", "Count", "Mean", "Std", "Min", "Max"], 3)
        self.bin_table = self._make_table(["Bin", "Items", "Correct", "Purity %"], 6)
        self.summary = QLabel("")
        self.summary.setObjectName("muted")
        self.summary.setWordWrap(True)
        table_layout.addWidget(self.signal_table)
        table_layout.addWidget(self.bin_table)
        table_layout.addWidget(self.summary)
        table_layout.addStretch(1)
        grid.addWidget(table_box, 1, 1)

        grid.setColumnStretch(0, 3)
        grid.setColumnStretch(1, 2)
        grid.setRowStretch(0, 1)
        grid.setRowStretch(1, 1)

        ctx.ticked.connect(self._on_tick)
        self.refresh()

    # ------------------------------------------------------------ helpers
    def _make_table(self, headers, rows):
        table = QTableWidget(rows, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for col in range(1, len(headers)):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)
        for row in range(rows):
            table.setRowHeight(row, 26)
        table.setFixedHeight(32 + rows * 26)
        table.setStyleSheet(
            "QTableWidget { gridline-color: #2d3540; background-color: #0f1319; } "
            "QHeaderView::section { background-color: #232a35; color: #e6e9ef; border: 0; padding: 4px; }"
        )
        return table

    @staticmethod
    def _set_cell(table, row, col, text):
        item = QTableWidgetItem(text)
        if col > 0:
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, col, item)

    def _on_tick(self):
        if not self.isVisible():
            return
        now = time.monotonic()
        if now - self._last_update < 2.0:
            return
        signature = (self.ctx.plant.event_count, self.ctx.controller.threshold)
        if signature == self._signature:
            return                      # nothing new, do not redraw the charts
        self._signature = signature
        self._last_update = now
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    # ------------------------------------------------------------ refresh
    def refresh(self):
        c = self.ctx.controller
        p = self.ctx.plant
        history = list(p.history)

        self._draw_time_charts(c, p, history)
        self._draw_pie(c, p)
        self._fill_tables(c, p, history)

        self.canvas_time.draw_idle()
        self.canvas_pie.draw_idle()

    def _draw_time_charts(self, c, p, history):
        recent = history[-100:]

        ax = self.ax_conf
        ax.clear()
        _style_axes(ax, "AI confidence per classified item (%)")
        if recent:
            ax.plot([e["item_id"] for e in recent], [e["confidence"] * 100 for e in recent],
                    color=BLUE, linewidth=1.2, marker="o", markersize=2.5)
            ax.axhline(c.threshold * 100, color=AMBER, linestyle="--", linewidth=1)
        else:
            _no_data(ax)
        ax.set_ylim(0, 105)

        ax = self.ax_acc
        ax.clear()
        _style_axes(ax, "Rolling accuracy of delivered items, last 20 (%)")
        flags = list(p.delivered_log)[-200:]
        if flags:
            series = []
            for i in range(len(flags)):
                window = flags[max(0, i - 19): i + 1]
                series.append(100.0 * sum(1 for f in window if f) / len(window))
            ax.plot(range(1, len(series) + 1), series, color=GREEN, linewidth=1.4)
        else:
            _no_data(ax)
        ax.set_ylim(0, 105)

    def _draw_pie(self, c, p):
        ax = self.ax_pie
        ax.clear()
        ax.set_facecolor(PANEL)
        names = [b for b in c.bins if p.delivered_by_bin[b] > 0]
        if names:
            ax.set_axis_on()
            values = [p.delivered_by_bin[b] for b in names]
            ax.pie(
                values,
                labels=names,
                colors=[CLASS_COLORS.get(n, "#5b6474") for n in names],
                autopct="%1.0f%%",
                textprops={"color": TEXT, "fontsize": 9},
                wedgeprops={"edgecolor": PANEL},
            )
        else:
            ax.set_axis_off()
            _no_data(ax, "no items delivered yet")

    def _fill_tables(self, c, p, history):
        signals = [
            ("AI confidence (%)", [e["confidence"] * 100 for e in history]),
            ("Inference time (ms)", [e["inference_ms"] for e in history]),
            ("Camera to bin (s)", [e["travel_s"] for e in history if e["travel_s"] is not None]),
        ]
        for row, (name, values) in enumerate(signals):
            self._set_cell(self.signal_table, row, 0, name)
            if values:
                arr = np.array(values, dtype=float)
                std = float(arr.std(ddof=1)) if len(arr) > 1 else 0.0
                cells = [str(len(arr)), f"{arr.mean():.2f}", f"{std:.2f}",
                         f"{arr.min():.2f}", f"{arr.max():.2f}"]
            else:
                cells = ["0", "-", "-", "-", "-"]
            for col, text in enumerate(cells, start=1):
                self._set_cell(self.signal_table, row, col, text)

        for row, name in enumerate(c.bins):
            items = p.delivered_by_bin[name]
            correct = p.correct_by_bin[name]
            purity = f"{100.0 * correct / items:.1f}" if items else "-"
            self._set_cell(self.bin_table, row, 0, name)
            self._set_cell(self.bin_table, row, 1, str(items))
            self._set_cell(self.bin_table, row, 2, str(correct))
            self._set_cell(self.bin_table, row, 3, purity)

        delivered = sum(p.delivered_by_bin.values())
        correct_total = sum(p.correct_by_bin.values())
        accuracy = f"{100.0 * correct_total / delivered:.1f}%" if delivered else "-"
        self.summary.setText(
            f"Delivered: {delivered}   Correct: {correct_total}   Overall accuracy: {accuracy}   "
            f"Low-confidence items: {c.low_confidence}   (purity = correct items / all items in that bin)"
        )
import time

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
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

from scada.process_window import CLASS_COLORS, UNKNOWN_COLOR, draw_centered
from scada.theme import AMBER, BLUE, GREEN, MUTED, TEXT

PANEL = "#1d232d"


class LineChart(QWidget):
    """Line chart with values from 0 to 100, an optional threshold line, and x labels."""

    def __init__(self, title):
        super().__init__()
        self.title = title
        self.xs = []
        self.ys = []
        self.threshold = None
        self.color = BLUE
        self._state = None
        self.setMinimumSize(360, 150)

    def set_data(self, xs, ys, threshold=None, color=BLUE):
        state = (tuple(xs), tuple(round(y, 2) for y in ys), threshold, color)
        if state == self._state:
            return
        self._state = state
        self.xs, self.ys, self.threshold, self.color = list(xs), list(ys), threshold, color
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 40, 14, 28, 24
        plot = QRectF(left, top, w - left - right, h - top - bottom)

        p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
        p.setPen(QColor(TEXT))
        p.drawText(QPointF(left, 18), self.title)

        p.setPen(QPen(QColor("#3a4454"), 1))
        p.setBrush(QColor("#0f1319"))
        p.drawRect(plot)

        # grid lines and y labels
        p.setFont(QFont("monospace", 8))
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            y = plot.bottom() - plot.height() * frac
            p.setPen(QPen(QColor("#2d3540"), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(MUTED))
            p.drawText(QPointF(6, y + 4), f"{int(frac * 100)}")

        # threshold line
        if self.threshold is not None:
            ty = plot.bottom() - plot.height() * (self.threshold / 100.0)
            p.setPen(QPen(QColor(AMBER), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(plot.left(), ty), QPointF(plot.right(), ty))

        n = len(self.ys)
        if n == 0:
            p.setPen(QColor(MUTED))
            p.setFont(QFont("monospace", 10))
            draw_centered(p, plot.center().x(), plot.center().y(), "no data yet")
            p.end()
            return

        points = []
        for i, value in enumerate(self.ys):
            x = plot.left() + (plot.width() * i / (n - 1) if n > 1 else plot.width() / 2.0)
            y = plot.bottom() - plot.height() * max(0.0, min(1.0, value / 100.0))
            points.append(QPointF(x, y))

        p.setPen(QPen(QColor(self.color), 1.6))
        for a, b in zip(points, points[1:]):
            p.drawLine(a, b)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.color))
        for point in points:
            p.drawEllipse(point, 2.2, 2.2)

        # x labels: first and last
        p.setFont(QFont("monospace", 8))
        p.setPen(QColor(MUTED))
        p.drawText(QPointF(plot.left(), h - 6), f"#{self.xs[0]}")
        last_text = f"#{self.xs[-1]}"
        width = QFontMetricsF(p.font()).horizontalAdvance(last_text)
        p.drawText(QPointF(plot.right() - width, h - 6), last_text)
        p.end()


class PieChart(QWidget):
    """Pie chart with a legend on the right."""

    def __init__(self):
        super().__init__()
        self.names = []
        self.values = []
        self.colors = []
        self._state = None
        self.setMinimumSize(300, 190)

    def set_data(self, names, values, colors):
        state = (tuple(names), tuple(values), tuple(colors))
        if state == self._state:
            return
        self._state = state
        self.names, self.values, self.colors = list(names), list(values), list(colors)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        total = sum(self.values)

        if total <= 0:
            p.setFont(QFont("monospace", 10))
            p.setPen(QColor(MUTED))
            draw_centered(p, w / 2.0, h / 2.0, "no items delivered yet")
            p.end()
            return

        side = max(40.0, min(w * 0.45, h - 24.0))
        rect = QRectF(14, (h - side) / 2.0, side, side)

        angle = 90.0                      # start at the top, go clockwise
        p.setPen(QPen(QColor(PANEL), 2))
        for value, color in zip(self.values, self.colors):
            if value <= 0:
                continue
            span = -360.0 * value / total
            p.setBrush(QColor(color))
            p.drawPie(rect, int(round(angle * 16)), int(round(span * 16)))
            angle += span

        # legend
        legend_x = rect.right() + 24
        row_h = 22
        y0 = (h - row_h * len(self.names)) / 2.0
        p.setFont(QFont("monospace", 9))
        for i, (name, value, color) in enumerate(zip(self.names, self.values, self.colors)):
            y = y0 + i * row_h
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(legend_x, y + 3, 12, 12), 3, 3)
            p.setPen(QColor(TEXT))
            p.drawText(QPointF(legend_x + 20, y + 14), f"{name}  {value}  ({100.0 * value / total:.0f}%)")
        p.end()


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
        time_box = QGroupBox("Signals over time")
        time_layout = QVBoxLayout(time_box)
        self.chart_conf = LineChart("AI confidence per classified item (%)")
        self.chart_acc = LineChart("Rolling accuracy of delivered items, last 20 (%)")
        time_layout.addWidget(self.chart_conf)
        time_layout.addWidget(self.chart_acc)
        grid.addWidget(time_box, 0, 0, 2, 1)

        # right top: pie chart
        pie_box = QGroupBox("Share of delivered items")
        pie_layout = QVBoxLayout(pie_box)
        self.pie = PieChart()
        pie_layout.addWidget(self.pie)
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
        if now - self._last_update < 0.5:
            return
        signature = (self.ctx.plant.event_count, self.ctx.controller.threshold)
        if signature == self._signature:
            return                      # nothing new, nothing to redraw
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

        self._update_charts(c, p, history)
        self._update_pie(c, p)
        self._fill_tables(c, p, history)

    def _update_charts(self, c, p, history):
        recent = history[-100:]
        self.chart_conf.set_data(
            [e["item_id"] for e in recent],
            [e["confidence"] * 100 for e in recent],
            threshold=c.threshold * 100,
            color=BLUE,
        )

        flags = list(p.delivered_log)[-200:]
        series = []
        for i in range(len(flags)):
            window = flags[max(0, i - 19): i + 1]
            series.append(100.0 * sum(1 for f in window if f) / len(window))
        offset = max(0, len(p.delivered_log) - len(flags))
        self.chart_acc.set_data(
            [offset + i + 1 for i in range(len(series))],
            series,
            color=GREEN,
        )

    def _update_pie(self, c, p):
        names = [b for b in c.bins if p.delivered_by_bin[b] > 0]
        self.pie.set_data(
            names,
            [p.delivered_by_bin[b] for b in names],
            [CLASS_COLORS.get(b, UNKNOWN_COLOR) for b in names],
        )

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
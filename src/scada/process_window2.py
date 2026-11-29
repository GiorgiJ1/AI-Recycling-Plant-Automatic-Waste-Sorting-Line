import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLCDNumber,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from scada.process_window import CLASS_COLORS, UNKNOWN_COLOR, draw_centered
from scada.theme import AMBER, BLUE, GREEN, GREY, MUTED, RED, TEXT


class GaugeWidget(QWidget):
    """A round dial with a needle, a colored arc and an optional marker."""

    START = 210.0     # angle of the minimum (degrees, counter-clockwise from 3 o'clock)
    SWEEP = 240.0     # the needle moves clockwise over this many degrees

    def __init__(self, title, vmin, vmax, unit="", decimals=0):
        super().__init__()
        self.title = title
        self.vmin = float(vmin)
        self.vmax = float(vmax)
        self.unit = unit
        self.decimals = decimals
        self.value = float(vmin)
        self.marker = None
        self.color = BLUE
        self._state = None
        self.setMinimumSize(170, 165)

    def set_value(self, value, marker=None, color=BLUE):
        value = max(self.vmin, min(self.vmax, float(value)))
        state = (round(value, 2), marker, color)
        if state == self._state:
            return
        self._state = state
        self.value, self.marker, self.color = value, marker, color
        self.update()

    def _fraction(self, value):
        return (value - self.vmin) / (self.vmax - self.vmin)

    def _angle(self, fraction):
        return math.radians(self.START - self.SWEEP * fraction)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
        p.setPen(QColor(MUTED))
        draw_centered(p, w / 2.0, 16, self.title)

        radius = max(20.0, min((w - 30) / 2.0, (h - 52) / 1.5))
        cx = w / 2.0
        cy = 32 + radius
        arc_rect = QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius)

        # background arc
        pen = QPen(QColor("#2d3540"), 10)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(arc_rect, int(self.START * 16), int(-self.SWEEP * 16))

        # value arc
        fraction = self._fraction(self.value)
        if fraction > 0:
            pen = QPen(QColor(self.color), 10)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(arc_rect, int(self.START * 16), int(-self.SWEEP * fraction * 16))

        # scale ticks
        p.setPen(QPen(QColor(MUTED), 1))
        for k in range(11):
            a = self._angle(k / 10.0)
            p.drawLine(
                QPointF(cx + (radius - 16) * math.cos(a), cy - (radius - 16) * math.sin(a)),
                QPointF(cx + (radius - 10) * math.cos(a), cy - (radius - 10) * math.sin(a)),
            )

        # marker (for example the confidence threshold)
        if self.marker is not None:
            a = self._angle(max(0.0, min(1.0, self._fraction(self.marker))))
            p.setPen(QPen(QColor(AMBER), 3))
            p.drawLine(
                QPointF(cx + (radius - 18) * math.cos(a), cy - (radius - 18) * math.sin(a)),
                QPointF(cx + (radius + 8) * math.cos(a), cy - (radius + 8) * math.sin(a)),
            )

        # needle
        a = self._angle(fraction)
        pen = QPen(QColor(TEXT), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + (radius - 20) * math.cos(a), cy - (radius - 20) * math.sin(a)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(TEXT))
        p.drawEllipse(QPointF(cx, cy), 5, 5)

        # numbers
        text = f"{self.value:.{self.decimals}f}"
        if self.unit:
            text += f" {self.unit}"
        p.setFont(QFont("monospace", 12, QFont.Weight.Bold))
        p.setPen(QColor(TEXT))
        draw_centered(p, cx, cy + radius * 0.62, text)

        p.setFont(QFont("monospace", 8))
        p.setPen(QColor(MUTED))
        for value, sign in ((self.vmin, -1), (self.vmax, 1)):
            draw_centered(p, cx + sign * radius * 0.866, cy + radius * 0.5 + 18, f"{value:g}")
        p.end()


class TankWidget(QWidget):
    """A vertical tank that shows how full a bin is."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.count = 0
        self.capacity = 1
        self._state = None
        self.setMinimumSize(100, 170)

    def set_level(self, count, capacity):
        state = (count, capacity)
        if state == self._state:
            return
        self._state = state
        self.count, self.capacity = count, max(1, capacity)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        full = self.count >= self.capacity

        p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
        p.setPen(QColor(TEXT))
        draw_centered(p, w / 2.0, 16, self.name)

        body = QRectF(w / 2.0 - 30, 26, 60, h - 26 - 26)
        path = QPainterPath()
        path.addRoundedRect(body, 10, 10)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0f1319"))
        p.drawPath(path)

        # liquid
        fraction = min(1.0, self.count / self.capacity)
        fill_h = (body.height() - 4) * fraction
        color = QColor(RED if full else CLASS_COLORS.get(self.name, UNKNOWN_COLOR))
        color.setAlpha(210)
        p.setClipPath(path)
        p.setBrush(color)
        p.drawRect(QRectF(body.left(), body.bottom() - fill_h, body.width(), fill_h))
        p.setClipping(False)

        # scale marks
        p.setPen(QPen(QColor("#6b7686"), 1))
        for frac in (0.25, 0.5, 0.75):
            y = body.bottom() - body.height() * frac
            p.drawLine(QPointF(body.right() - 12, y), QPointF(body.right(), y))

        # outline
        p.setPen(QPen(QColor(RED if full else "#6b7686"), 3 if full else 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(body, 10, 10)

        p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
        p.setPen(QColor(RED if full else TEXT))
        draw_centered(p, w / 2.0, h - 8, f"{self.count}/{self.capacity}")
        if full:
            draw_centered(p, w / 2.0, body.center().y() + 4, "FULL")
        p.end()


class ProbBars(QWidget):
    """Horizontal bars with the probability of each class and the threshold line."""

    def __init__(self):
        super().__init__()
        self.names = []
        self.probs = None
        self.predicted = None
        self.threshold = 0.6
        self._state = None
        self.setMinimumSize(280, 190)

    def set_data(self, names, probs, predicted, threshold):
        state = (tuple(names), tuple(sorted((probs or {}).items())), predicted, threshold)
        if state == self._state:
            return
        self._state = state
        self.names, self.probs, self.predicted, self.threshold = list(names), probs, predicted, threshold
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        if not self.probs:
            p.setFont(QFont("monospace", 10))
            p.setPen(QColor(MUTED))
            draw_centered(p, w / 2.0, h / 2.0, "no item classified yet")
            p.end()
            return

        left, right, top = 88, 50, 10
        bar_h, gap = 18, 8
        track_w = w - left - right

        for i, name in enumerate(self.names):
            y = top + i * (bar_h + gap)
            value = self.probs.get(name, 0.0)
            is_pred = name == self.predicted

            p.setFont(QFont("monospace", 10, QFont.Weight.Bold if is_pred else QFont.Weight.Normal))
            p.setPen(QColor(TEXT if is_pred else MUTED))
            p.drawText(QPointF(4, y + bar_h - 4), name)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#20262f"))
            p.drawRoundedRect(QRectF(left, y, track_w, bar_h), 4, 4)
            p.setBrush(QColor(CLASS_COLORS.get(name, UNKNOWN_COLOR) if is_pred else "#4b5563"))
            p.drawRoundedRect(QRectF(left, y, max(2.0, track_w * value), bar_h), 4, 4)

            p.setPen(QColor(TEXT if is_pred else MUTED))
            p.drawText(QPointF(left + track_w + 6, y + bar_h - 4), f"{value * 100:.0f}%")

        # threshold line
        x = left + track_w * self.threshold
        bottom = top + len(self.names) * (bar_h + gap) - gap
        p.setPen(QPen(QColor(AMBER), 2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, top - 4), QPointF(x, bottom + 4))
        p.setFont(QFont("monospace", 8))
        p.setPen(QColor(AMBER))
        draw_centered(p, x, bottom + 16, f"threshold {self.threshold * 100:.0f}%")
        p.end()


class LampsWidget(QWidget):
    """Indicator lamps: a list of (label, color or None)."""

    COLS = 6

    def __init__(self):
        super().__init__()
        self.lamps = []
        self._state = None
        self.setMinimumSize(380, 100)

    def set_lamps(self, lamps):
        state = tuple(lamps)
        if state == self._state:
            return
        self._state = state
        self.lamps = list(lamps)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cell_w = self.width() / self.COLS

        for index, (label, color) in enumerate(self.lamps):
            row, col = divmod(index, self.COLS)
            cx = (col + 0.5) * cell_w
            cy = 18 + row * 48

            if color:
                glow = QColor(color)
                glow.setAlpha(70)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(cx, cy), 15, 15)

            p.setPen(QPen(QColor("#4b5563"), 1.5))
            p.setBrush(QColor(color) if color else QColor("#222a35"))
            p.drawEllipse(QPointF(cx, cy), 9, 9)

            p.setFont(QFont("monospace", 8))
            p.setPen(QColor(TEXT if color else MUTED))
            draw_centered(p, cx, cy + 26, label)
        p.end()


class TrendWidget(QWidget):
    """Small line chart of values between 0 and 1 with a threshold line."""

    def __init__(self):
        super().__init__()
        self.values = []
        self.threshold = 0.6
        self._state = None
        self.setMinimumSize(300, 150)

    def set_data(self, values, threshold):
        state = (tuple(round(v, 3) for v in values), threshold)
        if state == self._state:
            return
        self._state = state
        self.values = list(values)
        self.threshold = threshold
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        left, right, top, bottom = 34, 10, 10, 14
        plot = QRectF(left, top, w - left - right, h - top - bottom)

        p.setPen(QPen(QColor("#3a4454"), 1))
        p.setBrush(QColor("#0f1319"))
        p.drawRect(plot)

        p.setFont(QFont("monospace", 8))
        for frac, label in ((0.0, "0"), (0.5, "50"), (1.0, "100")):
            y = plot.bottom() - plot.height() * frac
            p.setPen(QPen(QColor("#2d3540"), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(MUTED))
            p.drawText(QPointF(4, y + 4), label)

        ty = plot.bottom() - plot.height() * self.threshold
        p.setPen(QPen(QColor(AMBER), 1.5, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(plot.left(), ty), QPointF(plot.right(), ty))

        n = len(self.values)
        if n == 0:
            p.setPen(QColor(MUTED))
            draw_centered(p, plot.center().x(), plot.center().y(), "no data yet")
        else:
            points = []
            for i, v in enumerate(self.values):
                x = plot.left() + (plot.width() * i / (n - 1) if n > 1 else plot.width() / 2.0)
                y = plot.bottom() - plot.height() * max(0.0, min(1.0, v))
                points.append(QPointF(x, y))

            p.setPen(QPen(QColor(BLUE), 1.5))
            for a, b in zip(points, points[1:]):
                p.drawLine(a, b)
            p.setPen(Qt.PenStyle.NoPen)
            for point, v in zip(points, self.values):
                p.setBrush(QColor(GREEN if v >= self.threshold else AMBER))
                p.drawEllipse(point, 3, 3)
        p.end()


class ProcessWindow2(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("Process window 2 - AI decision and instruments")
        self.resize(1050, 720)

        central = QWidget()
        self.setCentralWidget(central)
        grid = QGridLayout(central)
        grid.setContentsMargins(8, 8, 8, 8)
        grid.setSpacing(8)

        # row 0: dials and class probabilities
        gauges_box = QGroupBox("Instruments")
        gauges_layout = QHBoxLayout(gauges_box)
        self.g_conf = GaugeWidget("AI confidence", 0, 100, "%")
        self.g_rate = GaugeWidget("Throughput", 0, 60, "/min")
        self.g_acc = GaugeWidget("Accuracy (last 20)", 0, 100, "%")
        for gauge in (self.g_conf, self.g_rate, self.g_acc):
            gauges_layout.addWidget(gauge)
        grid.addWidget(gauges_box, 0, 0)

        probs_box = QGroupBox("AI class probabilities (last item)")
        probs_layout = QVBoxLayout(probs_box)
        self.probs = ProbBars()
        probs_layout.addWidget(self.probs)
        grid.addWidget(probs_box, 0, 1)

        # row 1: tanks
        tanks_box = QGroupBox("Bins (tank levels)")
        tanks_layout = QHBoxLayout(tanks_box)
        self.tanks = {}
        for name in ctx.controller.bins:
            tank = TankWidget(name)
            self.tanks[name] = tank
            tanks_layout.addWidget(tank)
        grid.addWidget(tanks_box, 1, 0, 1, 2)

        # row 2: lamps, LCD counters, trend
        left = QVBoxLayout()
        lamps_box = QGroupBox("Indicator lamps")
        lamps_layout = QVBoxLayout(lamps_box)
        self.lamps = LampsWidget()
        lamps_layout.addWidget(self.lamps)
        left.addWidget(lamps_box)

        lcd_box = QGroupBox("Counters")
        lcd_layout = QHBoxLayout(lcd_box)
        self.lcd_classified = self._make_lcd(lcd_layout, "Classified")
        self.lcd_ms = self._make_lcd(lcd_layout, "AI time (ms)")
        self.lcd_alarms = self._make_lcd(lcd_layout, "Bin alarms")
        left.addWidget(lcd_box)
        grid.addLayout(left, 2, 0)

        trend_box = QGroupBox("AI confidence trend (last 60 items)")
        trend_layout = QVBoxLayout(trend_box)
        self.trend = TrendWidget()
        trend_layout.addWidget(self.trend)
        grid.addWidget(trend_box, 2, 1)

        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.setRowStretch(1, 1)

        ctx.ticked.connect(self.refresh)
        self.refresh()

    def _make_lcd(self, layout, caption):
        column = QVBoxLayout()
        label = QLabel(caption)
        label.setObjectName("muted")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lcd = QLCDNumber()
        lcd.setDigitCount(6)
        lcd.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
        lcd.setMinimumHeight(40)
        lcd.setStyleSheet(
            "QLCDNumber { color: #7cfc00; background-color: #0b0f14; border: 1px solid #2d3540; }"
        )
        column.addWidget(label)
        column.addWidget(lcd)
        layout.addLayout(column)
        return lcd

    def refresh(self):
        c = self.ctx.controller
        p = self.ctx.plant
        last = p.last_camera

        # dials
        if last:
            confident = last["confidence"] >= c.threshold
            self.g_conf.set_value(last["confidence"] * 100, marker=c.threshold * 100,
                                  color=GREEN if confident else AMBER)
            self.probs.set_data(c.bins, last.get("probabilities"), last["predicted"], c.threshold)
        else:
            self.g_conf.set_value(0, marker=c.threshold * 100, color=GREY)

        self.g_rate.set_value(p.items_per_minute(), color=BLUE)
        acc = p.rolling_accuracy(20)
        if acc is None:
            self.g_acc.set_value(0, color=GREY)
        else:
            color = GREEN if acc >= 0.85 else (AMBER if acc >= 0.7 else RED)
            self.g_acc.set_value(acc * 100, color=color)

        # tanks
        for name, tank in self.tanks.items():
            tank.set_level(c.bin_counts[name], c.bin_capacity)

        # lamps
        busy = any(i.state == "at_camera" for i in p.items)
        lamps = [
            ("Motor", GREEN if c.conveyor_on else None),
            ("Camera", BLUE if busy else None),
            ("Auto", GREEN if c.mode == "auto" else None),
            ("Manual", AMBER if c.mode == "manual" else None),
            ("Alarm", RED if c.alarm else None),
            ("E-stop", RED if c.emergency else None),
        ]
        for index, name in enumerate(c.bins):
            lamps.append((f"D{index + 1}", GREEN if c.diverters[name] else None))
        self.lamps.set_lamps(lamps)

        # LCD counters
        self.lcd_classified.display(c.total_sorted)
        self.lcd_ms.display(round(last["inference_ms"], 1) if last else 0)
        self.lcd_alarms.display(c.bin_full_alarms)

        # trend
        values = [e["confidence"] for e in list(p.history)[-60:]]
        self.trend.set_data(values, c.threshold)
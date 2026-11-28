import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QVBoxLayout, QWidget

from scada.theme import AMBER, BLUE, GREEN, MUTED, RED, TEXT

CLASS_COLORS = {
    "cardboard": "#c98f4a",
    "glass": "#4fc3dc",
    "metal": "#aab4c3",
    "paper": "#f2efe6",
    "plastic": "#f0c040",
    "trash": "#b07acc",
}
UNKNOWN_COLOR = "#5b6474"

LEFT = 50
RIGHT = 40
BELT_TOP = 96
BELT_H = 56
BIN_W = 72
ARM_LEN = 42
ARM_MAX_ANGLE = 65.0


def draw_centered(p, cx, baseline_y, text):
    width = QFontMetricsF(p.font()).horizontalAdvance(text)
    p.drawText(QPointF(cx - width / 2.0, baseline_y), text)


class BeltView(QWidget):
    """Draws the conveyor, the camera, the diverters, the bins and the items."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.phase = 0.0
        self._last = time.monotonic()
        self.setMinimumSize(860, 380)

    def advance(self):
        now = time.monotonic()
        dt = min(now - self._last, 0.1)
        self._last = now
        if self.ctx.controller.conveyor_on:
            speed = self.ctx.plant.BELT_SPEED * self.ctx.speed_factor
            self.phase = (self.phase + speed * dt) % 6.0
        self.update()

    def sx(self, x_units):
        usable = self.width() - LEFT - RIGHT
        return LEFT + x_units / 100.0 * usable

    # ------------------------------------------------------------ painting
    def paintEvent(self, event):
        c = self.ctx.controller
        plant = self.ctx.plant
        h = self.height()
        belt_bottom = BELT_TOP + BELT_H
        belt_mid = BELT_TOP + BELT_H / 2.0
        bin_top = belt_bottom + 70
        bin_h = max(70.0, h - bin_top - 14)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#14181f"))

        self._draw_status(p, plant, c)
        self._draw_belt(p, belt_bottom, belt_mid)
        self._draw_bins(p, plant, c, belt_bottom, bin_top, bin_h)
        self._draw_camera(p, plant, belt_bottom)
        self._draw_diverters(p, plant, c)
        self._draw_items(p, plant, belt_mid, bin_top)
        p.end()

    def _draw_status(self, p, plant, c):
        p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
        if c.emergency:
            state, color = "EMERGENCY STOP", RED
        elif c.alarm:
            state, color = "ALARM - line stopped", RED
        elif c.mode == "auto":
            state, color = "AUTO - running", GREEN
        elif c.mode == "manual":
            state, color = "MANUAL - the AI does not sort", AMBER
        else:
            state, color = "STOPPED", MUTED
        p.setPen(QColor(color))
        p.drawText(QPointF(LEFT, 24), state)

        p.setFont(QFont("monospace", 10))
        last = plant.last_camera
        if last:
            text = (f"Last: #{last['item_id']}  {last['predicted']} "
                    f"{last['confidence'] * 100:.0f}%  ->  bin {last['target_bin']}")
        else:
            text = "No item classified yet"
        p.setPen(QColor(TEXT))
        p.drawText(QPointF(LEFT, 46), text)

        right_text = f"Items on belt: {len(plant.items)}"
        width = QFontMetricsF(p.font()).horizontalAdvance(right_text)
        p.setPen(QColor(MUTED))
        p.drawText(QPointF(self.width() - RIGHT - width, 24), right_text)

    def _draw_belt(self, p, belt_bottom, belt_mid):
        x0 = self.sx(0)
        x1 = self.sx(100)

        p.setPen(QPen(QColor("#3a4454"), 2))
        p.setBrush(QColor("#242b36"))
        p.drawRoundedRect(QRectF(x0, BELT_TOP, x1 - x0, BELT_H), 8, 8)

        # moving stripes
        p.setPen(QPen(QColor("#3a4454"), 2))
        k = -1
        while True:
            x_units = k * 6.0 + self.phase
            if x_units > 100:
                break
            if x_units >= 0:
                x = self.sx(x_units)
                p.drawLine(QPointF(x, BELT_TOP + 4), QPointF(x, belt_bottom - 4))
            k += 1

        p.setFont(QFont("monospace", 8))
        p.setPen(QColor(MUTED))
        p.drawText(QPointF(4, belt_mid + 4), "FEED")
        p.drawText(QPointF(x1 + 6, belt_mid + 4), "END")

    def _draw_camera(self, p, plant, belt_bottom):
        cx = self.sx(plant.CAMERA_X)
        busy = any(i.state == "at_camera" for i in plant.items)
        rect = QRectF(cx - 24, BELT_TOP - 20, 48, BELT_H + 40)

        p.setPen(QPen(QColor(BLUE if busy else "#3a4454"), 2))
        if busy:
            p.setBrush(QColor(47, 129, 247, 50))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, 6, 6)

        if busy:
            y = BELT_TOP + (time.monotonic() * 90.0) % BELT_H
            p.setPen(QPen(QColor(BLUE), 2))
            p.drawLine(QPointF(cx - 22, y), QPointF(cx + 22, y))

        p.setFont(QFont("monospace", 9, QFont.Weight.Bold))
        p.setPen(QColor(BLUE if busy else MUTED))
        draw_centered(p, cx, BELT_TOP - 26, "CAMERA")

    def _draw_bins(self, p, plant, c, belt_bottom, bin_top, bin_h):
        capacity = max(1, c.bin_capacity)
        for name in c.bins:
            x = self.sx(plant.diverter_x(name))
            count = c.bin_counts[name]
            full = c.is_bin_full(name)
            rect = QRectF(x - BIN_W / 2.0, bin_top, BIN_W, bin_h)

            # chute from the belt to the bin
            p.setPen(QPen(QColor("#2d3540"), 2, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x, belt_bottom), QPointF(x, bin_top))

            # bin body
            p.setPen(QPen(QColor(RED if full else "#3a4454"), 3 if full else 2))
            p.setBrush(QColor("#1d232d"))
            p.drawRoundedRect(rect, 6, 6)

            # fill level
            fill_h = (bin_h - 4) * min(1.0, count / capacity)
            fill_color = QColor(CLASS_COLORS.get(name, UNKNOWN_COLOR))
            fill_color.setAlpha(150)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill_color)
            p.drawRect(QRectF(rect.left() + 2, rect.bottom() - 2 - fill_h, BIN_W - 4, fill_h))

            # texts
            p.setFont(QFont("monospace", 10, QFont.Weight.Bold))
            p.setPen(QColor(TEXT))
            draw_centered(p, x, bin_top + 18, name)
            p.setFont(QFont("monospace", 9))
            draw_centered(p, x, bin_top + 34, f"{count}/{capacity}")
            if full:
                p.setPen(QColor(RED))
                p.setFont(QFont("monospace", 9, QFont.Weight.Bold))
                draw_centered(p, x, bin_top + 50, "FULL")

    def _draw_diverters(self, p, plant, c):
        for i, name in enumerate(c.bins):
            x = self.sx(plant.diverter_x(name))
            remaining = plant.diverter_timers.get(name, 0.0)
            if remaining > 0:
                progress = 1.0 - remaining / plant.PUSH_TIME
                angle = ARM_MAX_ANGLE * math.sin(math.pi * progress)
            elif c.diverters[name]:
                angle = ARM_MAX_ANGLE
            else:
                angle = 0.0

            pivot = QPointF(x - 20, BELT_TOP - 6)
            rad = math.radians(angle)
            tip = QPointF(pivot.x() + ARM_LEN * math.cos(rad),
                          pivot.y() + ARM_LEN * math.sin(rad))

            pen = QPen(QColor(GREEN if angle > 1.0 else "#6b7686"), 7)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(pivot, tip)

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#9aa5b1"))
            p.drawEllipse(pivot, 6, 6)

            p.setFont(QFont("monospace", 9, QFont.Weight.Bold))
            p.setPen(QColor(GREEN if angle > 1.0 else MUTED))
            draw_centered(p, x, BELT_TOP - 20, f"D{i + 1}")

    def _draw_items(self, p, plant, belt_mid, bin_top):
        for item in plant.items:
            x = self.sx(item.x)
            y = belt_mid
            size = 24.0
            if item.state == "pushing":
                t = min(1.0, item.push_progress)
                y = belt_mid + (bin_top + 26 - belt_mid) * t
                size = 24.0 * (1.0 - 0.35 * t)

            if item.decision is None:
                fill = QColor(UNKNOWN_COLOR)
                text_color = QColor(TEXT)
            else:
                fill = QColor(CLASS_COLORS.get(item.decision.target_bin, UNKNOWN_COLOR))
                text_color = QColor("#111111")

            border = QPen(QColor("#e6e9ef"), 1.5)
            if item.decision is not None and item.decision.action == "low_confidence":
                border = QPen(QColor(AMBER), 3)

            p.setPen(border)
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(x - size / 2.0, y - size / 2.0, size, size), 5, 5)

            p.setPen(text_color)
            p.setFont(QFont("monospace", 7, QFont.Weight.Bold))
            draw_centered(p, x, y + 3, str(item.item_id))


class ProcessWindow1(QMainWindow):
    def __init__(self, ctx):
        super().__init__()
        self.setWindowTitle("Process window 1 - conveyor and diverters")
        self.resize(1000, 470)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)

        self.view = BeltView(ctx)
        layout.addWidget(self.view, 1)
        layout.addLayout(self._build_legend(ctx))

        ctx.ticked.connect(self.view.advance)

    def _build_legend(self, ctx):
        row = QHBoxLayout()
        row.setSpacing(6)
        for name in ctx.controller.bins:
            chip = QLabel(name)
            chip.setStyleSheet(
                f"background-color: {CLASS_COLORS.get(name, UNKNOWN_COLOR)}; color: #111; "
                f"border-radius: 4px; padding: 2px 8px; font-weight: bold;"
            )
            row.addWidget(chip)

        grey = QLabel("not classified yet")
        grey.setStyleSheet(
            f"background-color: {UNKNOWN_COLOR}; color: {TEXT}; "
            f"border-radius: 4px; padding: 2px 8px;"
        )
        amber = QLabel("amber frame = low confidence")
        amber.setStyleSheet(
            f"border: 2px solid {AMBER}; border-radius: 4px; padding: 1px 8px;"
        )
        row.addWidget(grey)
        row.addWidget(amber)
        row.addStretch(1)
        return row
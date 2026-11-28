BG = "#14181f"
PANEL = "#1d232d"
TEXT = "#e6e9ef"
MUTED = "#8b94a5"
GREEN = "#2ea043"
AMBER = "#d29922"
RED = "#da3633"
GREY = "#4b5563"
BLUE = "#2f81f7"

DARK_QSS = f"""
QWidget {{ background-color: {BG}; color: {TEXT}; font-size: 13px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 20px; font-weight: bold; letter-spacing: 2px; }}
QLabel#muted {{ color: {MUTED}; font-size: 12px; }}
QLabel#predBig {{ font-size: 22px; font-weight: bold; }}
QLabel#imageBox {{ background-color: #0f1319; border: 1px solid #2d3540; border-radius: 6px; color: {MUTED}; }}

QMenuBar {{ background-color: {BG}; }}
QMenuBar::item {{ padding: 4px 10px; background: transparent; }}
QMenuBar::item:selected {{ background-color: #2b3340; }}
QMenu {{ background-color: {PANEL}; border: 1px solid #2d3540; }}
QMenu::item {{ padding: 5px 22px; }}
QMenu::item:selected {{ background-color: #354052; }}
QMenu::item:disabled {{ color: #5b6474; }}

QFrame#tile {{ background-color: #232a35; border: 1px solid #2d3540; border-radius: 6px; }}
QLabel#tileCaption {{ color: {MUTED}; font-size: 11px; }}
QLabel#tileValue {{ font-size: 20px; font-weight: bold; }}

QGroupBox {{ background-color: {PANEL}; border: 1px solid #2d3540; border-radius: 8px;
             margin-top: 12px; padding: 6px; font-weight: bold; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 6px; color: {MUTED}; }}

QPushButton {{ background-color: #2b3340; border: 1px solid #3a4454; border-radius: 6px;
               padding: 6px 10px; font-weight: bold; }}
QPushButton:hover {{ background-color: #354052; }}
QPushButton:disabled {{ color: #5b6474; background-color: #20262f; border-color: #2a313c; }}
QPushButton#startBtn {{ background-color: {GREEN}; border-color: {GREEN}; }}
QPushButton#manualBtn {{ background-color: {AMBER}; border-color: {AMBER}; color: #111; }}
QPushButton#estopBtn {{ background-color: {RED}; border-color: {RED}; }}
QPushButton#startBtn:disabled, QPushButton#manualBtn:disabled, QPushButton#estopBtn:disabled {{
    background-color: #20262f; border-color: #2a313c; color: #5b6474; }}

QProgressBar {{ border: 1px solid #3a4454; border-radius: 5px; text-align: center;
                background: #20262f; min-height: 16px; max-height: 16px; font-size: 12px; }}
QProgressBar::chunk {{ background-color: {BLUE}; border-radius: 4px; }}

QPlainTextEdit {{ background-color: #0f1319; border: 1px solid #2d3540;
                  font-family: monospace; font-size: 12px; }}
"""


def set_led(label, text, color):
    """Big colored status label (header). Only restyles when something changed."""
    state = (text, color)
    if getattr(label, "_led_state", None) == state:
        return
    label._led_state = state
    label.setText(text)
    label.setStyleSheet(
        f"background-color: {color}; color: white; border-radius: 6px; "
        f"padding: 4px 10px; font-weight: bold;"
    )


def set_chip(label, text, color):
    """Small colored label (diverter lights)."""
    state = (text, color)
    if getattr(label, "_chip_state", None) == state:
        return
    label._chip_state = state
    label.setText(text)
    label.setStyleSheet(
        f"background-color: {color}; color: white; border-radius: 4px; "
        f"padding: 2px 6px; font-weight: bold; font-size: 12px;"
    )
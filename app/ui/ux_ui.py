from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QLineEdit, QComboBox, QTableWidget, QAbstractButton


UX_FOCUS_STYLE = """
QWidget:focus { outline: none; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QTableWidget:focus {
    border: 2px solid #00a99d;
}
QPushButton:disabled, QLineEdit:disabled, QComboBox:disabled {
    color: #8a94a8;
    background: #edf0f5;
}
QScrollBar:vertical { width: 12px; margin: 4px; background: #edf1f7; border-radius: 6px; }
QScrollBar::handle:vertical { min-height: 36px; background: #aab4c8; border-radius: 6px; }
QScrollBar::handle:vertical:hover { background: #6d5dfc; }
QScrollBar:horizontal { height: 12px; margin: 4px; background: #edf1f7; border-radius: 6px; }
QScrollBar::handle:horizontal { min-width: 36px; background: #aab4c8; border-radius: 6px; }
QScrollBar::handle:horizontal:hover { background: #6d5dfc; }
QTabBar::tab { padding: 9px 14px; margin: 2px; border-radius: 9px; }
QTabBar::tab:selected { background: #eef0ff; color: #5548d1; font-weight: 800; }
"""

HIGH_CONTRAST_STYLE = """
QWidget { color: #111827; }
QLineEdit, QComboBox, QTextEdit, QTableWidget { border: 2px solid #64748b; }
QPushButton { border: 2px solid #312e81; }
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QTableWidget:focus { border: 3px solid #b91c1c; }
QTableWidget::item:selected { background: #312e81; color: white; }
"""


def apply_accessibility(root: QWidget):
    """Apply lightweight accessibility metadata and consistent keyboard focus behavior."""
    for widget in root.findChildren(QWidget):
        if isinstance(widget, QAbstractButton):
            text = widget.text().strip()
            if text and not widget.accessibleName():
                widget.setAccessibleName(text)
            if text and not widget.toolTip():
                widget.setToolTip(text)
        elif isinstance(widget, QLineEdit):
            if not widget.accessibleName():
                widget.setAccessibleName(widget.placeholderText() or "فیلد ورودی")
        elif isinstance(widget, QComboBox):
            if not widget.accessibleName():
                widget.setAccessibleName("انتخابگر")
    root.setStyleSheet(root.styleSheet() + UX_FOCUS_STYLE)


def set_application_font(point_size: int):
    app = QApplication.instance()
    if not app:
        return
    font = QFont(app.font())
    font.setPointSize(point_size)
    app.setFont(font)


def toggle_high_contrast(enabled: bool):
    app = QApplication.instance()
    if not app:
        return
    current = app.styleSheet()
    if enabled and HIGH_CONTRAST_STYLE not in current:
        app.setStyleSheet(current + HIGH_CONTRAST_STYLE)
    elif not enabled:
        app.setStyleSheet(current.replace(HIGH_CONTRAST_STYLE, ""))

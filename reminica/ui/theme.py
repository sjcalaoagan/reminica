from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication


def apply_theme(mode='System'):
    app = QApplication.instance()
    dark = mode == 'Dark' or (mode == 'System' and app.styleHints().colorScheme() == Qt.ColorScheme.Dark)
    bg, panel, field, text, muted, border, accent = (
        ('#191c1e', '#202426', '#292e30', '#edf1ee', '#aab4ae', '#373e3a', '#b8d4a2') if dark else
        ('#f0f2ee', '#fafbf8', '#ffffff', '#20291f', '#596457', '#d5dbd0', '#365c28'))
    palette = QPalette()
    for role, value in [(QPalette.ColorRole.Window,bg),(QPalette.ColorRole.WindowText,text),
        (QPalette.ColorRole.Base,field),(QPalette.ColorRole.AlternateBase,panel),
        (QPalette.ColorRole.Text,text),(QPalette.ColorRole.Button,panel),
        (QPalette.ColorRole.ButtonText,text),(QPalette.ColorRole.Highlight,accent),
        (QPalette.ColorRole.HighlightedText,'#14200f' if dark else '#ffffff'),
        (QPalette.ColorRole.ToolTipBase,field),(QPalette.ColorRole.ToolTipText,text)]:
        palette.setColor(role, QColor(value))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(muted))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(muted))
    app.setPalette(palette)
    app.setStyleSheet(f'''
        QWidget {{ font-family: "Inter", "Noto Sans", sans-serif; font-size: 12px; }}
        QMainWindow {{ background: {bg}; }}
        QLabel#brand {{ font-size: 26px; font-weight: 650; letter-spacing: -1px; }}
        QLabel#eyebrow {{ color: {muted}; font-size: 10px; letter-spacing: 1.4px; font-weight: 650; }}
        QLabel#panelTitle {{ font-size: 17px; font-weight: 600; padding-bottom: 8px; }}
        QLabel#muted {{ color: {muted}; }}
        QPushButton {{ background: {panel}; border: 1px solid {border}; border-radius: 6px; padding: 7px 12px; }}
        QPushButton:hover {{ border-color: {accent}; }}
        QPushButton:pressed {{ background: {field}; }}
        QPushButton:focus, QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 1px solid {accent}; }}
        QPushButton#primary {{ background: {accent}; color: {'#172112' if dark else '#ffffff'}; font-weight: 650; border: 0; padding: 10px 20px; }}
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {field}; border: 1px solid {border}; border-radius: 4px; padding: 5px; min-height: 18px; }}
        QListWidget, QTreeWidget {{ background: {panel}; border: 1px solid {border}; border-radius: 6px; outline: 0; }}
        QListWidget::item {{ padding: 9px 8px; border-radius: 4px; }}
        QListWidget::item:selected {{ background: {'#35432f' if dark else '#dfead7'}; color: {text}; }}
        QTabBar::tab {{ padding: 8px 6px; color: {muted}; border-bottom: 2px solid transparent; }}
        QTabBar::tab:selected {{ color: {text}; border-bottom: 2px solid {accent}; }}
        QTabWidget::pane {{ border: 0; }}
        QScrollArea {{ border: 0; background: transparent; }}
        QScrollBar:vertical {{ width: 8px; background: transparent; }}
        QScrollBar::handle:vertical {{ background: {border}; border-radius: 4px; min-height: 24px; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QSlider::groove:horizontal {{ height: 4px; background: {border}; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
        QSlider::handle:horizontal {{ width: 12px; margin: -4px 0; background: {accent}; border-radius: 6px; }}
        QProgressBar {{ border: 0; border-radius: 3px; background: {border}; min-height: 6px; text-align: center; }}
        QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}
        QSplitter::handle {{ background: {border}; width: 1px; }}
        QToolTip {{ border: 1px solid {border}; padding: 5px; }}
    ''')

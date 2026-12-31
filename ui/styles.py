"""Windows Task Manager Light & Dark themes and color palettes."""

from __future__ import annotations

# Exact Windows Task Manager Performance accent colors
COLOR_CPU = "#117DBB"
COLOR_MEM = "#8B12AE"
COLOR_DISK = "#4DA60C"
COLOR_NET = "#A74F01"
COLOR_GPU = "#117DBB"

# Dark-mode vibrant accents
DARK_COLOR_CPU = "#38BDF8"
DARK_COLOR_MEM = "#C084FC"
DARK_COLOR_DISK = "#4ADE80"
DARK_COLOR_NET = "#FB923C"
DARK_COLOR_GPU = "#38BDF8"

# Heat-map cell tints
HEAT_LOW = "#FFF8E1"
HEAT_MED = "#FFE082"
HEAT_HIGH = "#FFAB40"

DARK_HEAT_LOW = "#3A331C"
DARK_HEAT_MED = "#5A4414"
DARK_HEAT_HIGH = "#7C3B14"


def get_metric_colors(dark: bool) -> dict[str, str]:
    if dark:
        return {
            "cpu": DARK_COLOR_CPU,
            "memory": DARK_COLOR_MEM,
            "disk": DARK_COLOR_DISK,
            "network": DARK_COLOR_NET,
            "gpu": DARK_COLOR_GPU,
        }
    return {
        "cpu": COLOR_CPU,
        "memory": COLOR_MEM,
        "disk": COLOR_DISK,
        "network": COLOR_NET,
        "gpu": COLOR_GPU,
    }


LIGHT_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #FFFFFF;
    color: #1A1A1A;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
}

QWidget {
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
    color: #1A1A1A;
}

QFrame#TopToolbar {
    background-color: #F7F7F7;
    border-bottom: 1px solid #DCDCDC;
}

QFrame#PerformanceHeader {
    background-color: #FFFFFF;
    border-bottom: 2px solid #D9D9D9;
}

QTabWidget::pane {
    border: none;
    border-top: 1px solid #D9D9D9;
    background-color: #FFFFFF;
}

QTabBar::tab {
    background-color: #F3F3F3;
    color: #333333;
    border: 1px solid #D9D9D9;
    border-bottom: none;
    padding: 6px 16px;
    margin-right: 2px;
    font-size: 9.5pt;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #000000;
    font-weight: 600;
    border-top: 2px solid #117DBB;
}

QTabBar::tab:hover:!selected {
    background-color: #E8F3FA;
}

QTableWidget, QTreeWidget {
    background-color: #FFFFFF;
    alternate-background-color: #FAFAFA;
    border: 1px solid #E0E0E0;
    gridline-color: #EFEFEF;
    selection-background-color: #CCE8FF;
    selection-color: #000000;
    outline: none;
}

QHeaderView::section {
    background-color: #F5F5F5;
    color: #222222;
    padding: 5px 8px;
    border: none;
    border-right: 1px solid #E0E0E0;
    border-bottom: 1px solid #D0D0D0;
    font-weight: 600;
    font-size: 8.5pt;
}

QHeaderView::section:hover {
    background-color: #E8F3FA;
}

QLineEdit, QComboBox {
    background-color: #FFFFFF;
    color: #1A1A1A;
    border: 1px solid #C8C8C8;
    border-radius: 3px;
    padding: 4px 8px;
    min-height: 22px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #117DBB;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #1A1A1A;
    selection-background-color: #CCE8FF;
    selection-color: #000000;
}

QPushButton {
    background-color: #F3F3F3;
    border: 1px solid #C8C8C8;
    border-radius: 3px;
    padding: 5px 11px;
    color: #1A1A1A;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #E5F1FB;
    border-color: #117DBB;
}

QPushButton:pressed {
    background-color: #CCE4F7;
}

QPushButton:disabled {
    background-color: #F7F7F7;
    color: #999999;
    border-color: #E0E0E0;
}

QPushButton#KillAllButton {
    background-color: #C42B1C;
    color: #FFFFFF;
    border: 1px solid #A42215;
    border-radius: 4px;
    padding: 6px 13px;
    font-weight: 700;
    font-size: 9pt;
}

QPushButton#KillAllButton:hover {
    background-color: #D83B2D;
}

QPushButton#GamingBoostButton {
    background-color: #7C3AED;
    color: #FFFFFF;
    border: 1px solid #6D28D9;
    border-radius: 4px;
    padding: 6px 13px;
    font-weight: 700;
    font-size: 9pt;
}

QPushButton#GamingBoostButton:hover {
    background-color: #8B5CF6;
}

QPushButton#TrimRamButton {
    background-color: #0E7490;
    color: #FFFFFF;
    border: 1px solid #0C637B;
    border-radius: 4px;
    padding: 6px 11px;
    font-weight: 600;
    font-size: 9pt;
}

QPushButton#TrimRamButton:hover {
    background-color: #0891B2;
}

QPushButton#EndTaskButton {
    background-color: #FFFFFF;
    color: #C42B1C;
    border: 1px solid #C42B1C;
    border-radius: 3px;
    padding: 5px 12px;
    font-weight: 600;
}

QPushButton#EndTaskButton:hover {
    background-color: #FDECEB;
}

QLabel#AdminBadgeOk {
    background-color: #E6F4EA;
    color: #137333;
    border: 1px solid #A8DAB5;
    border-radius: 3px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 8.5pt;
}

QLabel#AdminBadgeWarn {
    background-color: #FEF7E0;
    color: #9A6700;
    border: 1px solid #F6D57E;
    border-radius: 3px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 8.5pt;
}

QLabel#FreedBadge {
    background-color: #E6F4EA;
    color: #137333;
    border: 1px solid #81C995;
    border-radius: 4px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 9pt;
}

QStatusBar {
    background-color: #F5F5F5;
    border-top: 1px solid #DCDCDC;
    color: #444444;
    font-size: 8.5pt;
}

QMenu {
    background-color: #FFFFFF;
    color: #1A1A1A;
    border: 1px solid #CCCCCC;
}

QMenu::item:selected {
    background-color: #E5F1FB;
}
"""


DARK_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #18181E;
    color: #E6E6EB;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
}

QWidget {
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 9pt;
    color: #E6E6EB;
}

QFrame#TopToolbar {
    background-color: #202028;
    border-bottom: 1px solid #32323E;
}

QFrame#PerformanceHeader {
    background-color: #1C1C24;
    border-bottom: 2px solid #32323E;
}

QTabWidget::pane {
    border: none;
    border-top: 1px solid #32323E;
    background-color: #18181E;
}

QTabBar::tab {
    background-color: #22222B;
    color: #B4B4C2;
    border: 1px solid #32323E;
    border-bottom: none;
    padding: 6px 16px;
    margin-right: 2px;
    font-size: 9.5pt;
}

QTabBar::tab:selected {
    background-color: #18181E;
    color: #FFFFFF;
    font-weight: 600;
    border-top: 2px solid #A855F7;
}

QTabBar::tab:hover:!selected {
    background-color: #2C2C38;
}

QTableWidget, QTreeWidget {
    background-color: #18181E;
    alternate-background-color: #1F1F28;
    border: 1px solid #2F2F3B;
    gridline-color: #2A2A35;
    selection-background-color: #362C54;
    selection-color: #FFFFFF;
    outline: none;
}

QHeaderView::section {
    background-color: #23232D;
    color: #DCDCE6;
    padding: 5px 8px;
    border: none;
    border-right: 1px solid #32323E;
    border-bottom: 1px solid #3A3A48;
    font-weight: 600;
    font-size: 8.5pt;
}

QHeaderView::section:hover {
    background-color: #2E2E3B;
}

QLineEdit, QComboBox {
    background-color: #24242E;
    color: #F0F0F5;
    border: 1px solid #3A3A4A;
    border-radius: 3px;
    padding: 4px 8px;
    min-height: 22px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #A855F7;
}

QComboBox QAbstractItemView {
    background-color: #24242E;
    color: #F0F0F5;
    selection-background-color: #3B2E66;
    selection-color: #FFFFFF;
}

QPushButton {
    background-color: #282834;
    border: 1px solid #3D3D4E;
    border-radius: 3px;
    padding: 5px 11px;
    color: #EAEAF2;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #343445;
    border-color: #A855F7;
}

QPushButton:pressed {
    background-color: #403760;
}

QPushButton:disabled {
    background-color: #202028;
    color: #666677;
    border-color: #2D2D38;
}

QPushButton#KillAllButton {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    border-radius: 4px;
    padding: 6px 13px;
    font-weight: 700;
    font-size: 9pt;
}

QPushButton#KillAllButton:hover {
    background-color: #EF4444;
}

QPushButton#GamingBoostButton {
    background-color: #7C3AED;
    color: #FFFFFF;
    border: 1px solid #6D28D9;
    border-radius: 4px;
    padding: 6px 13px;
    font-weight: 700;
    font-size: 9pt;
}

QPushButton#GamingBoostButton:hover {
    background-color: #9333EA;
}

QPushButton#TrimRamButton {
    background-color: #0284C7;
    color: #FFFFFF;
    border: 1px solid #0369A1;
    border-radius: 4px;
    padding: 6px 11px;
    font-weight: 600;
    font-size: 9pt;
}

QPushButton#TrimRamButton:hover {
    background-color: #0EA5E9;
}

QPushButton#EndTaskButton {
    background-color: #2A191B;
    color: #F87171;
    border: 1px solid #DC2626;
    border-radius: 3px;
    padding: 5px 12px;
    font-weight: 600;
}

QPushButton#EndTaskButton:hover {
    background-color: #451B1F;
}

QLabel#AdminBadgeOk {
    background-color: #143524;
    color: #4ADE80;
    border: 1px solid #226641;
    border-radius: 3px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 8.5pt;
}

QLabel#AdminBadgeWarn {
    background-color: #3B2E12;
    color: #FBBF24;
    border: 1px solid #6B5118;
    border-radius: 3px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 8.5pt;
}

QLabel#FreedBadge {
    background-color: #143524;
    color: #4ADE80;
    border: 1px solid #22864E;
    border-radius: 4px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 9pt;
}

QStatusBar {
    background-color: #202028;
    border-top: 1px solid #32323E;
    color: #A0A0B2;
    font-size: 8.5pt;
}

QMenu {
    background-color: #24242E;
    color: #EAEAF2;
    border: 1px solid #3D3D4E;
}

QMenu::item:selected {
    background-color: #3B2E66;
}
"""

APP_STYLESHEET = LIGHT_STYLESHEET

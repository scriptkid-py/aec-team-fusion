"""Reusable sidebar with a collapsible seismic maps section."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt5.QtCore import QPropertyAnimation, pyqtSignal
from PyQt5.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from config import ACCENT_COLOR, BACKGROUND_COLOR, SIDEBAR_COLOR, TEXT_COLOR


class SidebarWidget(QFrame):
    """Dashboard sidebar with a collapsible seismic maps sub-menu."""

    page_selected = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.nav_buttons: Dict[str, QPushButton] = {}
        self.map_buttons: Dict[str, QPushButton] = {}
        self._maps_expanded = False
        self._build_ui()

    def _build_ui(self) -> None:
        self.setObjectName("sidebarRoot")
        self.setFixedWidth(248)
        self.setStyleSheet(
            f"QFrame#sidebarRoot {{ background: {SIDEBAR_COLOR}; border-radius: 14px; }}"
            f"QLabel {{ color: {TEXT_COLOR}; background: transparent; }}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 20, 18, 20)
        root.setSpacing(10)

        title = QLabel("Navigation")
        title.setStyleSheet("font-size: 13px; color: #94a3b8;")
        root.addWidget(title)

        for key, text in [
            ("dashboard", "Tableau de bord"),
            ("risk_map", "Carte des risques"),
            ("analytics", "Analytique"),
            ("portfolio", "Portefeuille"),
        ]:
            button = self._create_nav_button(text)
            button.clicked.connect(lambda checked, page=key: self.page_selected.emit(page))
            root.addWidget(button)
            self.nav_buttons[key] = button

        self.maps_toggle = self._create_nav_button("Cartes Sismiques")
        self.maps_toggle.clicked.connect(self.toggle_maps_section)
        root.addWidget(self.maps_toggle)

        self.maps_frame = QFrame()
        self.maps_frame.setMaximumHeight(0)
        self.maps_frame.setMinimumHeight(0)
        self.maps_frame.setStyleSheet(f"QFrame {{ background: {BACKGROUND_COLOR}; border-radius: 12px; }}")
        maps_layout = QVBoxLayout(self.maps_frame)
        maps_layout.setContentsMargins(8, 8, 8, 8)
        maps_layout.setSpacing(6)

        for key, text in [
            ("map1", "Map 1 - Zonage RPA 99"),
            ("map2", "Map 2 - Capital Assure"),
            ("map3", "Map 3 - Diagnostic"),
        ]:
            button = self._create_sub_button(text)
            button.clicked.connect(lambda checked, page=key: self.page_selected.emit(page))
            maps_layout.addWidget(button)
            self.map_buttons[key] = button

        root.addWidget(self.maps_frame)
        root.addStretch()

        self.maps_animation = QPropertyAnimation(self.maps_frame, b"maximumHeight", self)
        self.maps_animation.setDuration(220)

    def _create_nav_button(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setCheckable(True)
        button.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TEXT_COLOR}; border: 1px solid transparent; "
            "border-radius: 10px; padding: 10px 12px; text-align: left; }}"
            f"QPushButton:hover {{ background: {ACCENT_COLOR}; border-color: #35507a; }}"
            f"QPushButton:checked {{ background: {ACCENT_COLOR}; border-color: #4d6da0; }}"
        )
        return button

    def _create_sub_button(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setCheckable(True)
        button.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TEXT_COLOR}; border: none; "
            "border-radius: 8px; padding: 8px 10px; text-align: left; font-size: 12px; }}"
            f"QPushButton:hover {{ background: {ACCENT_COLOR}; }}"
            f"QPushButton:checked {{ background: {ACCENT_COLOR}; }}"
        )
        return button

    def toggle_maps_section(self) -> None:
        """Expand or collapse the seismic maps submenu."""
        self._maps_expanded = not self._maps_expanded
        self.maps_animation.stop()
        self.maps_animation.setStartValue(self.maps_frame.maximumHeight())
        self.maps_animation.setEndValue(128 if self._maps_expanded else 0)
        self.maps_animation.start()
        self.maps_toggle.setChecked(self._maps_expanded)

    def set_active_page(self, page_key: str) -> None:
        """Update checked states for top-level and sub-menu buttons."""
        for key, button in self.nav_buttons.items():
            button.setChecked(key == page_key)

        for key, button in self.map_buttons.items():
            button.setChecked(key == page_key)

        if page_key in self.map_buttons and not self._maps_expanded:
            self.toggle_maps_section()

"""Widget for concentration diagnostics and recommendations."""

from __future__ import annotations

from typing import Iterable, Optional

import folium
import pandas as pd
from PyQt5.QtCore import QPropertyAnimation, Qt, QUrl
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtWebEngineWidgets import QWebEngineView

from config import (
    ALGERIA_CENTER,
    ALGERIA_ZOOM,
    BACKGROUND_COLOR,
    MAP3_HTML,
    PHASE2_POINTS_CHAUDS_CSV,
    SIDEBAR_COLOR,
    TEXT_COLOR,
    WILAYA_SHP,
)

try:
    import geopandas as gpd
except ImportError:  # pragma: no cover - environment dependent
    gpd = None


DIAGNOSTIC_COLORS = {
    "SURCONCENTRATION": "#FF0000",
    "ATTENTION": "#FF8C00",
    "MODERE": "#FFD700",
    "ACCEPTABLE": "#228B22",
}


class Map3Widget(QWidget):
    """Display diagnostic concentration map with filters and recommendation panel."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.current_filter = "ALL"
        self._wilaya_dataset = pd.DataFrame()
        self._build_ui()
        self.generate_map()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        header = QFrame()
        header.setStyleSheet(f"QFrame {{ background: {SIDEBAR_COLOR}; border-radius: 12px; }}")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        header_layout.setSpacing(10)

        title = QLabel("Diagnostic de Concentration")
        title.setStyleSheet(f"QLabel {{ color: {TEXT_COLOR}; font-size: 18px; font-weight: 600; }}")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.filter_buttons = {}
        for key, label in [
            ("ALL", "All"),
            ("SURCONCENTRATION", "Surconcentration"),
            ("ATTENTION", "Attention"),
            ("MODERE", "Modere"),
            ("ACCEPTABLE", "Acceptable"),
        ]:
            button = QPushButton(label)
            button.setCheckable(True)
            button.clicked.connect(lambda checked, diagnostic=key: self._set_filter(diagnostic))
            button.setStyleSheet(
                f"QPushButton {{ background: {BACKGROUND_COLOR}; color: {TEXT_COLOR}; border: 1px solid #3f4a67; "
                "border-radius: 10px; padding: 8px 12px; }}"
                "QPushButton:checked { border-color: #9cc5ff; background: #24334d; }"
            )
            header_layout.addWidget(button)
            self.filter_buttons[key] = button

        self.panel_toggle = QToolButton()
        self.panel_toggle.setText("Masquer la liste")
        self.panel_toggle.setCheckable(True)
        self.panel_toggle.setChecked(True)
        self.panel_toggle.clicked.connect(self._toggle_panel)
        self.panel_toggle.setStyleSheet(
            f"QToolButton {{ background: {BACKGROUND_COLOR}; color: {TEXT_COLOR}; border: 1px solid #3f4a67; "
            "border-radius: 10px; padding: 8px 12px; }}"
        )
        header_layout.addWidget(self.panel_toggle)
        root.addWidget(header)

        self.message_label = QLabel()
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet(
            "QLabel { color: #fca5a5; background: #251b27; border-radius: 12px; padding: 18px; }"
        )
        self.message_label.hide()
        root.addWidget(self.message_label)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(12)

        self.web_view = QWebEngineView()
        content_layout.addWidget(self.web_view, 1)

        self.side_panel = QFrame()
        self.side_panel.setMinimumWidth(0)
        self.side_panel.setMaximumWidth(280)
        self.side_panel.setStyleSheet(
            f"QFrame {{ background: {SIDEBAR_COLOR}; border-radius: 12px; color: {TEXT_COLOR}; }}"
        )
        panel_layout = QVBoxLayout(self.side_panel)
        panel_layout.setContentsMargins(12, 12, 12, 12)
        panel_layout.setSpacing(10)

        panel_title = QLabel("Wilayas classees")
        panel_title.setStyleSheet(f"QLabel {{ color: {TEXT_COLOR}; font-size: 15px; font-weight: 600; }}")
        panel_layout.addWidget(panel_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        scroll.setWidget(self.list_container)
        panel_layout.addWidget(scroll, 1)

        content_layout.addWidget(self.side_panel)
        root.addLayout(content_layout, 1)

        self.panel_animation = QPropertyAnimation(self.side_panel, b"maximumWidth", self)
        self.panel_animation.setDuration(220)
        self._set_filter("ALL")

    def _set_filter(self, diagnostic: str) -> None:
        self.current_filter = diagnostic
        for key, button in self.filter_buttons.items():
            button.setChecked(key == diagnostic)
        self.generate_map()

    def _toggle_panel(self, checked: bool) -> None:
        self.panel_animation.stop()
        self.panel_animation.setStartValue(self.side_panel.maximumWidth())
        self.panel_animation.setEndValue(280 if checked else 0)
        self.panel_animation.start()
        self.panel_toggle.setText("Masquer la liste" if checked else "Afficher la liste")

    def generate_map(self) -> None:
        """Generate the filtered diagnostic map."""
        error = self._validate_environment()
        if error:
            self._show_error(error)
            return

        try:
            wilaya_gdf = gpd.read_file(WILAYA_SHP).to_crs(epsg=4326)
            diagnosis_df = pd.read_csv(PHASE2_POINTS_CHAUDS_CSV)
            merged = self._merge_geodata(wilaya_gdf, diagnosis_df)

            merged["__name"] = self._coalesce_series(merged, ["Wilaya_Name", "WILAYA_NAME", "NAME_1"], "Wilaya inconnue")
            merged["__diagnostic"] = self._coalesce_series(merged, ["DIAGNOSTIC", "Diagnostic"], "ACCEPTABLE")
            merged["__capital"] = pd.to_numeric(
                self._coalesce_series(merged, ["CAPITAL_TOTAL", "Capital"], 0), errors="coerce"
            ).fillna(0.0)
            merged["__capital_text"] = merged["__capital"].map(lambda value: f"{value:,.2f} Mrd DZD")
            merged["__score"] = pd.to_numeric(
                self._coalesce_series(merged, ["SCORE_COMPOSITE", "Score_Composite"], 0), errors="coerce"
            ).fillna(0.0)
            merged["__recommendation"] = self._coalesce_series(
                merged,
                ["RECOMMANDATION", "Recommendation", "RECOMMANDATION_TEXT"],
                "Aucune recommandation disponible.",
            )

            self._wilaya_dataset = merged.sort_values("__score", ascending=False).copy()
            filtered = (
                merged if self.current_filter == "ALL" else merged[merged["__diagnostic"].astype(str) == self.current_filter]
            )

            fmap = folium.Map(
                location=ALGERIA_CENTER,
                zoom_start=ALGERIA_ZOOM,
                tiles="CartoDB dark_matter",
                control_scale=True,
            )

            folium.GeoJson(
                filtered,
                name="Diagnostic",
                style_function=self._diagnostic_style,
                tooltip=folium.GeoJsonTooltip(
                    fields=["__name", "__diagnostic", "__capital_text", "__score", "__recommendation"],
                    aliases=["Wilaya", "Diagnostic", "Capital", "Score composite", "Recommandation"],
                    sticky=True,
                ),
            ).add_to(fmap)

            for _, row in filtered.iterrows():
                code = str(row.get("WILAYA_CODE", "")).strip()
                if row["__diagnostic"] == "SURCONCENTRATION" and code in {"16", "35"}:
                    centroid = row.geometry.centroid
                    popup_html = (
                        f"<b>{row['__name']}</b><br>"
                        f"Diagnostic: {row['__diagnostic']}<br>"
                        f"Capital: {row['__capital']:,.2f} Mrd DZD<br><br>"
                        f"{row['__recommendation']}"
                    )
                    folium.Marker(
                        [centroid.y, centroid.x],
                        popup=folium.Popup(popup_html, max_width=320),
                        icon=folium.Icon(color="red", icon="info-sign"),
                    ).add_to(fmap)

            fmap.get_root().html.add_child(folium.Element(self._legend_html()))
            folium.LayerControl(collapsed=False).add_to(fmap)
            fmap.save(str(MAP3_HTML))

            self._populate_side_panel()
            self.message_label.hide()
            self.web_view.show()
            self.web_view.load(QUrl.fromLocalFile(str(MAP3_HTML)))
        except FileNotFoundError as exc:
            self._show_error(f"Fichier introuvable : {exc}")
        except Exception as exc:  # pragma: no cover - UI safety
            self._show_error(f"Impossible de generer la carte 3 : {exc}")

    def _populate_side_panel(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        dataset = self._wilaya_dataset
        if self.current_filter != "ALL":
            dataset = dataset[dataset["__diagnostic"].astype(str) == self.current_filter]

        for _, row in dataset.iterrows():
            item_frame = QFrame()
            item_frame.setStyleSheet("QFrame { background: #0f1a30; border-radius: 10px; }")
            item_layout = QVBoxLayout(item_frame)
            item_layout.setContentsMargins(10, 8, 10, 8)
            item_layout.setSpacing(6)

            top = QHBoxLayout()
            name = QLabel(str(row["__name"]))
            name.setStyleSheet("QLabel { color: #e0e0e0; font-weight: 600; }")
            top.addWidget(name)
            top.addStretch()

            badge = QLabel(str(row["__diagnostic"]))
            badge.setStyleSheet(
                f"QLabel {{ background: {DIAGNOSTIC_COLORS.get(str(row['__diagnostic']), '#4b5563')}; "
                "color: #ffffff; border-radius: 8px; padding: 4px 8px; font-size: 11px; }}"
            )
            top.addWidget(badge)
            item_layout.addLayout(top)

            capital = QLabel(f"Capital : {row['__capital']:,.2f} Mrd DZD")
            capital.setStyleSheet("QLabel { color: #cbd5e1; font-size: 12px; }")
            item_layout.addWidget(capital)

            self.list_layout.addWidget(item_frame)

        self.list_layout.addStretch()

    def _merge_geodata(self, geodf, dataframe: pd.DataFrame):
        df = dataframe.copy()
        df.columns = [str(col).strip() for col in df.columns]

        shape_key = self._find_column(geodf.columns, ["WILAYA_CODE", "CODE_WILAYA", "CC_1", "GID_1", "NAME_1"])
        data_key = self._find_column(df.columns, ["WILAYA_CODE", "CODE_WILAYA", "Wilaya_Name", "WILAYA_NAME"])
        if not shape_key or not data_key:
            raise KeyError("Impossible de trouver une cle de jointure pour la carte 3.")

        geodf["__join_key"] = geodf[shape_key].astype(str).str.strip().str.lower()
        df["__join_key"] = df[data_key].astype(str).str.strip().str.lower()
        geodf["__join_key"] = geodf["__join_key"].str.extract(r"(\d+)", expand=False).fillna(geodf["__join_key"])
        df["__join_key"] = df["__join_key"].str.extract(r"(\d+)", expand=False).fillna(df["__join_key"])
        return geodf.merge(df, on="__join_key", how="left")

    def _diagnostic_style(self, feature: dict) -> dict:
        diagnostic = feature["properties"].get("__diagnostic", "ACCEPTABLE")
        return {
            "fillColor": DIAGNOSTIC_COLORS.get(diagnostic, "#4b5563"),
            "color": "#121826",
            "weight": 1.0,
            "fillOpacity": 0.82,
        }

    def _legend_html(self) -> str:
        items = "".join(
            f'<div style="display:flex;align-items:center;margin-bottom:6px;">'
            f'<span style="width:14px;height:14px;background:{color};display:inline-block;'
            f'margin-right:8px;border-radius:3px;"></span>{label}</div>'
            for label, color in DIAGNOSTIC_COLORS.items()
        )
        return (
            '<div style="position: fixed; bottom: 24px; right: 24px; z-index: 9999; '
            'background: rgba(22,33,62,0.95); color: #e0e0e0; padding: 14px 16px; '
            'border-radius: 10px; border: 1px solid #35507a; font-size: 12px;">'
            '<div style="font-weight:600; margin-bottom:10px;">Diagnostic</div>'
            f"{items}</div>"
        )

    def _validate_environment(self) -> Optional[str]:
        if gpd is None:
            return "geopandas n'est pas installe. Installez-le pour afficher les cartes sismiques."

        missing = [path.name for path in (WILAYA_SHP, PHASE2_POINTS_CHAUDS_CSV) if not path.exists()]
        if missing:
            return "Fichiers manquants : " + ", ".join(missing)
        return None

    def _show_error(self, message: str) -> None:
        self.message_label.setText(message)
        self.message_label.show()
        self.web_view.hide()

    @staticmethod
    def _find_column(columns: Iterable[str], candidates: Iterable[str]) -> Optional[str]:
        lower_map = {str(col).lower(): str(col) for col in columns}
        for candidate in candidates:
            found = lower_map.get(candidate.lower())
            if found:
                return found
        return None

    @staticmethod
    def _coalesce_series(frame, candidates: Iterable[str], default):
        for candidate in candidates:
            if candidate in frame.columns:
                return frame[candidate].fillna(default)
        return pd.Series([default] * len(frame), index=frame.index)

"""Widget for the RPA 99 seismic zoning map."""

from __future__ import annotations

from typing import Iterable, Optional

import folium
import pandas as pd
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from PyQt5.QtWebEngineWidgets import QWebEngineView

from config import (
    ALGERIA_CENTER,
    ALGERIA_ZOOM,
    BACKGROUND_COLOR,
    COMMUNE_SHP,
    MAP1_HTML,
    RPA99_CSV,
    SIDEBAR_COLOR,
    TEXT_COLOR,
    WILAYA_SHP,
)

try:
    import geopandas as gpd
except ImportError:  # pragma: no cover - environment dependent
    gpd = None


ZONE_COLORS = {
    "Zone 0": "#00FFFF",
    "Zone I": "#FFFF00",
    "Zone IIa": "#00FF00",
    "Zone IIb": "#FF00FF",
    "Zone III": "#FF0000",
}


class Map1Widget(QWidget):
    """Display the seismic zoning map with optional commune boundaries."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.show_communes = True
        self._build_ui()
        self.generate_map()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        header = QFrame()
        header.setStyleSheet(
            f"QFrame {{ background: {SIDEBAR_COLOR}; border-radius: 12px; }}"
            f"QLabel {{ color: {TEXT_COLOR}; font-size: 18px; font-weight: 600; }}"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)

        title = QLabel("Zonage Sismique RPA 99/2003")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.toggle_button = QPushButton("Masquer les communes")
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(True)
        self.toggle_button.clicked.connect(self._toggle_communes)
        self.toggle_button.setStyleSheet(
            f"QPushButton {{ background: {BACKGROUND_COLOR}; color: {TEXT_COLOR}; "
            "border: 1px solid #3f4a67; border-radius: 10px; padding: 8px 14px; }}"
            "QPushButton:hover { border-color: #6b7aa6; }"
        )
        header_layout.addWidget(self.toggle_button)
        root.addWidget(header)

        self.message_label = QLabel()
        self.message_label.setAlignment(Qt.AlignCenter)
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet(
            "QLabel { color: #fca5a5; background: #251b27; border-radius: 12px; padding: 18px; }"
        )
        self.message_label.hide()
        root.addWidget(self.message_label)

        self.web_view = QWebEngineView()
        self.web_view.setStyleSheet("border-radius: 12px;")
        root.addWidget(self.web_view, 1)

    def _toggle_communes(self, checked: bool) -> None:
        self.show_communes = checked
        self.toggle_button.setText("Masquer les communes" if checked else "Afficher les communes")
        self.generate_map()

    def generate_map(self) -> None:
        """Generate the folium map and load it in the web view."""
        error = self._validate_environment()
        if error:
            self._show_error(error)
            return

        try:
            wilaya_gdf = gpd.read_file(WILAYA_SHP).to_crs(epsg=4326)
            data_df = pd.read_csv(RPA99_CSV)
            merged = self._merge_wilaya_data(wilaya_gdf, data_df)

            fmap = folium.Map(
                location=ALGERIA_CENTER,
                zoom_start=ALGERIA_ZOOM,
                tiles="CartoDB dark_matter",
                control_scale=True,
            )

            folium.GeoJson(
                merged,
                name="Wilayas",
                style_function=self._wilaya_style,
                tooltip=folium.GeoJsonTooltip(
                    fields=[
                        "__display_name",
                        "__zone",
                        "__risk_level",
                        "__insurance_sensitivity",
                    ],
                    aliases=[
                        "Wilaya",
                        "Zone sismique",
                        "Niveau de risque",
                        "Sensibilite assurance",
                    ],
                    sticky=True,
                ),
            ).add_to(fmap)

            if self.show_communes and COMMUNE_SHP.exists():
                commune_gdf = gpd.read_file(COMMUNE_SHP).to_crs(epsg=4326)
                folium.GeoJson(
                    commune_gdf,
                    name="Communes",
                    style_function=lambda _: {
                        "fillOpacity": 0.0,
                        "weight": 0.5,
                        "color": "#8b8b9a",
                    },
                ).add_to(fmap)

            fmap.get_root().html.add_child(folium.Element(self._legend_html()))
            folium.LayerControl(collapsed=False).add_to(fmap)
            fmap.save(str(MAP1_HTML))
            self.message_label.hide()
            self.web_view.show()
            self.web_view.load(QUrl.fromLocalFile(str(MAP1_HTML)))
        except FileNotFoundError as exc:
            self._show_error(f"Fichier introuvable : {exc}")
        except Exception as exc:  # pragma: no cover - UI safety
            self._show_error(f"Impossible de generer la carte 1 : {exc}")

    def _validate_environment(self) -> Optional[str]:
        if gpd is None:
            return "geopandas n'est pas installe. Installez-le pour afficher les cartes sismiques."

        missing = [str(path.name) for path in (WILAYA_SHP, RPA99_CSV) if not path.exists()]
        if missing:
            return "Fichiers manquants : " + ", ".join(missing)
        return None

    def _show_error(self, message: str) -> None:
        self.message_label.setText(message)
        self.message_label.show()
        self.web_view.hide()

    def _merge_wilaya_data(self, wilaya_gdf, data_df: pd.DataFrame):
        joined = data_df.copy()
        joined.columns = [str(col).strip() for col in joined.columns]

        shape_code = self._find_column(wilaya_gdf.columns, ["WILAYA_CODE", "CODE_WILAYA", "CC_1", "HASC_1", "ID_1"])
        data_code = self._find_column(joined.columns, ["WILAYA_CODE", "CODE_WILAYA"])

        if shape_code and data_code:
            wilaya_gdf["__join_code"] = wilaya_gdf[shape_code].astype(str).str.extract(r"(\d+)")[0].fillna(
                wilaya_gdf[shape_code].astype(str)
            )
            joined["__join_code"] = joined[data_code].astype(str).str.extract(r"(\d+)")[0].fillna(
                joined[data_code].astype(str)
            )
            merged = wilaya_gdf.merge(joined, on="__join_code", how="left")
        else:
            shape_name = self._find_column(wilaya_gdf.columns, ["NAME_1", "Wilaya_Name", "WILAYA_NAME"])
            data_name = self._find_column(joined.columns, ["Wilaya_Name", "WILAYA_NAME", "NAME_1"])
            if not shape_name or not data_name:
                raise KeyError("Impossible de trouver une cle de jointure pour la carte 1.")
            wilaya_gdf["__join_name"] = wilaya_gdf[shape_name].astype(str).str.strip().str.lower()
            joined["__join_name"] = joined[data_name].astype(str).str.strip().str.lower()
            merged = wilaya_gdf.merge(joined, on="__join_name", how="left")

        name_col = self._find_column(merged.columns, ["Wilaya_Name", "WILAYA_NAME", "NAME_1"])
        merged["__display_name"] = merged[name_col].fillna("Wilaya inconnue") if name_col else "Wilaya inconnue"
        merged["__zone"] = merged.get("Seismic_Zone", merged.get("SEISMIC_ZONE", "Zone inconnue")).fillna("Zone inconnue")
        merged["__risk_level"] = merged.get("Risk_Level", merged.get("RISK_LEVEL", "N/A")).fillna("N/A")
        merged["__insurance_sensitivity"] = merged.get(
            "Insurance_Sensitivity",
            merged.get("INSURANCE_SENSITIVITY", "N/A"),
        ).fillna("N/A")
        return merged

    def _wilaya_style(self, feature: dict) -> dict:
        zone = feature["properties"].get("__zone", "Zone inconnue")
        return {
            "fillColor": ZONE_COLORS.get(zone, "#4b5563"),
            "color": "#111827",
            "weight": 1.2,
            "fillOpacity": 0.78,
        }

    def _legend_html(self) -> str:
        items = "".join(
            f'<div style="display:flex;align-items:center;margin-bottom:6px;">'
            f'<span style="width:14px;height:14px;background:{color};display:inline-block;'
            f'margin-right:8px;border-radius:3px;"></span>{label}</div>'
            for label, color in ZONE_COLORS.items()
        )
        return (
            '<div style="position: fixed; bottom: 24px; right: 24px; z-index: 9999; '
            'background: rgba(22,33,62,0.95); color: #e0e0e0; padding: 14px 16px; '
            'border-radius: 10px; border: 1px solid #35507a; font-size: 12px;">'
            '<div style="font-weight:600; margin-bottom:10px;">Legende RPA 99</div>'
            f"{items}</div>"
        )

    @staticmethod
    def _find_column(columns: Iterable[str], candidates: Iterable[str]) -> Optional[str]:
        lower_map = {str(col).lower(): col for col in columns}
        for candidate in candidates:
            found = lower_map.get(candidate.lower())
            if found is not None:
                return str(found)
        return None

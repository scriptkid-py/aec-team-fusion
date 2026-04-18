"""Widget for the insured capital choropleth map."""

from __future__ import annotations

from typing import Iterable, Optional

import branca.colormap as bcm
import folium
import pandas as pd
from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtWidgets import QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from PyQt5.QtWebEngineWidgets import QWebEngineView

from config import (
    ALGERIA_CENTER,
    ALGERIA_ZOOM,
    BACKGROUND_COLOR,
    COMMUNE_SHP,
    COMMUNE_SUMMARY_CSV,
    MAP2_HTML,
    PHASE2_CUMULS_CSV,
    SIDEBAR_COLOR,
    TEXT_COLOR,
    WILAYA_SHP,
)

try:
    import geopandas as gpd
except ImportError:  # pragma: no cover - environment dependent
    gpd = None


CAPITAL_COLORS = ["#F7F7F7", "#FEE5D9", "#FCBBA1", "#FC8767", "#F54F38", "#CB1B1B", "#4A0000"]
CAPITAL_THRESHOLDS = [0, 0.1, 0.5, 1, 3, 5, 999]


class Map2Widget(QWidget):
    """Display insured capital by wilaya or commune."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.current_level = "wilaya"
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
        header_layout.setSpacing(16)

        title = QLabel("Capital Assure par Wilaya")
        title.setStyleSheet(f"QLabel {{ color: {TEXT_COLOR}; font-size: 18px; font-weight: 600; }}")
        header_layout.addWidget(title)

        self.level_combo = QComboBox()
        self.level_combo.addItems(["Wilaya view", "Commune view"])
        self.level_combo.currentIndexChanged.connect(self._on_level_changed)
        self.level_combo.setStyleSheet(
            f"QComboBox {{ background: {BACKGROUND_COLOR}; color: {TEXT_COLOR}; border: 1px solid #3f4a67; "
            "border-radius: 10px; padding: 8px 12px; min-width: 150px; }}"
        )
        header_layout.addWidget(self.level_combo)
        header_layout.addStretch()

        stats_frame = QFrame()
        stats_frame.setStyleSheet(
            f"QFrame {{ background: {BACKGROUND_COLOR}; border: 1px solid #31405f; border-radius: 10px; }}"
            f"QLabel {{ color: {TEXT_COLOR}; }}"
        )
        stats_layout = QGridLayout(stats_frame)
        stats_layout.setContentsMargins(12, 10, 12, 10)
        stats_layout.setHorizontalSpacing(12)
        stats_layout.setVerticalSpacing(4)

        stats_layout.addWidget(QLabel("Capital total"), 0, 0)
        self.total_capital_label = QLabel("-")
        stats_layout.addWidget(self.total_capital_label, 0, 1)

        stats_layout.addWidget(QLabel("Top wilaya"), 1, 0)
        self.top_wilaya_label = QLabel("-")
        stats_layout.addWidget(self.top_wilaya_label, 1, 1)

        stats_layout.addWidget(QLabel("Nb contrats"), 2, 0)
        self.contracts_label = QLabel("-")
        stats_layout.addWidget(self.contracts_label, 2, 1)
        header_layout.addWidget(stats_frame)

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
        root.addWidget(self.web_view, 1)

    def _on_level_changed(self, index: int) -> None:
        self.current_level = "wilaya" if index == 0 else "commune"
        self.generate_map()

    def generate_map(self) -> None:
        """Generate the folium map based on the selected aggregation level."""
        error = self._validate_environment()
        if error:
            self._show_error(error)
            return

        try:
            fmap = folium.Map(
                location=ALGERIA_CENTER,
                zoom_start=ALGERIA_ZOOM,
                tiles="CartoDB dark_matter",
                control_scale=True,
            )

            if self.current_level == "wilaya":
                merged = self._load_wilaya_view()
                self._update_stats_from_wilaya(merged)
                fields = ["__name", "__capital_text", "__contracts", "__prime", "__portfolio_pct"]
                aliases = ["Wilaya", "Capital total", "Nb contrats", "Prime totale", "% portefeuille"]
            else:
                merged = self._load_commune_view()
                self._update_stats_from_commune(merged)
                fields = ["__name", "__capital_text", "__contracts", "__prime"]
                aliases = ["Commune", "Capital total", "Nb contrats", "Prime totale"]

            folium.GeoJson(
                merged,
                name=self.current_level.title(),
                style_function=self._capital_style,
                tooltip=folium.GeoJsonTooltip(fields=fields, aliases=aliases, sticky=True),
            ).add_to(fmap)

            cmap = bcm.StepColormap(
                colors=CAPITAL_COLORS,
                index=CAPITAL_THRESHOLDS,
                vmin=CAPITAL_THRESHOLDS[0],
                vmax=CAPITAL_THRESHOLDS[-1],
                caption="Capital assure (Mrd DZD)",
            )
            fmap.add_child(cmap)
            folium.LayerControl(collapsed=False).add_to(fmap)
            fmap.save(str(MAP2_HTML))

            self.message_label.hide()
            self.web_view.show()
            self.web_view.load(QUrl.fromLocalFile(str(MAP2_HTML)))
        except FileNotFoundError as exc:
            self._show_error(f"Fichier introuvable : {exc}")
        except Exception as exc:  # pragma: no cover - UI safety
            self._show_error(f"Impossible de generer la carte 2 : {exc}")

    def _load_wilaya_view(self):
        wilaya_gdf = gpd.read_file(WILAYA_SHP).to_crs(epsg=4326)
        capital_df = pd.read_csv(PHASE2_CUMULS_CSV)
        merged = self._merge_geodata(wilaya_gdf, capital_df)
        merged["__name"] = self._coalesce_series(merged, ["Wilaya_Name", "WILAYA_NAME", "NAME_1"], "Wilaya inconnue")
        merged["__capital"] = pd.to_numeric(
            self._coalesce_series(merged, ["CAPITAL_TOTAL", "capital_total"], 0), errors="coerce"
        ).fillna(0.0)
        merged["__contracts"] = self._coalesce_series(merged, ["NB_CONTRATS", "nb_contrats"], "0")
        merged["__prime"] = self._coalesce_series(merged, ["PRIME_TOTALE", "prime_totale"], "0")
        merged["__portfolio_pct"] = self._coalesce_series(merged, ["POURCENT_PORTFOLIO", "PCT_PORTFOLIO"], "N/A")
        merged["__capital_text"] = merged["__capital"].map(lambda value: f"{value:,.2f} Mrd DZD")
        return merged

    def _load_commune_view(self):
        commune_gdf = gpd.read_file(COMMUNE_SHP).to_crs(epsg=4326)
        commune_df = pd.read_csv(COMMUNE_SUMMARY_CSV)
        merged = self._merge_geodata(commune_gdf, commune_df, prefer_commune=True)
        merged["__name"] = self._coalesce_series(
            merged,
            ["COMMUNE_NAME", "Commune_Name", "NAME_2", "NAME_1"],
            "Commune inconnue",
        )
        merged["__capital"] = pd.to_numeric(
            self._coalesce_series(merged, ["CAPITAL_TOTAL", "capital_total"], 0), errors="coerce"
        ).fillna(0.0)
        merged["__contracts"] = self._coalesce_series(merged, ["NB_CONTRATS", "nb_contrats"], "0")
        merged["__prime"] = self._coalesce_series(merged, ["PRIME_TOTALE", "prime_totale"], "0")
        merged["__capital_text"] = merged["__capital"].map(lambda value: f"{value:,.2f} Mrd DZD")
        return merged

    def _capital_style(self, feature: dict) -> dict:
        capital_value = feature["properties"].get("__capital", 0)
        try:
            capital = float(capital_value)
        except (TypeError, ValueError):
            capital = 0.0

        color = CAPITAL_COLORS[0]
        for threshold, candidate in zip(CAPITAL_THRESHOLDS, CAPITAL_COLORS):
            if capital >= threshold:
                color = candidate

        return {
            "fillColor": color,
            "color": "#121826",
            "weight": 1.0,
            "fillOpacity": 0.8,
        }

    def _update_stats_from_wilaya(self, merged) -> None:
        total_capital = float(pd.to_numeric(merged["__capital"], errors="coerce").fillna(0).sum())
        contracts = int(pd.to_numeric(merged["__contracts"], errors="coerce").fillna(0).sum())
        top_row = merged.sort_values("__capital", ascending=False).head(1)
        top_wilaya = top_row["__name"].iloc[0] if not top_row.empty else "-"

        self.total_capital_label.setText(f"{total_capital:,.2f} Mrd DZD")
        self.top_wilaya_label.setText(str(top_wilaya))
        self.contracts_label.setText(f"{contracts:,}")

    def _update_stats_from_commune(self, merged) -> None:
        total_capital = float(pd.to_numeric(merged["__capital"], errors="coerce").fillna(0).sum())
        contracts = int(pd.to_numeric(merged["__contracts"], errors="coerce").fillna(0).sum())
        top_row = merged.sort_values("__capital", ascending=False).head(1)
        top_name = top_row["__name"].iloc[0] if not top_row.empty else "-"

        self.total_capital_label.setText(f"{total_capital:,.2f} Mrd DZD")
        self.top_wilaya_label.setText(str(top_name))
        self.contracts_label.setText(f"{contracts:,}")

    def _merge_geodata(self, geodf, dataframe: pd.DataFrame, prefer_commune: bool = False):
        df = dataframe.copy()
        df.columns = [str(col).strip() for col in df.columns]

        if prefer_commune:
            shape_candidates = ["COMMUNE_CODE", "CODE_COMMUNE", "GID_2", "NAME_2", "COMMUNE_NAME"]
            data_candidates = ["COMMUNE_CODE", "CODE_COMMUNE", "GID_2", "COMMUNE_NAME", "Commune_Name", "NAME_2"]
        else:
            shape_candidates = ["WILAYA_CODE", "CODE_WILAYA", "CC_1", "GID_1", "NAME_1"]
            data_candidates = ["WILAYA_CODE", "CODE_WILAYA", "Wilaya_Code", "Wilaya_Name", "WILAYA_NAME", "NAME_1"]

        shape_key = self._find_column(geodf.columns, shape_candidates)
        data_key = self._find_column(df.columns, data_candidates)
        if not shape_key or not data_key:
            raise KeyError("Impossible de trouver une cle de jointure pour la carte 2.")

        geodf["__join_key"] = geodf[shape_key].astype(str).str.strip().str.lower()
        df["__join_key"] = df[data_key].astype(str).str.strip().str.lower()

        if not prefer_commune:
            geodf["__join_key"] = geodf["__join_key"].str.extract(r"(\d+)", expand=False).fillna(geodf["__join_key"])
            df["__join_key"] = df["__join_key"].str.extract(r"(\d+)", expand=False).fillna(df["__join_key"])

        return geodf.merge(df, on="__join_key", how="left")

    def _validate_environment(self) -> Optional[str]:
        if gpd is None:
            return "geopandas n'est pas installe. Installez-le pour afficher les cartes sismiques."

        base_files = [WILAYA_SHP, PHASE2_CUMULS_CSV]
        if self.current_level == "commune":
            base_files = [COMMUNE_SHP, COMMUNE_SUMMARY_CSV]

        missing = [path.name for path in base_files if not path.exists()]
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

"""Shared configuration for seismic map pages."""

from __future__ import annotations

import tempfile
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

ALGERIA_CENTER = (28.0, 2.5)
ALGERIA_ZOOM = 5

BACKGROUND_COLOR = "#1a1a2e"
SIDEBAR_COLOR = "#16213e"
ACCENT_COLOR = "#0f3460"
TEXT_COLOR = "#e0e0e0"

RPA99_CSV = DATA_DIR / "algeria_seismic_risk_rpa99.csv"
RPA99_COMMUNES_CSV = DATA_DIR / "rpa99_communes_seismiques.csv"
PHASE2_CUMULS_CSV = DATA_DIR / "phase2_cumuls.csv"
COMMUNE_SUMMARY_CSV = DATA_DIR / "commune_summary.csv"
PHASE2_POINTS_CHAUDS_CSV = DATA_DIR / "phase2_points_chauds.csv"
COMMUNE_DIAGNOSTIC_CSV = DATA_DIR / "commune_diagnostic.csv"
WILAYA_SHP = DATA_DIR / "gadm41_DZA_1.shp"
COMMUNE_SHP = DATA_DIR / "gadm41_DZA_2.shp"

MAP1_HTML = Path(tempfile.gettempdir()) / "map1.html"
MAP2_HTML = Path(tempfile.gettempdir()) / "map2.html"
MAP3_HTML = Path(tempfile.gettempdir()) / "map3.html"


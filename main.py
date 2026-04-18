import os
import sys

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QPixmap
from PyQt5.QtWidgets import QApplication, QSplashScreen

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui.main_window import MainWindow
from ui.styles import AppStyles


def create_splash_screen():
    splash_pixmap = QPixmap(500, 300)
    splash_pixmap.fill(QColor("#0a0e27"))

    splash = QSplashScreen(splash_pixmap, Qt.WindowStaysOnTopHint)
    splash.setFont(QFont("Segoe UI", 18, QFont.Bold))
    splash.showMessage(
        "Plateforme de gestion du risque sismique\n\nChargement de l'application...",
        Qt.AlignCenter,
        QColor("#00ffff"),
    )
    return splash


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Plateforme de risque sismique")
    app.setApplicationVersion("1.0.0")
    app.setStyle("Fusion")
    app.setStyleSheet(AppStyles.MAIN_STYLE)

    splash = create_splash_screen()
    splash.show()
    app.processEvents()

    window = MainWindow()

    QTimer.singleShot(
        2000,
        lambda: (
            splash.finish(window),
            window.showMaximized(),
        ),
    )

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QGraphicsOpacityEffect
from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import Qt, QPropertyAnimation
from estilos import RUTA_LOGO


class PantallaSplash(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("background-color: white;")

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)

        label_logo = QLabel()
        pixmap = QPixmap(RUTA_LOGO)
        pixmap = pixmap.scaledToWidth(220, Qt.SmoothTransformation)
        label_logo.setPixmap(pixmap)
        label_logo.setAlignment(Qt.AlignCenter)

        layout.addWidget(label_logo)
        self.setLayout(layout)

        self.efecto_opacidad = QGraphicsOpacityEffect()
        self.setGraphicsEffect(self.efecto_opacidad)

        self.animacion = QPropertyAnimation(self.efecto_opacidad, b"opacity")
        self.animacion.setDuration(800)
        self.animacion.setStartValue(0)
        self.animacion.setEndValue(1)
        self.animacion.start()

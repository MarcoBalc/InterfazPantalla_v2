import math
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt5.QtCore import Qt, QPointF
from PyQt5.QtGui import QPainter, QPen, QColor
from estilos import COLOR_FONDO, COLOR_TEXTO, COLOR_TEXTO_SECUNDARIO, COLOR_ACENTO, COLOR_BORDE
from pantallas.widgets_comunes import crear_boton_nav, crear_encabezado, aplicar_foco, agregar_marca_agua


class DialManometro(QWidget):
    def __init__(self):
        super().__init__()
        self.presion = 0.0
        self.presion_maxima = 400.0
        self.setMinimumSize(180, 180)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        lado = min(self.width(), self.height())
        centro_x = self.width() / 2
        centro_y = self.height() / 2
        radio = lado / 2 - 10

        painter.setPen(QPen(QColor(COLOR_BORDE), 3))
        painter.drawEllipse(QPointF(centro_x, centro_y), radio, radio)

        angulo_inicio = 135
        angulo_fin = 405
        for valor in range(0, int(self.presion_maxima) + 1, 100):
            fraccion = valor / self.presion_maxima
            angulo = math.radians(angulo_inicio + fraccion * (angulo_fin - angulo_inicio))
            x1 = centro_x + (radio - 10) * math.cos(angulo)
            y1 = centro_y + (radio - 10) * math.sin(angulo)
            x2 = centro_x + radio * math.cos(angulo)
            y2 = centro_y + radio * math.sin(angulo)
            painter.setPen(QPen(QColor(COLOR_TEXTO_SECUNDARIO), 2))
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        fraccion_aguja = min(self.presion / self.presion_maxima, 1.0)
        angulo_aguja = math.radians(angulo_inicio + fraccion_aguja * (angulo_fin - angulo_inicio))
        x_aguja = centro_x + (radio - 20) * math.cos(angulo_aguja)
        y_aguja = centro_y + (radio - 20) * math.sin(angulo_aguja)

        painter.setPen(QPen(QColor(COLOR_ACENTO), 3))
        painter.drawLine(QPointF(centro_x, centro_y), QPointF(x_aguja, y_aguja))
        painter.setBrush(QColor(COLOR_ACENTO))
        painter.drawEllipse(QPointF(centro_x, centro_y), 5, 5)

    def set_presion(self, valor):
        self.presion = valor
        self.update()


class PantallaManometro(QWidget):
    def __init__(self, cambiar_pantalla):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(crear_encabezado("Manómetro"))

        centro = QHBoxLayout()
        centro.setContentsMargins(20, 20, 20, 20)
        centro.setSpacing(24)

        self.dial = DialManometro()

        self.label_valor = QLabel("0,0 mmHg")
        self.label_valor.setStyleSheet(f"color: {COLOR_TEXTO}; font-size: 22px; font-weight: 500;")

        centro.addWidget(self.dial)
        centro.addWidget(self.label_valor)

        layout.addLayout(centro)
        layout.addStretch()

        fila_botones = QHBoxLayout()
        fila_botones.setContentsMargins(16, 10, 16, 10)
        boton_volver = crear_boton_nav("Volver")
        boton_volver.clicked.connect(lambda: self.cambiar_pantalla(2))
        fila_botones.addStretch()
        fila_botones.addWidget(boton_volver)

        layout.addLayout(fila_botones)
        self.setLayout(layout)
        agregar_marca_agua(self)

        self.elementos_foco = [boton_volver]
        self.indice_foco = 0
        self.actualizar_resaltado()

    def actualizar_resaltado(self):
        for i, elemento in enumerate(self.elementos_foco):
            aplicar_foco(elemento, i == self.indice_foco)

    def mover_foco(self, direccion):
        if direccion == 'a':
            self.indice_foco = (self.indice_foco - 1) % len(self.elementos_foco)
        elif direccion == 'd':
            self.indice_foco = (self.indice_foco + 1) % len(self.elementos_foco)
        self.actualizar_resaltado()

    def activar_elemento(self):
        elemento = self.elementos_foco[self.indice_foco]
        if hasattr(elemento, 'click'):
            elemento.click()

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt5.QtCore import Qt
from estilos import COLOR_FONDO, COLOR_ACENTO, COLOR_TEXTO_SECUNDARIO
from pantallas.widgets_comunes import (
    crear_tarjeta, crear_boton_nav, crear_encabezado, aplicar_foco, cambiar_valor, agregar_marca_agua,
    conectar_tactil
)


class PantallaFuga(QWidget):
    def __init__(self, cambiar_pantalla):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(crear_encabezado("Ensayo fuga"))

        centro = QVBoxLayout()
        centro.setAlignment(Qt.AlignCenter)
        centro.setSpacing(14)

        label_lectura = QLabel("0,0 mmHg")
        label_lectura.setStyleSheet(f"color: {COLOR_ACENTO}; font-size: 26px; font-weight: 500;")
        label_lectura.setAlignment(Qt.AlignCenter)

        fila_objetivo = QHBoxLayout()
        fila_objetivo.setAlignment(Qt.AlignCenter)
        fila_objetivo.setSpacing(10)

        etiqueta = QLabel("Presión objetivo:")
        etiqueta.setStyleSheet(f"color: {COLOR_TEXTO_SECUNDARIO}; font-size: 13px;")

        self.tarjeta_objetivo = crear_tarjeta("", 283, "mmHg", editable=True, minimo=0, maximo=400, paso=1)

        fila_objetivo.addWidget(etiqueta)
        fila_objetivo.addWidget(self.tarjeta_objetivo)

        centro.addWidget(label_lectura)
        centro.addLayout(fila_objetivo)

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

        self.elementos_foco = [self.tarjeta_objetivo, boton_volver]
        self.indice_foco = 0
        conectar_tactil(self, self.tarjeta_objetivo)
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

    def ajustar_valor(self, direccion):
        # botones físicos W / S: cambian el elemento que tiene el foco
        self.ajustar_tarjeta(self.elementos_foco[self.indice_foco], direccion)

    def ajustar_tarjeta(self, tarjeta, direccion):
        # lo usan tanto los botones físicos como los + / - táctiles
        if hasattr(tarjeta, 'editable') and tarjeta.editable:
            cambiar_valor(tarjeta, direccion)

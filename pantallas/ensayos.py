from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt5.QtCore import Qt
from estilos import COLOR_FONDO
from pantallas.widgets_comunes import crear_boton_nav, crear_encabezado, aplicar_foco, agregar_marca_agua


class PantallaEnsayos(QWidget):
    def __init__(self, cambiar_pantalla):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(crear_encabezado("Ensayos"))

        contenido = QVBoxLayout()
        contenido.setContentsMargins(16, 16, 16, 16)
        contenido.setSpacing(10)

        boton_fuga = crear_boton_nav("Ensayo fuga")
        boton_fuga.clicked.connect(lambda: self.cambiar_pantalla(3))

        boton_manometro = crear_boton_nav("Manómetro")
        boton_manometro.clicked.connect(lambda: self.cambiar_pantalla(4))

        contenido.addWidget(boton_fuga)
        contenido.addWidget(boton_manometro)

        layout.addLayout(contenido)
        layout.addStretch()

        fila_botones = QHBoxLayout()
        fila_botones.setContentsMargins(16, 10, 16, 10)
        boton_volver = crear_boton_nav("Volver")
        boton_volver.clicked.connect(lambda: self.cambiar_pantalla(1))
        fila_botones.addStretch()
        fila_botones.addWidget(boton_volver)

        layout.addLayout(fila_botones)
        self.setLayout(layout)
        agregar_marca_agua(self)

        self.elementos_foco = [boton_fuga, boton_manometro, boton_volver]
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

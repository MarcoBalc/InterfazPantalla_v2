from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel
from PyQt5.QtCore import Qt
from estilos import COLOR_FONDO, COLOR_TEXTO_SECUNDARIO
from pantallas.widgets_comunes import (
    crear_tarjeta, crear_boton_nav, crear_encabezado, aplicar_foco, cambiar_valor, agregar_marca_agua,
    conectar_tactil
)


def calcular_presion_atmosferica(altitud_metros):
    presion_nivel_mar = 760.0
    presion = presion_nivel_mar * (1 - 2.25577e-5 * altitud_metros) ** 5.25588
    return round(presion, 1)


class PantallaCompensacion(QWidget):
    def __init__(self, cambiar_pantalla):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(crear_encabezado("Compensación"))

        altitud_inicial = 3750
        presion_inicial = calcular_presion_atmosferica(altitud_inicial)

        grid = QGridLayout()
        grid.setContentsMargins(16, 16, 16, 16)
        grid.setSpacing(8)

        self.tarjeta_altitud = crear_tarjeta(
            "Altitud", altitud_inicial, "m.s.n.m", editable=True, minimo=0, maximo=6000, paso=50
        )
        self.tarjeta_presion = crear_tarjeta(
            "Presión atmosférica local", presion_inicial, "mmHg", editable=False
        )

        grid.addWidget(self.tarjeta_altitud, 0, 0)
        grid.addWidget(self.tarjeta_presion, 0, 1)

        layout.addLayout(grid)

        nota = QLabel(
            "El sensor MPX5050GP es de tipo gauge: ya mide de forma\n"
            "relativa a la atmósfera local, sin necesitar corrección extra.\n"
            "Estos datos quedan como registro de condiciones ambientales."
        )
        nota.setStyleSheet(f"color: {COLOR_TEXTO_SECUNDARIO}; font-size: 11px; padding: 0 16px;")
        layout.addWidget(nota)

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

        self.elementos_foco = [self.tarjeta_altitud, boton_volver]
        self.indice_foco = 0
        conectar_tactil(self, self.tarjeta_altitud)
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
        if tarjeta is self.tarjeta_altitud:
            cambiar_valor(tarjeta, direccion)
            self.recalcular_presion()

    def recalcular_presion(self):
        nueva_presion = calcular_presion_atmosferica(self.tarjeta_altitud.valor)
        self.tarjeta_presion.valor = nueva_presion
        texto = f"{nueva_presion} {self.tarjeta_presion.unidad}".strip()
        self.tarjeta_presion.label_valor.setText(texto)

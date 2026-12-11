from PyQt5.QtWidgets import QWidget, QPushButton, QVBoxLayout, QLabel
from PyQt5.QtCore import Qt
from estilos import (
    COLOR_FONDO, COLOR_TEXTO, COLOR_ACENTO, COLOR_ACENTO_OSCURO, COLOR_TEXTO_SECUNDARIO
)
from pantallas.widgets_comunes import aplicar_foco, agregar_marca_agua


class PantallaInicio(QWidget):
    def __init__(self, cambiar_pantalla):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout = QVBoxLayout()
        layout.setContentsMargins(40, 60, 40, 60)
        layout.setSpacing(12)

        label_titulo = QLabel("Calibrador de tensiómetros")
        label_titulo.setStyleSheet(f"color: {COLOR_TEXTO}; font-size: 20px; font-weight: 500;")
        label_titulo.setAlignment(Qt.AlignCenter)

        label_subtitulo = QLabel("de alta altitud")
        label_subtitulo.setStyleSheet(f"color: {COLOR_ACENTO}; font-size: 14px;")
        label_subtitulo.setAlignment(Qt.AlignCenter)

        label_bienvenida = QLabel(
            "Bienvenido. Presione INICIAR para comenzar la\ncomunicación con el sistema."
        )
        label_bienvenida.setStyleSheet(f"color: {COLOR_TEXTO_SECUNDARIO}; font-size: 12px;")
        label_bienvenida.setAlignment(Qt.AlignCenter)

        boton = QPushButton("INICIAR")
        boton.estilo_normal = f"""
            QPushButton {{
                background-color: {COLOR_ACENTO};
                color: {COLOR_ACENTO_OSCURO};
                font-size: 14px;
                font-weight: 500;
                border-radius: 6px;
                padding: 10px 32px;
            }}
        """
        boton.estilo_foco = f"""
            QPushButton {{
                background-color: {COLOR_ACENTO};
                color: {COLOR_ACENTO_OSCURO};
                font-size: 14px;
                font-weight: 500;
                border: 3px solid #e8c547;
                border-radius: 6px;
                padding: 8px 30px;
            }}
        """
        boton.setStyleSheet(boton.estilo_normal)
        boton.clicked.connect(lambda: self.cambiar_pantalla(1))

        layout.addWidget(label_titulo)
        layout.addWidget(label_subtitulo)
        layout.addSpacing(20)
        layout.addWidget(label_bienvenida)
        layout.addSpacing(20)
        layout.addWidget(boton, alignment=Qt.AlignCenter)

        self.setLayout(layout)
        agregar_marca_agua(self)

        self.elementos_foco = [boton]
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

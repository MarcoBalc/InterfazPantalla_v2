from PyQt5.QtWidgets import QWidget, QStackedWidget, QVBoxLayout
from PyQt5.QtCore import Qt
from pantallas.inicio import PantallaInicio
from pantallas.simulacion import PantallaSimulacion
from pantallas.ensayos import PantallaEnsayos
from pantallas.ensayo_fuga import PantallaFuga
from pantallas.manometro import PantallaManometro
from pantallas.compensacion import PantallaCompensacion
from pantallas.grafica import PantallaGrafica
from comunicacion_esp32 import EnlaceESP32

# Teclas del teclado -> misma "letra" que mandan los botones físicos (útil para probar en el PC)
TECLAS = {
    Qt.Key_A: 'a', Qt.Key_Left: 'a',
    Qt.Key_D: 'd', Qt.Key_Right: 'd',
    Qt.Key_W: 'w', Qt.Key_Up: 'w',
    Qt.Key_S: 's', Qt.Key_Down: 's',
    Qt.Key_E: 'e', Qt.Key_Return: 'e', Qt.Key_Enter: 'e',
}


class VentanaPrincipal(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CEAA - Calibrador de tensiómetros de alta altitud")
        self.resize(800, 480)

        self.enlace_esp32 = EnlaceESP32()

        self.pantalla_compensacion = PantallaCompensacion(self.cambiar_pantalla)

        self.stack = QStackedWidget()
        self.stack.addWidget(PantallaInicio(self.cambiar_pantalla))        # índice 0
        self.stack.addWidget(PantallaSimulacion(                           # índice 1
            self.cambiar_pantalla,
            enlace=self.enlace_esp32,
            obtener_altitud=lambda: self.pantalla_compensacion.tarjeta_altitud.valor,
        ))
        self.stack.addWidget(PantallaEnsayos(self.cambiar_pantalla))       # índice 2
        self.stack.addWidget(PantallaFuga(self.cambiar_pantalla))          # índice 3
        self.stack.addWidget(PantallaManometro(self.cambiar_pantalla))     # índice 4
        self.stack.addWidget(self.pantalla_compensacion)                   # índice 5
        self.stack.addWidget(PantallaGrafica(                              # índice 6
            self.cambiar_pantalla, enlace=self.enlace_esp32))

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)
        self.setLayout(layout)

        # Botones físicos: opcionales. Si no hay GPIO (PC, o librería no instalada)
        # la interfaz sigue funcionando con la pantalla táctil / teclado.
        self.lector_botones = None
        try:
            from botones_gpio import LectorBotones
            self.lector_botones = LectorBotones()
            self.lector_botones.letra_recibida.connect(self.recibir_letra)
            print("Botones físicos GPIO: activos")
        except Exception as error:
            print(f"Botones físicos GPIO: no disponibles ({error}). Se usa solo táctil / teclado.")

    def cambiar_pantalla(self, indice):
        self.stack.setCurrentIndex(indice)

    def keyPressEvent(self, evento):
        letra = TECLAS.get(evento.key())
        if letra is not None and not evento.isAutoRepeat():
            self.recibir_letra(letra)
        else:
            super().keyPressEvent(evento)

    def recibir_letra(self, letra):
        pantalla_actual = self.stack.currentWidget()

        if letra in ('a', 'd'):
            if hasattr(pantalla_actual, 'mover_foco'):
                pantalla_actual.mover_foco(letra)
        elif letra == 'e':
            if hasattr(pantalla_actual, 'activar_elemento'):
                pantalla_actual.activar_elemento()
        elif letra in ('w', 's'):
            if hasattr(pantalla_actual, 'ajustar_valor'):
                pantalla_actual.ajustar_valor(letra)

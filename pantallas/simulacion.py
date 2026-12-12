from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt5.QtCore import Qt, QTimer
from estilos import COLOR_FONDO, COLOR_AMARILLO, COLOR_ACENTO, COLOR_ROJO, COLOR_TEXTO, color_con_opacidad, COLOR_PANEL
from pantallas.widgets_comunes import (
    crear_tarjeta, crear_boton_nav, crear_encabezado, aplicar_foco, cambiar_valor, agregar_marca_agua,
    conectar_tactil
)


def calcular_pam(sistolica, diastolica):
    """PAM = (PAS + 2 x PAD) / 3"""
    return round((sistolica + 2 * diastolica) / 3)


class PantallaSimulacion(QWidget):
    def __init__(self, cambiar_pantalla, enlace=None, obtener_altitud=None):
        """
        enlace          : EnlaceESP32 (comunicacion_esp32.py) para mandar la configuración al pulsar Guardar.
        obtener_altitud : función que devuelve la altitud (m.s.n.m) de la pantalla Compensación.
        """
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.enlace = enlace
        self.obtener_altitud = obtener_altitud
        self._guardando = False
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout_general = QVBoxLayout()
        layout_general.setContentsMargins(0, 0, 0, 0)
        layout_general.setSpacing(0)
        layout_general.addWidget(crear_encabezado("Simulación NIBP"))

        columna = QVBoxLayout()
        columna.setContentsMargins(16, 8, 16, 4)
        columna.setSpacing(6)

        self.tarjeta_sistolica = crear_tarjeta("Sistólica", 120, "mmHg", editable=True, minimo=40, maximo=300)
        self.tarjeta_diastolica = crear_tarjeta("Diastólica", 80, "mmHg", editable=True, minimo=20, maximo=200)

        pam_inicial = calcular_pam(self.tarjeta_sistolica.valor, self.tarjeta_diastolica.valor)
        self.tarjeta_pam = crear_tarjeta("PAM", pam_inicial, "mmHg", editable=False)

        self.tarjeta_fc = crear_tarjeta("Frec. cardiaca", 75, "lpm", editable=True, minimo=30, maximo=220)
        self.tarjeta_modo = crear_tarjeta("Modo", "Adulto", "", opciones=["Adulto", "Neonato"])
        self.tarjeta_onda = crear_tarjeta("Amplitud onda", 100, "%", editable=True, minimo=0, maximo=100, paso=5)

        columna.addWidget(self.tarjeta_sistolica)
        columna.addWidget(self.tarjeta_diastolica)
        columna.addWidget(self.tarjeta_pam)
        columna.addWidget(self.tarjeta_fc)
        columna.addWidget(self.tarjeta_modo)
        columna.addWidget(self.tarjeta_onda)

        layout_general.addLayout(columna)
        layout_general.addStretch()

        fila_botones = QHBoxLayout()
        fila_botones.setContentsMargins(16, 6, 16, 8)
        fila_botones.setSpacing(6)

        self.boton_guardar = crear_boton_nav("Guardar")
        self.boton_guardar.clicked.connect(self.guardar_configuracion)

        boton_inicio = crear_boton_nav("Inicio")
        boton_inicio.clicked.connect(lambda: self.cambiar_pantalla(0))

        boton_ensayos = crear_boton_nav("Ensayos")
        boton_ensayos.clicked.connect(lambda: self.cambiar_pantalla(2))

        boton_compensacion = crear_boton_nav("Compensación")
        boton_compensacion.clicked.connect(lambda: self.cambiar_pantalla(5))

        boton_grafica = crear_boton_nav("Gráfica")
        boton_grafica.clicked.connect(lambda: self.cambiar_pantalla(6))

        fila_botones.addWidget(self.boton_guardar)
        fila_botones.addWidget(boton_inicio)
        fila_botones.addWidget(boton_ensayos)
        fila_botones.addWidget(boton_compensacion)
        fila_botones.addWidget(boton_grafica)

        layout_general.addLayout(fila_botones)
        self.setLayout(layout_general)
        agregar_marca_agua(self)

        self.elementos_foco = [
            self.tarjeta_sistolica, self.tarjeta_diastolica, self.tarjeta_fc,
            self.tarjeta_modo, self.tarjeta_onda,
            self.boton_guardar, boton_inicio, boton_ensayos, boton_compensacion, boton_grafica
        ]
        self.indice_foco = 0

        # táctil: tocar la tarjeta la enfoca; los botones - / + cambian su valor
        for tarjeta in (self.tarjeta_sistolica, self.tarjeta_diastolica, self.tarjeta_fc,
                        self.tarjeta_modo, self.tarjeta_onda):
            conectar_tactil(self, tarjeta)

        if self.enlace is not None:
            self.enlace.resultado.connect(self._resultado_envio)

        self.actualizar_resaltado()

    # ------------------------------------------------------------ foco / botones físicos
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
            if tarjeta is self.tarjeta_sistolica or tarjeta is self.tarjeta_diastolica:
                self.recalcular_pam()

    def recalcular_pam(self):
        nuevo_pam = calcular_pam(self.tarjeta_sistolica.valor, self.tarjeta_diastolica.valor)
        self.tarjeta_pam.valor = nuevo_pam
        texto = f"{nuevo_pam} {self.tarjeta_pam.unidad}".strip()
        self.tarjeta_pam.label_valor.setText(texto)

    # ------------------------------------------------------------ guardar -> ESP32
    def obtener_configuracion(self):
        """Valores actuales de la pantalla, con los nombres de campo del protocolo UART."""
        config = {
            "SIS": self.tarjeta_sistolica.valor,
            "DIA": self.tarjeta_diastolica.valor,
            "PAM": self.tarjeta_pam.valor,
            "FC": self.tarjeta_fc.valor,
            "MODO": self.tarjeta_modo.opciones.index(self.tarjeta_modo.valor),   # 0 = Adulto, 1 = Neonato
            "ONDA": self.tarjeta_onda.valor,
        }
        if self.obtener_altitud is not None:
            config["ALT"] = self.obtener_altitud()
        return config

    def guardar_configuracion(self):
        if self._guardando:
            return
        config = self.obtener_configuracion()
        print("Guardar ->", config)

        if self.enlace is None:
            self._mostrar_estado("Sin enlace", COLOR_ROJO)
            return

        self._guardando = True
        self._mostrar_estado("Enviando...", COLOR_AMARILLO, restaurar=False)
        self.enlace.enviar_configuracion(config)

    def _resultado_envio(self, ok, mensaje):
        self._guardando = False
        print("ESP32:", mensaje)
        if ok:
            self._mostrar_estado("Guardado", COLOR_ACENTO)
        else:
            self._mostrar_estado("Error envío", COLOR_ROJO)

    def _mostrar_estado(self, texto, color, restaurar=True):
        """Cambia un momento el texto y borde del botón Guardar para dar feedback."""
        fondo = color_con_opacidad(COLOR_PANEL, 0.75)
        self.boton_guardar.setText(texto)
        self.boton_guardar.setStyleSheet(f"""
            QPushButton {{
                background-color: {fondo};
                color: {color};
                font-size: 16px;
                border: 2px solid {color};
                border-radius: 8px;
                padding: 12px 10px;
            }}
        """)
        if restaurar:
            QTimer.singleShot(2000, self._restaurar_boton_guardar)

    def _restaurar_boton_guardar(self):
        if self._guardando:
            return
        self.boton_guardar.setText("Guardar")
        self.actualizar_resaltado()

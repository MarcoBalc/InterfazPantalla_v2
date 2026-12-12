import math
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout
from PyQt5.QtGui import QPainter, QPen, QColor, QFont, QPolygonF
from PyQt5.QtCore import Qt, QPointF, QRectF
from estilos import (
    COLOR_FONDO, COLOR_PANEL, COLOR_BORDE, COLOR_ACENTO, COLOR_AMARILLO, COLOR_ROJO,
    COLOR_TEXTO, COLOR_TEXTO_SECUNDARIO
)
from pantallas.widgets_comunes import (
    crear_tarjeta, crear_boton_nav, crear_encabezado, aplicar_foco, agregar_marca_agua
)
from comunicacion_esp32 import DURACION_GRAFICA

Y_MINIMO = 200      # el eje vertical llega al menos a 200 mmHg (como en el ProSim 8)
Y_PASO = 50         # una línea de cuadrícula cada 50 mmHg
Y_TOPE = 400        # el sensor no pasa de ~375 mmHg


class WidgetGrafica(QWidget):
    """Dibuja presión (mmHg) vs tiempo (s). Eje X fijo de 0 a 30 s."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(180)
        self.tiempos = []
        self.presiones = []
        self.y_max = Y_MINIMO
        self.simulado = False
        self.capturando = False
        self.mensaje = "Pulsa «Iniciar» para capturar 30 s"
        self.mensaje_error = False

    def limpiar(self):
        self.tiempos = []
        self.presiones = []
        self.y_max = Y_MINIMO
        self.simulado = False
        self.update()

    def agregar(self, t, presion):
        if t > DURACION_GRAFICA:          # pasados los 30 s ya no se recibe nada
            return
        self.tiempos.append(t)
        self.presiones.append(presion)
        necesario = min(Y_TOPE, math.ceil(max(presion, 1) / Y_PASO) * Y_PASO)
        if necesario > self.y_max:
            self.y_max = necesario
        self.update()

    def paintEvent(self, evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        # fondo semitransparente igual que las tarjetas
        fondo = QColor(COLOR_PANEL)
        fondo.setAlphaF(0.75)
        p.setPen(QPen(QColor(COLOR_BORDE), 2))
        p.setBrush(fondo)
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 6, 6)

        izq, der, arriba, abajo = 58, self.width() - 16, 26, self.height() - 34
        ancho, alto = der - izq, abajo - arriba
        x_de = lambda t: izq + (t / DURACION_GRAFICA) * ancho
        y_de = lambda v: abajo - (v / self.y_max) * alto

        fuente = QFont()
        fuente.setPixelSize(11)
        p.setFont(fuente)

        # cuadrícula y números
        pluma_grid = QPen(QColor(COLOR_BORDE), 1)
        for v in range(0, int(self.y_max) + 1, Y_PASO):
            p.setPen(pluma_grid)
            p.drawLine(QPointF(izq, y_de(v)), QPointF(der, y_de(v)))
            p.setPen(QColor(COLOR_TEXTO_SECUNDARIO))
            p.drawText(QRectF(0, y_de(v) - 9, izq - 8, 18), Qt.AlignRight | Qt.AlignVCenter, str(v))
        for s in range(0, int(DURACION_GRAFICA) + 1, 5):
            p.setPen(pluma_grid)
            p.drawLine(QPointF(x_de(s), arriba), QPointF(x_de(s), abajo))
            p.setPen(QColor(COLOR_TEXTO_SECUNDARIO))
            p.drawText(QRectF(x_de(s) - 20, abajo + 4, 40, 16), Qt.AlignCenter, str(s))
        p.setPen(QColor(COLOR_TEXTO_SECUNDARIO))
        p.drawText(QRectF(izq, abajo + 18, ancho, 14), Qt.AlignCenter, "tiempo (s)")
        p.drawText(QRectF(8, 5, 50, 14), Qt.AlignLeft, "mmHg")

        # ejes
        p.setPen(QPen(QColor(COLOR_TEXTO_SECUNDARIO), 2))
        p.drawLine(QPointF(izq, arriba), QPointF(izq, abajo))
        p.drawLine(QPointF(izq, abajo), QPointF(der, abajo))

        # curva
        if len(self.tiempos) > 1:
            puntos = QPolygonF([QPointF(x_de(t), y_de(v)) for t, v in zip(self.tiempos, self.presiones)])
            pluma = QPen(QColor(COLOR_ACENTO), 2)
            pluma.setJoinStyle(Qt.RoundJoin)
            p.setPen(pluma)
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(puntos)
        if self.tiempos and self.capturando:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLOR_AMARILLO))
            p.drawEllipse(QPointF(x_de(self.tiempos[-1]), y_de(self.presiones[-1])), 4, 4)

        # mensaje central (antes de capturar o si hubo un error)
        if not self.tiempos and self.mensaje:
            p.setPen(QColor(COLOR_ROJO if self.mensaje_error else COLOR_TEXTO_SECUNDARIO))
            fuente_msg = QFont()
            fuente_msg.setPixelSize(15)
            p.setFont(fuente_msg)
            p.drawText(QRectF(izq, arriba, ancho, alto), Qt.AlignCenter | Qt.TextWordWrap, self.mensaje)

        # aviso de datos simulados (sensor no conectado)
        if self.simulado:
            p.setFont(fuente)
            p.setPen(QPen(QColor(COLOR_AMARILLO), 1.5))
            p.setBrush(Qt.NoBrush)
            caja = QRectF(der - 190, arriba + 6, 184, 20)
            p.drawRoundedRect(caja, 10, 10)
            p.setPen(QColor(COLOR_AMARILLO))
            p.drawText(caja, Qt.AlignCenter, "DATOS SIMULADOS (sin sensor)")


class PantallaGrafica(QWidget):
    def __init__(self, cambiar_pantalla, enlace=None):
        super().__init__()
        self.cambiar_pantalla = cambiar_pantalla
        self.enlace = enlace
        self.estado = "espera"      # espera | conectando | capturando | deteniendo | completa | detenida | error
        self.presion_maxima = None
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background-color: {COLOR_FONDO};")

        layout_general = QVBoxLayout()
        layout_general.setContentsMargins(0, 0, 0, 0)
        layout_general.setSpacing(0)
        layout_general.addWidget(crear_encabezado("Gráfica de presión"))

        cuerpo = QVBoxLayout()
        cuerpo.setContentsMargins(16, 8, 16, 4)
        cuerpo.setSpacing(6)

        self.grafica = WidgetGrafica()
        cuerpo.addWidget(self.grafica, 1)

        fila_info = QHBoxLayout()
        fila_info.setSpacing(6)
        self.tarjeta_actual = crear_tarjeta("Presión actual", "--", "mmHg")
        self.tarjeta_maxima = crear_tarjeta("Presión máxima", "--", "mmHg")
        self.tarjeta_tiempo = crear_tarjeta("Tiempo", f"0.0 / {DURACION_GRAFICA:.0f}", "s")
        self.tarjeta_estado = crear_tarjeta("Estado", "En espera")
        for tarjeta in (self.tarjeta_actual, self.tarjeta_maxima, self.tarjeta_tiempo, self.tarjeta_estado):
            fila_info.addWidget(tarjeta)
        cuerpo.addLayout(fila_info)
        layout_general.addLayout(cuerpo)

        fila_botones = QHBoxLayout()
        fila_botones.setContentsMargins(16, 4, 16, 8)
        fila_botones.setSpacing(6)
        self.boton_iniciar = crear_boton_nav("Iniciar")
        self.boton_iniciar.clicked.connect(self.alternar_captura)
        self.boton_volver = crear_boton_nav("Volver")
        self.boton_volver.clicked.connect(self.volver)
        fila_botones.addWidget(self.boton_iniciar)
        fila_botones.addWidget(self.boton_volver)
        layout_general.addLayout(fila_botones)

        self.setLayout(layout_general)
        agregar_marca_agua(self)

        self.elementos_foco = [self.boton_iniciar, self.boton_volver]
        self.indice_foco = 0
        self.actualizar_resaltado()

        if self.enlace is not None:
            self.enlace.grafica_iniciada.connect(self._al_iniciar)
            self.enlace.grafica_muestra.connect(self._al_recibir_muestra)
            self.enlace.grafica_terminada.connect(self._al_terminar)
            self.enlace.grafica_error.connect(self._al_fallar)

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
        self.elementos_foco[self.indice_foco].click()

    # ------------------------------------------------------------ captura
    def _poner_estado(self, estado, texto, boton):
        self.estado = estado
        self.tarjeta_estado.label_valor.setText(texto)
        self.boton_iniciar.setText(boton)
        self.boton_iniciar.setEnabled(estado != "deteniendo")
        self.grafica.capturando = estado == "capturando"
        self.grafica.update()

    def alternar_captura(self):
        if self.estado in ("conectando", "capturando"):
            self.enlace.detener_grafica()
            self._poner_estado("deteniendo", "Deteniendo...", "Deteniendo...")
            return
        if self.estado == "deteniendo":
            return
        self.iniciar_captura()

    def iniciar_captura(self):
        self.grafica.limpiar()
        self.presion_maxima = None
        self.tarjeta_actual.label_valor.setText("-- mmHg")
        self.tarjeta_maxima.label_valor.setText("-- mmHg")
        self.tarjeta_tiempo.label_valor.setText(f"0.0 / {DURACION_GRAFICA:.0f} s")
        if self.enlace is None:
            self._al_fallar("Sin enlace con el ESP32")
            return
        self.grafica.mensaje = "Conectando con el ESP32..."
        self.grafica.mensaje_error = False
        self._poner_estado("conectando", "Conectando...", "Detener")
        self.enlace.iniciar_grafica()

    def volver(self):
        if self.enlace is not None and self.estado in ("conectando", "capturando"):
            self.enlace.detener_grafica()
            self._poner_estado("deteniendo", "Deteniendo...", "Deteniendo...")
        self.cambiar_pantalla(1)

    # ------------------------------------------------------------ señales del ESP32
    def _al_iniciar(self, modo):
        if self.estado != "conectando":
            return
        self.grafica.simulado = (modo == "SIM")
        self._poner_estado("capturando", "Capturando", "Detener")

    def _al_recibir_muestra(self, t, presion):
        if self.estado != "capturando":
            return
        self.grafica.agregar(t, presion)
        if self.presion_maxima is None or presion > self.presion_maxima:
            self.presion_maxima = presion
        self.tarjeta_actual.label_valor.setText(f"{presion:.1f} mmHg")
        self.tarjeta_maxima.label_valor.setText(f"{self.presion_maxima:.1f} mmHg")
        self.tarjeta_tiempo.label_valor.setText(f"{min(t, DURACION_GRAFICA):.1f} / {DURACION_GRAFICA:.0f} s")

    def _al_terminar(self, completa):
        if completa:
            self._poner_estado("completa", "Completa", "Nueva captura")
        else:
            self._poner_estado("detenida", "Detenida", "Nueva captura")

    def _al_fallar(self, mensaje):
        self.grafica.mensaje = mensaje
        self.grafica.mensaje_error = True
        self._poner_estado("error", "Error", "Reintentar")

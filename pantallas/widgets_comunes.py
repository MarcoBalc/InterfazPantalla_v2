import time
from PyQt5.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QGraphicsOpacityEffect
)
from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from estilos import (
    COLOR_PANEL, COLOR_BORDE, COLOR_TEXTO, COLOR_TEXTO_SECUNDARIO, COLOR_AMARILLO,
    COLOR_ACENTO, COLOR_ACENTO_OSCURO, RUTA_LOGO, color_con_opacidad
)
from repeticion import ESPERA_INICIAL, intervalo_repeticion

OPACIDAD_TARJETA = 0.75


class BotonRepetir(QPushButton):
    """
    Botón táctil "+" / "-". Emite `paso` al tocarlo y, si se mantiene pulsado,
    sigue emitiendo cada vez más rápido (igual que W / S físicos).
    Con repetir=False emite un solo paso por toque (para opciones tipo Adulto/Neonato).
    """
    paso = pyqtSignal()

    def __init__(self, texto, repetir=True):
        super().__init__(texto)
        self._repetir_activo = repetir
        self._t_inicio = None
        self.setFocusPolicy(Qt.NoFocus)   # el foco lo manejan los botones físicos / el toque en la tarjeta
        self.setFixedSize(64, 40)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLOR_ACENTO_OSCURO};
                color: {COLOR_ACENTO};
                font-size: 22px;
                font-weight: bold;
                border: 2px solid {COLOR_ACENTO};
                border-radius: 6px;
                padding: 0px;
            }}
            QPushButton:pressed {{
                background-color: {COLOR_ACENTO};
                color: {COLOR_ACENTO_OSCURO};
            }}
        """)

        self._temporizador = QTimer(self)
        self._temporizador.setSingleShot(True)
        self._temporizador.timeout.connect(self._repetir)
        self.pressed.connect(self._al_presionar)
        self.released.connect(self._detener)

    def _al_presionar(self):
        self._t_inicio = time.monotonic()
        self.paso.emit()
        if self._repetir_activo:
            self._temporizador.start(int(ESPERA_INICIAL * 1000))

    def _repetir(self):
        if self._t_inicio is None:
            return
        self.paso.emit()
        pulsado = time.monotonic() - self._t_inicio
        self._temporizador.start(int(intervalo_repeticion(pulsado) * 1000))

    def _detener(self):
        self._temporizador.stop()
        self._t_inicio = None

    def hideEvent(self, evento):
        # si se cambia de pantalla con el dedo aún apoyado, no seguir repitiendo
        self._detener()
        super().hideEvent(evento)


class Tarjeta(QFrame):
    """
    Tarjeta con título pequeño, valor grande y (si es editable) botones táctiles - / +.
    Señales:
      tocada            -> se tocó la tarjeta (sirve para darle el foco)
      solicitud_cambio  -> se pulsó un botón táctil; trae 'w' (subir) o 's' (bajar)
    """
    tocada = pyqtSignal()
    solicitud_cambio = pyqtSignal(str)

    def mousePressEvent(self, evento):
        self.tocada.emit()
        super().mousePressEvent(evento)


def crear_tarjeta(titulo, valor, unidad="", editable=False, minimo=None, maximo=None, paso=1, opciones=None):
    """
    Crea una tarjeta con un título pequeño arriba y un valor grande abajo.
    Si editable=True, guarda su valor numérico y sube/baja dentro de [minimo, maximo],
    y muestra botones táctiles - / + a la derecha.
    Si se pasa `opciones` (lista de strings), cicla entre esas opciones en vez de sumar/restar
    (los botones táctiles muestran < y >).
    """
    tarjeta = Tarjeta()
    fondo = color_con_opacidad(COLOR_PANEL, OPACIDAD_TARJETA)

    tarjeta.estilo_normal = f"background-color: {fondo}; border: 2px solid {COLOR_BORDE}; border-radius: 6px;"
    tarjeta.estilo_foco = f"background-color: {fondo}; border: 2px solid {COLOR_AMARILLO}; border-radius: 6px;"
    tarjeta.setStyleSheet(tarjeta.estilo_normal)

    layout = QHBoxLayout()
    layout.setContentsMargins(10, 4, 8, 4)
    layout.setSpacing(6)

    columna_texto = QVBoxLayout()
    columna_texto.setSpacing(2)

    label_titulo = QLabel(titulo)
    label_titulo.setStyleSheet(f"color: {COLOR_TEXTO_SECUNDARIO}; font-size: 10px; border: none; background: transparent;")

    texto_valor = f"{valor} {unidad}".strip()
    label_valor = QLabel(texto_valor)
    label_valor.setStyleSheet(f"color: {COLOR_TEXTO}; font-size: 15px; font-weight: 500; border: none; background: transparent;")

    columna_texto.addWidget(label_titulo)
    columna_texto.addWidget(label_valor)
    layout.addLayout(columna_texto, 1)
    tarjeta.setLayout(layout)

    tarjeta.editable = editable or (opciones is not None)
    tarjeta.valor = valor
    tarjeta.unidad = unidad
    tarjeta.minimo = minimo
    tarjeta.maximo = maximo
    tarjeta.paso = paso
    tarjeta.opciones = opciones
    tarjeta.label_valor = label_valor
    tarjeta.boton_menos = None
    tarjeta.boton_mas = None

    if tarjeta.editable:
        es_opcion = opciones is not None
        tarjeta.boton_menos = BotonRepetir("<" if es_opcion else "−", repetir=not es_opcion)
        tarjeta.boton_mas = BotonRepetir(">" if es_opcion else "+", repetir=not es_opcion)
        tarjeta.boton_menos.paso.connect(lambda: tarjeta.solicitud_cambio.emit('s'))
        tarjeta.boton_mas.paso.connect(lambda: tarjeta.solicitud_cambio.emit('w'))
        layout.addWidget(tarjeta.boton_menos)
        layout.addWidget(tarjeta.boton_mas)

    return tarjeta


def conectar_tactil(pantalla, tarjeta):
    """
    Conecta los controles táctiles de una tarjeta con su pantalla:
      - tocar la tarjeta le da el foco (borde amarillo)
      - pulsar - / + le da el foco y cambia el valor llamando a pantalla.ajustar_tarjeta(tarjeta, 'w'/'s')
    La pantalla debe tener elementos_foco, indice_foco, actualizar_resaltado() y ajustar_tarjeta().
    """
    def enfocar():
        if tarjeta in pantalla.elementos_foco:
            pantalla.indice_foco = pantalla.elementos_foco.index(tarjeta)
            pantalla.actualizar_resaltado()

    def cambiar(direccion):
        enfocar()
        pantalla.ajustar_tarjeta(tarjeta, direccion)

    tarjeta.tocada.connect(enfocar)
    tarjeta.solicitud_cambio.connect(cambiar)


def cambiar_valor(tarjeta, direccion):
    """Sube o baja el valor de una tarjeta editable. direccion es 'w' (subir) o 's' (bajar)."""
    if not tarjeta.editable:
        return

    if tarjeta.opciones:
        indice_actual = tarjeta.opciones.index(tarjeta.valor)
        if direccion == 'w':
            indice_actual = (indice_actual + 1) % len(tarjeta.opciones)
        else:
            indice_actual = (indice_actual - 1) % len(tarjeta.opciones)
        tarjeta.valor = tarjeta.opciones[indice_actual]
    else:
        nuevo_valor = tarjeta.valor + tarjeta.paso if direccion == 'w' else tarjeta.valor - tarjeta.paso
        if tarjeta.minimo is not None:
            nuevo_valor = max(tarjeta.minimo, nuevo_valor)
        if tarjeta.maximo is not None:
            nuevo_valor = min(tarjeta.maximo, nuevo_valor)
        tarjeta.valor = nuevo_valor

    texto_valor = f"{tarjeta.valor} {tarjeta.unidad}".strip()
    tarjeta.label_valor.setText(texto_valor)


def crear_boton_nav(texto):
    """Crea un botón con el estilo estándar de navegación inferior."""
    boton = QPushButton(texto)
    fondo = color_con_opacidad(COLOR_PANEL, OPACIDAD_TARJETA)

    boton.estilo_normal = f"""
        QPushButton {{
            background-color: {fondo};
            color: {COLOR_TEXTO};
            font-size: 16px;
            border: 2px solid {COLOR_BORDE};
            border-radius: 8px;
            padding: 12px 10px;
        }}
    """
    boton.estilo_foco = f"""
        QPushButton {{
            background-color: {fondo};
            color: {COLOR_TEXTO};
            font-size: 16px;
            border: 2px solid {COLOR_AMARILLO};
            border-radius: 8px;
            padding: 12px 10px;
        }}
    """
    boton.setStyleSheet(boton.estilo_normal)
    boton.setFocusPolicy(Qt.NoFocus)
    return boton


def crear_encabezado(texto):
    """Crea la barra de título superior de cada pantalla."""
    encabezado = QLabel(texto)
    encabezado.setStyleSheet(
        f"background-color: {COLOR_PANEL}; color: {COLOR_TEXTO}; "
        f"font-size: 14px; font-weight: 500; padding: 8px 16px;"
    )
    return encabezado


def aplicar_foco(elemento, tiene_foco):
    """Alterna entre el estilo normal y el estilo con borde amarillo (foco)."""
    if tiene_foco:
        elemento.setStyleSheet(elemento.estilo_foco)
    else:
        elemento.setStyleSheet(elemento.estilo_normal)


def agregar_marca_agua(pantalla, ruta_imagen=RUTA_LOGO, opacidad=0.06):
    """Agrega el logo como marca de agua detrás del contenido de la pantalla."""
    marca = QLabel(pantalla)
    pixmap = QPixmap(ruta_imagen).scaledToWidth(240, Qt.SmoothTransformation)
    marca.setPixmap(pixmap)
    marca.setAlignment(Qt.AlignCenter)
    marca.resize(pantalla.size())
    marca.lower()

    efecto = QGraphicsOpacityEffect()
    efecto.setOpacity(opacidad)
    marca.setGraphicsEffect(efecto)

    resize_original = pantalla.resizeEvent

    def nuevo_resize(evento):
        marca.resize(pantalla.size())
        resize_original(evento)

    pantalla.resizeEvent = nuevo_resize
    return marca

import time
from PyQt5.QtCore import QObject, pyqtSignal, QTimer
from gpiozero import Button

# Pines BCM (pin físico entre paréntesis)
PIN_A = 5    # pin físico 29
PIN_D = 6    # pin físico 31
PIN_W = 13   # pin físico 33
PIN_S = 19   # pin físico 35
PIN_E = 26   # pin físico 37


class LectorBotones(QObject):
    """
    Lee los 5 botones directo de los pines GPIO de la Raspberry Pi
    (reemplaza al antiguo hilo_serial.py que escuchaba al ESP32).

    A, D, E: un solo evento por pulsación.
    W, S: se repiten mientras se mantienen presionados, acelerando con el
    tiempo (mismo patrón de zonas que usábamos en el firmware del ESP32).
    """
    letra_recibida = pyqtSignal(str)

    def __init__(self):
        super().__init__()

        self.boton_a = Button(PIN_A, pull_up=True, bounce_time=0.05)
        self.boton_d = Button(PIN_D, pull_up=True, bounce_time=0.05)
        self.boton_w = Button(PIN_W, pull_up=True, bounce_time=0.05)
        self.boton_s = Button(PIN_S, pull_up=True, bounce_time=0.05)
        self.boton_e = Button(PIN_E, pull_up=True, bounce_time=0.05)

        self.boton_a.when_pressed = lambda: self.letra_recibida.emit('a')
        self.boton_d.when_pressed = lambda: self.letra_recibida.emit('d')
        self.boton_e.when_pressed = lambda: self.letra_recibida.emit('e')

        self._tiempo_presion_w = None
        self._tiempo_ultimo_envio_w = None
        self._tiempo_presion_s = None
        self._tiempo_ultimo_envio_s = None

        self._temporizador = QTimer()
        self._temporizador.timeout.connect(self._revisar_w_s)
        self._temporizador.start(20)  # revisa cada 20 ms

    def _calcular_intervalo(self, tiempo_presionado):
        if tiempo_presionado < 0.5:
            return None       # zona muerta: todavía no repite
        elif tiempo_presionado < 1.5:
            return 0.2        # lento
        elif tiempo_presionado < 3.0:
            return 0.09       # medio
        else:
            return 0.035      # rápido

    def _revisar_boton_con_repeticion(self, boton, letra, estado_tiempo_presion, estado_tiempo_envio):
        ahora = time.monotonic()
        tiempo_presion = getattr(self, estado_tiempo_presion)
        tiempo_envio = getattr(self, estado_tiempo_envio)

        if boton.is_pressed:
            if tiempo_presion is None:
                setattr(self, estado_tiempo_presion, ahora)
                setattr(self, estado_tiempo_envio, ahora)
                self.letra_recibida.emit(letra)
            else:
                intervalo = self._calcular_intervalo(ahora - tiempo_presion)
                if intervalo is not None and (ahora - tiempo_envio) >= intervalo:
                    self.letra_recibida.emit(letra)
                    setattr(self, estado_tiempo_envio, ahora)
        else:
            setattr(self, estado_tiempo_presion, None)

    def _revisar_w_s(self):
        self._revisar_boton_con_repeticion(
            self.boton_w, 'w', '_tiempo_presion_w', '_tiempo_ultimo_envio_w'
        )
        self._revisar_boton_con_repeticion(
            self.boton_s, 's', '_tiempo_presion_s', '_tiempo_ultimo_envio_s'
        )

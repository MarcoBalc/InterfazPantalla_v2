"""
Comunicación Raspberry Pi <-> ESP32 por UART (pines RX / TX).

Cableado:  Pi GPIO14 (TX, pin 8)  ->  ESP32 GPIO16 (RX2)
           Pi GPIO15 (RX, pin 10) <-  ESP32 GPIO17 (TX2)
           GND con GND.   115200 baudios, 8N1, ambos a 3.3 V.

Protocolo (texto, una trama por línea, estilo NMEA con checksum XOR):

    $cuerpo*XX\\n      XX = XOR de todos los caracteres del cuerpo, 2 dígitos hexadecimales

    Pi -> ESP32
        $CFG,SIS=120,DIA=80,PAM=93,FC=75,MODO=0,ONDA=100,ALT=3750*68    configuración (Guardar)
        $GRAF,START*XX      empezar la captura de presión (30 s)
        $GRAF,STOP*XX       abortar la captura

    ESP32 -> Pi
        $ACK,CFG*27 | $ACK,GRAF,SIM*XX | $ACK,GRAF,REAL*XX | $ACK,GRAF,STOP*XX
        $NAK,CHK*XX         checksum incorrecto -> la Pi reintenta
        $NAK,RANGO*XX       algún valor fuera de rango
        $NAK,CMD*XX         comando desconocido
        $P,<t_ms>,<mmHg>*XX una muestra de presión (50 por segundo)
        $GRAF,END*XX        la captura terminó (30 s)
"""
import os
import threading
import time

from PyQt5.QtCore import QObject, pyqtSignal

try:
    import serial
except ImportError:          # en un PC sin pyserial la interfaz igual abre
    serial = None

PUERTO = os.environ.get("CEAA_PUERTO", "/dev/serial0")
BAUDIOS = 115200
TIMEOUT_ACK = 1.0            # segundos esperando la respuesta del ESP32
REINTENTOS = 3
DURACION_GRAFICA = 30.0      # segundos que dura una captura
SIN_DATOS_MAX = 2.0          # si durante la captura pasan 2 s sin muestras, se da por perdida la comunicación

# Orden fijo de los campos en la trama de configuración
CLAVES = ("SIS", "DIA", "PAM", "FC", "MODO", "ONDA", "ALT")


# ---------------------------------------------------------------- protocolo
def checksum(texto):
    """XOR de todos los caracteres, en 2 dígitos hex mayúscula."""
    valor = 0
    for caracter in texto.encode("ascii"):
        valor ^= caracter
    return f"{valor:02X}"


def armar_comando(cuerpo):
    """'GRAF,START' -> '$GRAF,START*XX\\n'"""
    return f"${cuerpo}*{checksum(cuerpo)}\n"


def armar_trama(config):
    """Convierte un dict {'SIS': 120, ...} en la línea de configuración lista para enviar."""
    campos = [f"{clave}={int(config[clave])}" for clave in CLAVES if clave in config]
    return armar_comando("CFG," + ",".join(campos))


def leer_trama(linea):
    """
    Valida una línea recibida ('$cuerpo*XX'). Devuelve el cuerpo si el checksum
    es correcto, o None si la línea no sirve.
    """
    linea = linea.strip()
    if not linea.startswith("$") or "*" not in linea:
        return None
    cuerpo, _, suma = linea[1:].rpartition("*")
    if checksum(cuerpo) != suma.upper():
        return None
    return cuerpo


# ------------------------------------------------------------------- enlace
class EnlaceESP32(QObject):
    """
    Habla con el ESP32 sin congelar la interfaz: todo el trabajo con el puerto serie se hace en
    hilos, y los resultados vuelven por señales de Qt.

    Configuración (botón Guardar):
        enviar_configuracion(dict)  ->  resultado(ok, mensaje)

    Gráfica de presión (30 s):
        iniciar_grafica()           ->  grafica_iniciada(modo)   modo = 'SIM' o 'REAL'
                                        grafica_muestra(t_s, mmHg)   (50 por segundo)
                                        grafica_terminada(completa)  True = llegaron los 30 s
                                        grafica_error(mensaje)
        detener_grafica()           aborta la captura
    """
    resultado = pyqtSignal(bool, str)
    grafica_iniciada = pyqtSignal(str)
    grafica_muestra = pyqtSignal(float, float)
    grafica_terminada = pyqtSignal(bool)
    grafica_error = pyqtSignal(str)

    def __init__(self, puerto=None):
        super().__init__()
        self.puerto = puerto or PUERTO
        self._serial = None
        self._rx = b""                     # bytes recibidos que aún no forman una línea completa
        self._ocupado = False              # enviando configuración
        self._capturando = False           # capturando la gráfica
        self._parar = threading.Event()

    # ------------------------------------------------------------ API (hilo principal)
    def enviar_configuracion(self, config):
        if self._capturando:
            self.resultado.emit(False, "Captura de gráfica en curso")
            return
        if self._ocupado:
            return
        self._ocupado = True
        threading.Thread(target=self._enviar, args=(config,), daemon=True).start()

    def iniciar_grafica(self):
        if self._ocupado:
            self.grafica_error.emit("Enviando configuración, espera un momento")
            return
        if self._capturando:
            return
        self._capturando = True
        self._parar.clear()
        threading.Thread(target=self._capturar, daemon=True).start()

    def detener_grafica(self):
        self._parar.set()

    @property
    def capturando(self):
        return self._capturando

    # ------------------------------------------------------------ puerto serie (en hilos)
    def _abrir(self):
        if serial is None:
            raise RuntimeError("Falta pyserial")
        if self._serial is None or not self._serial.is_open:
            self._serial = serial.Serial(self.puerto, BAUDIOS, timeout=0.05)

    def _cerrar(self):
        try:
            if self._serial is not None:
                self._serial.close()
        except Exception:
            pass
        self._serial = None
        self._rx = b""

    def _vaciar_entrada(self):
        self._serial.reset_input_buffer()
        self._rx = b""

    def _siguiente_linea(self, espera):
        """Siguiente línea completa recibida, o None si pasan `espera` segundos sin completarse una."""
        limite = time.monotonic() + espera
        while True:
            fin = self._rx.find(b"\n")
            if fin >= 0:
                linea, self._rx = self._rx[:fin], self._rx[fin + 1:]
                return linea.decode("ascii", errors="ignore")
            if time.monotonic() >= limite:
                return None
            self._rx += self._serial.read(max(1, self._serial.in_waiting))

    def _esperar_respuesta(self):
        """Lee líneas hasta recibir ACK/NAK válido o agotar el tiempo. Devuelve el cuerpo o None."""
        limite = time.monotonic() + TIMEOUT_ACK
        while time.monotonic() < limite:
            linea = self._siguiente_linea(limite - time.monotonic())
            if linea is None:
                break
            cuerpo = leer_trama(linea)
            if cuerpo and (cuerpo.startswith("ACK") or cuerpo.startswith("NAK")):
                return cuerpo
        return None

    def _pedir(self, trama):
        """Envía una trama y reintenta si hace falta. Devuelve (cuerpo_de_respuesta, error)."""
        error = "Sin respuesta del ESP32"
        for _ in range(REINTENTOS):
            self._vaciar_entrada()
            self._serial.write(trama.encode("ascii"))
            self._serial.flush()
            respuesta = self._esperar_respuesta()
            if respuesta is None:
                error = "Sin respuesta del ESP32"
            elif respuesta.startswith("ACK"):
                return respuesta, None
            elif respuesta == "NAK,CHK":
                error = "ESP32 reportó error de checksum"       # reintenta
            else:
                return None, f"ESP32 rechazó el comando ({respuesta})"
        return None, error

    def _enviar(self, config):
        try:
            try:
                self._abrir()
            except Exception as error:
                self._cerrar()
                self.resultado.emit(False, f"Sin puerto serie ({error})")
                return
            try:
                respuesta, error = self._pedir(armar_trama(config))
            except Exception as error:
                self._cerrar()
                self.resultado.emit(False, f"Error serie ({error})")
                return
            if respuesta:
                self.resultado.emit(True, "Configuración recibida por el ESP32")
            else:
                self.resultado.emit(False, error)
        finally:
            self._ocupado = False

    def _capturar(self):
        try:
            try:
                self._abrir()
            except Exception as error:
                self._cerrar()
                self.grafica_error.emit(f"Sin puerto serie ({error})")
                return
            try:
                respuesta, error = self._pedir(armar_comando("GRAF,START"))
                if not respuesta:
                    self.grafica_error.emit(error)
                    return
                partes = respuesta.split(",")
                self.grafica_iniciada.emit(partes[2] if len(partes) > 2 else "REAL")

                inicio = time.monotonic()
                ultimo_dato = inicio
                terminada = False
                while not self._parar.is_set():
                    ahora = time.monotonic()
                    if ahora - inicio > DURACION_GRAFICA + 5:
                        break
                    linea = self._siguiente_linea(0.1)
                    if linea is None:
                        if ahora - ultimo_dato > SIN_DATOS_MAX:
                            self.grafica_error.emit("Se perdió la comunicación con el ESP32")
                            return
                        continue
                    cuerpo = leer_trama(linea)
                    if cuerpo is None:
                        continue                      # trama dañada: se descarta esa muestra
                    ultimo_dato = ahora
                    if cuerpo.startswith("P,"):
                        try:
                            _, t_ms, mmhg = cuerpo.split(",")
                            self.grafica_muestra.emit(int(t_ms) / 1000.0, float(mmhg))
                        except ValueError:
                            continue
                    elif cuerpo == "GRAF,END":
                        terminada = True
                        break

                if self._parar.is_set():
                    self._serial.write(armar_comando("GRAF,STOP").encode("ascii"))
                    self._serial.flush()
                    self.grafica_terminada.emit(False)
                elif terminada:
                    self.grafica_terminada.emit(True)
                else:
                    self.grafica_error.emit("La captura no terminó a tiempo")
            except Exception as error:
                self._cerrar()
                self.grafica_error.emit(f"Error serie ({error})")
        finally:
            self._capturando = False

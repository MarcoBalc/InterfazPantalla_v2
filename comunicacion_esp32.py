"""
Comunicación Raspberry Pi -> ESP32 por UART (pines RX / TX).

Cableado:  Pi GPIO14 (TX, pin 8)  ->  ESP32 GPIO16 (RX2)
           Pi GPIO15 (RX, pin 10) <-  ESP32 GPIO17 (TX2)
           GND con GND.   115200 baudios, 8N1, ambos a 3.3 V.

Protocolo (texto, una trama por línea, estilo NMEA con checksum XOR):

    Pi  -> ESP32:   $CFG,SIS=120,DIA=80,PAM=93,FC=75,MODO=0,ONDA=100,ALT=3750*5C\\n
    ESP32 -> Pi:    $ACK,CFG*XX\\n          (recibido y válido)
                    $NAK,CHK*XX\\n          (checksum incorrecto -> la Pi reintenta)
                    $NAK,RANGO*XX\\n        (algún valor fuera de rango)
                    $NAK,CMD*XX\\n          (comando desconocido)

    El checksum son 2 dígitos hexadecimales: XOR de todos los caracteres
    entre '$' y '*' (sin incluirlos).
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

# Orden fijo de los campos en la trama
CLAVES = ("SIS", "DIA", "PAM", "FC", "MODO", "ONDA", "ALT")


# ---------------------------------------------------------------- protocolo
def checksum(texto):
    """XOR de todos los caracteres, en 2 dígitos hex mayúscula."""
    valor = 0
    for caracter in texto.encode("ascii"):
        valor ^= caracter
    return f"{valor:02X}"


def armar_trama(config):
    """Convierte un dict {'SIS': 120, ...} en la línea completa lista para enviar."""
    campos = [f"{clave}={int(config[clave])}" for clave in CLAVES if clave in config]
    cuerpo = "CFG," + ",".join(campos)
    return f"${cuerpo}*{checksum(cuerpo)}\n"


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
    Envía la configuración al ESP32 sin congelar la interfaz: el envío y la
    espera del ACK se hacen en un hilo, y el resultado vuelve por la señal
    `resultado(ok, mensaje)`.
    """
    resultado = pyqtSignal(bool, str)

    def __init__(self, puerto=None):
        super().__init__()
        self.puerto = puerto or PUERTO
        self._serial = None
        self._ocupado = False

    def enviar_configuracion(self, config):
        if self._ocupado:
            return
        self._ocupado = True
        hilo = threading.Thread(target=self._enviar, args=(config,), daemon=True)
        hilo.start()

    # --- todo lo de abajo corre en el hilo ---
    def _abrir(self):
        if serial is None:
            raise RuntimeError("Falta pyserial")
        if self._serial is None or not self._serial.is_open:
            self._serial = serial.Serial(self.puerto, BAUDIOS, timeout=0.1)

    def _cerrar(self):
        try:
            if self._serial is not None:
                self._serial.close()
        except Exception:
            pass
        self._serial = None

    def _esperar_respuesta(self):
        """Lee líneas hasta recibir ACK/NAK válido o agotar el tiempo. Devuelve el cuerpo o None."""
        limite = time.monotonic() + TIMEOUT_ACK
        while time.monotonic() < limite:
            linea = self._serial.readline()
            if not linea:
                continue
            cuerpo = leer_trama(linea.decode("ascii", errors="ignore"))
            if cuerpo and (cuerpo.startswith("ACK") or cuerpo.startswith("NAK")):
                return cuerpo
        return None

    def _enviar(self, config):
        try:
            trama = armar_trama(config)
            try:
                self._abrir()
            except Exception as error:
                self._cerrar()
                self.resultado.emit(False, f"Sin puerto serie ({error})")
                return

            ultimo_error = "Sin respuesta del ESP32"
            for intento in range(REINTENTOS):
                try:
                    self._serial.reset_input_buffer()
                    self._serial.write(trama.encode("ascii"))
                    self._serial.flush()
                    respuesta = self._esperar_respuesta()
                except Exception as error:
                    self._cerrar()
                    self.resultado.emit(False, f"Error serie ({error})")
                    return

                if respuesta is None:
                    ultimo_error = "Sin respuesta del ESP32"
                elif respuesta.startswith("ACK"):
                    self.resultado.emit(True, "Configuración recibida por el ESP32")
                    return
                elif respuesta == "NAK,CHK":
                    ultimo_error = "ESP32 reportó error de checksum"     # reintenta
                else:
                    self.resultado.emit(False, f"ESP32 rechazó la configuración ({respuesta})")
                    return

            self.resultado.emit(False, ultimo_error)
        finally:
            self._ocupado = False

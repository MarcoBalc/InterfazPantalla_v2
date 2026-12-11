"""
Prueba rápida del enlace UART Pi <-> ESP32, SIN abrir la interfaz.

    python probar_uart.py              # manda una configuración de ejemplo y espera el ACK
    python probar_uart.py --lazo       # prueba con un cable puente entre pin 8 (TX) y pin 10 (RX)

Resultados:
  "ACK"            -> el ESP32 recibió y validó la trama (todo bien)
  "Sin respuesta"  -> revisar cableado TX/RX cruzado, GND común, ESP32 encendido y con el firmware cargado
  "Sin puerto"     -> UART sin habilitar (raspi-config) o falta el grupo dialout
"""
import sys
import time
import serial
from comunicacion_esp32 import PUERTO, BAUDIOS, armar_trama, leer_trama

EJEMPLO = {"SIS": 120, "DIA": 80, "PAM": 93, "FC": 75, "MODO": 0, "ONDA": 100, "ALT": 3750}

try:
    puerto = serial.Serial(PUERTO, BAUDIOS, timeout=0.2)
except Exception as error:
    print(f"Sin puerto ({error})")
    sys.exit(1)

trama = armar_trama(EJEMPLO)
print("Puerto :", PUERTO, "a", BAUDIOS, "baudios")
print("Envío  :", trama.strip())
puerto.reset_input_buffer()
puerto.write(trama.encode())

limite = time.monotonic() + 2.0
recibido = None
while time.monotonic() < limite:
    linea = puerto.readline().decode(errors="ignore").strip()
    if linea:
        recibido = linea
        print("Recibo :", linea)
        if "--lazo" in sys.argv or leer_trama(linea):
            break

if "--lazo" in sys.argv:
    print("LAZO OK: lo que sale por TX vuelve por RX" if recibido == trama.strip() else "LAZO FALLÓ: revisa el cable puente pin 8 <-> pin 10")
elif recibido and (leer_trama(recibido) or "").startswith("ACK"):
    print("ACK: el ESP32 recibió la configuración")
else:
    print("Sin respuesta del ESP32")

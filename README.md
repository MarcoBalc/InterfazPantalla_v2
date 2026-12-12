# CEAA · Calibrador de tensiómetros de alta altitud

Interfaz gráfica (PyQt5) para una **Raspberry Pi con pantalla táctil de 7" (800×480)** que configura el simulador de
presión arterial NIBP. La Pi muestra la interfaz y lee los botones; un **ESP32** recibe la configuración por UART y
(en la siguiente etapa) controla el sensor de presión y el motor paso a paso que genera los pulsos.

```
 Pantalla táctil + 5 botones físicos          UART (RX/TX)           Sensor MPX5050GP
        │                                         │                  Motor NEMA 17 + driver
        ▼                                         ▼                         ▲
  ┌──────────────┐   $CFG,SIS=120,DIA=80,...*68  ┌──────────────┐          │
  │ Raspberry Pi │ ─────────────────────────────► │    ESP32     │ ─────────┘
  │ (interfaz)   │ ◄───────────────────────────── │ (actuadores) │
  └──────────────┘          $ACK,CFG*27           └──────────────┘
```

## Contenido del repositorio

| Ruta | Qué es |
|---|---|
| `main.py` | Punto de entrada: splash de 3 s y luego la interfaz en pantalla completa |
| `ventana_principal.py` | Contiene las 6 pantallas, reparte los botones físicos y crea el enlace con el ESP32 |
| `pantallas/` | Inicio, Simulación NIBP, Ensayos, Ensayo de fuga, Manómetro, Compensación por altitud y **Gráfica** (presión vs tiempo) |
| `botones_gpio.py` | Lectura de los 5 botones físicos (gpiozero), con repetición acelerada en W / S |
| `comunicacion_esp32.py` | **Enlace UART con el ESP32** (armado de la trama, checksum, envío, ACK y reintentos) |
| `probar_uart.py` | Prueba del cable Pi ↔ ESP32 sin abrir la interfaz |
| `firmware_esp32/ceaa_esp32/` | Sketch de Arduino IDE para el ESP32: `ceaa_esp32.ino` + `protocolo.h` + `simulacion_presion.h` (van juntos) |
| `docs/` | Esquemático de conexiones (2 hojas, PNG y SVG) |

---

## Comunicación Raspberry Pi ↔ ESP32

### Tipo de comunicación

**UART (comunicación serie asíncrona), full duplex, punto a punto**: es decir, solo dos dispositivos conectados,
con una línea para cada sentido (TX y RX) y sin señal de reloj.

| Parámetro | Valor |
|---|---|
| Velocidad | **115200 baudios** |
| Formato | **8N1** (8 bits de datos, sin paridad, 1 bit de parada) |
| Nivel lógico | **3,3 V en ambos lados** (no hace falta level shifter) |
| Puerto en la Pi | `/dev/serial0` (UART del header GPIO; se puede cambiar con la variable de entorno `CEAA_PUERTO`) |
| Puerto en el ESP32 | `Serial2` (UART2) |
| Sentido principal | Pi → ESP32 (configuración). El ESP32 responde con ACK / NAK |

Se eligió UART porque necesita solo 3 cables, ambos equipos ya traen el periférico y los dos trabajan a 3,3 V.

### Conexión física

| Raspberry Pi | | ESP32 | Función |
|---|---|---|---|
| **GPIO14 (TXD)** · pin físico **8** | ──► | **GPIO16 (RX2)** · pin `D16` | Datos Pi → ESP32 |
| **GPIO15 (RXD)** · pin físico **10** | ◄── | **GPIO17 (TX2)** · pin `D17` | Datos ESP32 → Pi |
| **GND** · pin físico **6** (sirve cualquier GND) | ─── | **GND** | Referencia común (obligatorio) |

Puntos importantes:

- **TX va con RX (cruzados)**: el TX de un equipo se conecta al RX del otro.
- **GND común** entre los dos equipos; sin él la comunicación no funciona o llega basura.
- **No se cablea alimentación entre ellos**: el ESP32 se alimenta aparte (USB o fuente de 5 V a `VIN`). Los pines TX/RX solo llevan datos.
- Ambos lados son de 3,3 V. **No conectar nada de 5 V a los pines RX/TX de la Pi ni del ESP32.**

```
 Raspberry Pi (header de 40 pines)                 ESP32 DevKit
 ┌────────────────────────────────┐                ┌──────────────────────┐
 │ pin 8  · GPIO14 · TXD  ────────┼───────────────►│ D16 · GPIO16 · RX2   │
 │ pin 10 · GPIO15 · RXD  ◄───────┼────────────────│ D17 · GPIO17 · TX2   │
 │ pin 6  · GND           ────────┼────────────────│ GND                  │
 └────────────────────────────────┘                └──────────────────────┘
                                                     (ESP32 con su propia alimentación)
```

Esquemático completo (botones, UART, sensor, driver del motor, batería y alimentación):

![Hoja 1 - Raspberry Pi: botones y UART](docs/esquematico_hoja1_pi.png)
![Hoja 2 - ESP32: sensor, motor, batería y alimentación](docs/esquematico_hoja2_esp32.png)

### Protocolo (texto, una trama por línea)

Cada mensaje es una línea de texto ASCII terminada en `\n`, con checksum al estilo NMEA:

```
$<cuerpo>*<checksum>\n
```

El checksum son **2 dígitos hexadecimales**: el XOR de todos los caracteres del cuerpo (lo que está entre `$` y `*`).

**Pi → ESP32** (al pulsar *Guardar*):

```
$CFG,SIS=120,DIA=80,PAM=93,FC=75,MODO=0,ONDA=100,ALT=3750*68
```

| Campo | Significado | Rango |
|---|---|---|
| `SIS` | Presión sistólica (mmHg) | 40 – 300 |
| `DIA` | Presión diastólica (mmHg) | 20 – 200 |
| `PAM` | Presión arterial media = (SIS + 2·DIA) / 3 | 0 – 300 |
| `FC` | Frecuencia cardiaca (lpm) | 30 – 220 |
| `MODO` | 0 = Adulto, 1 = Neonato | 0 – 1 |
| `ONDA` | Amplitud de la onda (%) | 0 – 100 |
| `ALT` | Altitud (m.s.n.m) de la pantalla Compensación | 0 – 6000 |

**Pi → ESP32** (pantalla Gráfica):

| Trama | Significado |
|---|---|
| `$GRAF,START*XX` | Empezar la captura de presión (dura 30 s) |
| `$GRAF,STOP*XX` | Abortar la captura |

**ESP32 → Pi**:

| Trama | Significado |
|---|---|
| `$ACK,CFG*27` | Configuración recibida y válida |
| `$ACK,GRAF,SIM*XX` / `$ACK,GRAF,REAL*XX` | Captura aceptada. `SIM` = el ESP32 manda una curva simulada (sensor no conectado); `REAL` = lee el sensor |
| `$ACK,GRAF,STOP*XX` | Captura detenida |
| `$P,<t_ms>,<mmHg>*XX` | Una muestra de presión (50 por segundo). Ej.: `$P,1240,87.3*45` |
| `$GRAF,END*XX` | La captura terminó (se cumplieron los 30 s). Después el ESP32 no manda más muestras |
| `$NAK,CHK*XX` | Checksum incorrecto: la Pi **reintenta** |
| `$NAK,RANGO*XX` | Algún valor fuera de rango: no se aplica nada, no se reintenta |
| `$NAK,CMD*XX` | Comando o campo desconocido |

La Pi espera hasta 1 s por respuesta y reintenta hasta 3 veces. El envío corre en un hilo aparte, así que la interfaz no se congela.
El botón **Guardar** muestra `Enviando...` → `Guardado` (verde) o `Error envío` (rojo).

El formato de la trama está definido en `firmware_esp32/ceaa_esp32/protocolo.h` (lado ESP32) y en `comunicacion_esp32.py` (lado Pi).

---

## Gráfica de presión

En **Simulación** hay un botón **Gráfica**. Abre una pantalla que dibuja **presión (mmHg) vs tiempo (0 – 30 s)**, como la
pantalla NIBP del ProSim 8:

1. **Iniciar** → la Pi manda `$GRAF,START` y el ESP32 empieza a mandar muestras de presión, 50 por segundo.
2. La curva se dibuja en vivo. Las tarjetas muestran presión actual, presión máxima, tiempo y estado.
3. A los 30 s el ESP32 manda `$GRAF,END` y **no se recibe nada más**. El eje X queda fijo en 30 s y el eje Y crece solo si la presión pasa de 200 mmHg.
4. **Detener** aborta antes de tiempo; **Nueva captura** borra la gráfica y empieza otra. Mientras captura, *Guardar* se rechaza para no mezclar tramas.

Con los botones físicos: `A` / `D` mueven el foco entre *Iniciar* y *Volver*, y `E` los acciona.

**Origen de los datos.** En `ceaa_esp32.ino` la constante `SIMULAR_SENSOR` decide qué manda el ESP32:

| `SIMULAR_SENSOR` | Qué hace |
|---|---|
| `1` (por defecto) | Manda una curva **simulada** (inflado hasta SIS+30, desinflado escalonado con pulsos en campana alrededor de la PAM, venteo). Sirve para probar toda la cadena sin sensor. La pantalla muestra el aviso **DATOS SIMULADOS** |
| `0` | Lee el sensor **MPX5050GP** en `D34` (ADC1) con el divisor 10k/20k de la hoja 2. Al encender, el ESP32 toma la tara (cero), así que debe arrancar **sin presión** en el sensor |

La conversión es `Vout = Vs · (0,018 · P[kPa] + 0,04)`; con el divisor, `Vout = V_ADC · 1,5`. Si tu sensor es el MP3V5050GP
(3 V) cambia `SENSOR_VS_MV` y `SENSOR_FACTOR_DIVISOR` en el `.ino` (ver comentarios).

---

## Botones físicos (directo a la Pi)

Pulsadores normalmente abiertos de 2 patas: una pata al GPIO y la otra a GND. No llevan resistencias (se usa el pull-up interno).

| Botón | Función | GPIO | Pin físico |
|---|---|---|---|
| A | Mover foco a la izquierda | GPIO5 | 29 |
| D | Mover foco a la derecha | GPIO6 | 31 |
| W | Subir valor (+) | GPIO13 | 33 |
| S | Bajar valor (−) | GPIO19 | 35 |
| E | Enter / aceptar | GPIO26 | 37 |
| GND común | | GND | 34 |

La interfaz también funciona **sin botones**: cada valor editable tiene botones táctiles **− / +** (mantener pulsado repite
cada vez más rápido). En un PC también responde al teclado (WASD / flechas / Enter).

---

## Puesta en marcha

### 1. ESP32

1. Abre `firmware_esp32/ceaa_esp32/ceaa_esp32.ino` en el Arduino IDE (`protocolo.h` debe estar en la misma carpeta).
2. Placa: **ESP32 Dev Module**. Sube el programa.
3. El monitor serie (115200) debe mostrar `CEAA ESP32 listo` y `Presión: SIMULADA` (o `sensor real en GPIO34` si pusiste `SIMULAR_SENSOR 0`).

### 2. Raspberry Pi (una sola vez)

```bash
sudo raspi-config
#   Interface Options → Serial Port
#     ¿Login shell accesible por serial?  →  No
#     ¿Hardware serial habilitado?        →  Sí
sudo reboot

sudo usermod -aG dialout,gpio $USER      # cerrar sesión y volver a entrar
sudo apt install -y python3-pyqt5 python3-gpiozero python3-lgpio python3-serial
```

Si usas un entorno virtual, créalo con acceso a los paquetes del sistema:

```bash
python3 -m venv --system-site-packages venv
source venv/bin/activate
```

### 3. Probar el enlace antes de abrir la interfaz

```bash
python probar_uart.py          # debe terminar con: ACK: el ESP32 recibió la configuración
python probar_uart.py --lazo   # sin ESP32: une el pin 8 con el pin 10 con un cable y prueba el puerto
```

### 4. Ejecutar la interfaz

```bash
python main.py
```

Si lo lanzas por SSH, primero `export DISPLAY=:0`. Para cerrarla desde otra terminal: `pkill -f main.py`.

## Solución de problemas

| Mensaje / síntoma | Causa probable |
|---|---|
| `Sin puerto serie` | UART no habilitado (raspi-config) o falta el grupo `dialout` (hay que volver a iniciar sesión) |
| `Sin respuesta del ESP32` | TX/RX sin cruzar, falta GND común, ESP32 apagado o sin el firmware cargado |
| `ESP32 rechazó la configuración (NAK,RANGO)` | Un valor está fuera de los rangos de la tabla |
| Gráfica: `Sin respuesta del ESP32` | Igual que arriba; además verifica que el ESP32 tenga el firmware **nuevo** (el anterior no entiende `$GRAF`: responde `NAK,CMD`) |
| Gráfica: `Se perdió la comunicación` | El ESP32 dejó de mandar muestras por 2 s: revisar cables y alimentación |
| Aviso `DATOS SIMULADOS` | El firmware tiene `SIMULAR_SENSOR 1`. Ponlo en `0` cuando el sensor esté conectado |
| `Botones físicos GPIO: no disponibles` | Normal en un PC. En la Pi, revisa `python3-gpiozero` / `python3-lgpio` y el grupo `gpio` |
| Texto basura en el monitor del ESP32 | Velocidades distintas: ambos deben ir a 115200 |

## Etapa siguiente

El firmware actual recibe y valida la configuración y entrega la presión (simulada o del sensor) para la gráfica.
La lectura del sensor real (`SIMULAR_SENSOR 0`) está programada pero **pendiente de verificar con el sensor cableado**.
Queda por implementar en el ESP32: pulsos oscilométricos con el motor NEMA 17 (STEP D4, DIR D5, EN D18) y lectura de la
batería (D35). Los pines ya están definidos en el esquemático (hoja 2).

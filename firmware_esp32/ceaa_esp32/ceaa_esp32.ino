/*
  CEAA - Firmware ESP32 (receptor de configuración y fuente de la gráfica de presión)

  La Raspberry Pi lee los botones y muestra la interfaz. Con "Guardar" manda los valores por UART
  y este programa los valida y contesta ACK. Con "Gráfica" la Pi pide una captura de 30 s y este
  programa le manda la presión del sensor MPX5050GP 50 veces por segundo.

  CONEXIÓN UART (3,3 V, sin level shifter):
      Raspberry Pi GPIO14 (TX, pin 8)   ->  ESP32 GPIO16 (RX2)
      Raspberry Pi GPIO15 (RX, pin 10)  <-  ESP32 GPIO17 (TX2)
      Raspberry Pi GND  (pin 6)         --  ESP32 GND
  El ESP32 se alimenta APARTE (USB o la fuente del proyecto): TX/RX no dan energía.

  SENSOR DE PRESIÓN (hoja 2 del esquemático):  Vout -> divisor 10k/20k -> GPIO34
      SIMULAR_SENSOR = 1  -> manda una curva simulada (sirve para probar la gráfica SIN sensor).
                             La Pi lo muestra como "simulado".
      SIMULAR_SENSOR = 0  -> lee el sensor real.  Arranca el ESP32 SIN presión en el sensor:
                             en ese momento se toma la tara (cero).

  Monitor serie (USB, 115200) = mensajes de depuración.
  Placa en Arduino IDE: "ESP32 Dev Module".

  Archivos de esta carpeta (van juntos): ceaa_esp32.ino, protocolo.h, simulacion_presion.h
*/
#include "protocolo.h"
#include "simulacion_presion.h"

// ---- UART con la Raspberry Pi ----
#define PIN_RX2   16
#define PIN_TX2   17
#define BAUDIOS   115200

// ---- Sensor de presión ----
#define SIMULAR_SENSOR          1        // 1 = curva simulada, 0 = sensor real (GPIO34)
#define PIN_PRESION             34
#define SENSOR_VS_MV            5000.0f  // MPX5050GP alimentado a 5 V.  (MP3V5050GP a 3,3 V: 3300.0f)
#define SENSOR_FACTOR_DIVISOR   1.5f     // divisor 10k/20k -> Vout = Vadc * 1,5.  (sin divisor: 1.0f)
#define PERIODO_MUESTRA_MS      20       // 50 muestras por segundo
#define DURACION_GRAFICA_MS     30000    // la captura dura 30 s y se detiene sola

// ---- Pines para las siguientes etapas (todavía NO se usan en este firmware) ----
// #define PIN_BATERIA   35   // sensor de batería (ADC1)
// #define PIN_STEP       4   // driver A4988/DRV8825 -> STEP
// #define PIN_DIR        5   // driver -> DIR
// #define PIN_ENABLE    18   // driver -> EN (activo en bajo)

#define PIN_LED   2           // LED azul de la placa: parpadea al recibir una configuración válida

Config cfg = {120, 80, 93, 75, 0, 100, 3750};   // valores iniciales = los de la interfaz

char linea[160];
size_t largo = 0;
bool descartando = false;     // true si la línea fue demasiado larga: se ignora hasta el salto de línea

float offsetMmHg = 0.0f;      // tara del sensor
bool capturando = false;
uint32_t t0Captura = 0;
uint32_t proximaMuestra = 0;

float leerPresionBrutaMmHg() {
  uint32_t suma = 0;
  for (int i = 0; i < 8; i++) suma += analogReadMilliVolts(PIN_PRESION);
  return ceaa_mv_a_mmhg(suma / 8.0f, SENSOR_FACTOR_DIVISOR, SENSOR_VS_MV);
}

void imprimirConfig() {
  Serial.printf("CFG  SIS=%d DIA=%d PAM=%d FC=%d MODO=%s ONDA=%d%% ALT=%d m\n",
                cfg.sis, cfg.dia, cfg.pam, cfg.fc, cfg.modo ? "Neonato" : "Adulto", cfg.onda, cfg.alt);
}

void procesarLinea(const char* texto) {
  char respuesta[48];
  ResultadoCmd r = ceaa_procesar_linea(texto, &cfg, SIMULAR_SENSOR, respuesta, sizeof(respuesta));

  Serial2.print(respuesta);                       // contesta a la Raspberry (SIEMPRE antes de las muestras)
  Serial.printf("RX: %s  ->  %s", texto, respuesta);

  if (r == CEAA_OK_CFG) {
    imprimirConfig();
    digitalWrite(PIN_LED, HIGH); delay(60); digitalWrite(PIN_LED, LOW);
    // AQUÍ, en la siguiente etapa: usar cfg.sis / cfg.dia / cfg.fc / cfg.onda ... para generar los pulsos
  } else if (r == CEAA_OK_GRAF_START) {
    capturando = true;
    t0Captura = millis();
    proximaMuestra = t0Captura;
    Serial.println(SIMULAR_SENSOR ? "Captura iniciada (SIMULADA)" : "Captura iniciada (sensor real)");
  } else if (r == CEAA_OK_GRAF_STOP) {
    capturando = false;
    Serial.println("Captura detenida por la Raspberry");
  }
}

// Envía una muestra por cada PERIODO_MUESTRA_MS mientras dura la captura
void atenderCaptura() {
  if (!capturando) return;
  uint32_t ahora = millis();
  if ((int32_t)(ahora - proximaMuestra) < 0) return;
  proximaMuestra += PERIODO_MUESTRA_MS;

  uint32_t t = ahora - t0Captura;
  char trama[64];
  if (t > DURACION_GRAFICA_MS) {
    capturando = false;
    ceaa_armar_respuesta("GRAF,END", trama, sizeof(trama));
    Serial2.print(trama);
    Serial.println("Captura completa (30 s)");
    return;
  }
#if SIMULAR_SENSOR
  float presion = ceaa_presion_simulada(t / 1000.0f, &cfg);
#else
  float presion = leerPresionBrutaMmHg() - offsetMmHg;
#endif
  ceaa_armar_muestra(t, presion, trama, sizeof(trama));
  Serial2.print(trama);
}

void setup() {
  Serial.begin(115200);                                   // USB (depuración)
  Serial2.begin(BAUDIOS, SERIAL_8N1, PIN_RX2, PIN_TX2);   // UART con la Raspberry Pi
  pinMode(PIN_LED, OUTPUT);
#if !SIMULAR_SENSOR
  analogSetPinAttenuation(PIN_PRESION, ADC_11db);         // rango 0 - ~3,1 V
  delay(300);
  float suma = 0;
  for (int i = 0; i < 32; i++) { suma += leerPresionBrutaMmHg(); delay(5); }
  offsetMmHg = suma / 32.0f;                              // tara: el sensor debe estar sin presión ahora
  Serial.printf("Tara del sensor: %.1f mmHg\n", offsetMmHg);
#endif
  Serial.println("CEAA ESP32 listo. Esperando configuración de la Raspberry...");
  Serial.println(SIMULAR_SENSOR ? "Presión: SIMULADA" : "Presión: sensor real en GPIO34");
  imprimirConfig();
}

void loop() {
  while (Serial2.available()) {
    char c = (char)Serial2.read();
    if (c == '\n' || c == '\r') {
      if (!descartando && largo > 0) {
        linea[largo] = '\0';
        procesarLinea(linea);
      }
      largo = 0;
      descartando = false;
    } else if (!descartando) {
      if (largo < sizeof(linea) - 1) linea[largo++] = c;
      else { descartando = true; largo = 0; }             // demasiado larga: ignorar
    }
  }
  atenderCaptura();
}

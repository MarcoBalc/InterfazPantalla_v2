/*
  CEAA - Firmware ESP32 (receptor de configuración desde la Raspberry Pi)

  La Raspberry Pi lee los botones y muestra la interfaz. Cuando se pulsa "Guardar"
  manda los valores por UART y este programa los recibe, los valida y contesta ACK.

  CONEXIÓN UART (3.3 V, sin level shifter):
      Raspberry Pi GPIO14 (TX, pin 8)   ->  ESP32 GPIO16 (RX2)
      Raspberry Pi GPIO15 (RX, pin 10)  <-  ESP32 GPIO17 (TX2)
      Raspberry Pi GND  (pin 6)         --  ESP32 GND
  El ESP32 se alimenta APARTE (USB o la fuente del proyecto): TX/RX no dan energía.

  Monitor serie (USB, 115200) = mensajes de depuración con lo que se recibe.
  Placa en Arduino IDE: "ESP32 Dev Module".

  Archivos de esta carpeta: ceaa_esp32.ino (este) + protocolo.h (formato de la trama).
*/
#include "protocolo.h"

// ---- UART con la Raspberry Pi ----
#define PIN_RX2   16
#define PIN_TX2   17
#define BAUDIOS   115200

// ---- Pines para las siguientes etapas (todavía NO se usan en este firmware) ----
// #define PIN_PRESION   34   // sensor MPX5050GP (ADC1) -> con divisor 10k/20k si es de 5 V
// #define PIN_BATERIA   35   // sensor de batería (ADC1)
// #define PIN_STEP       4   // driver A4988/DRV8825 -> STEP
// #define PIN_DIR        5   // driver -> DIR
// #define PIN_ENABLE    18   // driver -> EN (activo en bajo)

#define PIN_LED   2           // LED azul de la placa: parpadea al recibir una configuración válida

Config cfg = {120, 80, 93, 75, 0, 100, 3750};   // valores iniciales = los de la interfaz

char linea[160];
size_t largo = 0;
bool descartando = false;     // true si la línea fue demasiado larga: se ignora hasta el salto de línea

void imprimirConfig() {
  Serial.printf("CFG  SIS=%d DIA=%d PAM=%d FC=%d MODO=%s ONDA=%d%% ALT=%d m\n",
                cfg.sis, cfg.dia, cfg.pam, cfg.fc, cfg.modo ? "Neonato" : "Adulto", cfg.onda, cfg.alt);
}

void procesarLinea(const char* texto) {
  char respuesta[32];
  ResultadoCmd r = ceaa_procesar_linea(texto, &cfg, respuesta, sizeof(respuesta));

  Serial2.print(respuesta);                       // contesta a la Raspberry
  Serial.printf("RX: %s  ->  %s", texto, respuesta);

  if (r == CEAA_OK_CFG) {
    imprimirConfig();
    digitalWrite(PIN_LED, HIGH); delay(60); digitalWrite(PIN_LED, LOW);
    // AQUÍ, en la siguiente etapa: usar cfg.sis / cfg.dia / cfg.fc / cfg.onda ... para generar los pulsos
  }
}

void setup() {
  Serial.begin(115200);                                   // USB (depuración)
  Serial2.begin(BAUDIOS, SERIAL_8N1, PIN_RX2, PIN_TX2);   // UART con la Raspberry Pi
  pinMode(PIN_LED, OUTPUT);
  Serial.println("CEAA ESP32 listo. Esperando configuración de la Raspberry...");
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
}

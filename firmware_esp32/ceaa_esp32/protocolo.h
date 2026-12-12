// protocolo.h  --  Tramas Raspberry Pi <-> ESP32 del CEAA
//
// Formato general:   $cuerpo*XX     (XX = checksum: XOR de lo que hay entre $ y *, en hexadecimal)
//
// Pi -> ESP32
//   $CFG,SIS=120,DIA=80,PAM=93,FC=75,MODO=0,ONDA=100,ALT=3750*68    configuración (botón Guardar)
//   $GRAF,START*XX                                                  empezar captura de presión (30 s)
//   $GRAF,STOP*XX                                                   abortar la captura
//
// ESP32 -> Pi
//   $ACK,CFG*27   $ACK,GRAF,SIM*XX   $ACK,GRAF,REAL*XX   $ACK,GRAF,STOP*XX
//   $NAK,CHK*XX   $NAK,RANGO*XX      $NAK,CMD*XX
//   $P,<t_ms>,<mmHg>*XX      una muestra de presión (50 por segundo durante la captura)
//   $GRAF,END*XX             la captura terminó (se cumplieron los 30 s)
//
// Solo C estándar (sin Arduino.h) para poder probarlo también en un PC.
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>

typedef struct {
  int sis;    // sistólica  (mmHg)        40..300
  int dia;    // diastólica (mmHg)        20..200
  int pam;    // presión arterial media   0..300
  int fc;     // frecuencia cardiaca      30..220
  int modo;   // 0 = Adulto, 1 = Neonato
  int onda;   // amplitud de la onda (%)  0..100
  int alt;    // altitud (m.s.n.m)        0..6000
} Config;

// XOR de todos los caracteres de s[0..n-1]
static inline uint8_t ceaa_checksum(const char* s, size_t n) {
  uint8_t x = 0;
  for (size_t i = 0; i < n; i++) x ^= (uint8_t)s[i];
  return x;
}

// Valida "$cuerpo*XX". Si está bien copia el cuerpo (sin $ ni *XX) en `cuerpo` y devuelve true.
static inline bool ceaa_validar_trama(const char* linea, char* cuerpo, size_t cap) {
  if (linea[0] != '$') return false;
  const char* asterisco = strrchr(linea, '*');
  if (!asterisco) return false;
  size_t n = (size_t)(asterisco - (linea + 1));
  if (n == 0 || n >= cap) return false;
  if (strlen(asterisco + 1) < 2) return false;
  char* fin;
  long recibido = strtol(asterisco + 1, &fin, 16);
  if (fin == asterisco + 1) return false;
  if ((uint8_t)recibido != ceaa_checksum(linea + 1, n)) return false;
  memcpy(cuerpo, linea + 1, n);
  cuerpo[n] = '\0';
  return true;
}

static inline bool ceaa_en_rango(int v, int minimo, int maximo) { return v >= minimo && v <= maximo; }

// Resultado de interpretar un cuerpo
typedef enum {
  CEAA_OK_CFG = 0,
  CEAA_OK_GRAF_START,
  CEAA_OK_GRAF_STOP,
  CEAA_ERR_CMD,
  CEAA_ERR_RANGO
} ResultadoCmd;

// Interpreta "CFG,SIS=120,DIA=80,..." y actualiza `cfg`. Los campos que no vengan
// conservan su valor anterior. Si algo viene fuera de rango NO se modifica nada.
// También reconoce "GRAF,START" y "GRAF,STOP".
static inline ResultadoCmd ceaa_interpretar(const char* cuerpo, Config* cfg) {
  if (!strcmp(cuerpo, "GRAF,START")) return CEAA_OK_GRAF_START;
  if (!strcmp(cuerpo, "GRAF,STOP"))  return CEAA_OK_GRAF_STOP;
  if (strncmp(cuerpo, "CFG,", 4) != 0) return CEAA_ERR_CMD;

  char copia[128];
  if (strlen(cuerpo + 4) >= sizeof(copia)) return CEAA_ERR_CMD;
  strcpy(copia, cuerpo + 4);

  Config nuevo = *cfg;
  char* guardado = NULL;
  for (char* campo = strtok_r(copia, ",", &guardado); campo; campo = strtok_r(NULL, ",", &guardado)) {
    char* igual = strchr(campo, '=');
    if (!igual) return CEAA_ERR_CMD;
    *igual = '\0';
    const char* clave = campo;
    int valor = atoi(igual + 1);

    if      (!strcmp(clave, "SIS"))  { if (!ceaa_en_rango(valor, 40, 300))  return CEAA_ERR_RANGO; nuevo.sis  = valor; }
    else if (!strcmp(clave, "DIA"))  { if (!ceaa_en_rango(valor, 20, 200))  return CEAA_ERR_RANGO; nuevo.dia  = valor; }
    else if (!strcmp(clave, "PAM"))  { if (!ceaa_en_rango(valor, 0, 300))   return CEAA_ERR_RANGO; nuevo.pam  = valor; }
    else if (!strcmp(clave, "FC"))   { if (!ceaa_en_rango(valor, 30, 220))  return CEAA_ERR_RANGO; nuevo.fc   = valor; }
    else if (!strcmp(clave, "MODO")) { if (!ceaa_en_rango(valor, 0, 1))     return CEAA_ERR_RANGO; nuevo.modo = valor; }
    else if (!strcmp(clave, "ONDA")) { if (!ceaa_en_rango(valor, 0, 100))   return CEAA_ERR_RANGO; nuevo.onda = valor; }
    else if (!strcmp(clave, "ALT"))  { if (!ceaa_en_rango(valor, 0, 6000))  return CEAA_ERR_RANGO; nuevo.alt  = valor; }
    else return CEAA_ERR_CMD;
  }
  *cfg = nuevo;
  return CEAA_OK_CFG;
}

// Arma la trama completa "$cuerpo*XX\r\n". `salida` debe tener espacio de sobra (>= 64 bytes).
static inline void ceaa_armar_respuesta(const char* cuerpo, char* salida, size_t cap) {
  snprintf(salida, cap, "$%s*%02X\r\n", cuerpo, ceaa_checksum(cuerpo, strlen(cuerpo)));
}

// Una muestra de presión: "$P,<t_ms>,<mmHg con un decimal>*XX\r\n"
static inline void ceaa_armar_muestra(uint32_t t_ms, float mmhg, char* salida, size_t cap) {
  char cuerpo[40];
  snprintf(cuerpo, sizeof(cuerpo), "P,%lu,%.1f", (unsigned long)t_ms, (double)mmhg);
  ceaa_armar_respuesta(cuerpo, salida, cap);
}

// Procesa una línea recibida completa. Devuelve en `respuesta` lo que hay que contestar.
// `simulado` = true si las muestras de presión son simuladas (sensor no conectado).
static inline ResultadoCmd ceaa_procesar_linea(const char* linea, Config* cfg, bool simulado,
                                               char* respuesta, size_t cap) {
  char cuerpo[160];
  if (!ceaa_validar_trama(linea, cuerpo, sizeof(cuerpo))) {
    ceaa_armar_respuesta("NAK,CHK", respuesta, cap);
    return CEAA_ERR_CMD;
  }
  ResultadoCmd r = ceaa_interpretar(cuerpo, cfg);
  switch (r) {
    case CEAA_OK_CFG:         ceaa_armar_respuesta("ACK,CFG", respuesta, cap); break;
    case CEAA_OK_GRAF_START:  ceaa_armar_respuesta(simulado ? "ACK,GRAF,SIM" : "ACK,GRAF,REAL", respuesta, cap); break;
    case CEAA_OK_GRAF_STOP:   ceaa_armar_respuesta("ACK,GRAF,STOP", respuesta, cap); break;
    case CEAA_ERR_RANGO:      ceaa_armar_respuesta("NAK,RANGO", respuesta, cap); break;
    default:                  ceaa_armar_respuesta("NAK,CMD", respuesta, cap); break;
  }
  return r;
}

// ---- Sensor de presión manométrica MPX5050GP / MP3V5050GP (salida ratiométrica) ----
//   Vout = Vs * (0.018 * P_kPa + 0.04)
// mv_adc          : milivoltios medidos por el ADC del ESP32
// factor_divisor  : Vout / V_adc  (1.5 con divisor 10k/20k; 1.0 si va directo al ADC)
// vs_mv           : tensión de alimentación del sensor en mV (5000 para el MPX5050GP a 5 V)
// Devuelve mmHg (sin tara; la tara se resta aparte).
static inline float ceaa_mv_a_mmhg(float mv_adc, float factor_divisor, float vs_mv) {
  float vout = mv_adc * factor_divisor;
  float kpa = (vout / vs_mv - 0.04f) / 0.018f;
  return kpa * 7.50062f;
}

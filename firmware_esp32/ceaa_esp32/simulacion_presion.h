// simulacion_presion.h  --  Curva de presión de un cuff simulada (para probar la gráfica sin sensor)
//
// Imita una medición oscilométrica de ~30 s:
//   0 - 8 s    inflado hasta SIS + 30 mmHg
//   8 - 26 s   desinflado escalonado hasta DIA - 30 mmHg (18 escalones)
//   26 - 30 s  venteo rápido a 0
// Sobre la rampa se suma un pulso por latido (frecuencia = FC) cuya amplitud tiene forma de campana
// con su máximo cuando la presión del cuff pasa por la PAM. Usa los valores de Config.
#pragma once
#include <math.h>
#include "protocolo.h"

#define CEAA_SIM_T_INFLAR  8.0f
#define CEAA_SIM_T_VENTEO  26.0f
#define CEAA_SIM_PASOS     18

static inline float ceaa_suavizar(float x) {
  if (x <= 0.0f) return 0.0f;
  if (x >= 1.0f) return 1.0f;
  return x * x * (3.0f - 2.0f * x);
}

// t en segundos desde el inicio de la captura
static inline float ceaa_presion_simulada(float t, const Config* c) {
  float p_max = (float)c->sis + 30.0f;  if (p_max > 290.0f) p_max = 290.0f;
  float p_fin = (float)c->dia - 30.0f;  if (p_fin < 20.0f)  p_fin = 20.0f;

  float base;
  float envolvente = 1.0f;     // los pulsos se apagan en el venteo
  if (t < CEAA_SIM_T_INFLAR) {
    base = p_max * (t / CEAA_SIM_T_INFLAR);
  } else if (t < CEAA_SIM_T_VENTEO) {
    float u = (t - CEAA_SIM_T_INFLAR) / (CEAA_SIM_T_VENTEO - CEAA_SIM_T_INFLAR);
    float paso = u * CEAA_SIM_PASOS;
    float k = floorf(paso);
    float caida = ceaa_suavizar((paso - k) / 0.2f);       // cada escalón baja en ~0,2 de su duración
    base = p_max - (p_max - p_fin) * (k + caida) / CEAA_SIM_PASOS;
  } else {
    base = p_fin * expf(-(t - CEAA_SIM_T_VENTEO) / 0.6f);
    envolvente = expf(-(t - CEAA_SIM_T_VENTEO) / 0.3f);
  }

  float s = sinf(6.2831853f * ((float)c->fc / 60.0f) * t);
  float pulso = s > 0.0f ? s * s : 0.0f;
  float sigma = ((float)(c->sis - c->dia)) / 2.5f;  if (sigma < 8.0f) sigma = 8.0f;
  float d = (base - (float)c->pam) / sigma;
  float amplitud = 3.5f * ((float)c->onda / 100.0f) * expf(-d * d / 2.0f) * envolvente;

  float p = base + amplitud * pulso + 0.15f * sinf(t * 91.7f);   // ruido leve
  return p < 0.0f ? 0.0f : p;
}

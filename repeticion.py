"""
Tiempos de repetición para los botones táctiles + / - cuando se mantienen pulsados.
Son los mismos tramos que usan los botones físicos W / S en botones_gpio.py.
"""

ESPERA_INICIAL = 0.5   # segundos de "zona muerta" antes de empezar a repetir


def intervalo_repeticion(tiempo_pulsado):
    """Devuelve cada cuántos segundos repetir según cuánto lleva pulsado el botón."""
    if tiempo_pulsado < 1.5:
        return 0.2      # lento
    elif tiempo_pulsado < 3.0:
        return 0.09     # medio
    return 0.035        # rápido

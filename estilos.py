import os

COLOR_FONDO = "#0e2233"
COLOR_PANEL = "#123449"
COLOR_BORDE = "#1c4a63"
COLOR_ACENTO = "#37c2a3"
COLOR_ACENTO_OSCURO = "#04342c"
COLOR_TEXTO = "#e8f2f0"
COLOR_TEXTO_SECUNDARIO = "#7fa3ab"
COLOR_AMARILLO = "#e8c547"
COLOR_ROJO = "#e05a5a"      # errores (feedback del botón Guardar)

# Ruta al logo, válida sin importar desde qué carpeta se ejecute
RUTA_LOGO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo_transparente.png")


def color_con_opacidad(color_hex, opacidad):
    """Convierte un color '#RRGGBB' a 'rgba(r, g, b, opacidad)'."""
    color_hex = color_hex.lstrip("#")
    r = int(color_hex[0:2], 16)
    g = int(color_hex[2:4], 16)
    b = int(color_hex[4:6], 16)
    return f"rgba({r}, {g}, {b}, {opacidad})"

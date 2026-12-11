import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
from ventana_principal import VentanaPrincipal
from pantalla_splash import PantallaSplash

app = QApplication(sys.argv)

splash = PantallaSplash()
splash.showFullScreen()

ventana = VentanaPrincipal()


def mostrar_interfaz_principal():
    ventana.showFullScreen()
    splash.close()


QTimer.singleShot(3000, mostrar_interfaz_principal)

sys.exit(app.exec_())

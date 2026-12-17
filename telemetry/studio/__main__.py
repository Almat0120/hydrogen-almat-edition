import sys
from PySide6.QtWidgets import QApplication, QTabWidget
from .ui import Window, STYLE
from .motor_ui import MotorWindow

class Studio(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Almat Telemetry Studio")
        self.hydro = Window()
        self.motor = MotorWindow()
        self.addTab(self.hydro, "HydroGen Encoder  ·  F103")
        self.addTab(self.motor, "Motor Control  ·  F411")
        self.currentChanged.connect(self.switch)
        self.resize(1320, 900)

    def switch(self, index):
        other = self.hydro if index else self.motor
        if other.running:
            other.toggle()

    def closeEvent(self, event):
        self.hydro.stop()
        self.motor.stop()
        super().closeEvent(event)

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Studio()
    window.show()
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())

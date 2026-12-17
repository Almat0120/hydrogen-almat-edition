# Scope and dependencies

Almat Tastybay developed this edition as part of a university telemetry project. The original STM32 laboratory setup provided the context for the two wire formats. This distribution contains Studio, an offline notebook, a standalone C calculation and tests, documentation, screenshots of Studio and synthetic recordings. The public repository starts with a new history.

The course firmware, board configurations, instructor applications, HAL, CMSIS, FreeRTOS, display drivers, fonts and private recordings are excluded. No ownership of that work is claimed. The portable RPM example requires only standard C headers. It does not depend on the course project.

## External packages

Install packages separately using the [Studio requirements](telemetry/requirements.txt) and optional [analysis requirements](telemetry/requirements-analysis.txt). They retain their own copyrights and licenses. No wheels, Python interpreter or Qt libraries are distributed here.

- PySide6 Essentials provides Qt for Python. See [Qt licensing options](https://doc.qt.io/qtforpython-6/licenses.html) for LGPL, GPL and commercial terms.
- pyqtgraph and pytest use MIT terms. pandas and pySerial use BSD-family terms. NumPy includes its own notices for bundled components.
- The optional analysis stack includes Matplotlib, seaborn and Jupyter packages. Consult each installed distribution's license before packaging a binary application.

The [MIT License](LICENSE) covers this project's original contributions. It does not relicense any of the above packages, product names or trademarks.

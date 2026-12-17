# HydroGen Almat Edition

**Explore encoder measurements and six simulated motors without a lab bench.** Almat Telemetry Studio is a Python desktop application for plotting serial telemetry, recording CSV sessions and replaying experiments. It includes an independent C example for converting pulse counts to RPM.

Start with **Simulation** or the [sample recordings](telemetry/examples). Both work without a board. **Live** reads serial data only. The desktop application sends no motor commands.

![Almat Telemetry Studio displaying six simulated motor channels during replay](docs/screenshots/motors.png)

*Replay of the included six-channel simulation. At 8 seconds, the model applies a load to M1. Its feedback dips while the other five channels continue independently.*

## Run Studio

Use Python 3.11 with a graphical desktop and an internet connection for the initial package installation. From the project root, use one of the following command sequences.

**Windows PowerShell**

```powershell
cd telemetry
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m studio
```

**macOS or Linux**

```sh
cd telemetry
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio
```

Run the last command again to reopen Studio. On macOS, `sh START_TELEMETRY.command` also handles first-time setup. Windows is the verification platform for this export. The author previously ran the stable version on Apple Silicon. Linux has not been tested.

## Three experiments

1. **Calibration and signal loss.** Open **HydroGen Encoder · F103 → Simulation**, select **Variable Load** and press **Start**. Switch to **Uncalibrated Sensor**. RPM becomes unavailable while frequency remains meaningful. Compare **Idle** (frames with zero edges) with **Signal Loss** (no incoming frames).
2. **Disturbance and feedback.** In **Motor Control · F411 → Simulation**, press **Start**. Select `feedback` and M1. At 8–12 s the model applies a disturbance. At 13–15 s M3 loses feedback. At 21–22 s M6 enters a simulated emergency stop. Compare `target`, `error` and `output`. The units are illustrative.
3. **Repeat an observation.** In either simulation, choose **Record CSV**, use a new filename, then stop recording. Select **Replay → Open CSV → Play** in the same tab. Try [encoder.csv](telemetry/examples/encoder.csv) or [motors.csv](telemetry/examples/motors.csv). Keep the adjacent `.csv.json` file to preserve any trailing silence.

![Encoder replay showing measured window, pulse frequency, duty and RPM trends](docs/screenshots/encoder.png)

*Studio replay of synthetic encoder data. The 6,000 RPM bar limit is a display scale. It is not a hardware rating.*

## From a sample to a plot

| Component | What to explore |
| --- | --- |
| [Encoder simulation](telemetry/studio/simulation.py) | How sampling time and pulses per revolution affect RPM and frequency |
| [Motor simulation](telemetry/studio/motor.py) | Six first-order plants, independent PID terms, bounded output and simulated faults |
| [Serial input](telemetry/studio/connection.py) | Nonblocking reads, partial lines, validation and CRC-16 on motor frames |
| [CSV and replay](telemetry/studio/replay.py) | How elapsed time, gaps and simultaneous channel samples survive playback |
| [Notebook](telemetry/analysis/Motor_Control.ipynb) | Rise time, overshoot, settling time and response to a load |
| [Portable C example](embedded/rpm_measurement.h) | Timing and 16-bit counter wrap, integer arithmetic and zero PPR |

Each tab converts one source into timestamped frames for the PySide6 interface. Pyqtgraph displays recent samples. Live and Simulation can save CSV. Replay uses the recorded time axis. The C example is independent of the Python runtime.

### Optional serial input

F103 and F411 are labels for the two telemetry formats used in the original lab. Live requires a compatible serial source at 115200 baud, 8N1. See the [protocol reference](docs/PROTOCOL.md) for M6 and MC2 examples. Studio can display raw ADC and accelerometer values when a valid MC2 message supplies them. MC2 does not report measured shaft feedback.

This release contains no board firmware, CubeIDE projects or physical motor commands. The simulation uses illustrative units. It cannot establish safe operating limits for equipment.

## Tests and analysis

From `telemetry`, use the same virtual environment as above. Replace `python` below with its full path if the environment is not activated.

```sh
python -m pytest -q
python -m pip install -r requirements-analysis.txt
python -m notebook analysis/Motor_Control.ipynb
```

Run the notebook cells in order. The default notebook generates its own labeled simulation. For a short analysis of the included motor file, run this in `telemetry`.

```python
from studio.analysis import load, motor_summary, disturbance

frames = load("examples/motors.csv")
print(motor_summary(frames))
print(disturbance(frames))
```

The analysis windows assume the demo timeline. Adjust them before interpreting other sessions. See [verification and test commands](docs/VERIFICATION.md), [contributing](CONTRIBUTING.md) and [security](SECURITY.md).

## Author and license

Maintained by [Almat Tastybay](https://github.com/Almat0120), a Computer Systems and Software Engineering student at the International Information Technology University in Almaty, Kazakhstan.

The public edition grew out of a university project. It is distributed under the [MIT License](LICENSE). [Provenance and dependencies](THIRD_PARTY.md) describes the scope and exclusions.

# Verification

The public edition was checked independently on Windows with Python 3.11. No board, private source tree or development environment from the course is required to run the simulations.

| Check | Result |
| --- | --- |
| Studio | Qt event loop started and exited successfully |
| Python tests | 27 passed, including serial framing, CRC, simulation, CSV, replay and UI tests |
| Example playback | 90 encoder rows and 2,880 motor rows replayed to completion |
| Analysis | All five notebook code cells ran in order with a noninteractive plotting backend |
| RPM example | All 22 C checks passed using Zig CC 0.13.0 as the host compiler |
| Arm compile check | GCC 14.3.1 compiled the C test for Cortex-M3 and Cortex-M4 with warnings treated as errors |

The Arm checks produced object files only. They did not link or flash firmware. No physical serial link, motor, sensor or safety system was tested. The two screenshots are from Studio replaying the included synthetic recordings.

## Repeat the checks

After [installing Studio](../README.md#run-studio), run the following from the telemetry directory in the activated environment.

```sh
python -m pip check
python -m pytest -q
```

For a headless runner, set `QT_QPA_PLATFORM=offscreen`. For the standalone calculation, run from the repository root with a C11 compiler. The executable returns zero on success or the failing line number.

```sh
cc -std=c11 -Wall -Wextra -Werror embedded/test_rpm.c -o test_rpm
./test_rpm
```

Optional cross-compile checks with Arm GNU Toolchain:

```sh
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -std=c11 -Wall -Wextra -Werror -c embedded/test_rpm.c -o rpm-m3.o
arm-none-eabi-gcc -mcpu=cortex-m4 -mthumb -std=c11 -Wall -Wextra -Werror -c embedded/test_rpm.c -o rpm-m4.o
```

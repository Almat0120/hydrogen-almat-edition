# Almat Telemetry Studio

Follow the [setup and experiments](../README.md#run-studio). Run `python -m studio` from this directory using the configured environment.

| Tab | Replay file | Suggested observation |
| --- | --- | --- |
| HydroGen Encoder | [encoder.csv](examples/encoder.csv) | Compare RPM, input frequency and PWM duty near 59 seconds. |
| Motor Control | [motors.csv](examples/motors.csv) | Compare M1 with M2 during the load disturbance at 8 seconds. |

Both files were generated with seed 42. Their timestamps are synthetic. The adjacent JSON files preserve recording duration. See [protocol details](../docs/PROTOCOL.md) and [verification](../docs/VERIFICATION.md).

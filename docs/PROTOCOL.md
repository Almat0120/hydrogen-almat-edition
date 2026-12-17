# Serial telemetry and recordings

Use **Live → Refresh ports**, select the intended serial interface, then **Connect** on F103 or **Start** on F411. Both use 115200 baud, 8 data bits, no parity, one stop bit and no flow control. Use an interface appropriate for the source. Studio requires a serial port. It does not configure native USB.

[Connection](../telemetry/studio/connection.py) polls a nonblocking serial handle with an 8,192-byte read budget. [LineReader](../telemetry/studio/parser.py) buffers partial ASCII lines, separates multiple frames on LF, strips trailing CR and discards overlong lines until LF. The pending limit is 512 bytes. Stop and reopen after disconnecting. An open port alone says nothing about data quality.

## Encoder · M6

Synthetic valid frame accepted by the Studio decoder.

```text
RPM=N/A TIM3_ARR=999 Pulse=500 delayPC13=0 param_TEST=0 Peak=N/A Avg=N/A Hz=100.0 Edges=100 Signal=PULSES DutyPct=50.0 Enc=0 dt_ms=1000 max_dt_ms=1000 PPR=0
```

The 15 known fields are mandatory. Unknown key/value pairs are ignored. Duplicate known keys and invalid values reject the line. `WAIT`, `PULSES` and `NO_PULSES` describe observation windows. No pulses does not diagnose a broken sensor.

[Measurement](../embedded/rpm_measurement.h) takes a baseline, then uses unsigned counter and millisecond differences. A zero interval keeps the previous baseline. Fewer than 65,536 edges must occur per window. For a worst-case window T seconds, keep the edge rate below 65,536/T and account for bursts. The tick interval must be shorter than 2^32 ms.

- Hz = edges × 1,000 / elapsed milliseconds, displayed to tenths.
- RPM = floor(edges × 60,000 / (elapsed milliseconds × PPR)). PPR defaults to zero. RPM, Peak and Avg are then unavailable. Simulation uses 2 in calibrated scenarios only.
- Peak and integer mean count valid RPM samples since startup. The mean weights each sample equally.
- TIM3_ARR is the reload register. Pulse is the compare value. DutyPct uses the compare value divided by ARR + 1 and clips to 100%.

## Motor diagnostics · MC2

One channel per frame. See the [Python decoder](../telemetry/studio/motor.py). Synthetic parser fixture with a valid checksum:

```text
$MC2,100,2,1,2,3,1,1,999,500,10000,500,999,999,0,0,0,95,3,14,15,0,0,0,0,1,-128,0,200*1720
```

| Numeric positions | Fields |
| --- | --- |
| 1–7 | tick_ms, seq, channel (1–6), mode, state, direction, enabled |
| 8–11 | ARR, CCR, frequency in tenths of Hz, duty in thousandths |
| 12–16 | target, output, feedback, error, flags |
| 17–24 | PSC, ADC validity mask, raw ADC4 through ADC9 |
| 25–28 | ADXL valid, signed raw X, Y, Z |

CRC-16 uses polynomial 0x1021, initial value 0xFFFF, no reflection and no final XOR. Compute `binascii.crc_hqx(payload, 0xFFFF)` on ASCII bytes from `MC2` through the last number, excluding `$` and `*`. Four hexadecimal digits follow the star. CRC detects corruption and does not authenticate a sender.

The legacy MC1 payload ends at field 16. MC2 feedback and error are placeholders and become missing values in Studio. ADC bit 0 represents ADC4. Invalid sensor samples stay missing. Do not infer voltage, acceleration, physical speed or angle without calibration.

## CSV

Each row begins with `session,started_utc,source,timestamp_utc,elapsed_s`. F103 adds 15 columns. F411 adds 33 including model-only fields. UTC time is host reception time for Live and synthetic for Simulation. Multiple channels may share a timestamp. Missing values use empty cells. Replay selects the corresponding tab's schema, retains the source label and disables re-recording.

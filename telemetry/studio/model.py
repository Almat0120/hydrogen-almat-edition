from dataclasses import dataclass
from datetime import datetime

FIELDS = "RPM TIM3_ARR Pulse delayPC13 param_TEST Peak Avg Hz Edges Signal DutyPct Enc dt_ms max_dt_ms PPR".split()
OPTIONAL = {"RPM", "Peak", "Avg", "Hz", "DutyPct"}
FLOATS = {"Hz", "DutyPct"}
LIMITS = {key: 65535 for key in FIELDS}
LIMITS.update(RPM=3932100000, Peak=3932100000, Avg=3932100000, Hz=65535000,
              dt_ms=2**32-1, max_dt_ms=2**32-1, DutyPct=100)

@dataclass(frozen=True)
class Frame:
    timestamp: datetime
    source: str
    values: dict

import re
from .model import FIELDS, OPTIONAL, FLOATS, LIMITS

def parse(line):
    """Return a full M6 frame. Ignore future keys, reject ambiguous or broken input."""
    result = {}
    for token in line.split():
        key, sep, raw = token.partition("=")
        if not sep or not raw:
            raise ValueError("Malformed token")
        if key not in FIELDS:
            continue
        if key in result:
            raise ValueError("Duplicate field")
        if key == "Signal":
            if raw not in ("WAIT", "PULSES", "NO_PULSES"):
                raise ValueError("Invalid signal state")
            value = raw
        elif key in OPTIONAL and raw == "N/A":
            value = None
        else:
            pattern = r"[0-9]{1,10}(?:\.[0-9])?" if key in FLOATS else r"[0-9]{1,10}"
            if not re.fullmatch(pattern, raw):
                raise ValueError("Invalid number")
            value = float(raw) if key in FLOATS else int(raw)
            if value > LIMITS[key]:
                raise ValueError("Out of range")
        result[key] = value
    if result.keys() != set(FIELDS):
        raise ValueError("Missing fields")
    if result["PPR"] == 0 and any(result[k] is not None for k in ("RPM","Peak","Avg")):
        raise ValueError("RPM without calibration")
    return result

class LineReader:
    def __init__(self, decode=parse):
        self.decode = decode
        self.pending = bytearray()
        self.discard = False
        self.rejected = 0

    def feed(self, data):
        for byte in data:
            if byte == 10:
                if self.pending and not self.discard:
                    line = bytes(self.pending).rstrip(b"\r")
                    if line:
                        try:
                            yield self.decode(line.decode("ascii"))
                        except ValueError:
                            self.rejected += 1
                self.pending.clear()
                self.discard = False
            elif not self.discard:
                if len(self.pending) >= 512:
                    self.rejected += 1
                    self.pending.clear()
                    self.discard = True
                else:
                    self.pending.append(byte)

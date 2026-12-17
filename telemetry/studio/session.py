import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from .model import FIELDS
from .parser import parse

META = ["session", "started_utc", "source", "timestamp_utc", "elapsed_s"]

class Recorder:
    def __init__(self, path, source, started=None, fields=FIELDS):
        self.fields = fields
        self.path = Path(path)
        if source not in ("LIVE", "SIMULATION"):
            raise ValueError("Invalid recording source")
        self.source = source
        self.start = (started or datetime.now(timezone.utc)).isoformat()
        self.count = 0
        self.last_elapsed = 0.
        self.file = self.path.open("x", newline="", encoding="utf-8")
        try:
            self.writer = csv.writer(self.file)
            self.writer.writerow(META + self.fields)
            self.file.flush()
        except OSError:
            self.file.close()
            raise

    def append(self, frame, elapsed):
        if frame.source != self.source:
            raise ValueError("Mixed recording sources")
        self.writer.writerow([self.path.stem, self.start, self.source, frame.timestamp.isoformat(),
                              round(elapsed, 6)] + [frame.values[k] for k in self.fields])
        self.file.flush()
        self.count += 1
        self.last_elapsed = elapsed

    def close(self, duration=None):
        if self.file.closed:
            return
        self.file.close()
        # Preserve a trailing loss of signal without inventing a CSV data row.
        summary = {"session": self.path.stem, "source": self.source, "started_utc": self.start,
                   "frames": self.count, "duration_s": max(self.last_elapsed, duration or 0.)}
        self.path.with_suffix(".csv.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

def read_session(path):
    """Validated, typed DataFrame for replay and subsequent notebook analysis."""
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    if not set(META + FIELDS).issubset(raw):
        raise ValueError("Missing CSV columns")
    summary_path = Path(path).with_suffix(".csv.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
    if not isinstance(summary, dict):
        raise ValueError("Invalid session metadata")
    if raw.empty:
        duration = summary.get("duration_s")
        if (summary.get("frames") != 0 or summary.get("source") not in ("LIVE","SIMULATION")
                or not isinstance(duration, (int,float)) or not np.isfinite(duration) or duration < 0):
            raise ValueError("Empty session requires its recording summary")
        raw.attrs.update(source=summary["source"], duration_s=duration)
        return raw
    if not raw.source.isin(["LIVE","SIMULATION"]).all() or any(
            raw[k].nunique() != 1 for k in ("source","started_utc","session")):
        raise ValueError("Inconsistent session metadata")
    raw["elapsed_s"] = pd.to_numeric(raw.elapsed_s)
    t = raw.elapsed_s.to_numpy(dtype=float)
    if not np.isfinite(t).all() or (t < 0).any() or (np.diff(t) < 0).any():
        raise ValueError("Invalid recording timeline")
    for key in ("timestamp_utc", "started_utc"):
        raw[key] = pd.to_datetime(raw[key], utc=True, errors="raise", format="mixed")
        if raw[key].isna().any():
            raise ValueError("Missing timestamp")
    decoded = [parse(" ".join(f"{key}={value or 'N/A'}" for key,value in zip(FIELDS,row)))
               for row in raw[FIELDS].itertuples(index=False,name=None)]
    table = pd.concat([raw[META], pd.DataFrame(decoded, columns=FIELDS)], axis=1)
    table.attrs["source"] = table.source.iloc[0]
    if all(summary.get(k) == raw[k].iloc[0] for k in ("source","session")) and summary.get("frames") == len(raw):
        duration = summary.get("duration_s")
        if isinstance(duration,(int,float)) and np.isfinite(duration) and duration >= t[-1]:
            table.attrs["duration_s"] = duration
    return table

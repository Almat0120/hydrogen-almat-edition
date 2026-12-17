import numpy as np
import pandas as pd
from .model import FIELDS, Frame

class Replay:
    def __init__(self, table, fields=FIELDS):
        self.fields = fields
        self.table = table
        self.times = table.elapsed_s.to_numpy(dtype=float)
        self.duration = float(table.attrs.get("duration_s", self.times[-1] if len(self.times) else 0))
        self.position = 0.
        self.index = 0
        self.playing = False

    def frame(self, i):
        row = self.table.iloc[i]
        return Frame(row.timestamp_utc.to_pydatetime(), row.source,
                     {k: None if pd.isna(row[k]) else row[k] for k in self.fields})

    def seek(self, seconds):
        self.position = float(np.clip(seconds, 0, self.duration))
        self.index = int(self.times.searchsorted(self.position, side="right"))
        return self.frame(self.index - 1) if self.index else None

    def advance(self, delta):
        if not self.playing:
            return []
        self.position = min(self.duration, self.position + delta)
        end = min(self.index + 128, int(self.times.searchsorted(self.position, side="right")))
        frames = [(self.times[i], self.frame(i)) for i in range(self.index, end)]
        self.index = end
        if end == len(self.times) and self.position >= self.duration:
            self.playing = False
        return frames

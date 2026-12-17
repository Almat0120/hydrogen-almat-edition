from datetime import datetime, timezone, timedelta
import numpy as np
from .model import Frame

SCENARIOS = ["Idle", "Acceleration", "Deceleration", "Stable RPM", "Variable Load",
             "Signal Loss", "Uncalibrated Sensor"]

class Simulation:
    def __init__(self, seed=42, start=None):
        self.rng = np.random.default_rng(seed)
        self.start = start or datetime.now(timezone.utc)
        self.tick = self.count = self.total = self.peak = self.max_dt = self.ms = 0
        self.phase = 0
        self.scenario = None

    def step(self, scenario):
        if scenario != self.scenario:
            self.phase = 0
            self.scenario = scenario
        t = self.phase
        self.phase += 1
        self.tick += 1
        dt = int(self.rng.integers(985, 1016))
        self.ms += dt
        self.max_dt = max(self.max_dt, dt)
        if scenario == "Signal Loss":
            return None
        if scenario == "Idle":
            target = 0
        elif scenario == "Acceleration":
            target = min(5600, 250 + 105*t)
        elif scenario == "Deceleration":
            target = max(0, 5600 - 105*t)
        elif scenario == "Stable RPM":
            target = 3000
        else:
            target = 2900 + 1400*np.sin(t/7) + 420*np.sin(t/2.5)
        edges = max(0, round(target * 2 * dt / 60000 + self.rng.normal(0, 0.4))) if target else 0
        ppr = 0 if scenario == "Uncalibrated Sensor" else 2
        rpm = edges*60000//(dt*ppr) if ppr else None
        if rpm is not None:
            self.count += 1
            self.total += rpm
            self.peak = max(self.peak, rpm)
        enc = int(1100 + 300*np.sin(self.tick/9))
        pulse = 20*edges + enc
        pulse = 4001 if pulse >= 3900 else (0 if pulse <= 1000 else pulse)
        v = dict(RPM=rpm, TIM3_ARR=4000, Pulse=pulse, delayPC13=1, param_TEST=1,
                 Peak=self.peak if ppr else None, Avg=self.total//self.count if ppr else None,
                 Hz=(edges*10000//dt)/10, Edges=edges, Signal="PULSES" if edges else "NO_PULSES",
                 DutyPct=min(1000,pulse*1000//4001)/10, Enc=enc, dt_ms=dt,
                 max_dt_ms=self.max_dt, PPR=ppr)
        return Frame(self.start + timedelta(milliseconds=self.ms), "SIMULATION", v)
